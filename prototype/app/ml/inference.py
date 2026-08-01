from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from .features import FEATURES, FEATURE_LABELS, FEATURE_UNITS, VALID_RANGES, display_value


class RiskModel:
    def __init__(self, model_path: str | Path, metadata_path: str | Path):
        self.model_path = Path(model_path)
        self.metadata_path = Path(metadata_path)
        self.artifact: dict[str, Any] | None = None
        self.metadata: dict[str, Any] = {}

    @property
    def ready(self) -> bool:
        return self.artifact is not None

    @property
    def version(self) -> str:
        return self.artifact["version"] if self.artifact else "not-loaded"

    def load(self) -> None:
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model artifact not found: {self.model_path}")
        self.artifact = joblib.load(self.model_path)
        self.metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))

    def _prepared_frame(self, state: dict[str, Any]) -> tuple[pd.DataFrame, list[str], list[str], float]:
        if not self.artifact:
            raise RuntimeError("Risk model is not loaded")
        missing = [feature for feature in FEATURES if state.get(feature) is None]
        values: dict[str, float] = {}
        warnings: list[str] = []
        for feature in FEATURES:
            value = state.get(feature)
            if value is None:
                value = self.artifact["medians"][feature]
            value = float(value)
            low, high = VALID_RANGES[feature]
            if value < low or value > high:
                warnings.append(f"{FEATURE_LABELS[feature]} is outside the supported range")
            values[feature] = value
        completeness = (len(FEATURES) - len(missing)) / len(FEATURES)
        if missing:
            labels = ", ".join(FEATURE_LABELS[item] for item in missing[:4])
            suffix = "…" if len(missing) > 4 else ""
            warnings.append(f"Missing observations imputed for this research estimate: {labels}{suffix}")
        return pd.DataFrame([values], columns=FEATURES), missing, warnings, completeness

    def predict(self, state: dict[str, Any]) -> dict[str, Any]:
        if not self.artifact:
            raise RuntimeError("Risk model is not loaded")
        frame, missing, warnings, completeness = self._prepared_frame(state)
        model = self.artifact["model"]
        raw_probability = float(model.predict_proba(frame)[:, 1][0])
        clipped = min(max(raw_probability, 1e-6), 1 - 1e-6)
        raw_logit = math.log(clipped / (1 - clipped))
        probability = float(self.artifact["calibrator"].predict_proba([[raw_logit]])[:, 1][0])
        baseline_probability = float(self.artifact["baseline"].predict_proba(frame)[:, 1][0])

        ablated_rows = pd.concat([frame] * len(FEATURES), ignore_index=True)
        for index, feature in enumerate(FEATURES):
            ablated_rows.loc[index, feature] = float(self.artifact["medians"][feature])
        counterfactual_probabilities = np.clip(model.predict_proba(ablated_rows)[:, 1], 1e-6, 1 - 1e-6)

        contributions = []
        for index, feature in enumerate(FEATURES):
            value = float(frame.iloc[0][feature])
            counterfactual_probability = float(counterfactual_probabilities[index])
            counterfactual_logit = math.log(counterfactual_probability / (1 - counterfactual_probability))
            contribution = raw_logit - counterfactual_logit
            contributions.append(
                {
                    "feature": feature,
                    "label": FEATURE_LABELS[feature],
                    "value": value,
                    "display_value": display_value(feature, value),
                    "unit": FEATURE_UNITS[feature],
                    "contribution": round(float(contribution), 5),
                    "direction": "raises" if contribution >= 0 else "lowers",
                }
            )
        contributions.sort(key=lambda item: abs(item["contribution"]), reverse=True)

        z_scores = {
            feature: abs(
                (float(frame.iloc[0][feature]) - float(self.artifact["means"][feature]))
                / max(float(self.artifact["stds"][feature]), 1e-6)
            )
            for feature in FEATURES
        }
        max_z = max(z_scores.values())
        if max_z > 3.5:
            warnings.append("This state is distant from the model-development distribution")
        if completeness >= 0.95 and max_z <= 2.7:
            confidence = "high"
        elif completeness >= 0.72 and max_z <= 3.5:
            confidence = "moderate"
        else:
            confidence = "low"
        quality = "good" if not warnings else ("caution" if confidence != "low" else "limited")
        risk_band = "low" if probability < 0.05 else ("moderate" if probability < 0.25 else "high")
        return {
            "risk_probability": round(probability, 6),
            "raw_probability": round(raw_probability, 6),
            "baseline_probability": round(baseline_probability, 6),
            "risk_band": risk_band,
            "confidence": confidence,
            "data_quality": quality,
            "completeness": round(completeness, 4),
            "missing_features": missing,
            "warnings": warnings,
            "contributions": contributions,
            "model_version": self.version,
            "max_standardized_distance": round(max_z, 3),
        }
