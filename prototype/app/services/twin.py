from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from typing import Any

from app.db import Database, json_text
from app.ml.features import (
    FEATURES,
    FEATURE_LABELS,
    FEATURE_UNITS,
    WHAT_IF_FEATURES,
    display_value,
    validate_feature,
)
from app.ml.inference import RiskModel
from app.schemas import CanonicalEventIn


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def subtype_from_state(state: dict[str, Any]) -> str:
    required = (state.get("er_status"), state.get("pr_status"), state.get("her2_status"))
    if any(value is None for value in required):
        return "Pending receptor profile"
    er, pr, her2 = (int(float(value)) for value in required)
    if er == 0 and pr == 0 and her2 == 0:
        return "Triple-negative"
    if her2 == 1 and er == 0:
        return "HER2-enriched"
    if er == 1 and float(state.get("ki67_percent") or 0) >= 25:
        return "Luminal B-like"
    if er == 1:
        return "Luminal A-like"
    return "Other / unclassified"


class TwinService:
    def __init__(self, database: Database, model: RiskModel, disclaimer: str):
        self.database = database
        self.model = model
        self.disclaimer = disclaimer

    def create_patient(self, patient_id: str, pseudonym: str, baseline: dict[str, Any]) -> None:
        timestamp = now_iso()
        with self.database.connect() as connection:
            connection.execute(
                """INSERT INTO patients(id, pseudonym, baseline_json, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (patient_id, pseudonym, json_text(baseline), timestamp, timestamp),
            )
            connection.execute(
                "INSERT INTO audit_log(patient_id, action, created_at, detail_json) VALUES (?, ?, ?, ?)",
                (patient_id, "patient-created", timestamp, json_text({"cohort": "SYNTHETIC-DEMO"})),
            )

    def append_event(self, patient_id: str, event: CanonicalEventIn) -> dict[str, Any]:
        value, validation_warnings = validate_feature(event.code, event.value)
        received_at = now_iso()
        payload = {
            "code": event.code,
            "value": value,
            "unit": event.unit or FEATURE_UNITS[event.code],
            "note": event.note,
        }
        with self.database.connect() as connection:
            patient = connection.execute("SELECT id FROM patients WHERE id = ?", (patient_id,)).fetchone()
            if not patient:
                raise KeyError(patient_id)
            previous_latest = connection.execute(
                "SELECT MAX(effective_at) AS effective_at FROM events WHERE patient_id = ?",
                (patient_id,),
            ).fetchone()
            previous_latest_at = previous_latest["effective_at"] if previous_latest else None
            is_late_arrival = bool(previous_latest_at and event.effective_at.isoformat() < previous_latest_at)
            cursor = connection.execute(
                """INSERT INTO events(
                       patient_id, event_type, code, effective_at, received_at, source,
                       payload_json, quality_status, schema_version
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '1.0')""",
                (
                    patient_id,
                    event.event_type,
                    event.code,
                    event.effective_at.isoformat(),
                    received_at,
                    event.source,
                    json_text(payload),
                    "valid" if not validation_warnings else "warning",
                ),
            )
            event_id = int(cursor.lastrowid)
            connection.execute("UPDATE patients SET updated_at = ? WHERE id = ?", (received_at, patient_id))
            connection.execute(
                "INSERT INTO audit_log(patient_id, action, created_at, detail_json) VALUES (?, ?, ?, ?)",
                (
                    patient_id,
                    "event-appended",
                    received_at,
                    json_text(
                        {
                            "event_id": event_id,
                            "code": event.code,
                            "source": event.source,
                            "late_arrival": is_late_arrival,
                        }
                    ),
                ),
            )
        prediction_time = None if is_late_arrival else event.effective_at.isoformat()
        prediction = self.predict_and_store(patient_id, event_id, prediction_time)
        return {"event_id": event_id, "late_arrival": is_late_arrival, "prediction": prediction}

    def state_at(self, patient_id: str, until: str | None = None) -> dict[str, Any]:
        with self.database.connect() as connection:
            patient = connection.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
            if not patient:
                raise KeyError(patient_id)
            state = json.loads(patient["baseline_json"])
            query = "SELECT * FROM events WHERE patient_id = ?"
            params: list[Any] = [patient_id]
            if until:
                query += " AND effective_at <= ?"
                params.append(until)
            query += " ORDER BY effective_at, id"
            events = connection.execute(query, params).fetchall()
        for event in events:
            payload = json.loads(event["payload_json"])
            state[event["code"]] = payload["value"]
        state["state_version"] = len(events)
        state["subtype"] = subtype_from_state(state)
        state["patient_id"] = patient_id
        return state

    def predict_and_store(self, patient_id: str, event_id: int | None, effective_at: str | None = None) -> dict[str, Any]:
        state = self.state_at(patient_id, effective_at)
        result = self.model.predict(state)
        timestamp = effective_at or now_iso()
        with self.database.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO predictions(
                       patient_id, event_id, created_at, model_version, risk_probability,
                       raw_probability, baseline_probability, risk_band, confidence, data_quality,
                       completeness, state_version,
                       feature_json, contribution_json, warning_json
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    patient_id,
                    event_id,
                    timestamp,
                    result["model_version"],
                    result["risk_probability"],
                    result["raw_probability"],
                    result["baseline_probability"],
                    result["risk_band"],
                    result["confidence"],
                    result["data_quality"],
                    result["completeness"],
                    state["state_version"],
                    json_text({feature: state.get(feature) for feature in FEATURES}),
                    json_text(result["contributions"]),
                    json_text(result["warnings"]),
                ),
            )
            prediction_id = int(cursor.lastrowid)
            connection.execute(
                "INSERT INTO audit_log(patient_id, action, created_at, detail_json) VALUES (?, ?, ?, ?)",
                (
                    patient_id,
                    "prediction-created",
                    now_iso(),
                    json_text({"prediction_id": prediction_id, "model_version": result["model_version"]}),
                ),
            )
        return {"prediction_id": prediction_id, "created_at": timestamp, **result}

    def _events(self, patient_id: str) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM events WHERE patient_id = ? ORDER BY effective_at DESC, id DESC",
                (patient_id,),
            ).fetchall()
        events = self.database.decode_many(rows, ("payload_json",))
        for event in events:
            event["label"] = FEATURE_LABELS.get(event["code"], event["code"])
            event["display_value"] = display_value(event["code"], event["payload"]["value"])
            event["unit"] = event["payload"].get("unit")
        return events

    def _predictions(self, patient_id: str) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM predictions WHERE patient_id = ? ORDER BY created_at, id",
                (patient_id,),
            ).fetchall()
        return self.database.decode_many(rows, ("feature_json", "contribution_json", "warning_json"))

    def get_patient(self, patient_id: str) -> dict[str, Any]:
        with self.database.connect() as connection:
            row = connection.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
        patient = self.database.decode(row, ("baseline_json",))
        if not patient:
            raise KeyError(patient_id)
        state = self.state_at(patient_id)
        predictions = self._predictions(patient_id)
        events = self._events(patient_id)
        latest = predictions[-1] if predictions else self.predict_and_store(patient_id, None)
        if "contribution" in latest:
            latest["contributions"] = latest.pop("contribution")
        if "warning" in latest:
            latest["warnings"] = latest.pop("warning")
        feature_rows = [
            {
                "feature": feature,
                "label": FEATURE_LABELS[feature],
                "value": state.get(feature),
                "display_value": display_value(feature, state.get(feature)),
                "unit": FEATURE_UNITS[feature],
                "observed": state.get(feature) is not None,
            }
            for feature in FEATURES
        ]
        trajectory = [
            {
                "id": item["id"],
                "created_at": item["created_at"],
                "risk_probability": item["risk_probability"],
                "risk_band": item["risk_band"],
                "confidence": item["confidence"],
                "state_version": item["state_version"],
            }
            for item in predictions
        ]
        return {
            "patient": {
                "id": patient["id"],
                "pseudonym": patient["pseudonym"],
                "cohort": patient["cohort"],
                "created_at": patient["created_at"],
                "updated_at": patient["updated_at"],
                "diagnosis_year": patient["baseline"].get("diagnosis_year"),
            },
            "state": state,
            "features": feature_rows,
            "latest_prediction": latest,
            "trajectory": trajectory,
            "events": events,
            "disclaimer": self.disclaimer,
        }

    def list_patients(self) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """SELECT p.*,
                       (SELECT risk_probability FROM predictions x WHERE x.patient_id = p.id ORDER BY x.created_at DESC, x.id DESC LIMIT 1) AS risk_probability,
                       (SELECT risk_band FROM predictions x WHERE x.patient_id = p.id ORDER BY x.created_at DESC, x.id DESC LIMIT 1) AS risk_band,
                       (SELECT confidence FROM predictions x WHERE x.patient_id = p.id ORDER BY x.created_at DESC, x.id DESC LIMIT 1) AS confidence,
                       (SELECT state_version FROM predictions x WHERE x.patient_id = p.id ORDER BY x.created_at DESC, x.id DESC LIMIT 1) AS state_version
                   FROM patients p ORDER BY p.id"""
            ).fetchall()
        result = []
        for row in rows:
            state = self.state_at(row["id"])
            result.append(
                {
                    "id": row["id"],
                    "pseudonym": row["pseudonym"],
                    "cohort": row["cohort"],
                    "updated_at": row["updated_at"],
                    "risk_probability": row["risk_probability"],
                    "risk_band": row["risk_band"],
                    "confidence": row["confidence"],
                    "state_version": row["state_version"],
                    "subtype": state["subtype"],
                }
            )
        return result

    def what_if(self, patient_id: str, changes: dict[str, float | int]) -> dict[str, Any]:
        unsupported = sorted(set(changes) - WHAT_IF_FEATURES)
        if unsupported:
            raise ValueError(f"What-if does not allow: {', '.join(unsupported)}")
        state = self.state_at(patient_id)
        validated: dict[str, float] = {}
        for feature, value in changes.items():
            validated[feature] = validate_feature(feature, value)[0]
            state[feature] = validated[feature]
        result = self.model.predict(state)
        return {
            "changes": validated,
            "prediction": result,
            "non_causal_notice": (
                "This sensitivity check changes model inputs only. It is not a causal estimate, intervention, or treatment recommendation."
            ),
        }

    def audit_log(self, patient_id: str) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM audit_log WHERE patient_id = ? ORDER BY created_at DESC, id DESC LIMIT 100",
                (patient_id,),
            ).fetchall()
        return self.database.decode_many(rows, ("detail_json",))

    def report_html(self, patient_id: str) -> str:
        data = self.get_patient(patient_id)
        patient = data["patient"]
        state = data["state"]
        prediction = data["latest_prediction"]
        feature_rows = "".join(
            f"<tr><td>{html.escape(item['label'])}</td><td>{html.escape(item['display_value'])}</td><td>{html.escape(item['unit'])}</td></tr>"
            for item in data["features"]
        )
        factor_rows = "".join(
            f"<li><strong>{html.escape(item['label'])}</strong>: {html.escape(item['direction'])} the model output ({item['contribution']:+.3f})</li>"
            for item in prediction["contributions"][:6]
        )
        return f"""<!doctype html><html><head><meta charset='utf-8'><title>{patient['id']} research report</title>
        <style>body{{font:15px Arial;max-width:850px;margin:40px auto;color:#18313a}}h1{{color:#007c78}}.warn{{padding:12px;background:#fff0e8;border-left:5px solid #c56042}}table{{border-collapse:collapse;width:100%}}td,th{{padding:8px;border:1px solid #ccd5d8;text-align:left}}</style></head><body>
        <p class='warn'>{html.escape(self.disclaimer)}</p><h1>OncoTwin-BRCA research report</h1>
        <p><strong>Twin:</strong> {patient['id']} · {html.escape(patient['pseudonym'])} · {html.escape(state['subtype'])}</p>
        <h2>Current model output</h2><p><strong>{prediction['risk_probability'] * 100:.1f}%</strong> five-year recurrence-risk estimate · {prediction['risk_band']} band · {prediction['confidence']} confidence</p>
        <p>Model: {html.escape(prediction['model_version'])} · State version: {state['state_version']} · Audit prediction ID: {prediction['id']}</p>
        <h2>Twin state</h2><table><thead><tr><th>Feature</th><th>Value</th><th>Unit</th></tr></thead><tbody>{feature_rows}</tbody></table>
        <h2>Largest model contributions</h2><ul>{factor_rows}</ul>
        <p><em>Feature contributions describe model behaviour and are not causal explanations.</em></p></body></html>"""
