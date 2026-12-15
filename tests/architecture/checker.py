"""Source checks for architecture rules B1 and B9, read with ``ast`` (NFR design Q4).

Each function returns a list of violations (empty means clean), so a test can
run it on the real package and, as a control, on a planted bad snippet.
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterator
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "itops_console"

# B1: baseline/ imports only the standard library, pydantic, pyyaml and itself,
# and never does I/O, reads the clock or touches the network.
B1_ALLOWED_THIRD_PARTY = {"pydantic", "yaml", "itops_console"}
B1_FORBIDDEN_STDLIB = {
    "asyncio",
    "http",
    "io",
    "os",
    "pathlib",
    "random",
    "secrets",
    "shutil",
    "socket",
    "subprocess",
    "threading",
    "time",
    "urllib",
}
B1_FORBIDDEN_CALLS = {"open", "now", "utcnow", "today", "time", "input", "print"}

# B9: no unsafe deserialization, synchronous HTTP or prohibited frameworks anywhere.
B9_FORBIDDEN_MODULES = {
    "pickle",
    "shelve",
    "requests",
    "langchain",
    "langchain_core",
    "langchain_openai",
    "langgraph",
    "llama_index",
    "crewai",
    "autogen",
    "anthropic",
    "google",
    "streamlit",
    "gradio",
    "chainlit",
    "flask",
    "django",
    "paramiko",
    "asyncssh",
    "fabric",
    "sqlalchemy",
    "jwt",
    "jose",
}
B9_FORBIDDEN_YAML = {"load", "unsafe_load", "full_load", "load_all", "unsafe_load_all"}


def _imported_roots(tree: ast.AST) -> Iterator[tuple[int, str]]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.lineno, node.module.split(".")[0]


def _called_names(tree: ast.AST) -> Iterator[tuple[int, str, str | None]]:
    """(line, function name, owner name when called as owner.name(...))."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name):
                yield node.lineno, fn.id, None
            elif isinstance(fn, ast.Attribute):
                owner = fn.value.id if isinstance(fn.value, ast.Name) else None
                yield node.lineno, fn.attr, owner


def check_b1(source: str, name: str = "<source>") -> list[str]:
    """Violations of B1 in one baseline module's source."""
    tree = ast.parse(source)
    problems = []
    for line, root in _imported_roots(tree):
        if root == "__future__":
            continue
        if root in B1_FORBIDDEN_STDLIB:
            problems.append(f"{name}:{line}: B1 forbids importing {root}")
        elif root not in sys.stdlib_module_names and root not in B1_ALLOWED_THIRD_PARTY:
            problems.append(f"{name}:{line}: B1 forbids third-party import {root}")
    for line, fn, _owner in _called_names(tree):
        if fn in B1_FORBIDDEN_CALLS:
            problems.append(f"{name}:{line}: B1 forbids calling {fn}()")
    return problems


def check_b9(source: str, name: str = "<source>") -> list[str]:
    """Violations of B9 in any module's source."""
    tree = ast.parse(source)
    problems = [
        f"{name}:{line}: B9 forbids importing {root}"
        for line, root in _imported_roots(tree)
        if root in B9_FORBIDDEN_MODULES
    ]
    problems += [
        f"{name}:{line}: B9 forbids yaml.{fn}(); use yaml.safe_load"
        for line, fn, owner in _called_names(tree)
        if owner == "yaml" and fn in B9_FORBIDDEN_YAML
    ]
    return problems


def package_files(subdir: str = "") -> list[Path]:
    """Every Python file in the package, or in one subdirectory of it."""
    root = PACKAGE / subdir if subdir else PACKAGE
    return sorted(root.rglob("*.py"))
