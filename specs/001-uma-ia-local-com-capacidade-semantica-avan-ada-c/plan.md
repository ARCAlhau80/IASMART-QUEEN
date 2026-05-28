# Implementation Plan — IASMART-QUEEN

**Project:** IASMART-QUEEN
**Feature Key:** 001-uma-ia-local-com-capacidade-semantica-avan-ada-c
**Status:** ✅ Implementado
**Atualizado:** 2026-05-28

---

## Resumo Executivo

Sistema de IA local com Ollama (`qwen2.5:14b`) exposto via FastAPI. Arquitetura em camadas com pipeline claro: schemas → cliente HTTP → ferramentas/RAG → serviços → API. Suporta chat conversacional com streaming e agente autônomo com 7 ferramentas.

---

## Contexto Técnico

| Item | Valor |
|---|---|
| Linguagem | Python 3.13 |
| Framework | FastAPI 0.116.1 |
| LLM Provider | Ollama local (http://localhost:11434) |
| Modelo padrão | qwen2.5:14b |
| Validação | Pydantic v2 com field_validator |
| HTTP client | httpx 0.28.1 (async) |
| Vector DB | ChromaDB ≥ 0.6.0 (PersistentClient) |
| Internet search | duckduckgo-search ≥ 6.0.0 |
| Testes | pytest 8.3.5 + pytest-asyncio 0.24.0 |

---

## Arquitetura em Camadas

```
┌────────────────────────────────────────────────────────────────┐
│  HTTP / WebSocket / SSE  (main.py — FastAPI)                   │
├────────────────────────────────────────────────────────────────┤
│  Serviços  (service.py — ChatService, AgentService)            │
│    └─ _rag_inject(): enriquece system prompt com contexto RAG  │
├────────────────────────────────────────────────────────────────┤
│  Ferramentas do Agente  (agent_tools.py — FileSandbox)         │
│    └─ 7 tools: file (5) + search_knowledge + web_search        │
├────────────────────────────────────────────────────────────────┤
│  RAG  (rag.py — RAGStore + ChromaDB)                           │
│    └─ Indexação + busca semântica por cosseno                  │
├────────────────────────────────────────────────────────────────┤
│  LLM Adapter  (ollama_client.py — httpx.AsyncClient)           │
│    └─ chat(), chat_stream(), health_check()                    │
├────────────────────────────────────────────────────────────────┤
│  Schemas  (models.py — Pydantic BaseModel)                     │
└────────────────────────────────────────────────────────────────┘
```

---

## Fluxos Principais

### Chat (modo stream)
```
UI → WS /ws/chat → ChatService.chat_stream()
  → _rag_inject(last_message)  ← RAGStore.search()
  → _build_messages() com system prompt enriquecido
  → ollama_client.chat_stream() → chunks via WebSocket
```

### Agente (ReAct loop)
```
UI → POST /agent → AgentService.run()
  → _rag_inject(task)  ← RAGStore.search()
  → loop até max_iterations:
      → ollama_client.chat(messages, tools=TOOLS_SCHEMA)
      → se tool_calls → FileSandbox.execute_tool()
          → read_file | write_file | list_directory
          → search_in_files | delete_file
          → search_knowledge → RAGStore.search()
          → web_search → DDGS().text()
      → adiciona result ao histórico
      → se sem tool_calls → resposta final
```

---

## Design de Segurança

| Superfície | Proteção |
|---|---|
| Operações de arquivo | `FileSandbox._safe_path()` — rejeita paths fora do workspace com `PermissionError` |
| Inputs da API | Pydantic v2 valida todos os campos; `min_length`, `ge/le` em campos críticos |
| Segredos | `OLLAMA_BASE_URL`, `OLLAMA_MODEL` via env vars (python-dotenv); nenhum hardcoded |
| Erros HTTP | Exceções capturadas e mapeadas para 422/502/500 sem expor stack trace |
| Prompt injection | FileSandbox isola execução; o modelo não tem acesso ao sistema operacional |

---

## Plano de Observabilidade

- **Logger:** `logging.basicConfig(level=INFO)` — formato `asctime [LEVEL] name: message`.
- **Cobertura:** todas iterações do agente, tool calls, erros de Ollama, RAG inject.
- **Health check:** `GET /health` retorna `{"ollama": "online"|"offline"}`.
- **Sem print():** todo output de diagnóstico via `logger.info/warning/error`.

---

## Estratégia de Testes

| Arquivo | Testes | Cobertura |
|---|---|---|
| `test_health.py` | 3 | `/health` online, offline, estrutura |
| `test_chat.py` | 4 | chat OK, 422, 502, SSE stream |
| `test_agent.py` | 9 | FileSandbox CRUD, path traversal, agente endpoint |
| **Total** | **16** | **100% rotas críticas** |

Mocks usados: `unittest.mock.patch` em `ollama_client.chat` e `health_check`. Client: `httpx.AsyncClient(transport=ASGITransport(app=app))`.

---

## Slices Implementados

### Slice 1 — Fundação (concluído)
- `models.py`, `ollama_client.py`, `main.py` básico, `GET /health`, `POST /chat`.

### Slice 2 — Agente + Ferramentas (concluído)
- `agent_tools.py` com FileSandbox, `service.py` com AgentService, `POST /agent`, TOOLS_SCHEMA com 5 ferramentas de arquivo.

### Slice 3 — RAG + Busca Internet (concluído)
- `rag.py` com ChromaDB, `web_search` via DuckDuckGo, `search_knowledge` como tool, endpoints `/rag/*`, injeção automática de contexto no chat e no agente.

### Slice 4 — Interface Web (concluído)
- `static/index.html` responsivo, sidebar com modos Chat/Agente, painel RAG, streaming WebSocket, display de steps do agente.

---

## Decisões Técnicas Registradas

| Decisão | Alternativa considerada | Motivo |
|---|---|---|
| Ollama como LLM provider | OpenAI API | Local-first, sem custo, privacidade |
| ChromaDB PersistentClient | FAISS / Qdrant | Mais simples, sem servidor separado |
| DuckDuckGo sem API key | Serper / Tavily | Zero configuração, gratuito |
| WebSocket para streaming | SSE apenas | Bidirecional, mais robusto para histórico |
| FileSandbox por request | Singleton global | Evita estado compartilhado entre requests |

