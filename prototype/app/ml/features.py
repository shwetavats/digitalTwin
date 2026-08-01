from __future__ import annotations

from typing import Any


FEATURES = [
    "age_at_diagnosis",
    "tumor_size_mm",
    "grade",
    "positive_nodes",
    "stage",
    "er_status",
    "pr_status",
    "her2_status",
    "ki67_percent",
    "genomic_risk_score",
    "months_since_diagnosis",
]

FEATURE_LABELS = {
    "age_at_diagnosis": "Age at diagnosis",
    "tumor_size_mm": "Tumour size",
    "grade": "Histologic grade",
    "positive_nodes": "Positive lymph nodes",
    "stage": "Tumour stage",
    "er_status": "ER positive",
    "pr_status": "PR positive",
    "her2_status": "HER2 positive",
    "ki67_percent": "Ki-67",
    "genomic_risk_score": "Genomic risk score",
    "months_since_diagnosis": "Months since diagnosis",
}

FEATURE_UNITS = {
    "age_at_diagnosis": "years",
    "tumor_size_mm": "mm",
    "grade": "grade",
    "positive_nodes": "nodes",
    "stage": "stage",
    "er_status": "boolean",
    "pr_status": "boolean",
    "her2_status": "boolean",
    "ki67_percent": "%",
    "genomic_risk_score": "score",
    "months_since_diagnosis": "months",
}

VALID_RANGES = {
    "age_at_diagnosis": (18.0, 95.0),
    "tumor_size_mm": (1.0, 150.0),
    "grade": (1.0, 3.0),
    "positive_nodes": (0.0, 40.0),
    "stage": (1.0, 4.0),
    "er_status": (0.0, 1.0),
    "pr_status": (0.0, 1.0),
    "her2_status": (0.0, 1.0),
    "ki67_percent": (0.0, 100.0),
    "genomic_risk_score": (0.0, 100.0),
    "months_since_diagnosis": (0.0, 120.0),
}

WHAT_IF_FEATURES = {
    "tumor_size_mm",
    "positive_nodes",
    "ki67_percent",
    "genomic_risk_score",
    "months_since_diagnosis",
}


def numeric_value(value: Any) -> float:
    if isinstance(value, bool):
        return float(int(value))
    if isinstance(value, (int, float)):
        return float(value)
    normalized = str(value).strip().lower()
    if normalized in {"positive", "pos", "yes", "true", "+"}:
        return 1.0
    if normalized in {"negative", "neg", "no", "false", "-"}:
        return 0.0
    return float(normalized)


def validate_feature(code: str, value: Any) -> tuple[float, list[str]]:
    if code not in VALID_RANGES:
        raise ValueError(f"Unsupported clinical feature: {code}")
    parsed = numeric_value(value)
    low, high = VALID_RANGES[code]
    warnings: list[str] = []
    if parsed < low or parsed > high:
        raise ValueError(f"{FEATURE_LABELS[code]} must be between {low:g} and {high:g}")
    if code in {"grade", "positive_nodes", "stage", "er_status", "pr_status", "her2_status"}:
        if not parsed.is_integer():
            raise ValueError(f"{FEATURE_LABELS[code]} must be a whole number")
    return parsed, warnings


def display_value(code: str, value: float | int | None) -> str:
    if value is None:
        return "Not observed"
    if code in {"er_status", "pr_status", "her2_status"}:
        return "Positive" if float(value) >= 0.5 else "Negative"
    if code in {"grade", "positive_nodes", "stage", "months_since_diagnosis"}:
        return str(int(round(float(value))))
    if code in {"ki67_percent", "genomic_risk_score"}:
        return f"{float(value):.0f}"
    return f"{float(value):.1f}"
