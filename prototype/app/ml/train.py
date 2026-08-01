from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURES, FEATURE_LABELS, VALID_RANGES


SEED = 202627
MODEL_VERSION = "oncotwin-brca-etr-synthetic-v1"


def sigmoid(value: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(value, -30, 30)))


def generate_synthetic_cohort(n: int = 3200, seed: int = SEED) -> pd.DataFrame:
    """Generate a deterministic METABRIC-style teaching cohort.

    This is deliberately not presented as a clinically representative dataset. It
    gives the complete prototype a reproducible model and test surface until a
    governed real-cohort pipeline is connected.
    """

    rng = np.random.default_rng(seed)
    age = np.clip(rng.normal(58, 12, n), 24, 88)
    er = rng.binomial(1, 0.72, n)
    pr = rng.binomial(1, np.where(er == 1, 0.68, 0.12), n)
    her2 = rng.binomial(1, np.where(er == 1, 0.14, 0.25), n)
    triple_negative = (er == 0) & (pr == 0) & (her2 == 0)
    grade_latent = 1.45 + 0.75 * triple_negative + 0.38 * her2 + rng.normal(0, 0.55, n)
    grade = np.clip(np.rint(grade_latent), 1, 3).astype(int)
    tumor_size = np.clip(rng.gamma(2.2, 11.5, n) + 3.8 * (grade - 1), 4, 110)
    node_rate = np.clip(0.25 + tumor_size / 37 + 0.38 * (grade - 1), 0.2, 7.5)
    nodes = np.clip(rng.poisson(node_rate), 0, 28)
    stage_score = 1 + (tumor_size >= 20) + (tumor_size >= 50) + (nodes >= 4)
    stage = np.clip(stage_score + rng.binomial(1, 0.08, n), 1, 4).astype(int)
    ki67 = np.clip(rng.normal(13 + 14 * (grade - 1) + 15 * triple_negative + 7 * her2, 10, n), 2, 95)
    genomic = np.clip(
        rng.normal(25 + 17 * (grade - 1) + 18 * triple_negative + 8 * her2 - 6 * er, 12, n),
        2,
        98,
    )
    months = np.clip(rng.gamma(2.0, 13.0, n), 0, 60)

    logit = (
        -4.25
        + 0.020 * (age - 55)
        + 0.025 * (tumor_size - 25)
        + 0.53 * (grade - 1)
        + 0.19 * nodes
        + 0.37 * (stage - 1)
        + 0.43 * (1 - er)
        + 0.22 * her2
        + 0.016 * (ki67 - 20)
        + 0.020 * (genomic - 40)
        - 0.010 * months
        + 0.48 * triple_negative
        + 0.36 * ((tumor_size > 45) & (nodes >= 4))
        + rng.normal(0, 0.42, n)
    )
    recurrence = rng.binomial(1, sigmoid(logit))
    return pd.DataFrame(
        {
            "age_at_diagnosis": age.round(1),
            "tumor_size_mm": tumor_size.round(1),
            "grade": grade,
            "positive_nodes": nodes,
            "stage": stage,
            "er_status": er,
            "pr_status": pr,
            "her2_status": her2,
            "ki67_percent": ki67.round(1),
            "genomic_risk_score": genomic.round(1),
            "months_since_diagnosis": months.round(1),
            "recurrence_within_5y": recurrence,
        }
    )


def expected_calibration_error(y_true: np.ndarray, probabilities: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0, 1, bins + 1)
    value = 0.0
    for index in range(bins):
        mask = (probabilities >= edges[index]) & (
            probabilities <= edges[index + 1] if index == bins - 1 else probabilities < edges[index + 1]
        )
        if np.any(mask):
            value += float(np.mean(mask)) * abs(float(np.mean(y_true[mask])) - float(np.mean(probabilities[mask])))
    return value


def metric_block(y_true: np.ndarray, probabilities: np.ndarray, threshold: float = 0.35) -> dict[str, float]:
    predicted = (probabilities >= threshold).astype(int)
    return {
        "auroc": round(float(roc_auc_score(y_true, probabilities)), 4),
        "auprc": round(float(average_precision_score(y_true, probabilities)), 4),
        "brier": round(float(brier_score_loss(y_true, probabilities)), 4),
        "ece": round(expected_calibration_error(y_true, probabilities), 4),
        "accuracy": round(float(accuracy_score(y_true, predicted)), 4),
        "precision": round(float(precision_score(y_true, predicted, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, predicted, zero_division=0)), 4),
    }


def train_model(
    model_path: str | Path,
    metadata_path: str | Path,
    cohort_path: str | Path | None = None,
) -> dict:
    cohort = generate_synthetic_cohort()
    development, test = train_test_split(
        cohort, test_size=0.15, stratify=cohort["recurrence_within_5y"], random_state=SEED
    )
    train, validation = train_test_split(
        development,
        test_size=0.1765,
        stratify=development["recurrence_within_5y"],
        random_state=SEED,
    )
    x_train, y_train = train[FEATURES], train["recurrence_within_5y"].to_numpy()
    x_validation, y_validation = validation[FEATURES], validation["recurrence_within_5y"].to_numpy()
    x_test, y_test = test[FEATURES], test["recurrence_within_5y"].to_numpy()

    baseline = Pipeline(
        [
            ("scale", StandardScaler()),
            ("model", LogisticRegression(C=0.8, max_iter=1500, class_weight="balanced", random_state=SEED)),
        ]
    )
    baseline.fit(x_train, y_train)

    candidate = ExtraTreesClassifier(
        n_estimators=250,
        max_depth=8,
        min_samples_leaf=7,
        max_features=0.9,
        class_weight="balanced",
        n_jobs=2,
        random_state=SEED,
    )
    candidate.fit(x_train, y_train)

    raw_validation = np.clip(candidate.predict_proba(x_validation)[:, 1], 1e-6, 1 - 1e-6)
    calibration_input = np.log(raw_validation / (1 - raw_validation)).reshape(-1, 1)
    calibrator = LogisticRegression(C=1000, max_iter=1000, random_state=SEED)
    calibrator.fit(calibration_input, y_validation)

    raw_test = np.clip(candidate.predict_proba(x_test)[:, 1], 1e-6, 1 - 1e-6)
    calibrated_test = calibrator.predict_proba(np.log(raw_test / (1 - raw_test)).reshape(-1, 1))[:, 1]
    baseline_test = baseline.predict_proba(x_test)[:, 1]
    means = x_train.mean().to_dict()
    stds = x_train.std().replace(0, 1).to_dict()
    medians = x_train.median().to_dict()
    train_min = x_train.min().to_dict()
    train_max = x_train.max().to_dict()

    model_path = Path(model_path)
    metadata_path = Path(metadata_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    artifact = {
        "model": candidate,
        "baseline": baseline,
        "calibrator": calibrator,
        "features": FEATURES,
        "means": means,
        "stds": stds,
        "medians": medians,
        "train_min": train_min,
        "train_max": train_max,
        "version": MODEL_VERSION,
    }
    joblib.dump(artifact, model_path)

    subgroup: dict[str, dict[str, float]] = {}
    for name, mask in {
        "age_under_50": x_test["age_at_diagnosis"].to_numpy() < 50,
        "age_50_plus": x_test["age_at_diagnosis"].to_numpy() >= 50,
        "er_positive": x_test["er_status"].to_numpy() == 1,
        "er_negative": x_test["er_status"].to_numpy() == 0,
    }.items():
        if int(mask.sum()) >= 25 and len(np.unique(y_test[mask])) == 2:
            subgroup[name] = {
                "n": int(mask.sum()),
                "auroc": round(float(roc_auc_score(y_test[mask], calibrated_test[mask])), 4),
                "brier": round(float(brier_score_loss(y_test[mask], calibrated_test[mask])), 4),
            }

    calibration_points = calibration_curve(y_test, calibrated_test, n_bins=8, strategy="quantile")
    metadata = {
        "model_name": "Calibrated extremely-randomised-trees risk demonstrator",
        "model_version": MODEL_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "intended_use": "Software-engineering research demonstration of longitudinal, explainable risk monitoring.",
        "excluded_use": "Diagnosis, treatment selection, dosage, causal inference, or clinical decision-making.",
        "training_data": "Deterministic synthetic METABRIC-style cohort; not clinical evidence.",
        "explanation_method": (
            "Local one-feature ablation in raw-model log-odds relative to the training median; "
            "directional and non-causal."
        ),
        "cohort_size": int(len(cohort)),
        "split_sizes": {"train": int(len(train)), "validation": int(len(validation)), "test": int(len(test))},
        "event_rate": round(float(cohort["recurrence_within_5y"].mean()), 4),
        "risk_band_thresholds": {
            "low": "probability < 0.05",
            "moderate": "0.05 <= probability < 0.25",
            "high": "probability >= 0.25",
            "status": "demonstration thresholds; not clinically validated",
        },
        "feature_labels": FEATURE_LABELS,
        "valid_ranges": VALID_RANGES,
        "metrics": {
            "baseline_logistic": metric_block(y_test, baseline_test),
            "candidate_calibrated": metric_block(y_test, calibrated_test),
        },
        "subgroup_metrics": subgroup,
        "calibration_curve": {
            "observed": [round(float(v), 4) for v in calibration_points[0]],
            "predicted": [round(float(v), 4) for v in calibration_points[1]],
        },
        "limitations": [
            "The current artifact is trained on synthetic data and cannot establish clinical performance.",
            "Feature contributions explain model behaviour and are not causal effects.",
            "External validation on a governed real cohort is required before any clinical study.",
            "The prototype intentionally excludes treatment recommendations.",
        ],
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    if cohort_path:
        cohort_path = Path(cohort_path)
        cohort_path.parent.mkdir(parents=True, exist_ok=True)
        cohort.to_csv(cohort_path, index=False)
    return metadata
