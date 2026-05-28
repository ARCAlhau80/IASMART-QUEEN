"""IASMART-QUEEN — API principal."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, StreamingResponse

from .models import (
    AgentRequest,
    AgentResponse,
    ChatRequest,
    ChatResponse,
    InputPayload,
    OutputPayload,
    RAGAddRequest,
    RAGIndexRequest,
    RAGIndexResponse,
    RAGStatusResponse,
)
from .service import AgentService, ChatService
from . import ollama_client
from . import rag as rag_module

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="IASMART-QUEEN",
    version="1.0.0",
    description=(
        "IA local com Ollama (qwen2.5:14b) — modo chat e agente com "
        "capacidade de manipulacao de arquivos e integracao com VSCode."
    ),
)

_chat_service = ChatService()
_agent_service = AgentService()


_STATIC_DIR = Path(__file__).parent.parent.parent / "static"


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def chat_ui() -> HTMLResponse:
    """Interface web de chat para testes locais."""
    return HTMLResponse((_STATIC_DIR / "index.html").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/health", tags=["infra"])
async def health() -> dict:
    ollama_ok = await ollama_client.health_check()
    return {
        "status": "ok",
        "service": "IASMART-QUEEN",
        "ollama": "online" if ollama_ok else "offline",
    }


# ---------------------------------------------------------------------------
# Chat (REST)
# ---------------------------------------------------------------------------

@app.post("/chat", response_model=ChatResponse, tags=["chat"])
async def chat(req: ChatRequest) -> ChatResponse:
    """Chat regular com historico de mensagens."""
    try:
        return await _chat_service.chat(req)
    except Exception as exc:
        logger.error("Chat error: %s", exc)
        raise HTTPException(status_code=502, detail=f"Erro ao conectar com Ollama: {exc}") from exc


@app.post("/chat/stream", tags=["chat"])
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    """Chat com streaming SSE. Cada evento tem formato: data: {\"content\": \"...\"}"""

    async def event_generator():
        try:
            async for chunk in _chat_service.chat_stream(req):
                payload = json.dumps({"content": chunk}, ensure_ascii=False)
                yield f"data: {payload}\n\n"
        except Exception as exc:
            error_payload = json.dumps({"error": str(exc)}, ensure_ascii=False)
            yield f"data: {error_payload}\n\n"
        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ---------------------------------------------------------------------------
# Chat (WebSocket) — para integracao com VSCode / extensoes
# ---------------------------------------------------------------------------

@app.websocket("/ws/chat")
async def ws_chat(websocket: WebSocket) -> None:
    """WebSocket de chat. Envie JSON {messages, model?, system_prompt?}. Receba chunks."""
    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                req = ChatRequest.model_validate_json(raw)
            except Exception as exc:
                await websocket.send_json({"error": f"Payload invalido: {exc}"})
                continue

            try:
                async for chunk in _chat_service.chat_stream(req):
                    await websocket.send_json({"content": chunk, "done": False})
                await websocket.send_json({"content": "", "done": True})
            except Exception as exc:
                await websocket.send_json({"error": str(exc), "done": True})
    except WebSocketDisconnect:
        logger.info("WebSocket desconectado")


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

@app.post("/agent", response_model=AgentResponse, tags=["agent"])
async def agent(req: AgentRequest) -> AgentResponse:
    """Agente autonomo com acesso a ferramentas de manipulacao de arquivos."""
    try:
        return await _agent_service.run(req)
    except Exception as exc:
        logger.error("Agent error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Processo generico (compatibilidade retroativa)
# ---------------------------------------------------------------------------

@app.post("/process", response_model=OutputPayload, tags=["legacy"])
def process(payload: InputPayload) -> OutputPayload:
    return OutputPayload(status="ok", result={"message": "Use /chat ou /agent para funcionalidades de IA"})


# ---------------------------------------------------------------------------
# RAG
# ---------------------------------------------------------------------------

@app.get("/rag/status", response_model=RAGStatusResponse, tags=["rag"])
def rag_status() -> RAGStatusResponse:
    """Retorna quantos chunks estao indexados."""
    try:
        store = rag_module.get_store()
        n = store.count()
        return RAGStatusResponse(chunks=n, ready=n > 0)
    except Exception:
        return RAGStatusResponse(chunks=0, ready=False)


@app.post("/rag/index", response_model=RAGIndexResponse, tags=["rag"])
async def rag_index(req: RAGIndexRequest) -> RAGIndexResponse:
    """Indexa todos os arquivos suportados de um diretorio para o RAG."""
    try:
        store = rag_module.get_store()
        result = store.index_directory(req.workspace)
        return RAGIndexResponse(
            files=result["files"],
            chunks=result["chunks"],
            workspace=req.workspace,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.error("RAG index error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/rag/add", tags=["rag"])
async def rag_add(req: RAGAddRequest) -> dict:
    """Adiciona / atualiza um documento avulso no indice RAG."""
    try:
        store = rag_module.get_store()
        n = store.add_document(req.doc_id, req.content, req.metadata)
        return {"doc_id": req.doc_id, "chunks": n}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/rag/clear", tags=["rag"])
def rag_clear() -> dict:
    """Remove todos os chunks do indice RAG."""
    try:
        store = rag_module.get_store()
        store.clear()
        return {"cleared": True}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
