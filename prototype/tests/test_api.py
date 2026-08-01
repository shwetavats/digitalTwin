from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_and_seeded_patient_contract(client):
    health = client.get("/api/health")
    patients = client.get("/api/patients")
    detail = client.get("/api/patients/TW-1001")

    assert health.status_code == 200
    assert health.json()["model_ready"] is True
    assert health.json()["research_only"] is True
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["x-research-only"] == "true"
    assert len(patients.json()["items"]) == 5
    payload = detail.json()
    assert payload["state"]["state_version"] == 10
    assert len(payload["trajectory"]) == 10
    assert len(payload["latest_prediction"]["contributions"]) == 11
    assert "clinical use" in payload["disclaimer"]


def test_canonical_event_advances_twin_and_prediction(client):
    before = client.get("/api/patients/TW-1001").json()
    response = client.post(
        "/api/patients/TW-1001/events",
        json={
            "event_type": "follow-up",
            "effective_at": "2026-07-30T09:00:00Z",
            "source": "Automated test",
            "code": "months_since_diagnosis",
            "value": 17,
            "unit": "months",
            "note": "Contract test",
        },
    )
    after = client.get("/api/patients/TW-1001").json()

    assert response.status_code == 201
    assert response.json()["prediction"]["model_version"].startswith("oncotwin-brca")
    assert after["state"]["state_version"] == before["state"]["state_version"] + 1
    assert after["state"]["months_since_diagnosis"] == 17
    assert len(after["trajectory"]) == len(before["trajectory"]) + 1


def test_late_historical_event_is_versioned_without_overwriting_current_state(client):
    response = client.post(
        "/api/patients/TW-1001/events",
        json={
            "event_type": "observation",
            "effective_at": "2025-01-20T09:00:00Z",
            "source": "Late historical import",
            "code": "tumor_size_mm",
            "value": 12,
            "unit": "mm",
        },
    )
    detail = client.get("/api/patients/TW-1001").json()

    assert response.status_code == 201
    assert response.json()["late_arrival"] is True
    assert detail["state"]["state_version"] == 11
    assert detail["state"]["tumor_size_mm"] == 19
    assert detail["trajectory"][0]["state_version"] == 1
    assert detail["trajectory"][-1]["state_version"] == 11


def test_fhir_observation_is_mapped_and_audited(client):
    response = client.post(
        "/api/patients/TW-1005/fhir",
        json={
            "resourceType": "Observation",
            "id": "obs-genomic-1",
            "status": "final",
            "effectiveDateTime": "2026-07-20T12:00:00Z",
            "code": {"coding": [{"system": "https://oncotwin.local/codes", "code": "genomic-risk-score"}]},
            "valueQuantity": {"value": 38, "unit": "score"},
        },
    )
    audit = client.get("/api/patients/TW-1005/audit").json()["items"]

    assert response.status_code == 201
    assert response.json()["mapped_event"]["code"] == "genomic_risk_score"
    assert response.json()["mapped_event"]["source"] == "FHIR R4/obs-genomic-1"
    assert any(item["action"] == "event-appended" for item in audit)


def test_domain_validation_rejects_out_of_range_value(client):
    response = client.post(
        "/api/patients/TW-1001/events",
        json={
            "event_type": "observation",
            "source": "Automated test",
            "code": "tumor_size_mm",
            "value": 500,
        },
    )

    assert response.status_code == 422
    assert "between 1 and 150" in response.json()["detail"]


def test_what_if_does_not_mutate_stored_twin(client):
    before = client.get("/api/patients/TW-1002").json()
    response = client.post(
        "/api/patients/TW-1002/what-if",
        json={"changes": {"tumor_size_mm": 22, "positive_nodes": 1}},
    )
    after = client.get("/api/patients/TW-1002").json()

    assert response.status_code == 200
    assert "not a causal estimate" in response.json()["non_causal_notice"]
    assert before["state"]["state_version"] == after["state"]["state_version"]
    assert before["state"]["tumor_size_mm"] == after["state"]["tumor_size_mm"]


def test_model_card_report_and_reset(client):
    model_card = client.get("/api/model-card")
    report = client.get("/api/patients/TW-1003/report")
    reset = client.post("/api/admin/reset-demo", json={"confirmation": "RESET DEMO"})

    assert model_card.status_code == 200
    assert "candidate_calibrated" in model_card.json()["metrics"]
    assert model_card.json()["research_only"] is True
    assert report.status_code == 200
    assert "OncoTwin-BRCA research report" in report.text
    assert "not for diagnosis" in report.text
    assert reset.status_code == 200
    assert reset.json()["patients"] == 5


def test_unknown_twin_and_unsupported_fhir_are_safe_errors(client):
    missing = client.get("/api/patients/TW-9999")
    unsupported = client.post(
        "/api/patients/TW-1001/fhir",
        json={
            "resourceType": "MedicationRequest",
            "code": {"text": "drug"},
            "valueString": "excluded",
        },
    )

    assert missing.status_code == 404
    assert unsupported.status_code == 422
    assert "Observation" in unsupported.json()["detail"]


def test_optional_research_token_protects_data_endpoints(tmp_path, model_files):
    model_path, metadata_path = model_files
    settings = Settings(
        environment="test-auth",
        database_path=tmp_path / "auth.db",
        model_path=model_path,
        metadata_path=metadata_path,
        static_path=Settings().static_path,
        api_token="test-secret",
    )
    with TestClient(create_app(settings)) as protected:
        assert protected.get("/api/health").status_code == 200
        assert protected.get("/api/patients").status_code == 401
        authorised = protected.get(
            "/api/patients",
            headers={"Authorization": "Bearer test-secret"},
        )
        assert authorised.status_code == 200
        assert len(authorised.json()["items"]) == 5
