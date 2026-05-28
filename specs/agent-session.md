# Agent Session Plan — IASMART-QUEEN

**Atualizado:** 2026-05-28
**Status:** ✅ Sprint 1 concluída
**Stack:** Python 3.13 + FastAPI 0.116 + Ollama (qwen2.5:14b)
**Arquitetura:** ML Pipeline + Feature Engineering + Model Wrapper + Inference Endpoint

---

## Sprint 1 — Concluída ✅

| # | Agente | Tarefa | Status |
|---|---|---|---|
| 1 | KNOWLEDGE | Busca no Hub: `IA LOCAL FastAPI` | ✅ |
| 2 | ARCHITECT | Valida design: camadas, DI, DTOs | ✅ |
| 3 | QA | Plano de testes (pytest + asyncio) | ✅ |
| 4 | OBSERVABILITY | Logs estruturados + `/health` | ✅ |
| 5 | BACKEND | Slice 1: models + ollama_client + service + main | ✅ |
| 6 | BACKEND | Slice 2: FileSandbox + AgentService + TOOLS_SCHEMA | ✅ |
| 7 | BACKEND | Slice 3: RAG (rag.py) + web_search + search_knowledge | ✅ |
| 8 | BACKEND | UI responsiva (static/index.html) | ✅ |
| 9 | QA | 16 testes implementados e passando | ✅ |
| 10 | BUILD | `pip install -r requirements.txt` + `pytest` | ✅ |
| 11 | DEPLOY | `start.bat` + health check validado | ✅ |

---

## O que foi entregue

### Endpoints ativos

```
GET  /              → UI Web
GET  /health        → {"status":"ok","ollama":"online|offline"}
POST /chat          → Chat síncrono
POST /chat/stream   → SSE streaming
WS   /ws/chat       → WebSocket streaming
POST /agent         → Agente com tool calling
GET  /rag/status    → {"chunks": N, "ready": true}
POST /rag/index     → Indexa diretório
POST /rag/add       → Adiciona documento
DELETE /rag/clear   → Limpa índice
```

### Ferramentas do agente (7)

```
read_file, write_file, list_directory,
search_in_files, delete_file,
search_knowledge (RAG), web_search (DuckDuckGo)
```

### Arquivos implementados

```
src/iasmart_queen/
  models.py         — Pydantic schemas
  ollama_client.py  — HTTP adapter Ollama
  agent_tools.py    — FileSandbox + TOOLS_SCHEMA
  rag.py            — RAGStore + ChromaDB
  service.py        — ChatService + AgentService
  main.py           — FastAPI app
static/index.html   — UI responsiva
tests/
  test_health.py    — 3 testes
  test_chat.py      — 4 testes
  test_agent.py     — 9 testes
requirements.txt    — todas as dependências
start.bat           — script de início Windows
```

---

## Sprint 2 — Planejada

| # | Agente | Tarefa | Prioridade |
|---|---|---|---|
| 1 | BACKEND | Autenticação via API Key (header `X-API-Key`) | Alta |
| 2 | BACKEND | Histórico persistente de conversas (SQLite) | Média |
| 3 | BACKEND | Suporte a múltiplos modelos Ollama (seleção na UI) | Média |
| 4 | BACKEND | Extensão VSCode (chat inline no editor) | Alta |
| 5 | QA | Testes para endpoints RAG | Alta |
| 6 | BUILD | CI/CD com GitHub Actions | Média |
| 7 | DEPLOY | Containerização Docker + docker-compose | Baixa |

---

## Comandos de referência

```bash
# Instalar dependências
pip install -r requirements.txt

# Rodar testes
pytest

# Iniciar servidor (Windows)
start.bat

# Iniciar servidor (manual)
uvicorn src.iasmart_queen.main:app --host 0.0.0.0 --port 8000 --reload

# Indexar workspace via API
curl -X POST http://localhost:8000/rag/index \
  -H "Content-Type: application/json" \
  -d '{"workspace": "."}'
```

---

## Captura de aprendizados no Hub

```powershell
.\capture-pipeline.ps1 -FromFile "caminho\solucao.solution.md" -Project "IASMART-QUEEN"
```
