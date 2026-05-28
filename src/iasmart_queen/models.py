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
    max_iterations: int = Field(default=15, ge=1, le=50)
    system_prompt: Optional[str] = None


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
