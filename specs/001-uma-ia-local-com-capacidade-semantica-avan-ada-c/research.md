# Research — IASMART-QUEEN

**Project:** IASMART-QUEEN
**Status:** ✅ Concluído
**Atualizado:** 2026-05-28

---

## Contexto

IA local com Ollama (`qwen2.5:14b`), exposição via FastAPI, capacidade semântica via RAG e busca na internet. Stack: Python 3.13 + FastAPI + Pydantic v2 + httpx + ChromaDB + duckduckgo-search.

---

## Decisões Validadas

### LLM Provider: Ollama
- **Escolhido:** Ollama com `qwen2.5:14b`
- **Motivo:** Local-first, sem custo, sem dados enviados externamente, suporta function calling nativo.
- **API:** REST em `http://localhost:11434`; endpoints `/api/chat`, `/api/tags`.
- **Configuração:** `OLLAMA_BASE_URL` e `OLLAMA_MODEL` via env vars.

### Vector Store: ChromaDB
- **Escolhido:** ChromaDB PersistentClient (armazenamento local em `.rag/`)
- **Alternativas descartadas:** FAISS (sem persistência nativa), Qdrant (requer servidor separado).
- **Embeddings:** modelo padrão do ChromaDB (`all-MiniLM-L6-v2` via onnxruntime).
- **Similaridade:** cosseno (`hnsw:space: cosine`).
- **Chunking:** 600 chars com overlap de 80 chars.

### Internet Search: DuckDuckGo
- **Escolhido:** `duckduckgo-search` (DDGS)
- **Motivo:** Sem API key necessária, gratuito, integração simples.
- **Alternativas futuras:** Tavily (melhor para agentes), Serper (Google Search API).

### Streaming: WebSocket + SSE
- **WebSocket (`/ws/chat`):** para a UI web — bidirecional, suporta histórico.
- **SSE (`/chat/stream`):** para integrações externas — formato `data: {...}\n\n`.

### Segurança de Arquivos: FileSandbox
- **Decisão:** todas as operações de arquivo são restritas via `Path.resolve()` + validação de prefixo.
- **Rejeição:** `PermissionError` para qualquer tentativa de path traversal (`../`).

---

## Restrições Técnicas

- Modelo congelado — nenhuma alteração de pesos durante execução.
- Ollama deve estar rodando localmente antes de iniciar o servidor.
- ChromaDB baixa embeddings na primeira execução (requer internet na 1ª indexação).
- `qwen2.5:14b` requer ~10GB de RAM/VRAM.

---

## O que pode virar artefato no Knowledge Hub

- Padrão FileSandbox para agentes com ferramentas de arquivo.
- Padrão RAGStore com ChromaDB + injeção automática de contexto.
- Padrão ReAct loop com Ollama function calling.
- Padrão UI responsiva para chat IA com WebSocket streaming.

