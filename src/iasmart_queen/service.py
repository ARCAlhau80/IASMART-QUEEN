"""Camada de servico: ChatService e AgentService."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, AsyncGenerator

from .models import (
    AgentRequest,
    AgentResponse,
    AgentStep,
    ChatRequest,
    ChatResponse,
    Message,
    Role,
)
from .providers import Provider, ProviderRegistry
from .agent_tools import TOOLS_SCHEMA, FileSandbox
from . import rag as rag_module

logger = logging.getLogger(__name__)


def _agent_system_prompt(model: str) -> str:
    return (
        f"Voce e IASMART-QUEEN, um agente de IA rodando com {model}.\n"
        "Voce pode manipular arquivos dentro do workspace fornecido para completar tarefas de desenvolvimento.\n\n"
        "REGRAS OBRIGATORIAS — siga SEMPRE:\n"
        "1. Execute a tarefa COMPLETAMENTE de forma autonoma, sem parar no meio para pedir permissao ou confirmacao.\n"
        "2. NUNCA encerre com frases como 'me avise se quiser mais detalhes', 'posso continuar se desejar' ou similares enquanto a tarefa ainda nao estiver 100% concluida.\n"
        "3. Continue chamando ferramentas quantas vezes forem necessarias ate ter explorado tudo que a tarefa exige.\n"
        "4. Nao se limite a estrutura superficial — leia os arquivos relevantes, subpastas e dependencias.\n"
        "5. Leia os arquivos antes de modifica-los. Siga os padroes e convencoes ja existentes no projeto.\n"
        "6. Somente retorne sua resposta final quando tiver respondido TODOS os aspectos da tarefa.\n"
        "7. Se nao conseguir completar por limitacao real (arquivo nao existe, erro de acesso), explique com clareza e pare.\n"
    )


def _chat_system_prompt(model: str) -> str:
    return (
        f"Voce e IASMART-QUEEN, um assistente de IA inteligente rodando com {model}.\n"
        "Voce ajuda com programacao, arquitetura de software, revisao de codigo e questoes tecnicas em geral.\n"
        "Responda de forma clara, concisa e tecnica. Prefira exemplos praticos.\n"
    )


# ---------------------------------------------------------------------------
# Chat Service
# ---------------------------------------------------------------------------

class ChatService:
    def __init__(self, registry: ProviderRegistry) -> None:
        self._registry = registry

    def _resolve_provider(self, req_provider: str | None, model: str) -> Provider:
        if req_provider:
            p = self._registry.get(req_provider)
            if p is None:
                raise ValueError(f"Provider nao encontrado: {req_provider}. Disponiveis: {self._registry.list_providers()}")
            return p
        return self._registry.provider_for_model(model)

    def _resolve_model(self, provider: Provider, req_provider: str | None, model: str) -> str:
        if req_provider and model == "qwen2.5:14b" and hasattr(provider, "default_model"):
            return provider.default_model
        return model

    async def chat(self, req: ChatRequest) -> ChatResponse:
        provider = self._resolve_provider(req.provider, req.model)
        model = self._resolve_model(provider, req.provider, req.model)
        system = req.system_prompt or _chat_system_prompt(model)
        system += _rag_inject(req.messages[-1].content)
        messages = _build_messages(req.messages, system)
        response = await provider.chat(messages, model=model)
        
        logger.info(f"[ChatService] Provider: {provider.name}, Model: {model}")
        logger.debug(f"[ChatService] Response: {json.dumps(response, ensure_ascii=False)[:500]}")
        
        msg_data = response.get("message", {})
        content = msg_data.get("content", "")
        
        if not content:
            logger.warning(f"[ChatService] Empty content from provider {provider.name}")
        
        return ChatResponse(
            message=Message(
                role=Role(msg_data.get("role", "assistant")),
                content=content,
            ),
            model=response.get("model", model),
            done=response.get("done", True),
        )

    async def chat_stream(
        self, req: ChatRequest
    ) -> AsyncGenerator[str, None]:
        provider = self._resolve_provider(req.provider, req.model)
        model = self._resolve_model(provider, req.provider, req.model)
        system = req.system_prompt or _chat_system_prompt(model)
        system += _rag_inject(req.messages[-1].content)
        messages = _build_messages(req.messages, system)
        async for chunk in provider.chat_stream(messages, model=model):
            yield chunk


# ---------------------------------------------------------------------------
# Agent Service
# ---------------------------------------------------------------------------

class AgentService:
    def __init__(self, registry: ProviderRegistry) -> None:
        self._registry = registry

    def _resolve_provider(self, req_provider: str | None, model: str) -> Provider:
        if req_provider:
            p = self._registry.get(req_provider)
            if p is None:
                raise ValueError(f"Provider nao encontrado: {req_provider}. Disponiveis: {self._registry.list_providers()}")
            return p
        return self._registry.provider_for_model(model)

    def _resolve_model(self, provider: Provider, req_provider: str | None, model: str) -> str:
        if req_provider and model == "qwen2.5:14b" and hasattr(provider, "default_model"):
            return provider.default_model
        return model

    async def run(self, req: AgentRequest) -> AgentResponse:
        workspace_path = Path(req.workspace).resolve()
        try:
            sandbox = FileSandbox(str(workspace_path))
        except ValueError as exc:
            return AgentResponse(result=str(exc), done=False)

        provider = self._resolve_provider(req.provider, req.model)
        model = self._resolve_model(provider, req.provider, req.model)

        system = req.system_prompt or _agent_system_prompt(model)
        system += _rag_inject(req.task)
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system},
        ]
        for ctx in req.prior_context:
            role = ctx.get("role", "user")
            if role in ("user", "assistant"):
                messages.append({"role": role, "content": ctx.get("content", "")})
        messages.append({"role": "user", "content": req.task})

        steps: list[AgentStep] = []
        iterations = 0

        for iteration in range(req.max_iterations):
            iterations = iteration + 1
            logger.info("Agent iteration %d (provider=%s, model=%s)", iterations, provider.name, model)

            try:
                response = await provider.chat(
                    messages, model=model, tools=TOOLS_SCHEMA
                )
            except Exception as exc:
                logger.error("Provider error [%s]: %s", provider.name, exc)
                return AgentResponse(
                    result=f"Erro ao comunicar com {provider.name} ({type(exc).__name__}): {exc or 'sem mensagem'}",
                    steps=steps,
                    done=False,
                    iterations=iterations,
                )

            msg = response.get("message", {})
            tool_calls: list[dict[str, Any]] = msg.get("tool_calls") or []

            if not tool_calls:
                final_content = msg.get("content", "Tarefa concluida.")
                return AgentResponse(
                    result=final_content,
                    steps=steps,
                    done=True,
                    iterations=iterations,
                )

            messages.append({"role": "assistant", "content": msg.get("content", ""), "tool_calls": tool_calls})

            for tc in tool_calls:
                fn = tc.get("function", {})
                tool_name: str = fn.get("name", "")
                raw_args = fn.get("arguments", {})
                args: dict[str, Any] = raw_args if isinstance(raw_args, dict) else {}

                logger.info("Tool call: %s(%s)", tool_name, args)

                try:
                    result = sandbox.execute_tool(tool_name, args)
                    step = AgentStep(tool=tool_name, args=args, result=result)
                except PermissionError as exc:
                    result = {"error": str(exc)}
                    step = AgentStep(tool=tool_name, args=args, error=str(exc))
                except Exception as exc:
                    result = {"error": str(exc)}
                    step = AgentStep(tool=tool_name, args=args, error=str(exc))

                steps.append(step)

                messages.append({
                    "role": "tool",
                    "content": json.dumps(result, ensure_ascii=False),
                })

        return AgentResponse(
            result="Limite de iteracoes atingido sem resposta final.",
            steps=steps,
            done=False,
            iterations=iterations,
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _rag_inject(query: str) -> str:
    """Busca contexto relevante no RAG e retorna string para injetar no prompt."""
    try:
        store = rag_module.get_store()
        if store.count() == 0:
            return ""
        results = store.search(query, n_results=3)
        return rag_module.format_context(results)
    except Exception as exc:
        logger.debug("RAG inject ignorado: %s", exc)
        return ""


def _build_messages(
    messages: list[Message], system_prompt: str
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    result.extend({"role": m.role.value, "content": m.content} for m in messages)
    return result
