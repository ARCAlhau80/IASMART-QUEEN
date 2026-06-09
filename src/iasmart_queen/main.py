"""IASMART-QUEEN — API principal."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
import httpx
from fastapi.responses import HTMLResponse, StreamingResponse

from .models import (
    AgentRequest,
    AgentResponse,
    ChatRequest,
    ChatResponse,
    InputPayload,
    OutputPayload,
    ProviderInfo,
    ProviderListResponse,
    RAGAddRequest,
    RAGIndexRequest,
    RAGIndexResponse,
    RAGStatusResponse,
    SaveMessagesRequest,
    SessionCreate,
    SessionListResponse,
    SessionMessagesResponse,
)
from .service import AgentService, ChatService
from .providers import create_default_registry, _TIMEOUT
from . import ollama_client
from . import rag as rag_module
from . import history

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="IASMART-QUEEN",
    version="1.1.0",
    description=(
        "IA local com suporte a multiplos providers (Ollama, OpenCode Zen/Go, OpenAI, Anthropic) "
        "— modo chat e agente com capacidade de manipulacao de arquivos e integracao com VSCode."
    ),
)

_registry = create_default_registry()
_chat_service = ChatService(_registry)
_agent_service = AgentService(_registry)

history.init_db()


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
        "providers": _registry.list_providers(),
    }


@app.get("/models", tags=["infra"])
async def get_models() -> dict:
    """Lista modelos disponiveis no Ollama."""
    models = await ollama_client.list_models()
    return {"models": models, "default": ollama_client.DEFAULT_MODEL}


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------

@app.get("/providers", response_model=ProviderListResponse, tags=["providers"])
async def list_providers() -> ProviderListResponse:
    """Lista todos os providers configurados e seu status."""
    providers = []
    for name in _registry.list_providers():
        provider = _registry.get(name)
        available = await provider.health_check() if provider else False
        default_model = getattr(provider, "default_model", "qwen2.5:14b") if provider else ""
        providers.append(ProviderInfo(name=name, available=available, default_model=default_model))
    return ProviderListResponse(providers=providers, default="ollama")


@app.post("/providers/{provider_name}/default", tags=["providers"])
async def set_default_provider(provider_name: str) -> dict:
    """Define o provider padrao."""
    try:
        _registry.set_default(provider_name)
        return {"ok": True, "default": provider_name}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/providers/{provider_name}/test", tags=["providers"])
async def test_provider(provider_name: str) -> dict:
    """Testa a conexão com um provider e retorna detalhes do erro se houver."""
    provider = _registry.get(provider_name)
    if not provider:
        raise HTTPException(status_code=404, detail=f"Provider nao encontrado: {provider_name}")
    
    try:
        available = await provider.health_check()
        if not available:
            return {"ok": False, "error": "Health check falhou - provider inacessível"}
        
        # Tentar uma requisição simples
        async with httpx.AsyncClient(timeout=httpx.Timeout(connect=10.0, read=30.0, write=30.0, pool=10.0)) as client:
            if provider_name == "ollama":
                resp = await client.get(f"{provider.base_url}/api/tags")
            else:
                resp = await client.get(f"{provider.base_url}/models", headers=provider._headers())
        
        return {
            "ok": True,
            "provider": provider_name,
            "base_url": provider.base_url,
            "status": resp.status_code,
            "response": resp.text[:200] if resp.status_code != 200 else "OK"
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc), "provider": provider_name}


@app.get("/providers/{provider_name}/models", tags=["providers"])
async def get_provider_models(provider_name: str) -> dict:
    """Lista modelos disponiveis no provider especificado."""
    provider = _registry.get(provider_name)
    if not provider:
        raise HTTPException(status_code=404, detail=f"Provider nao encontrado: {provider_name}")
    
    # Modelos conhecidos (usados como fallback quando API nao lista modelos)
    known_models = {
        "ollama": [],  # será preenchido dinamicamente
        "opencode-go": [
            "qwen3-coder-480b",
            "qwen3-coder-30b-a3b",
            "deepseek-v3-0324",
            "gpt-5-nano",
            "gpt-5-mini",
            "claude-sonnet-4-20250514",
            "claude-haiku-4-20250514",
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "llama-3.3-70b-instruct",
            "mistral-large-2411",
        ],
        "opencode-zen": [
            "gpt-5-nano",
            "gpt-5-mini",
            "gpt-4o",
            "claude-sonnet-4-20250514",
            "claude-haiku-4-20250514",
            "gemini-2.5-flash",
            "gemini-2.5-pro",
        ],
        "openai": [
            "gpt-4o",
            "gpt-4o-mini",
            "gpt-4.1",
            "gpt-4.1-mini",
            "gpt-4.1-nano",
            "o3",
            "o4-mini",
        ],
        "anthropic": [
            "claude-sonnet-4-20250514",
            "claude-haiku-4-20250514",
            "claude-opus-4-20250514",
        ],
    }
    
    # Para providers cloud, usar lista conhecida (API pode nao expor /models)
    if provider_name != "ollama":
        models = known_models.get(provider_name, [])
        return {"models": models, "default": getattr(provider, "default_model", models[0] if models else "")}
    
    # Para Ollama, buscar dinamicamente
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(f"{provider.base_url}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            models = [m["name"] for m in data.get("models", [])]
        
        return {"models": models, "default": models[0] if models else "qwen2.5:14b"}
    except Exception as exc:
        logger.error(f"Erro ao buscar modelos de Ollama: {exc}")
        return {"models": ["qwen2.5:14b"], "default": "qwen2.5:14b", "error": str(exc)}


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

@app.get("/sessions", response_model=SessionListResponse, tags=["sessions"])
def get_sessions() -> SessionListResponse:
    """Lista todas as sessoes salvas."""
    return SessionListResponse(sessions=history.list_sessions())


@app.post("/sessions", response_model=dict, tags=["sessions"])
def create_session(req: SessionCreate) -> dict:
    """Cria uma nova sessao."""
    return history.create_session(req.title, req.model, req.mode)


@app.delete("/sessions/{session_id}", tags=["sessions"])
def delete_session(session_id: str) -> dict:
    """Remove uma sessao e seu historico."""
    if not history.delete_session(session_id):
        raise HTTPException(status_code=404, detail="Sessao nao encontrada")
    return {"ok": True}


@app.get("/sessions/{session_id}/messages", response_model=SessionMessagesResponse, tags=["sessions"])
def get_session_messages(session_id: str) -> SessionMessagesResponse:
    """Retorna as mensagens de uma sessao."""
    if not history.get_session(session_id):
        raise HTTPException(status_code=404, detail="Sessao nao encontrada")
    return SessionMessagesResponse(
        session_id=session_id,
        messages=history.get_messages(session_id),
    )


@app.post("/sessions/{session_id}/messages", tags=["sessions"])
def save_session_messages(session_id: str, req: SaveMessagesRequest) -> dict:
    """Salva/atualiza as mensagens de uma sessao."""
    if not history.get_session(session_id):
        raise HTTPException(status_code=404, detail="Sessao nao encontrada")
    history.save_messages(session_id, req.messages, req.model)
    return {"ok": True}


# ---------------------------------------------------------------------------
# Chat (REST)
# ---------------------------------------------------------------------------

@app.post("/chat", response_model=ChatResponse, tags=["chat"])
async def chat(req: ChatRequest) -> ChatResponse:
    """Chat regular com historico de mensagens. Suporta multiplos providers."""
    try:
        return await _chat_service.chat(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        # Erros específicos do provider (ex: endpoint não encontrado)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        detail = f"Erro HTTP {exc.response.status_code} do provider: {exc.response.text[:200]}"
        raise HTTPException(status_code=502, detail=detail) from exc
    except Exception as exc:
        logger.error("Chat error: %s", exc, exc_info=True)
        raise HTTPException(status_code=502, detail=f"Erro ao comunicar com provider: {exc}") from exc


@app.post("/chat/stream", tags=["chat"])
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    """Chat com streaming SSE. Suporta multiplos providers. Cada evento: data: {"content": "..."}"""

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
# Chat (WebSocket)
# ---------------------------------------------------------------------------

@app.websocket("/ws/chat")
async def ws_chat(websocket: WebSocket) -> None:
    """WebSocket de chat. Envie JSON {messages, model?, system_prompt?, provider?}. Receba chunks."""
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
    """Agente autonomo com acesso a ferramentas de manipulacao de arquivos. Suporta multiplos providers."""
    try:
        return await _agent_service.run(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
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
