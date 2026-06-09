"""Testes para health, providers e endpoint legacy."""

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from src.iasmart_queen.main import app

client = TestClient(app)


def test_health_ok() -> None:
    with patch(
        "src.iasmart_queen.ollama_client.health_check",
        new_callable=AsyncMock,
        return_value=True,
    ):
        resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["ollama"] == "online"
    assert "providers" in data


def test_health_ollama_offline() -> None:
    with patch(
        "src.iasmart_queen.ollama_client.health_check",
        new_callable=AsyncMock,
        return_value=False,
    ):
        resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ollama"] == "offline"


def test_process_legacy() -> None:
    resp = client.post("/process", json={"data": {"key": "value"}})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"


def test_providers_list() -> None:
    with patch(
        "src.iasmart_queen.providers.OllamaProvider.health_check",
        new_callable=AsyncMock,
        return_value=True,
    ):
        resp = client.get("/providers")
    assert resp.status_code == 200
    data = resp.json()
    assert "providers" in data
    assert "default" in data
    assert len(data["providers"]) >= 1
    ollama = next(p for p in data["providers"] if p["name"] == "ollama")
    assert ollama["available"] is True


def test_set_default_provider() -> None:
    resp = client.post("/providers/ollama/default")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["default"] == "ollama"


def test_set_default_provider_not_found() -> None:
    resp = client.post("/providers/inexistente/default")
    assert resp.status_code == 404
