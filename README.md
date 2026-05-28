# IASMART-QUEEN

> IA local com capacidade semântica avançada — chat, agente autônomo, busca na internet e RAG.

---

## Visão Geral

**IASMART-QUEEN** é uma IA local construída sobre [Ollama](https://ollama.com) com o modelo `qwen2.5:14b`, exposta via API FastAPI. Funciona em dois modos:

- **Chat** — conversa com histórico, streaming via WebSocket/SSE, contexto RAG automático.
- **Agente** — executa tarefas autônomas com ferramentas de manipulação de arquivos, busca semântica na base de conhecimento e busca na internet.

---

## Stack

| Componente | Versão |
|---|---|
| Python | 3.13 |
| FastAPI | 0.116.1 |
| Uvicorn | 0.35.0 |
| Pydantic | 2.11.0 |
| httpx | 0.28.1 |
| ChromaDB | ≥ 0.6.0 |
| duckduckgo-search | ≥ 6.0.0 |
| pytest | 8.3.5 |
| Ollama (modelo) | qwen2.5:14b |

---

## Arquitetura

```
models.py          — Schemas Pydantic (request / response)
ollama_client.py   — Adapter HTTP para a API REST do Ollama
agent_tools.py     — FileSandbox + 7 ferramentas (file + RAG + web)
rag.py             — RAG com ChromaDB (indexação + busca semântica)
service.py         — ChatService + AgentService (lógica de negócio)
main.py            — FastAPI app (endpoints, WebSocket, SSE)
static/index.html  — Web UI responsiva (chat + agente)
```

---

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| GET | `/` | Interface web |
| GET | `/health` | Status do servidor e Ollama |
| POST | `/chat` | Chat síncrono com histórico |
| POST | `/chat/stream` | Chat com streaming SSE |
| WS | `/ws/chat` | Chat via WebSocket |
| POST | `/agent` | Agente autônomo com ferramentas |
| GET | `/rag/status` | Quantidade de chunks indexados |
| POST | `/rag/index` | Indexa diretório no RAG |
| POST | `/rag/add` | Adiciona documento avulso ao RAG |
| DELETE | `/rag/clear` | Limpa o índice RAG |
| POST | `/process` | Endpoint legado |

Documentação interativa: `http://localhost:8000/docs`

---

## Ferramentas do Agente

| Ferramenta | Descrição |
|---|---|
| `read_file` | Lê arquivo do workspace (sandboxed) |
| `write_file` | Escreve/sobrescreve arquivo |
| `list_directory` | Lista arquivos e pastas |
| `search_in_files` | Busca texto em arquivos |
| `delete_file` | Remove arquivo |
| `search_knowledge` | Busca semântica no índice RAG local |
| `web_search` | Busca na internet via DuckDuckGo |

---

## Instalação e Execução

### Pré-requisitos

- Python 3.10+
- [Ollama](https://ollama.com) instalado e rodando
- Modelo baixado: `ollama pull qwen2.5:14b`

### Instalação

```bash
pip install -r requirements.txt
```

### Iniciar o servidor

```bat
start.bat
```

Ou manualmente:

```bash
uvicorn src.iasmart_queen.main:app --host 0.0.0.0 --port 8000 --reload
```

### Acesso

- UI Web: http://localhost:8000
- API Docs: http://localhost:8000/docs

---

## Testes

```bash
pytest
```

16 testes cobrindo: health, chat (sync + stream), agente, FileSandbox (path traversal, CRUD).

---

## RAG — Base de Conhecimento

O índice RAG é persistido em `.rag/` (ChromaDB local). Para indexar o projeto:

```bash
curl -X POST http://localhost:8000/rag/index \
  -H "Content-Type: application/json" \
  -d '{"workspace": "."}'
```

Ou use o botão **⚡ Indexar workspace** na sidebar da UI.

---

## Variáveis de Ambiente

| Variável | Padrão | Descrição |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | URL da API do Ollama |
| `OLLAMA_MODEL` | `qwen2.5:14b` | Modelo padrão |

---

## Segurança

- `FileSandbox` previne path traversal — operações restritas ao workspace configurado.
- Inputs validados via Pydantic v2 com `field_validator`.
- Segredos via variáveis de ambiente — nenhum hardcoded.
- Logs estruturados — sem `print()` em produção.
