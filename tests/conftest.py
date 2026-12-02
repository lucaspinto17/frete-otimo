import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setenv("FRETE_DB", str(tmp_path / "teste.db"))
    monkeypatch.setenv("FRETE_LOGS", str(tmp_path / "logs"))
    from app.main import app
    with TestClient(app) as c:
        yield c
