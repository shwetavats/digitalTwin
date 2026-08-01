from __future__ import annotations

from datetime import datetime

from app.schemas import CanonicalEventIn

from .twin import TwinService


DEMO_PATIENTS = [
    {
        "id": "TW-1001",
        "pseudonym": "Asha M. (synthetic)",
        "baseline": {"age_at_diagnosis": 47, "diagnosis_year": 2025},
        "events": [
            ("2025-02-04T09:00:00+00:00", "tumor_size_mm", 19, "mm", "Imaging summary"),
            ("2025-02-07T09:00:00+00:00", "grade", 1, None, "Pathology"),
            ("2025-02-07T09:05:00+00:00", "er_status", 1, None, "Pathology"),
            ("2025-02-07T09:06:00+00:00", "pr_status", 1, None, "Pathology"),
            ("2025-02-07T09:07:00+00:00", "her2_status", 0, None, "Pathology"),
            ("2025-02-18T09:00:00+00:00", "positive_nodes", 0, "nodes", "Surgery"),
            ("2025-02-18T09:02:00+00:00", "stage", 1, None, "Tumour board"),
            ("2025-02-20T09:00:00+00:00", "ki67_percent", 11, "%", "Pathology"),
            ("2025-03-03T09:00:00+00:00", "genomic_risk_score", 21, None, "Molecular report"),
            ("2026-02-03T09:00:00+00:00", "months_since_diagnosis", 12, "months", "Follow-up"),
        ],
    },
    {
        "id": "TW-1002",
        "pseudonym": "Meera K. (synthetic)",
        "baseline": {"age_at_diagnosis": 61, "diagnosis_year": 2025},
        "events": [
            ("2025-06-12T10:00:00+00:00", "tumor_size_mm", 48, "mm", "Imaging summary"),
            ("2025-06-15T10:00:00+00:00", "grade", 3, None, "Pathology"),
            ("2025-06-15T10:05:00+00:00", "er_status", 0, None, "Pathology"),
            ("2025-06-15T10:06:00+00:00", "pr_status", 0, None, "Pathology"),
            ("2025-06-15T10:07:00+00:00", "her2_status", 1, None, "Pathology"),
            ("2025-06-28T10:00:00+00:00", "positive_nodes", 5, "nodes", "Surgery"),
            ("2025-06-28T10:02:00+00:00", "stage", 3, None, "Tumour board"),
            ("2025-07-01T10:00:00+00:00", "ki67_percent", 49, "%", "Pathology"),
            ("2025-07-10T10:00:00+00:00", "genomic_risk_score", 74, None, "Molecular report"),
            ("2026-02-12T10:00:00+00:00", "months_since_diagnosis", 8, "months", "Follow-up"),
        ],
    },
    {
        "id": "TW-1003",
        "pseudonym": "Kavya R. (synthetic)",
        "baseline": {"age_at_diagnosis": 53, "diagnosis_year": 2026},
        "events": [
            ("2026-01-08T11:00:00+00:00", "tumor_size_mm", 34, "mm", "Imaging summary"),
            ("2026-01-10T11:00:00+00:00", "grade", 3, None, "Pathology"),
            ("2026-01-10T11:05:00+00:00", "er_status", 0, None, "Pathology"),
            ("2026-01-10T11:06:00+00:00", "pr_status", 0, None, "Pathology"),
            ("2026-01-10T11:07:00+00:00", "her2_status", 0, None, "Pathology"),
            ("2026-01-22T11:00:00+00:00", "positive_nodes", 2, "nodes", "Surgery"),
            ("2026-01-22T11:02:00+00:00", "stage", 2, None, "Tumour board"),
            ("2026-01-25T11:00:00+00:00", "ki67_percent", 71, "%", "Pathology"),
            ("2026-02-02T11:00:00+00:00", "genomic_risk_score", 86, None, "Molecular report"),
            ("2026-05-08T11:00:00+00:00", "months_since_diagnosis", 4, "months", "Follow-up"),
        ],
    },
    {
        "id": "TW-1004",
        "pseudonym": "Leela S. (synthetic)",
        "baseline": {"age_at_diagnosis": 68, "diagnosis_year": 2024},
        "events": [
            ("2024-08-19T08:30:00+00:00", "tumor_size_mm", 27, "mm", "Imaging summary"),
            ("2024-08-22T08:30:00+00:00", "grade", 2, None, "Pathology"),
            ("2024-08-22T08:35:00+00:00", "er_status", 1, None, "Pathology"),
            ("2024-08-22T08:36:00+00:00", "pr_status", 1, None, "Pathology"),
            ("2024-08-22T08:37:00+00:00", "her2_status", 0, None, "Pathology"),
            ("2024-09-04T08:30:00+00:00", "positive_nodes", 1, "nodes", "Surgery"),
            ("2024-09-04T08:32:00+00:00", "stage", 2, None, "Tumour board"),
            ("2024-09-06T08:30:00+00:00", "ki67_percent", 24, "%", "Pathology"),
            ("2024-09-16T08:30:00+00:00", "genomic_risk_score", 44, None, "Molecular report"),
            ("2026-02-19T08:30:00+00:00", "months_since_diagnosis", 18, "months", "Follow-up"),
        ],
    },
    {
        "id": "TW-1005",
        "pseudonym": "Naina P. (synthetic)",
        "baseline": {"age_at_diagnosis": 42, "diagnosis_year": 2026},
        "events": [
            ("2026-02-14T12:00:00+00:00", "tumor_size_mm", 18, "mm", "Imaging summary"),
            ("2026-02-17T12:00:00+00:00", "grade", 2, None, "Pathology"),
            ("2026-02-17T12:05:00+00:00", "er_status", 1, None, "Pathology"),
            ("2026-02-17T12:06:00+00:00", "pr_status", 0, None, "Pathology"),
            ("2026-02-17T12:07:00+00:00", "her2_status", 0, None, "Pathology"),
            ("2026-02-26T12:00:00+00:00", "positive_nodes", 0, "nodes", "Surgery"),
            ("2026-02-26T12:02:00+00:00", "stage", 1, None, "Tumour board"),
            ("2026-03-01T12:00:00+00:00", "ki67_percent", 31, "%", "Pathology"),
            ("2026-07-14T12:00:00+00:00", "months_since_diagnosis", 5, "months", "Follow-up"),
        ],
    },
]


def seed_demo(service: TwinService, reset: bool = False) -> None:
    if reset:
        service.database.clear_demo()
    if service.database.is_seeded():
        return
    for patient in DEMO_PATIENTS:
        service.create_patient(patient["id"], patient["pseudonym"], patient["baseline"])
        for effective_at, code, value, unit, source in patient["events"]:
            service.append_event(
                patient["id"],
                CanonicalEventIn(
                    event_type="follow-up" if code == "months_since_diagnosis" else "observation",
                    effective_at=datetime.fromisoformat(effective_at),
                    source=source,
                    code=code,
                    value=value,
                    unit=unit,
                ),
            )
