"""Camada de servico: ChatService e AgentService."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, AsyncGenerator

from . import ollama_client
from .agent_tools import TOOLS_SCHEMA, FileSandbox
from .models import (
    AgentRequest,
    AgentResponse,
    AgentStep,
    ChatRequest,
    ChatResponse,
    Message,
    Role,
)
from . import rag as rag_module

logger = logging.getLogger(__name__)

_AGENT_SYSTEM_PROMPT = """Voce e IASMART-QUEEN, um agente de IA local rodando com Ollama (qwen2.5:14b).
Voce pode manipular arquivos dentro do workspace fornecido para completar tarefas de desenvolvimento.

Diretrizes:
- Sempre use as ferramentas disponíveis para explorar o contexto antes de fazer mudancas.
- Leia os arquivos relevantes antes de modificar qualquer coisa.
- Ao escrever codigo, siga os padroes e convencoes ja existentes no projeto.
- Ao concluir, forneça um resumo claro do que foi feito.
- Se nao conseguir completar a tarefa, explique o motivo com clareza.
"""

_CHAT_SYSTEM_PROMPT = """Voce e IASMART-QUEEN, um assistente de IA local e inteligente rodando com Ollama (qwen2.5:14b).
Voce ajuda com programacao, arquitetura de software, revisao de codigo e questoes tecnicas em geral.
Responda de forma clara, concisa e tecnica. Prefira exemplos praticos.
"""


# ---------------------------------------------------------------------------
# Chat Service
# ---------------------------------------------------------------------------

class ChatService:
    async def chat(self, req: ChatRequest) -> ChatResponse:
        system = req.system_prompt or _CHAT_SYSTEM_PROMPT
        system += _rag_inject(req.messages[-1].content)
        messages = _build_messages(req.messages, system)
        response = await ollama_client.chat(messages, model=req.model)
        msg_data = response.get("message", {})
        return ChatResponse(
            message=Message(
                role=Role(msg_data.get("role", "assistant")),
                content=msg_data.get("content", ""),
            ),
            model=response.get("model", req.model),
            done=response.get("done", True),
        )

    async def chat_stream(
        self, req: ChatRequest
    ) -> AsyncGenerator[str, None]:
        system = req.system_prompt or _CHAT_SYSTEM_PROMPT
        system += _rag_inject(req.messages[-1].content)
        messages = _build_messages(req.messages, system)
        async for chunk in ollama_client.chat_stream(messages, model=req.model):
            yield chunk


# ---------------------------------------------------------------------------
# Agent Service
# ---------------------------------------------------------------------------

class AgentService:
    async def run(self, req: AgentRequest) -> AgentResponse:
        workspace_path = Path(req.workspace).resolve()
        try:
            sandbox = FileSandbox(str(workspace_path))
        except ValueError as exc:
            return AgentResponse(result=str(exc), done=False)

        system = req.system_prompt or _AGENT_SYSTEM_PROMPT
        system += _rag_inject(req.task)
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": req.task},
        ]

        steps: list[AgentStep] = []
        iterations = 0

        for iteration in range(req.max_iterations):
            iterations = iteration + 1
            logger.info("Agent iteration %d", iterations)

            try:
                response = await ollama_client.chat(
                    messages, model=req.model, tools=TOOLS_SCHEMA
                )
            except Exception as exc:
                logger.error("Ollama error: %s", exc)
                return AgentResponse(
                    result=f"Erro ao comunicar com Ollama: {exc}",
                    steps=steps,
                    done=False,
                    iterations=iterations,
                )

            msg = response.get("message", {})
            tool_calls: list[dict[str, Any]] = msg.get("tool_calls") or []

            # Sem tool calls → resposta final
            if not tool_calls:
                final_content = msg.get("content", "Tarefa concluida.")
                return AgentResponse(
                    result=final_content,
                    steps=steps,
                    done=True,
                    iterations=iterations,
                )

            # Adiciona a mensagem do assistente ao historico
            messages.append({"role": "assistant", "content": msg.get("content", ""), "tool_calls": tool_calls})

            # Executa cada tool call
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

                # Retorna resultado da tool para o modelo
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
