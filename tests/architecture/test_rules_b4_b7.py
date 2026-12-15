"""Architecture rules B2 (openai), adapted B4 and B7 (U3 NFR Q7), each with a control."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.architecture.checker import PACKAGE, check_b2, check_b4, check_b7, package_files


def rel(path: Path) -> str:
    return path.relative_to(PACKAGE).as_posix()


def test_u3_modules_are_scanned() -> None:
    names = {rel(p) for p in package_files()}
    assert {"llm.py", "agent/loop.py", "agent/tools.py", "chat/printer.py"} <= names


@pytest.mark.parametrize("path", package_files(), ids=rel)
def test_b2_b4_b7_hold(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    assert check_b2(source, rel(path)) == []
    assert check_b4(source, rel(path)) == []
    assert check_b7(source, rel(path)) == []


def test_controls() -> None:
    assert check_b2("import openai\n", "agent/loop.py") != []
    assert check_b2("import openai\n", "llm.py") == []
    assert check_b4("from itops_console.mcp.clients import ReadClient\n", "agent/tools.py") != []
    assert check_b4("import fastmcp\n", "agent/loop.py") != []
    assert check_b4("from itops_console.mcp.clients import ReadClient\n", "chat/session.py") == []
    assert check_b7("print('x')\n", "agent/loop.py") != []
    assert check_b7("import sys\nsys.stdout.write('x')\n", "scoring.py") != []
    assert check_b7("print('x')\n", "chat/printer.py") == []


@pytest.mark.parametrize(
    "snippet",
    [
        "from fastmcp import Client\n",
        "from ..mcp.clients import ReadClient\n",
        "from .. import mcp\n",
        "from itops_console import mcp\n",
    ],
)
def test_b4_control_catches_indirect_imports(snippet: str) -> None:
    """Review finding: these forms passed the first checker."""
    assert check_b4(snippet, "agent/loop.py") != []


@pytest.mark.parametrize(
    "snippet",
    [
        "from sys import stdout\nstdout.write('x')\n",
        "import sys\nsys.stderr.write('x')\n",
    ],
)
def test_b7_control_catches_stream_imports_and_main(snippet: str) -> None:
    """Review finding: main.py is no longer exempt, and imported streams are caught."""
    assert check_b7(snippet, "main.py") != []
