from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.schemas import CanonicalEventIn, FhirResourceIn


FHIR_CODE_MAP = {
    "tumor-size-mm": "tumor_size_mm",
    "tumour-size-mm": "tumor_size_mm",
    "21889-1": "tumor_size_mm",
    "histologic-grade": "grade",
    "grade": "grade",
    "positive-nodes": "positive_nodes",
    "stage": "stage",
    "er-status": "er_status",
    "pr-status": "pr_status",
    "her2-status": "her2_status",
    "ki67": "ki67_percent",
    "ki67-percent": "ki67_percent",
    "genomic-risk": "genomic_risk_score",
    "genomic-risk-score": "genomic_risk_score",
    "months-since-diagnosis": "months_since_diagnosis",
}


def _coding_value(code: dict[str, Any] | None) -> str:
    if not code:
        raise ValueError("FHIR resource requires a code")
    for coding in code.get("coding", []):
        value = str(coding.get("code", "")).strip()
        if value:
            return value
    text = str(code.get("text", "")).strip()
    if text:
        return text
    raise ValueError("FHIR code has no coding.code or text")


def map_fhir_resource(resource: FhirResourceIn) -> CanonicalEventIn:
    if resource.resourceType != "Observation":
        raise ValueError("The prototype currently accepts FHIR Observation resources only")
    source_code = _coding_value(resource.code)
    normalized = source_code.lower().replace("_", "-")
    feature = FHIR_CODE_MAP.get(normalized)
    if not feature:
        raise ValueError(f"Unsupported FHIR observation code: {source_code}")

    unit = None
    if resource.valueQuantity is not None:
        if "value" not in resource.valueQuantity:
            raise ValueError("valueQuantity.value is required")
        value: Any = resource.valueQuantity["value"]
        unit = resource.valueQuantity.get("unit") or resource.valueQuantity.get("code")
    elif resource.valueInteger is not None:
        value = resource.valueInteger
    elif resource.valueBoolean is not None:
        value = resource.valueBoolean
    elif resource.valueString is not None:
        value = resource.valueString
    else:
        raise ValueError("FHIR Observation needs a supported value[x]")

    return CanonicalEventIn(
        event_type="observation",
        effective_at=resource.effectiveDateTime or resource.issued or datetime.now(timezone.utc),
        source=f"FHIR R4{f'/{resource.id}' if resource.id else ''}",
        code=feature,
        value=value,
        unit=unit,
        note="Mapped from a FHIR R4 Observation",
    )
