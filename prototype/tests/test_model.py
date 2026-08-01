from __future__ import annotations

from app.ml.features import FEATURES


def test_complete_state_produces_bounded_explainable_prediction(client):
    model = client.app.state.model
    state = {
        "age_at_diagnosis": 52,
        "tumor_size_mm": 31,
        "grade": 2,
        "positive_nodes": 1,
        "stage": 2,
        "er_status": 1,
        "pr_status": 1,
        "her2_status": 0,
        "ki67_percent": 24,
        "genomic_risk_score": 45,
        "months_since_diagnosis": 14,
    }
    result = model.predict(state)

    assert 0 <= result["risk_probability"] <= 1
    assert result["risk_band"] in {"low", "moderate", "high"}
    assert result["completeness"] == 1
    assert len(result["contributions"]) == len(FEATURES)
    assert {item["feature"] for item in result["contributions"]} == set(FEATURES)
    assert all(item["direction"] in {"raises", "lowers"} for item in result["contributions"])


def test_missing_state_is_imputed_and_explicitly_limited(client):
    result = client.app.state.model.predict({"age_at_diagnosis": 47})

    assert result["completeness"] < 0.1
    assert result["confidence"] == "low"
    assert result["data_quality"] == "limited"
    assert len(result["missing_features"]) == len(FEATURES) - 1
    assert any("Missing observations imputed" in warning for warning in result["warnings"])
