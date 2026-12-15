"""Architecture rules B1 and B9, each with a control proving the check can fail."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.architecture.checker import check_b1, check_b9, package_files


def test_baseline_files_exist() -> None:
    # Control for the scan itself: an empty file list would make B1 pass vacuously.
    names = {p.name for p in package_files("baseline")}
    assert {"models.py", "policy.py", "rules.py", "certification.py"} <= names


@pytest.mark.parametrize("path", package_files("baseline"), ids=lambda p: p.name)
def test_b1_baseline_is_pure(path: Path) -> None:
    assert check_b1(path.read_text(encoding="utf-8"), path.name) == []


@pytest.mark.parametrize("path", package_files(), ids=lambda p: str(p.name))
def test_b9_no_unsafe_or_prohibited_imports(path: Path) -> None:
    assert check_b9(path.read_text(encoding="utf-8"), path.name) == []


@pytest.mark.parametrize(
    "snippet",
    [
        "import socket\n",
        "from datetime import datetime\nx = datetime.now()\n",
        "with open('f') as f: pass\n",
        "import httpx\n",
        "import time\n",
        "print('hi')\n",
    ],
)
def test_b1_control_catches_planted_violation(snippet: str) -> None:
    assert check_b1(snippet) != []


@pytest.mark.parametrize(
    "snippet",
    [
        "import pickle\n",
        "import requests\n",
        "from langchain_core import x\n",
        "import yaml\nyaml.load(s)\n",
        "import yaml\nyaml.unsafe_load(s)\n",
    ],
)
def test_b9_control_catches_planted_violation(snippet: str) -> None:
    assert check_b9(snippet) != []


def test_b9_allows_safe_load() -> None:
    assert check_b9("import yaml\nyaml.safe_load(s)\n") == []
