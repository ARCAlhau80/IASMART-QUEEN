# Data Model — IASMART-QUEEN

**Project:** IASMART-QUEEN
**Status:** ✅ Implementado
**Atualizado:** 2026-05-28

---

## Schemas Pydantic (`models.py`)

### Chat

```python
class Role(str, Enum):
    system | user | assistant | tool

class Message:
    role: Role
    content: str = ""

class ChatRequest:
    messages: list[Message]   # min_length=1
    model: str                # default: "qwen2.5:14b"
    stream: bool              # default: False
    system_prompt: str | None

class ChatResponse:
    message: Message
    model: str
    done: bool
```

### Agente

```python
class AgentStep:
    tool: str
    args: dict[str, Any]
    result: Any | None
    error: str | None

class AgentRequest:
    task: str                 # min_length=1
    workspace: str            # default: "."
    model: str                # default: "qwen2.5:14b"
    max_iterations: int       # ge=1, le=50, default=15
    system_prompt: str | None

class AgentResponse:
    result: str
    steps: list[AgentStep]
    done: bool
    iterations: int
```

### RAG

```python
class RAGIndexRequest:
    workspace: str            # default: "."

class RAGAddRequest:
    doc_id: str               # identificador único
    content: str              # min_length=10
    metadata: dict | None

class RAGStatusResponse:
    chunks: int
    ready: bool

class RAGIndexResponse:
    files: int
    chunks: int
    workspace: str
```

---

## Estrutura Interna do RAG (ChromaDB)

```
Collection: "iasmart_docs"
  similarity: cosine

Document (chunk):
  id:       sha1(source:index:content[:40])
  document: str  (600 chars com overlap 80)
  metadata:
    source: str   (caminho relativo do arquivo)
    chunk:  int   (índice do chunk no arquivo)
```

---

## Estrutura de Arquivos do Projeto

```
src/iasmart_queen/
  __init__.py
  main.py           — FastAPI app
  models.py         — Pydantic schemas
  ollama_client.py  — HTTP adapter
  agent_tools.py    — FileSandbox + TOOLS_SCHEMA
  rag.py            — RAGStore + ChromaDB
  service.py        — ChatService + AgentService

static/
  index.html        — Web UI

tests/
  test_health.py
  test_chat.py
  test_agent.py

.rag/               — ChromaDB PersistentClient (gerado em runtime)
requirements.txt
start.bat
```

