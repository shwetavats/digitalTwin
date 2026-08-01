from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


PROTOTYPE_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    app_name: str = "OncoTwin-BRCA"
    environment: str = os.getenv("ONCOTWIN_ENV", "demo")
    database_path: Path = Path(
        os.getenv("ONCOTWIN_DB", str(PROTOTYPE_ROOT / "data" / "oncotwin.db"))
    )
    model_path: Path = Path(
        os.getenv("ONCOTWIN_MODEL", str(PROTOTYPE_ROOT / "artifacts" / "risk_model.joblib"))
    )
    metadata_path: Path = Path(
        os.getenv("ONCOTWIN_METADATA", str(PROTOTYPE_ROOT / "artifacts" / "model_metadata.json"))
    )
    static_path: Path = PROTOTYPE_ROOT / "app" / "static"
    api_token: str = os.getenv("ONCOTWIN_API_TOKEN", "")
    allowed_origin: str = os.getenv("ONCOTWIN_ALLOWED_ORIGIN", "http://127.0.0.1:8000")
    disclaimer: str = (
        "Research prototype — not for diagnosis, treatment selection, dosage, or clinical use."
    )


settings = Settings()
