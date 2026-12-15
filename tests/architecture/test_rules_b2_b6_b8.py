"""Architecture rules B2, B6 and B8 (U2 NFR Q6), each with a planted-violation control."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.architecture.checker import PACKAGE, check_b2, check_b6, check_b8, package_files


def rel(path: Path) -> str:
    return path.relative_to(PACKAGE).as_posix()


def test_u2_modules_are_scanned() -> None:
    names = {rel(p) for p in package_files()}
    assert {"mcp/clients.py", "main.py", "transcript.py", "events.py"} <= names


@pytest.mark.parametrize("path", package_files(), ids=rel)
def test_b2_b6_b8_hold(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    assert check_b2(source, rel(path)) == []
    assert check_b6(source, rel(path)) == []
    assert check_b8(source, rel(path)) == []


def test_b2_control() -> None:
    assert check_b2("import fastmcp\n", "scoring.py") != []
    assert check_b2("from fastmcp import Client\n", "mcp/clients.py") == []
    assert check_b2("import openai\n", "agent/loop.py") != []


def test_b6_control() -> None:
    assert check_b6("x = EventBus([], c, [])\n", "scoring.py") != []
    assert check_b6("x = EventBus([], c, [])\n", "main.py") == []


def test_b8_control_cannot_be_fooled_by_a_comment() -> None:
    """Review finding: the old text check passed this; the syntax-tree check must not."""
    sneaky = "import os\n# O_APPEND\nopen(p, 'w')\n"
    assert check_b8(sneaky, "transcript.py") != []


@pytest.mark.parametrize(
    "snippet",
    [
        "p.write_text('x')\n",
        "p.unlink()\n",
        "import os\nos.remove(p)\n",
        "import os\nos.rename(a, b)\n",
        "import shutil\nshutil.rmtree(d)\n",
        "import os\nos.fdopen(fd, 'w')\n",
    ],
)
def test_b8_control_catches_deletes_and_rewrites(snippet: str) -> None:
    assert check_b8(snippet, "transcript.py") != []


def test_b8_allows_str_and_dataclass_replace() -> None:
    assert check_b8("x = text.replace('a', 'b')\ny = replace(obj, a=1)\n", "events.py") == []


def test_b8_control() -> None:
    assert check_b8("open('x', 'w')\n", "scoring.py") != []
    assert check_b8("import os\nos.open(p, os.O_WRONLY | os.O_TRUNC)\n", "transcript.py") != []
    assert check_b8("import os\nos.open(p, os.O_APPEND)\n", "transcript.py") == []
