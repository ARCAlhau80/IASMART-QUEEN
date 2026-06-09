"""IASMART-QUEEN RAG MCP Server — ChromaDB semantic search via MCP protocol."""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from iasmart_queen.rag import RAGStore, format_context, get_store

logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger(__name__)

app = Server("iasmart-rag")


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="iasmart-rag_search",
            description="Busca semantica na base de conhecimento local indexada via RAG (ChromaDB). Retorna chunks relevantes para a query.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Consulta em linguagem natural para busca semantica",
                    },
                    "n_results": {
                        "type": "integer",
                        "description": "Numero de resultados (1-10, default: 4)",
                        "default": 4,
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="iasmart-rag_index",
            description="Indexa recursivamente todos os arquivos suportados de um diretorio no RAG local.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Caminho do diretorio a indexar (default: '.')",
                        "default": ".",
                    },
                },
            },
        ),
        Tool(
            name="iasmart-rag_add",
            description="Adiciona ou atualiza um documento avulso no indice RAG.",
            inputSchema={
                "type": "object",
                "properties": {
                    "doc_id": {
                        "type": "string",
                        "description": "Identificador unico do documento",
                    },
                    "content": {
                        "type": "string",
                        "description": "Conteudo a indexar",
                    },
                    "metadata": {
                        "type": "object",
                        "description": "Metadados opcionais (chave-valor)",
                    },
                },
                "required": ["doc_id", "content"],
            },
        ),
        Tool(
            name="iasmart-rag_status",
            description="Retorna o status do indice RAG: quantidade de chunks indexados.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
        Tool(
            name="iasmart-rag_clear",
            description="Remove todos os chunks do indice RAG. Use com cautela.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    try:
        store = get_store()

        if name == "iasmart-rag_search":
            query = arguments["query"]
            n = arguments.get("n_results", 4)
            results = store.search(query, n_results=n)
            if not results:
                return [TextContent(type="text", text="Nenhum resultado encontrado no indice RAG.")]
            output = format_context(results)
            return [TextContent(type="text", text=output)]

        elif name == "iasmart-rag_index":
            workspace = arguments.get("workspace", ".")
            result = store.index_directory(workspace)
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False))]

        elif name == "iasmart-rag_add":
            doc_id = arguments["doc_id"]
            content = arguments["content"]
            metadata = arguments.get("metadata")
            n = store.add_document(doc_id, content, metadata)
            return [TextContent(type="text", text=json.dumps({"doc_id": doc_id, "chunks": n}))]

        elif name == "iasmart-rag_status":
            count = store.count()
            return [TextContent(type="text", text=json.dumps({"chunks": count, "ready": count > 0}))]

        elif name == "iasmart-rag_clear":
            store.clear()
            return [TextContent(type="text", text=json.dumps({"cleared": True}))]

        else:
            return [TextContent(type="text", text=f"Ferramenta desconhecida: {name}")]

    except Exception as exc:
        logger.error("RAG MCP error: %s", exc, exc_info=True)
        return [TextContent(type="text", text=f"Erro: {exc}")]


async def main():
    async with stdio_server() as (read, write):
        await app.run(read, write, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
