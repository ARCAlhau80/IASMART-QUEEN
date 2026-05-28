# Spec — IASMART-QUEEN: IA Local com Capacidade Semântica Avançada

**Project:** IASMART-QUEEN
**Feature Key:** 001-uma-ia-local-com-capacidade-semantica-avan-ada-c
**Status:** ✅ IMPLEMENTADO
**Atualizado:** 2026-05-28

---

## Overview

IA local rodando com Ollama (`qwen2.5:14b`), exposta via FastAPI. Suporta dois modos de operação: **chat conversacional** com streaming e **agente autônomo** com ferramentas. Possui busca semântica via RAG (ChromaDB local) e busca na internet via DuckDuckGo.

---

## Goals

- ✅ IA local sem dependência de APIs externas pagas (apenas Ollama).
- ✅ Modo chat com histórico e streaming em tempo real.
- ✅ Modo agente capaz de ler, escrever e buscar arquivos no workspace.
- ✅ Base de conhecimento semântica (RAG) para enriquecer respostas com documentos indexados.
- ✅ Busca na internet em tempo real.
- ✅ Interface web responsiva para uso imediato.
- ✅ API REST + WebSocket para integração com VSCode e outras ferramentas.

---

## Non-Goals

- Fine-tuning ou alteração dos pesos do modelo (modelo é congelado).
- Autenticação/autorização (escopo futuro).
- Deploy em produção / cloud (foco local-first).

---

## User Stories

### Story 1 — Desenvolvedor usa o chat para tirar dúvidas técnicas
Como desenvolvedor, quero digitar uma pergunta na UI e receber a resposta em streaming, para ter feedback imediato sem sair do ambiente local.

### Story 2 — Desenvolvedor delega tarefas ao agente
Como desenvolvedor, quero descrever uma tarefa (ex: "refatore o arquivo X") e o agente executar autonomamente lendo/escrevendo arquivos, para acelerar trabalho repetitivo.

### Story 3 — IA usa conhecimento do projeto para responder melhor
Como desenvolvedor, quero indexar meu workspace e ter as respostas enriquecidas com contexto dos meus arquivos, para que a IA entenda o projeto sem precisar recolar código manualmente.

### Story 4 — IA busca informações atualizadas na internet
Como desenvolvedor, quero que o agente busque informações externas quando necessário, para responder perguntas sobre versões, documentação recente ou notícias técnicas.

---

## Functional Requirements

### Chat
- FR01 — Receber histórico de mensagens e retornar resposta do modelo.
- FR02 — Suportar streaming via SSE (`/chat/stream`) e WebSocket (`/ws/chat`).
- FR03 — Injetar contexto RAG relevante automaticamente no prompt.
- FR04 — System prompt configurável por requisição.

### Agente
- FR05 — Executar loop ReAct (raciocínio + ação) com ferramentas via Ollama function calling.
- FR06 — Ferramentas de arquivo: `read_file`, `write_file`, `list_directory`, `search_in_files`, `delete_file`.
- FR07 — Ferramenta `search_knowledge` para busca semântica no RAG.
- FR08 — Ferramenta `web_search` para busca na internet (DuckDuckGo, sem API key).
- FR09 — Limitar iterações via parâmetro `max_iterations` (1–50, padrão 15).
- FR10 — Todas operações de arquivo restritas ao workspace configurado (FileSandbox).

### RAG
- FR11 — Indexar diretório recursivamente (`.py`, `.md`, `.txt`, `.json`, `.yaml`, etc.).
- FR12 — Adicionar documentos avulsos via endpoint `/rag/add`.
- FR13 — Busca semântica por cosseno (ChromaDB + embeddings padrão).
- FR14 — Persistência do índice em disco (`.rag/` via ChromaDB PersistentClient).
- FR15 — Limpar índice via `/rag/clear`.

### Interface
- FR16 — Web UI dark-themed com sidebar responsiva.
- FR17 — Toggle entre modo Chat e modo Agente.
- FR18 — Campo workspace visível apenas no modo Agente.
- FR19 — Painel RAG na sidebar com status de chunks e botão de indexação.
- FR20 — Indicador de status do Ollama com polling a cada 15s.

---

## Engineering Pillars

| Pilar | Relevância | Implementação |
|---|---|---|
| 🔒 Security | Alta | FileSandbox previne path traversal; Pydantic v2 valida todos os inputs; segredos via env vars |
| 🏗️ Arquitetura | Alta | Camadas separadas: models → client → tools/rag → service → main; DI por injeção; sem lógica no controller |
| 🧪 Qualidade | Alta | 16 testes (pytest + pytest-asyncio); cobertura: health, chat sync/stream, agente, sandbox |
| 🚀 DevOps | Média | `start.bat` para Windows; `GET /health`; logs estruturados com `logging.basicConfig` |

---

## Non-Functional Requirements

- **Segurança:** Path traversal bloqueado no FileSandbox; inputs validados por Pydantic v2; nenhum segredo hardcoded.
- **Observabilidade:** Logs estruturados em todas as operações críticas; `/health` reporta status do Ollama.
- **Testabilidade:** Testes com `httpx.AsyncClient` + mocks; cobertura das rotas e lógica de serviço.
- **Performance:** `httpx.AsyncClient` com timeouts configurados (connect=5s, read=180s); streaming não bloqueia.

---

## Success Criteria

- ✅ Servidor inicia sem erros com `start.bat`.
- ✅ `/health` retorna `{"ollama": "online"}` com Ollama rodando.
- ✅ Chat responde via WebSocket com streaming visível na UI.
- ✅ Agente executa tarefas com ferramentas de arquivo e retorna steps detalhados.
- ✅ RAG indexa workspace e enriquece respostas automaticamente.
- ✅ `pytest` — 16 testes passando, 0 falhas.
