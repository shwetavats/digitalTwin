#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import settings  # noqa: E402
from app.ml.train import train_model  # noqa: E402


if __name__ == "__main__":
    metadata = train_model(
        settings.model_path,
        settings.metadata_path,
        ROOT / "data" / "synthetic_model_cohort.csv",
    )
    print(json.dumps(metadata["metrics"], indent=2))
