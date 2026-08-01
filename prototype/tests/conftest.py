from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.ml.train import train_model  # noqa: E402


@pytest.fixture(scope="session")
def model_files(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    folder = tmp_path_factory.mktemp("model")
    model_path = folder / "risk_model.joblib"
    metadata_path = folder / "model_metadata.json"
    train_model(model_path, metadata_path)
    return model_path, metadata_path


@pytest.fixture()
def client(tmp_path: Path, model_files: tuple[Path, Path]):
    model_path, metadata_path = model_files
    settings = Settings(
        environment="test",
        database_path=tmp_path / "oncotwin-test.db",
        model_path=model_path,
        metadata_path=metadata_path,
        static_path=ROOT / "app" / "static",
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client
