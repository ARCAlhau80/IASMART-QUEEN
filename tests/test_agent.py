"""Testes para AgentService, FileSandbox e endpoint /agent."""

import json
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from src.iasmart_queen.agent_tools import FileSandbox
from src.iasmart_queen.main import app

client = TestClient(app)


# ---------------------------------------------------------------------------
# FileSandbox unit tests
# ---------------------------------------------------------------------------

def test_sandbox_read_existing_file(tmp_path: Path) -> None:
    f = tmp_path / "hello.txt"
    f.write_text("conteudo", encoding="utf-8")
    sb = FileSandbox(str(tmp_path))
    result = sb.read_file("hello.txt")
    assert result["content"] == "conteudo"


def test_sandbox_write_and_read(tmp_path: Path) -> None:
    sb = FileSandbox(str(tmp_path))
    sb.write_file("novo.py", "print('hello')")
    result = sb.read_file("novo.py")
    assert "hello" in result["content"]


def test_sandbox_list_directory(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("")
    (tmp_path / "subdir").mkdir()
    sb = FileSandbox(str(tmp_path))
    result = sb.list_directory(".")
    names = [e["name"] for e in result["entries"]]
    assert "a.py" in names
    assert "subdir" in names


def test_sandbox_search_in_files(tmp_path: Path) -> None:
    (tmp_path / "code.py").write_text("def foo(): pass\n")
    sb = FileSandbox(str(tmp_path))
    result = sb.search_in_files("def foo")
    assert len(result["matches"]) == 1
    assert "code.py" in result["matches"][0]["file"]


def test_sandbox_path_traversal_blocked(tmp_path: Path) -> None:
    sb = FileSandbox(str(tmp_path))
    with pytest.raises(PermissionError):
        sb.read_file("../../etc/passwd")


def test_sandbox_read_missing_file(tmp_path: Path) -> None:
    sb = FileSandbox(str(tmp_path))
    result = sb.read_file("nao_existe.txt")
    assert "error" in result


# ---------------------------------------------------------------------------
# Agent endpoint integration tests
# ---------------------------------------------------------------------------

def _make_provider_final(text: str) -> dict:
    return {
        "model": "qwen2.5:14b",
        "message": {"role": "assistant", "content": text, "tool_calls": None},
        "done": True,
    }


def test_agent_completes_simple_task(tmp_path: Path) -> None:
    with patch(
        "src.iasmart_queen.providers.OllamaProvider.chat",
        new_callable=AsyncMock,
        return_value=_make_provider_final("Tarefa concluida com sucesso."),
    ):
        resp = client.post(
            "/agent",
            json={"task": "Liste os arquivos", "workspace": str(tmp_path)},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["done"] is True
    assert "concluida" in data["result"]


def test_agent_uses_tool_then_finishes(tmp_path: Path) -> None:
    (tmp_path / "readme.md").write_text("# Projeto")

    tool_call_response = {
        "model": "qwen2.5:14b",
        "message": {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"function": {"name": "list_directory", "arguments": {"path": "."}}}
            ],
        },
        "done": True,
    }
    final_response = _make_provider_final("Encontrei readme.md no diretorio.")

    with patch(
        "src.iasmart_queen.providers.OllamaProvider.chat",
        new_callable=AsyncMock,
        side_effect=[tool_call_response, final_response],
    ):
        resp = client.post(
            "/agent",
            json={"task": "O que existe no diretorio?", "workspace": str(tmp_path)},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["done"] is True
    assert len(data["steps"]) == 1
    assert data["steps"][0]["tool"] == "list_directory"


def test_agent_invalid_workspace_returns_error() -> None:
    resp = client.post(
        "/agent",
        json={"task": "qualquer", "workspace": "/caminho/inexistente/xyz123"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["done"] is False
    assert "error" in data["result"].lower() or "nao encontrado" in data["result"].lower()
