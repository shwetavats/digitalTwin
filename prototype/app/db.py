from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS patients (
    id TEXT PRIMARY KEY,
    pseudonym TEXT NOT NULL,
    cohort TEXT NOT NULL DEFAULT 'SYNTHETIC-DEMO',
    baseline_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    code TEXT NOT NULL,
    effective_at TEXT NOT NULL,
    received_at TEXT NOT NULL,
    source TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    quality_status TEXT NOT NULL,
    schema_version TEXT NOT NULL DEFAULT '1.0'
);

CREATE INDEX IF NOT EXISTS idx_events_patient_time
    ON events(patient_id, effective_at, id);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    event_id INTEGER REFERENCES events(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    model_version TEXT NOT NULL,
    risk_probability REAL NOT NULL,
    raw_probability REAL NOT NULL,
    baseline_probability REAL NOT NULL,
    risk_band TEXT NOT NULL,
    confidence TEXT NOT NULL,
    data_quality TEXT NOT NULL,
    completeness REAL NOT NULL,
    state_version INTEGER NOT NULL,
    feature_json TEXT NOT NULL,
    contribution_json TEXT NOT NULL,
    warning_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_predictions_patient_time
    ON predictions(patient_id, created_at, id);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT,
    action TEXT NOT NULL,
    created_at TEXT NOT NULL,
    detail_json TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(SCHEMA)

    def is_seeded(self) -> bool:
        with self.connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS count FROM patients").fetchone()
            return bool(row and row["count"])

    def clear_demo(self) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM audit_log")
            connection.execute("DELETE FROM predictions")
            connection.execute("DELETE FROM events")
            connection.execute("DELETE FROM patients")

    @staticmethod
    def decode(row: sqlite3.Row | None, json_fields: tuple[str, ...] = ()) -> dict[str, Any] | None:
        if row is None:
            return None
        data = dict(row)
        for field in json_fields:
            if field in data:
                data[field.removesuffix("_json")] = json.loads(data.pop(field))
        return data

    @staticmethod
    def decode_many(rows: list[sqlite3.Row], json_fields: tuple[str, ...] = ()) -> list[dict[str, Any]]:
        return [Database.decode(row, json_fields) or {} for row in rows]


def json_text(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))
