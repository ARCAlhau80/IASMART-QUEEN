# Tasks — IASMART-QUEEN

**Feature Key:** 001-uma-ia-local-com-capacidade-semantica-avan-ada-c
**Atualizado:** 2026-05-28
**Status geral:** ✅ Sprint 1 concluída

---

## Phase 1 — Fundação ✅

- [x] T001 Revisar `spec.md` e `constitution.md` para confirmar escopo e princípios.
- [x] T002 Definir stack: Python + FastAPI + Pydantic v2 + httpx + Ollama.
- [x] T003 Criar estrutura de pastas: `src/iasmart_queen/`, `tests/`, `static/`.
- [x] T004 Criar `requirements.txt` com todas as dependências.
- [x] T005 Criar `models.py` com schemas Pydantic (Message, ChatRequest, ChatResponse, AgentRequest, AgentResponse, RAG models).

## Phase 2 — Core Backend ✅

- [x] T006 Criar `ollama_client.py` — adapter HTTP para Ollama REST API com `httpx.AsyncClient`.
  - `health_check()`, `chat()`, `chat_stream()` (generator assíncrono).
  - Timeouts: connect=5s, read=180s, write=30s.
  - URL configurável via `OLLAMA_BASE_URL` env var.
- [x] T007 Criar `agent_tools.py` — `FileSandbox` + `TOOLS_SCHEMA` (Ollama function calling).
  - 5 ferramentas de arquivo (todas sandboxed): `read_file`, `write_file`, `list_directory`, `search_in_files`, `delete_file`.
  - Proteção path traversal via `_safe_path()`.
- [x] T008 Criar `service.py` — `ChatService` e `AgentService`.
  - `ChatService.chat()` e `chat_stream()` com injeção de contexto RAG.
  - `AgentService.run()` — loop ReAct com tool calling até `max_iterations`.
- [x] T009 Criar `main.py` — FastAPI com todos os endpoints (chat, stream, WebSocket, agente, health, UI, RAG).
- [x] T010 Criar `start.bat` — script Windows para iniciar o servidor.

## Phase 3 — RAG e Ferramentas Avançadas ✅

- [x] T011 Criar `rag.py` — RAGStore com ChromaDB PersistentClient.
  - Chunking com overlap, indexação recursiva de diretório.
  - Busca semântica por cosseno, `add_document()`, `clear()`.
  - Singleton `get_store()` reutilizável.
- [x] T012 Integrar RAG no `service.py` — `_rag_inject()` enriquece system prompt automaticamente.
- [x] T013 Adicionar ferramenta `search_knowledge` ao agente (busca semântica explícita via tool call).
- [x] T014 Adicionar ferramenta `web_search` ao agente (DuckDuckGo, sem API key).
- [x] T015 Adicionar endpoints `/rag/status`, `/rag/index`, `/rag/add`, `/rag/clear`.
- [x] T016 Adicionar modelos Pydantic: `RAGIndexRequest`, `RAGAddRequest`, `RAGStatusResponse`, `RAGIndexResponse`.

## Phase 4 — Interface Web ✅

- [x] T017 Criar `static/index.html` — UI dark-themed com sidebar.
- [x] T018 Implementar modo Chat com WebSocket streaming.
- [x] T019 Implementar modo Agente com display de steps.
- [x] T020 Tornar UI totalmente responsiva (mobile/tablet/desktop/wide).
  - Sidebar como gaveta deslizante em ≤ 900px.
  - Hamburger menu, backdrop, iOS safe-area.
- [x] T021 Adicionar painel RAG na sidebar (status, indexar, limpar).
- [x] T022 Renderização Markdown básica (code blocks, bold, italic, headers).

## Phase 5 — Qualidade ✅

- [x] T023 Criar `tests/test_health.py` (3 testes — health online/offline).
- [x] T024 Criar `tests/test_chat.py` (4 testes — chat, 422, 502, SSE stream).
- [x] T025 Criar `tests/test_agent.py` (9 testes — FileSandbox CRUD + path traversal + agente endpoint).
- [x] T026 Todos os 16 testes passando com `pytest`.

---

## Backlog — Próximas Iterações

- [ ] T027 Autenticação na API (JWT ou API Key via header).
- [ ] T028 Rate limiting no endpoint `/chat` e `/agent`.
- [ ] T029 Fine-tuning do modelo com dados do projeto (Unsloth + GGUF).
- [ ] T030 Suporte a múltiplos modelos Ollama (seleção via UI).
- [ ] T031 Histórico persistente de conversas (SQLite ou arquivo JSON).
- [ ] T032 Extensão VSCode para chat direto no editor.
- [ ] T033 Pipeline CI/CD com GitHub Actions.
- [ ] T034 Containerização com Docker + docker-compose.

