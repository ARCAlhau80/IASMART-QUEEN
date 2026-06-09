"""Adapter para a API do Ollama (http://localhost:11434)."""

from __future__ import annotations

import json
import os
from typing import Any, AsyncGenerator

import httpx

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
_TIMEOUT = httpx.Timeout(connect=10.0, read=None, write=60.0, pool=10.0)


async def health_check() -> bool:
    """Verifica se o servidor Ollama esta acessivel."""
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            return resp.status_code == 200
    except Exception:
        return False


async def list_models() -> list[str]:
    """Retorna os nomes dos modelos disponiveis no Ollama."""
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            return [m["name"] for m in data.get("models", [])]
    except Exception:
        return []


async def chat(
    messages: list[dict[str, Any]],
    model: str = DEFAULT_MODEL,
    tools: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Chat sem streaming. Retorna o objeto completo de resposta do Ollama."""
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    if tools:
        payload["tools"] = tools

    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        resp = await client.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json()


async def chat_stream(
    messages: list[dict[str, Any]],
    model: str = DEFAULT_MODEL,
) -> AsyncGenerator[str, None]:
    """Chat com streaming. Gera chunks de texto conforme chegam."""
    payload = {"model": model, "messages": messages, "stream": True}

    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        async with client.stream(
            "POST", f"{OLLAMA_BASE_URL}/api/chat", json=payload
        ) as resp:
            resp.raise_for_status()
            async for raw_line in resp.aiter_lines():
                if not raw_line:
                    continue
                try:
                    data = json.loads(raw_line)
                except json.JSONDecodeError:
                    continue
                chunk = data.get("message", {}).get("content", "")
                if chunk:
                    yield chunk
                if data.get("done"):
                    break
