"""Testes para ChatService e endpoint /chat."""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from src.iasmart_queen.main import app

client = TestClient(app)

_PROVIDER_RESPONSE = {
    "model": "qwen2.5:14b",
    "message": {"role": "assistant", "content": "Ola! Como posso ajudar?"},
    "done": True,
}


def test_chat_returns_assistant_message() -> None:
    with patch(
        "src.iasmart_queen.providers.OllamaProvider.chat",
        new_callable=AsyncMock,
        return_value=_PROVIDER_RESPONSE,
    ):
        resp = client.post(
            "/chat",
            json={"messages": [{"role": "user", "content": "Ola"}]},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["message"]["role"] == "assistant"
    assert "Ola" in data["message"]["content"]
    assert data["done"] is True


def test_chat_invalid_payload_returns_422() -> None:
    resp = client.post("/chat", json={"messages": []})
    assert resp.status_code == 422


def test_chat_ollama_error_returns_502() -> None:
    with patch(
        "src.iasmart_queen.providers.OllamaProvider.chat",
        new_callable=AsyncMock,
        side_effect=Exception("connection refused"),
    ):
        resp = client.post(
            "/chat",
            json={"messages": [{"role": "user", "content": "teste"}]},
        )
    assert resp.status_code == 502


def test_chat_stream_returns_sse() -> None:
    async def fake_stream(*args, **kwargs):
        yield "Ola "
        yield "mundo!"

    with patch("src.iasmart_queen.providers.OllamaProvider.chat_stream", side_effect=fake_stream):
        resp = client.post(
            "/chat/stream",
            json={"messages": [{"role": "user", "content": "Ola"}]},
        )
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]
    body = resp.text
    assert "Ola" in body
    assert "[DONE]" in body
