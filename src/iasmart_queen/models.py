from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Shared
# ---------------------------------------------------------------------------

class InputPayload(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict, description="Dados de entrada do servico")


class OutputPayload(BaseModel):
    status: str = "ok"
    result: dict[str, Any] = Field(default_factory=dict, description="Resultado processado")


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

class Role(str, Enum):
    system = "system"
    user = "user"
    assistant = "assistant"
    tool = "tool"


class Message(BaseModel):
    role: Role
    content: str = ""


class ChatRequest(BaseModel):
    messages: list[Message] = Field(..., min_length=1)
    model: str = "qwen2.5:14b"
    stream: bool = False
    system_prompt: Optional[str] = None
    provider: Optional[str] = Field(
        default=None,
        description="Provider a usar: ollama, opencode-zen, opencode-go, openai, anthropic, nvidia, openrouter. Auto-detect se omitido.",
    )


class ChatResponse(BaseModel):
    message: Message
    model: str
    done: bool = True


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class AgentStep(BaseModel):
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    result: Any = None
    error: Optional[str] = None


class AgentRequest(BaseModel):
    task: str = Field(..., min_length=1, description="Tarefa a ser executada pelo agente")
    workspace: str = Field(default=".", description="Diretorio raiz para operacoes de arquivo")
    model: str = "qwen2.5:14b"
    max_iterations: int = Field(default=25, ge=1, le=80)
    system_prompt: Optional[str] = None
    provider: Optional[str] = Field(
        default=None,
        description="Provider a usar: ollama, opencode-zen, opencode-go, openai, anthropic, nvidia, openrouter. Auto-detect se omitido.",
    )
    prior_context: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Historico de interacoes anteriores nesta sessao"
    )


class AgentResponse(BaseModel):
    result: str
    steps: list[AgentStep] = Field(default_factory=list)
    done: bool
    iterations: int = 0


# ---------------------------------------------------------------------------
# RAG
# ---------------------------------------------------------------------------

class RAGIndexRequest(BaseModel):
    workspace: str = Field(default=".", description="Diretorio a indexar")


class RAGAddRequest(BaseModel):
    doc_id: str = Field(..., description="Identificador unico do documento")
    content: str = Field(..., min_length=10, description="Conteudo a indexar")
    metadata: Optional[dict[str, Any]] = None


class RAGStatusResponse(BaseModel):
    chunks: int
    ready: bool


class RAGIndexResponse(BaseModel):
    files: int
    chunks: int
    workspace: str


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class ModelsListResponse(BaseModel):
    models: list[str]
    default: str


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

class SessionInfo(BaseModel):
    id: str
    title: str
    model: str
    mode: str
    created_at: str
    updated_at: str


class SessionListResponse(BaseModel):
    sessions: list[SessionInfo]


class SessionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=80)
    model: str
    mode: str = "chat"


class SaveMessagesRequest(BaseModel):
    messages: list[dict[str, Any]]
    model: str


class SessionMessagesResponse(BaseModel):
    session_id: str
    messages: list[dict[str, Any]]


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------

class ProviderInfo(BaseModel):
    name: str
    available: bool
    default_model: str = ""


class ProviderListResponse(BaseModel):
    providers: list[ProviderInfo]
    default: str
