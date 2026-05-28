"""Ferramentas de manipulacao de arquivos e busca web para o agente (sandboxed)."""

from __future__ import annotations

import fnmatch
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Sandbox
# ---------------------------------------------------------------------------

class FileSandbox:
    """Restringe operacoes de arquivo a um diretorio workspace."""

    def __init__(self, workspace: str) -> None:
        self.workspace = Path(workspace).resolve()
        if not self.workspace.exists():
            raise ValueError(f"Workspace nao encontrado: {self.workspace}")

    def _safe_path(self, relative: str) -> Path:
        resolved = (self.workspace / relative).resolve()
        if not str(resolved).startswith(str(self.workspace)):
            raise PermissionError(f"Acesso negado: caminho fora do workspace ({relative})")
        return resolved

    # ------------------------------------------------------------------
    def read_file(self, path: str) -> dict[str, Any]:
        p = self._safe_path(path)
        if not p.exists():
            return {"error": f"Arquivo nao encontrado: {path}"}
        if not p.is_file():
            return {"error": f"Nao e um arquivo: {path}"}
        try:
            content = p.read_text(encoding="utf-8")
            return {"path": path, "content": content, "size": p.stat().st_size}
        except Exception as exc:
            return {"error": str(exc)}

    def write_file(self, path: str, content: str) -> dict[str, Any]:
        p = self._safe_path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return {"path": path, "written": True, "size": len(content)}

    def list_directory(self, path: str = ".") -> dict[str, Any]:
        p = self._safe_path(path)
        if not p.exists():
            return {"error": f"Diretorio nao encontrado: {path}"}
        if not p.is_dir():
            return {"error": f"Nao e um diretorio: {path}"}
        entries = sorted(
            [
                {
                    "name": e.name,
                    "type": "directory" if e.is_dir() else "file",
                    "size": e.stat().st_size if e.is_file() else None,
                }
                for e in p.iterdir()
            ],
            key=lambda x: (x["type"] == "file", x["name"]),
        )
        return {"path": path, "entries": entries}

    def search_in_files(
        self, pattern: str, directory: str = ".", file_glob: str = "*"
    ) -> dict[str, Any]:
        d = self._safe_path(directory)
        matches: list[dict[str, Any]] = []
        for fp in d.rglob(file_glob):
            if not fp.is_file():
                continue
            try:
                text = fp.read_text(encoding="utf-8", errors="ignore")
                lines = [
                    {"line": i + 1, "content": line.rstrip()}
                    for i, line in enumerate(text.splitlines())
                    if pattern.lower() in line.lower()
                ]
                if lines:
                    matches.append(
                        {
                            "file": str(fp.relative_to(self.workspace)).replace("\\", "/"),
                            "occurrences": lines,
                        }
                    )
            except Exception:
                continue
        return {"pattern": pattern, "matches": matches}

    def delete_file(self, path: str) -> dict[str, Any]:
        p = self._safe_path(path)
        if not p.exists():
            return {"error": f"Nao encontrado: {path}"}
        if p.is_dir():
            return {"error": "Use delete_directory para diretorios"}
        p.unlink()
        return {"path": path, "deleted": True}

    # ------------------------------------------------------------------
    @staticmethod
    def search_knowledge(query: str, n_results: int = 4) -> dict[str, Any]:
        """Busca semantica na base de conhecimento indexada (RAG local)."""
        try:
            from .rag import format_context, get_store
            results = get_store().search(query, n_results=n_results)
            if not results:
                return {"query": query, "results": [], "message": "Base de conhecimento vazia ou sem resultados relevantes."}
            return {"query": query, "results": results, "count": len(results), "context": format_context(results)}
        except Exception as exc:
            logger.warning("search_knowledge falhou: %s", exc)
            return {"error": str(exc)}

    # ------------------------------------------------------------------
    @staticmethod
    def web_search(query: str, max_results: int = 5) -> dict[str, Any]:
        """Busca na internet via DuckDuckGo (sem API key)."""
        try:
            from duckduckgo_search import DDGS
            results = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results):
                    results.append({
                        "title": r.get("title", ""),
                        "url": r.get("href", ""),
                        "snippet": r.get("body", ""),
                    })
            return {"query": query, "results": results, "count": len(results)}
        except ImportError:
            return {"error": "duckduckgo-search nao instalado. Execute: pip install duckduckgo-search"}
        except Exception as exc:
            logger.warning("web_search falhou: %s", exc)
            return {"error": str(exc)}

    def execute_tool(self, name: str, args: dict[str, Any]) -> Any:
        dispatch = {
            "read_file": lambda: self.read_file(**args),
            "write_file": lambda: self.write_file(**args),
            "list_directory": lambda: self.list_directory(**args),
            "search_in_files": lambda: self.search_in_files(**args),
            "delete_file": lambda: self.delete_file(**args),
            "web_search": lambda: self.web_search(**args),
            "search_knowledge": lambda: self.search_knowledge(**args),
        }
        fn = dispatch.get(name)
        if fn is None:
            return {"error": f"Ferramenta desconhecida: {name}"}
        return fn()


# ---------------------------------------------------------------------------
# Definicao das ferramentas para o Ollama (function calling schema)
# ---------------------------------------------------------------------------

TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Le o conteudo de um arquivo dentro do workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Caminho relativo ao workspace (ex: src/main.py)",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Escreve ou sobrescreve um arquivo dentro do workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Caminho relativo ao workspace",
                    },
                    "content": {
                        "type": "string",
                        "description": "Conteudo a ser escrito no arquivo",
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "Lista arquivos e diretorios em um caminho.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Caminho relativo ao workspace (default: raiz)",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_in_files",
            "description": "Busca um padrao de texto em arquivos do workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Texto a buscar (case-insensitive)",
                    },
                    "directory": {
                        "type": "string",
                        "description": "Diretorio de busca (default: raiz)",
                    },
                    "file_glob": {
                        "type": "string",
                        "description": "Filtro de nome de arquivo (ex: *.py)",
                    },
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_file",
            "description": "Remove um arquivo do workspace (use com cautela).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Caminho relativo ao arquivo a remover",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "Busca na base de conhecimento local indexada via RAG. Use para encontrar informacoes sobre o projeto, documentacao interna, codigo ja analisado ou feedbacks anteriores.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Consulta em linguagem natural para busca semantica",
                    },
                    "n_results": {
                        "type": "integer",
                        "description": "Numero de resultados a retornar (1-10, default: 4)",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Busca informacoes na internet via DuckDuckGo. Use para obter dados atualizados, noticias, documentacao ou qualquer informacao externa.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Consulta de busca em linguagem natural",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Numero maximo de resultados (1-10, default: 5)",
                    },
                },
                "required": ["query"],
            },
        },
    },
]
