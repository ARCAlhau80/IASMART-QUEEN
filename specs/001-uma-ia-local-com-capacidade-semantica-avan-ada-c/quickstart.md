# Quickstart — IASMART-QUEEN

**Atualizado:** 2026-05-28

---

## Pré-requisitos

- Python 3.10+
- [Ollama](https://ollama.com) instalado e rodando
- Modelo baixado:
  ```bash
  ollama pull qwen2.5:14b
  ```

---

## 1. Instalação

```bash
cd c:\Users\AR CALHAU\source\repos\IASMART-QUEEN
pip install -r requirements.txt
```

---

## 2. Iniciar o servidor

```bat
start.bat
```

Ou manualmente:
```bash
uvicorn src.iasmart_queen.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 3. Validar saúde

```bash
curl http://localhost:8000/health
# {"status":"ok","service":"IASMART-QUEEN","ollama":"online"}
```

---

## 4. Usar a interface web

Abra: **http://localhost:8000**

- Sidebar esquerda: toggle **Chat** / **Agente**, modelo, workspace.
- **Chat:** digite uma mensagem e pressione Enter.
- **Agente:** descreva uma tarefa (ex: *"liste os arquivos do projeto"*) e pressione Enter.

---

## 5. Indexar o workspace para RAG

Na sidebar, clique **⚡ Indexar workspace** (com o caminho do projeto preenchido).

Ou via API:
```bash
curl -X POST http://localhost:8000/rag/index \
  -H "Content-Type: application/json" \
  -d "{\"workspace\": \".\"}"
# {"files": 12, "chunks": 342, "workspace": "."}
```

Após indexar, o chat e o agente usam automaticamente o contexto dos seus arquivos.

---

## 6. Rodar os testes

```bash
pytest
# 16 passed
```

---

## 7. Usar o agente com busca na internet

No modo **Agente**, peça algo como:
> *"pesquise as novidades do Python 3.14 e me dê um resumo"*

O agente vai chamar `web_search` automaticamente.

---

## 8. Adicionar conhecimento manual ao RAG

```bash
curl -X POST http://localhost:8000/rag/add \
  -H "Content-Type: application/json" \
  -d "{\"doc_id\": \"nota-01\", \"content\": \"O projeto usa Pydantic v2. Sempre usar field_validator ao invés de validator.\"}"
```

---

## Variáveis de ambiente (opcional)

Crie um arquivo `.env` na raiz:

```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:14b
```

---

## Referência rápida de endpoints

| Método | URL | Descrição |
|---|---|---|
| GET | `/` | Interface web |
| GET | `/health` | Status |
| POST | `/chat` | Chat síncrono |
| POST | `/chat/stream` | SSE streaming |
| WS | `/ws/chat` | WebSocket |
| POST | `/agent` | Agente |
| GET | `/rag/status` | Status RAG |
| POST | `/rag/index` | Indexar diretório |
| POST | `/rag/add` | Adicionar doc |
| DELETE | `/rag/clear` | Limpar índice |
| GET | `/docs` | Swagger UI |

