# IASMART-QUEEN — OpenCode Agent Guide

## Stack

| Item | Valor |
|---|---|
| Linguagem | Python 3.13 |
| Framework | FastAPI 0.116.1 |
| Testes | pytest + pytest-asyncio |
| Build | `pip install -r requirements.txt` |
| Test | `pytest` |
| Run | `uvicorn src.iasmart_queen.main:app --reload` |
| Lint | `ruff check src/` |
| Provider IA | Ollama local (qwen2.5:14b) |
| RAG | ChromaDB local (.rag/) |
| Knowledge Hub | SQLite + FTS5 (data/knowledge.db) |

## Arquitetura

```
src/iasmart_queen/
  models.py          — Schemas Pydantic (request/response)
  ollama_client.py   — Adapter HTTP para Ollama API
  agent_tools.py     — FileSandbox + 7 ferramentas
  rag.py             — RAG com ChromaDB (indexacao + busca semantica)
  service.py         — ChatService + AgentService
  main.py            — FastAPI app (endpoints, WebSocket, SSE)
  history.py         — Persistencia de sessoes (SQLite)
  mcp/
    rag_server.py    — MCP Server para RAG (ChromaDB)
    knowledge_server.py — MCP Server para Knowledge Hub (FTS5)
```

## MCP Servers Disponiveis

### iasmart-rag (ChromaDB)
- `iasmart-rag_search` — Busca semantica no indice RAG
- `iasmart-rag_index` — Indexa diretorio no RAG
- `iasmart-rag_add` — Adiciona documento avulso
- `iasmart-rag_status` — Status do indice
- `iasmart-rag_clear` — Limpa indice

### iasmart-knowledge (SQLite FTS5)
- `iasmart-knowledge_search` — Busca solucoes no Knowledge Hub
- `iasmart-knowledge_capture` — Captura nova solucao
- `iasmart-knowledge_stats` — Metricas do Hub
- `iasmart-knowledge_search_cross` — Busca cross-project
- `iasmart-knowledge_register_project` — Registra projeto
- `iasmart-knowledge_log_session` — Log de sessao Hermes

## Agentes Especializados

| Agente | Tipo | Quando Usar |
|---|---|---|
| architect | subagent | Revisar arquitetura, validar design |
| backend | subagent | Gerar codigo, implementar features |
| qa | subagent | Criar testes, validar qualidade |
| refactor | subagent | Code smells, refatoracao |
| knowledge | subagent | Buscar/capturar solucoes, metricas |
| observability | subagent | Logs, metricas, tracing |
| coordinator | subagent | Planejamento, sequenciamento |

## Workflow: Nova Feature

```
1. @knowledge -> Busca solucoes similares no Knowledge Hub
2. @coordinator -> Divide em tarefas
3. @architect -> Valida design (se complexo)
4. @backend -> Gera codigo
5. @qa -> Gera testes
6. @knowledge -> Captura solucoes novas para reuso futuro
```

## Workflow: Build -> Commit -> Deploy

```
1. BUILD -> pip install -r requirements.txt && pytest
            Gate: 0 erros + 0 testes falhando
2. COMMIT -> Verifica segredos, gera mensagem Conventional Commits
3. DEPLOY -> uvicorn + health check
```

## Regras Obrigatorias

1. BUILD deve passar (0 erros + 0 falhas) ANTES de COMMIT
2. Segredos NUNCA hardcoded — usar variaveis de ambiente
3. Todo novo padrao deve ser capturado no Knowledge Hub
4. Logs estruturados — sem print() em producao
5. @knowledge SEMPRE primeiro — consultar Hub antes de gerar codigo
