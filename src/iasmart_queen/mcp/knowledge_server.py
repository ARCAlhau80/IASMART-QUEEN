"""IASMART-QUEEN Knowledge Hub MCP Server — SQLite FTS5 knowledge base via MCP."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent.parent.parent / "data" / "knowledge.db"

app = Server("iasmart-knowledge")


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _init_db() -> None:
    with _conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS learned_solutions (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                domain          TEXT,
                pattern         TEXT,
                language        TEXT,
                framework       TEXT,
                solution_summary TEXT NOT NULL,
                solution_detail TEXT,
                content_hash    TEXT UNIQUE,
                source_project  TEXT,
                quality_score   REAL DEFAULT 0.5,
                usage_count     INTEGER DEFAULT 0,
                tokens_saved    INTEGER DEFAULT 0,
                layer_used      TEXT DEFAULT 'external',
                created_at      TEXT NOT NULL,
                updated_at      TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS factory_projects (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT UNIQUE NOT NULL,
                language    TEXT,
                framework   TEXT,
                domain      TEXT,
                description TEXT,
                created_at  TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS hermes_sessions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                query       TEXT NOT NULL,
                layer_used  TEXT NOT NULL,
                resolved_by TEXT,
                elapsed_sec REAL,
                created_at  TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS hermes_escalations (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                query       TEXT NOT NULL,
                from_layer  TEXT NOT NULL,
                to_layer    TEXT NOT NULL,
                reason      TEXT,
                escalated_at TEXT NOT NULL
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS solutions_fts USING fts5(
                solution_summary, solution_detail, domain, pattern, language, framework,
                content='learned_solutions',
                content_rowid='id'
            );

            CREATE TRIGGER IF NOT EXISTS solutions_ai AFTER INSERT ON learned_solutions BEGIN
                INSERT INTO solutions_fts(rowid, solution_summary, solution_detail, domain, pattern, language, framework)
                VALUES (new.id, new.solution_summary, new.solution_detail, new.domain, new.pattern, new.language, new.framework);
            END;
        """)


_init_db()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="iasmart-knowledge_search",
            description="Busca solucoes no Knowledge Hub local via FTS5. Retorna solucoes aprendidas anteriormente que podem resolver a demanda sem custo de tokens externos.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Termos de busca (palavras-chave ou descricao do problema)",
                    },
                    "domain": {
                        "type": "string",
                        "description": "Filtrar por dominio (ex: backend, frontend, devops)",
                    },
                    "language": {
                        "type": "string",
                        "description": "Filtrar por linguagem (ex: python, java, typescript)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximo de resultados (default: 5)",
                        "default": 5,
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="iasmart-knowledge_capture",
            description="Captura uma nova solucao no Knowledge Hub para reuso futuro. Use APOS resolver uma demanda nova para que futuras consultas similares sejam gratuitas.",
            inputSchema={
                "type": "object",
                "properties": {
                    "summary": {
                        "type": "string",
                        "description": "Resumo conciso da solucao (1-2 frases)",
                    },
                    "detail": {
                        "type": "string",
                        "description": "Detalhe completo da solucao (codigo, explicacao, etc.)",
                    },
                    "domain": {
                        "type": "string",
                        "description": "Dominio (ex: backend, frontend, devops, architecture)",
                    },
                    "pattern": {
                        "type": "string",
                        "description": "Pattern utilizado (ex: repository, crud-api, auth-flow)",
                    },
                    "language": {
                        "type": "string",
                        "description": "Linguagem (ex: python, java, typescript)",
                    },
                    "framework": {
                        "type": "string",
                        "description": "Framework (ex: fastapi, spring-boot, nestjs)",
                    },
                    "source_project": {
                        "type": "string",
                        "description": "Projeto de origem (ex: IASMART-QUEEN)",
                    },
                    "layer_used": {
                        "type": "string",
                        "description": "Camada que resolveu: local-hub, ollama, claude, gpt",
                        "default": "ollama",
                    },
                },
                "required": ["summary", "detail"],
            },
        ),
        Tool(
            name="iasmart-knowledge_stats",
            description="Retorna metricas do Knowledge Hub: total de solucoes, projetos, economia de tokens, top dominios.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
        Tool(
            name="iasmart-knowledge_search_cross",
            description="Busca solucoes entre todos os projetos registrados no Knowledge Hub. Util para reuso cross-project.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Termos de busca",
                    },
                    "exclude_project": {
                        "type": "string",
                        "description": "Excluir solucoes deste projeto (para ver so de outros projetos)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximo de resultados (default: 5)",
                        "default": 5,
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="iasmart-knowledge_register_project",
            description="Registra um projeto no Knowledge Hub para rastreamento de solucoes por projeto.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Nome do projeto",
                    },
                    "language": {
                        "type": "string",
                        "description": "Linguagem principal",
                    },
                    "framework": {
                        "type": "string",
                        "description": "Framework principal",
                    },
                    "domain": {
                        "type": "string",
                        "description": "Dominio do projeto",
                    },
                    "description": {
                        "type": "string",
                        "description": "Descricao breve do projeto",
                    },
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="iasmart-knowledge_log_session",
            description="Registra uma sessao de resolucao Hermes (query, camada usada, tempo). Para metricas de economia.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Query original",
                    },
                    "layer_used": {
                        "type": "string",
                        "description": "Camada que resolveu: local-hub, ollama, external",
                    },
                    "resolved_by": {
                        "type": "string",
                        "description": "Resolvedor especifico (ex: fts5, chromadb, qwen2.5:14b, claude)",
                    },
                    "elapsed_sec": {
                        "type": "number",
                        "description": "Tempo de resolucao em segundos",
                    },
                },
                "required": ["query", "layer_used"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    try:
        if name == "iasmart-knowledge_search":
            return _search(arguments)
        elif name == "iasmart-knowledge_capture":
            return _capture(arguments)
        elif name == "iasmart-knowledge_stats":
            return _stats()
        elif name == "iasmart-knowledge_search_cross":
            return _search_cross(arguments)
        elif name == "iasmart-knowledge_register_project":
            return _register_project(arguments)
        elif name == "iasmart-knowledge_log_session":
            return _log_session(arguments)
        else:
            return [TextContent(type="text", text=f"Ferramenta desconhecida: {name}")]
    except Exception as exc:
        logger.error("Knowledge MCP error: %s", exc, exc_info=True)
        return [TextContent(type="text", text=f"Erro: {exc}")]


def _search(args: dict) -> list[TextContent]:
    query = args["query"]
    limit = args.get("limit", 5)
    domain = args.get("domain")
    language = args.get("language")

    safe_query = query.replace('"', '""').replace('-', ' ')

    with _conn() as conn:
        sql = """
            SELECT ls.*, rank
            FROM solutions_fts fts
            JOIN learned_solutions ls ON ls.id = fts.rowid
            WHERE solutions_fts MATCH ?
        """
        params: list[Any] = [safe_query]

        if domain:
            sql += " AND ls.domain = ?"
            params.append(domain)
        if language:
            sql += " AND ls.language = ?"
            params.append(language)

        sql += " ORDER BY rank LIMIT ?"
        params.append(limit)

        rows = conn.execute(sql, params).fetchall()

    if not rows:
        return [TextContent(type="text", text="Nenhuma solucao encontrada no Knowledge Hub.")]

    results = [dict(r) for r in rows]
    return [TextContent(type="text", text=json.dumps(results, ensure_ascii=False, default=str))]


def _capture(args: dict) -> list[TextContent]:
    summary = args["summary"]
    detail = args["detail"]
    content_hash = hashlib.sha256(f"{summary}:{detail}".encode()).hexdigest()[:16]
    ts = _now()

    with _conn() as conn:
        try:
            conn.execute(
                """INSERT INTO learned_solutions
                   (domain, pattern, language, framework, solution_summary,
                    solution_detail, content_hash, source_project, layer_used, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    args.get("domain"),
                    args.get("pattern"),
                    args.get("language"),
                    args.get("framework"),
                    summary,
                    detail,
                    content_hash,
                    args.get("source_project"),
                    args.get("layer_used", "ollama"),
                    ts,
                    ts,
                ),
            )
        except sqlite3.IntegrityError:
            return [TextContent(type="text", text="Solucao duplicada (mesmo content_hash). Ignorada.")]

    return [TextContent(type="text", text=json.dumps({"captured": True, "hash": content_hash}))]


def _stats() -> list[TextContent]:
    with _conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM learned_solutions").fetchone()[0]
        projects = conn.execute("SELECT COUNT(*) FROM factory_projects").fetchone()[0]
        sessions = conn.execute("SELECT COUNT(*) FROM hermes_sessions").fetchone()[0]
        escalations = conn.execute("SELECT COUNT(*) FROM hermes_escalations").fetchone()[0]

        top_domains = conn.execute(
            "SELECT domain, COUNT(*) as cnt FROM learned_solutions WHERE domain IS NOT NULL GROUP BY domain ORDER BY cnt DESC LIMIT 5"
        ).fetchall()

        top_layers = conn.execute(
            "SELECT layer_used, COUNT(*) as cnt FROM learned_solutions GROUP BY layer_used ORDER BY cnt DESC"
        ).fetchall()

    return [TextContent(type="text", text=json.dumps({
        "total_solutions": total,
        "registered_projects": projects,
        "hermes_sessions": sessions,
        "hermes_escalations": escalations,
        "top_domains": [dict(r) for r in top_domains],
        "by_layer": [dict(r) for r in top_layers],
    }, ensure_ascii=False, default=str))]


def _search_cross(args: dict) -> list[TextContent]:
    query = args["query"]
    limit = args.get("limit", 5)
    exclude = args.get("exclude_project")

    safe_query = query.replace('"', '""').replace('-', ' ')

    with _conn() as conn:
        sql = """
            SELECT ls.*, rank
            FROM solutions_fts fts
            JOIN learned_solutions ls ON ls.id = fts.rowid
            WHERE solutions_fts MATCH ?
        """
        params: list[Any] = [safe_query]

        if exclude:
            sql += " AND (ls.source_project IS NULL OR ls.source_project != ?)"
            params.append(exclude)

        sql += " ORDER BY rank LIMIT ?"
        params.append(limit)

        rows = conn.execute(sql, params).fetchall()

    if not rows:
        return [TextContent(type="text", text="Nenhuma solucao cross-project encontrada.")]

    results = [dict(r) for r in rows]
    return [TextContent(type="text", text=json.dumps(results, ensure_ascii=False, default=str))]


def _register_project(args: dict) -> list[TextContent]:
    ts = _now()
    with _conn() as conn:
        try:
            conn.execute(
                """INSERT INTO factory_projects (name, language, framework, domain, description, created_at)
                   VALUES (?,?,?,?,?,?)""",
                (args["name"], args.get("language"), args.get("framework"),
                 args.get("domain"), args.get("description"), ts),
            )
        except sqlite3.IntegrityError:
            return [TextContent(type="text", text=f"Projeto '{args['name']}' ja registrado.")]

    return [TextContent(type="text", text=json.dumps({"registered": True, "name": args["name"]}))]


def _log_session(args: dict) -> list[TextContent]:
    ts = _now()
    with _conn() as conn:
        conn.execute(
            """INSERT INTO hermes_sessions (query, layer_used, resolved_by, elapsed_sec, created_at)
               VALUES (?,?,?,?,?)""",
            (args["query"], args["layer_used"], args.get("resolved_by"),
             args.get("elapsed_sec"), ts),
        )

    return [TextContent(type="text", text=json.dumps({"logged": True}))]


async def main():
    async with stdio_server() as (read, write):
        await app.run(read, write, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
