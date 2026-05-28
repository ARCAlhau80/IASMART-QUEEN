from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from src.iasmart_queen.main import app

client = TestClient(app)


def test_health_ok() -> None:
    with patch("src.iasmart_queen.main.ollama_client.health_check", new_callable=AsyncMock, return_value=True):
        response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "IASMART-QUEEN"


def test_health_ollama_offline() -> None:
    with patch("src.iasmart_queen.main.ollama_client.health_check", new_callable=AsyncMock, return_value=False):
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["ollama"] == "offline"


def test_process_legacy() -> None:
    response = client.post("/process", json={"data": {}})
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

