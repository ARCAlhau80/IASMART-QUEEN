"""Multi-provider abstraction — Ollama local + OpenAI-compatible (Zen, Go, etc.)."""

from __future__ import annotations

import json
import logging
import os
from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator

import httpx

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(connect=10.0, read=None, write=60.0, pool=10.0)


class Provider(ABC):
    """Abstract base for LLM providers."""

    name: str

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if provider is accessible."""

    @abstractmethod
    async def chat(
        self,
        messages: list[dict[str, Any]],
        model: str,
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Chat without streaming. Returns complete response."""

    @abstractmethod
    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        model: str,
    ) -> AsyncGenerator[str, None]:
        """Chat with streaming. Yields text chunks."""


class OllamaProvider(Provider):
    """Ollama local provider (http://localhost:11434)."""

    name = "ollama"

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False

    async def chat(
        self,
        messages: list[dict[str, Any]],
        model: str,
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools

        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            return resp.json()

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        model: str,
    ) -> AsyncGenerator[str, None]:
        payload = {"model": model, "messages": messages, "stream": True}

        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            async with client.stream(
                "POST", f"{self.base_url}/api/chat", json=payload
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


class OpenAICompatibleProvider(Provider):
    """OpenAI-compatible provider (Zen, Go, OpenAI, etc.)."""

    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str,
        default_model: str,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.default_model = default_model

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                resp = await client.get(
                    f"{self.base_url}/models",
                    headers=self._headers(),
                )
                return resp.status_code == 200
        except Exception:
            return False

    async def chat(
        self,
        messages: list[dict[str, Any]],
        model: str,
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model or self.default_model,
            "messages": messages,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools

        logger.info(f"[{self.name}] Request: POST {self.base_url}/chat/completions")
        logger.debug(f"[{self.name}] Payload: {json.dumps(payload, ensure_ascii=False)[:500]}")

        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            logger.info(f"[{self.name}] Response: {resp.status_code}")
            logger.debug(f"[{self.name}] Response body: {resp.text[:500]}")
            
            if resp.status_code == 404:
                raise RuntimeError(f"Endpoint /chat/completions não encontrado em {self.base_url}. Verifique se o provider suporta API OpenAI-compatible.")
            resp.raise_for_status()
            data = resp.json()

        return self._normalize_response(data, model)

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        model: str,
    ) -> AsyncGenerator[str, None]:
        payload = {
            "model": model or self.default_model,
            "messages": messages,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as resp:
                resp.raise_for_status()
                async for raw_line in resp.aiter_lines():
                    if not raw_line or not raw_line.startswith("data: "):
                        continue
                    data_str = raw_line[6:]
                    if data_str == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    delta = data.get("choices", [{}])[0].get("delta", {})
                    chunk = delta.get("content", "")
                    if chunk:
                        yield chunk

    def _normalize_response(self, data: dict[str, Any], model: str) -> dict[str, Any]:
        """Normalize OpenAI response to Ollama-like format."""
        logger.debug(f"[{self.name}] Raw response: {json.dumps(data, ensure_ascii=False)[:1000]}")
        
        choice = data.get("choices", [{}])[0]
        message = choice.get("message", {})
        content = message.get("content", "")
        
        if not content:
            logger.warning(f"[{self.name}] Empty content in response. Full response: {data}")
        
        normalized = {
            "model": data.get("model", model),
            "message": {
                "role": message.get("role", "assistant"),
                "content": content,
            },
            "done": True,
        }
        
        logger.debug(f"[{self.name}] Normalized response: {json.dumps(normalized, ensure_ascii=False)[:500]}")
        return normalized


class ProviderRegistry:
    """Registry of available providers."""

    def __init__(self) -> None:
        self._providers: dict[str, Provider] = {}
        self._default: str = "ollama"

    def register(self, provider: Provider) -> None:
        self._providers[provider.name] = provider
        logger.info("Provider registered: %s", provider.name)

    def get(self, name: str) -> Provider | None:
        return self._providers.get(name)

    def get_default(self) -> Provider:
        return self._providers[self._default]

    def set_default(self, name: str) -> None:
        if name not in self._providers:
            raise ValueError(f"Provider not found: {name}")
        self._default = name

    def list_providers(self) -> list[str]:
        return list(self._providers.keys())

    def provider_for_model(self, model: str) -> Provider:
        """Heuristic: if model contains ':', assume Ollama; else use default."""
        if ":" in model and "ollama" in self._providers:
            return self._providers["ollama"]
        return self.get_default()


def create_default_registry() -> ProviderRegistry:
    """Create registry with Ollama + optional cloud providers from env."""
    registry = ProviderRegistry()

    registry.register(OllamaProvider())

    if os.getenv("OPENCODE_ZEN_API_KEY"):
        registry.register(
            OpenAICompatibleProvider(
                name="opencode-zen",
                base_url=os.getenv("OPENCODE_ZEN_BASE_URL", "https://api.opencode.ai/v1"),
                api_key=os.getenv("OPENCODE_ZEN_API_KEY"),
                default_model=os.getenv("OPENCODE_ZEN_MODEL", "gpt-5-nano"),
            )
        )

    if os.getenv("OPENCODE_GO_API_KEY"):
        registry.register(
            OpenAICompatibleProvider(
                name="opencode-go",
                base_url=os.getenv("OPENCODE_GO_BASE_URL", "https://api.opencode.ai/v1"),
                api_key=os.getenv("OPENCODE_GO_API_KEY"),
                default_model=os.getenv("OPENCODE_GO_MODEL", "qwen3-coder-480b"),
            )
        )

    if os.getenv("OPENAI_API_KEY"):
        registry.register(
            OpenAICompatibleProvider(
                name="openai",
                base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
                api_key=os.getenv("OPENAI_API_KEY"),
                default_model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            )
        )

    if os.getenv("ANTHROPIC_API_KEY"):
        registry.register(
            OpenAICompatibleProvider(
                name="anthropic",
                base_url=os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1"),
                api_key=os.getenv("ANTHROPIC_API_KEY"),
                default_model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514"),
            )
        )

    if os.getenv("NVIDIA_API_KEY"):
        registry.register(
            OpenAICompatibleProvider(
                name="nvidia",
                base_url=os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"),
                api_key=os.getenv("NVIDIA_API_KEY"),
                default_model=os.getenv("NVIDIA_MODEL", "nvidia/llama-3.3-nemotron-ultra-253b-v1"),
            )
        )

    if os.getenv("OPENROUTER_API_KEY"):
        registry.register(
            OpenAICompatibleProvider(
                name="openrouter",
                base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
                api_key=os.getenv("OPENROUTER_API_KEY"),
                default_model=os.getenv("OPENROUTER_MODEL", "nvidia/llama-3.3-nemotron-ultra-253b-v1"),
            )
        )

    return registry
