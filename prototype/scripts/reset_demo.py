#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import settings  # noqa: E402
from app.db import Database  # noqa: E402
from app.ml.inference import RiskModel  # noqa: E402
from app.services.seed import seed_demo  # noqa: E402
from app.services.twin import TwinService  # noqa: E402


if __name__ == "__main__":
    database = Database(settings.database_path)
    database.initialize()
    model = RiskModel(settings.model_path, settings.metadata_path)
    model.load()
    service = TwinService(database, model, settings.disclaimer)
    seed_demo(service, reset=True)
    print(f"Reset complete: {len(service.list_patients())} synthetic twins")
