"""RAG — Retrieval Augmented Generation com ChromaDB (banco vetorial local)."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuracao
# ---------------------------------------------------------------------------

SUPPORTED_EXTENSIONS = {
    ".py", ".md", ".txt", ".json", ".yaml", ".yml",
    ".toml", ".rst", ".html", ".js", ".ts", ".css",
    ".sh", ".bat", ".cfg", ".ini", ".env",
}

IGNORED_DIRS = {
    "__pycache__", ".git", "node_modules", "venv", ".venv",
    ".rag", "dist", "build", ".pytest_cache", "htmlcov",
}

CHUNK_SIZE    = 600   # caracteres por chunk
CHUNK_OVERLAP = 80    # sobreposicao entre chunks vizinhos


# ---------------------------------------------------------------------------
# RAGStore
# ---------------------------------------------------------------------------

class RAGStore:
    """Armazena e recupera chunks de documentos via ChromaDB."""

    def __init__(self, persist_dir: str = ".rag") -> None:
        import chromadb  # lazy import — nao falha se nao instalado no boot

        self._client = chromadb.PersistentClient(path=persist_dir)
        self._col = self._client.get_or_create_collection(
            name="iasmart_docs",
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("RAGStore iniciado — %d chunks indexados", self._col.count())

    # ------------------------------------------------------------------
    # Chunking
    # ------------------------------------------------------------------

    def _chunk(self, text: str) -> list[str]:
        chunks: list[str] = []
        start = 0
        while start < len(text):
            end = start + CHUNK_SIZE
            chunks.append(text[start:end])
            start = end - CHUNK_OVERLAP
        return [c for c in chunks if c.strip()]

    @staticmethod
    def _doc_id(source: str, index: int, content: str) -> str:
        key = f"{source}:{index}:{content[:40]}"
        return hashlib.sha1(key.encode()).hexdigest()

    # ------------------------------------------------------------------
    # Indexacao
    # ------------------------------------------------------------------

    def index_file(self, source: str, content: str) -> int:
        """Indexa um unico arquivo (upsert — reindexar e seguro)."""
        chunks = self._chunk(content)
        if not chunks:
            return 0
        ids   = [self._doc_id(source, i, c) for i, c in enumerate(chunks)]
        metas = [{"source": source, "chunk": i} for i in range(len(chunks))]
        self._col.upsert(ids=ids, documents=chunks, metadatas=metas)
        return len(chunks)

    def index_directory(self, workspace: str) -> dict[str, int]:
        """Indexa recursivamente todos os arquivos suportados de um diretorio."""
        root = Path(workspace).resolve()
        if not root.exists():
            raise ValueError(f"Diretorio nao encontrado: {workspace}")

        total_files = total_chunks = 0
        for fp in root.rglob("*"):
            if not fp.is_file():
                continue
            if fp.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            # ignora diretorios proibidos
            if any(
                part in IGNORED_DIRS or (part.startswith(".") and part != fp.name)
                for part in fp.parts
            ):
                continue
            try:
                content = fp.read_text(encoding="utf-8", errors="ignore").strip()
                if len(content) < 30:
                    continue
                rel = str(fp.relative_to(root)).replace("\\", "/")
                n = self.index_file(rel, content)
                total_chunks += n
                total_files  += 1
            except Exception as exc:
                logger.warning("Erro ao indexar %s: %s", fp, exc)

        logger.info("Indexados %d arquivos, %d chunks", total_files, total_chunks)
        return {"files": total_files, "chunks": total_chunks}

    def add_document(
        self,
        doc_id: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> int:
        """Adiciona / atualiza um documento avulso (ex: feedback, nota)."""
        chunks = self._chunk(content)
        if not chunks:
            return 0
        ids   = [f"{doc_id}:{i}" for i in range(len(chunks))]
        metas = [{**(metadata or {}), "source": doc_id, "chunk": i} for i in range(len(chunks))]
        self._col.upsert(ids=ids, documents=chunks, metadatas=metas)
        return len(chunks)

    # ------------------------------------------------------------------
    # Busca semantica
    # ------------------------------------------------------------------

    def search(self, query: str, n_results: int = 4) -> list[dict[str, str]]:
        """Retorna os chunks mais semanticamente proximos da query."""
        total = self._col.count()
        if total == 0:
            return []
        n = min(n_results, total)
        res = self._col.query(query_texts=[query], n_results=n)
        output: list[dict[str, str]] = []
        for doc, meta in zip(res["documents"][0], res["metadatas"][0]):
            output.append({"source": meta.get("source", "?"), "content": doc})
        return output

    # ------------------------------------------------------------------
    # Utilitarios
    # ------------------------------------------------------------------

    def count(self) -> int:
        return self._col.count()

    def clear(self) -> None:
        """Remove todos os chunks do indice."""
        self._client.delete_collection("iasmart_docs")
        self._col = self._client.get_or_create_collection(
            name="iasmart_docs",
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("Indice RAG limpo")


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------

_store: RAGStore | None = None


def get_store(persist_dir: str = ".rag") -> RAGStore:
    """Retorna a instancia singleton do RAGStore."""
    global _store
    if _store is None:
        _store = RAGStore(persist_dir=persist_dir)
    return _store


def format_context(results: list[dict[str, str]]) -> str:
    """Formata os chunks recuperados para injecao no system prompt."""
    if not results:
        return ""
    parts = ["\n[CONTEXTO RELEVANTE — Base de Conhecimento Indexada]"]
    for r in results:
        parts.append(f"\n--- Fonte: {r['source']}\n{r['content'].strip()}")
    parts.append("\n---\nUse o contexto acima apenas se for relevante para a pergunta.")
    return "\n".join(parts)
