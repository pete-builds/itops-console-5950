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


# B2: inside itops_console, only mcp/clients.py imports fastmcp (llm.py alone will import openai).
B2_OWNERS = {"fastmcp": "mcp/clients.py", "openai": "llm.py"}

# B6: only main.py constructs the shared components.
B6_SHARED = {
    "EventBus",
    "ReadClient",
    "ScoringService",
    "TranscriptWriter",
    "DemoEngine",
    "create_server",
    "LlmClient",
    "AgentLoop",
    "ToolRegistry",
}

# B8: only transcript.py opens transcript files (logs.py opens the log file); append only.
B8_OPENERS = {"transcript.py", "logs.py"}


def check_b2(source: str, relpath: str) -> list[str]:
    """Violations of B2 for one module, given its path relative to itops_console/."""
    tree = ast.parse(source)
    return [
        f"{relpath}:{line}: B2 allows importing {root} only in {owner}"
        for line, root in _imported_roots(tree)
        for lib, owner in B2_OWNERS.items()
        if root == lib and relpath != owner
    ]


def check_b6(source: str, relpath: str) -> list[str]:
    """Violations of B6: a shared component constructed outside main.py."""
    if relpath == "main.py":
        return []
    tree = ast.parse(source)
    return [
        f"{relpath}:{line}: B6 allows constructing {fn} only in main.py"
        for line, fn, _owner in _called_names(tree)
        if fn in B6_SHARED
    ]


B8_DELETERS = {"unlink", "rmtree", "write_text", "write_bytes", "truncate"}
B8_OS_DELETERS = {"remove", "rename", "replace", "unlink", "truncate"}


def _names_in(node: ast.AST) -> set[str]:
    out = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name):
            out.add(sub.id)
        elif isinstance(sub, ast.Attribute):
            out.add(sub.attr)
    return out


def _mode(call: ast.Call, position: int) -> str | None:
    node: ast.expr | None = call.args[position] if len(call.args) > position else None
    for kw in call.keywords:
        if kw.arg == "mode":
            node = kw.value
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def check_b8(source: str, relpath: str) -> list[str]:
    """Violations of B8, read from the syntax tree (comments cannot satisfy it).

    Files may be opened only in transcript.py and logs.py; transcript files only
    for appending (os.open with O_APPEND and never O_TRUNC, fdopen/open mode "a");
    nothing in the package may delete, rename or rewrite a file.
    """
    tree = ast.parse(source)
    name = relpath.rsplit("/", 1)[-1]
    problems = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        fname = (
            fn.id
            if isinstance(fn, ast.Name)
            else fn.attr
            if isinstance(fn, ast.Attribute)
            else None
        )
        owner = (
            fn.value.id
            if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name)
            else None
        )
        line = node.lineno
        if fname in B8_DELETERS or (owner in {"os", "shutil"} and fname in B8_OS_DELETERS):
            problems.append(f"{relpath}:{line}: B8 forbids deleting or rewriting files ({fname})")
        is_open = fname == "open" and owner in {None, "os"}
        is_fdopen = owner == "os" and fname == "fdopen"
        if not (is_open or is_fdopen):
            continue
        if name not in B8_OPENERS:
            problems.append(f"{relpath}:{line}: B8 forbids opening files here")
            continue
        if name != "transcript.py":
            continue
        if owner == "os" and fname == "open":
            flags = _names_in(node.args[1]) if len(node.args) > 1 else set()
            if "O_APPEND" not in flags or "O_TRUNC" in flags:
                problems.append(f"{relpath}:{line}: B8 requires O_APPEND and no O_TRUNC")
        elif _mode(node, 1) != "a":
            problems.append(f"{relpath}:{line}: B8 requires transcript files opened in mode 'a'")
    return problems


# B7: only chat/printer.py writes to the terminal; events.py keeps its stderr fallback (E6).
# main.py prints its banner, startup errors and goodbye through the printer.
B7_WRITERS = {"chat/printer.py", "events.py"}
_STREAMS = {"stdout", "stderr"}


def check_b7(source: str, relpath: str) -> list[str]:
    """Violations of B7: print(), sys.stdout/stderr writes or imports of them elsewhere."""
    if relpath in B7_WRITERS:
        return []
    tree = ast.parse(source)
    problems = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.ImportFrom)
            and node.module == "sys"
            and any(a.name in _STREAMS for a in node.names)
        ):
            problems.append(f"{relpath}:{node.lineno}: B7 forbids importing sys streams here")
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if isinstance(fn, ast.Name) and fn.id == "print":
            problems.append(f"{relpath}:{node.lineno}: B7 forbids print() here")
        if (
            isinstance(fn, ast.Attribute)
            and fn.attr in {"write", "writelines"}
            and isinstance(fn.value, ast.Attribute)
            and fn.value.attr in _STREAMS
        ):
            problems.append(f"{relpath}:{node.lineno}: B7 forbids writing to the terminal here")
    return problems


def check_b4(source: str, relpath: str) -> list[str]:
    """Adapted B4: nothing under agent/ imports the MCP client package or fastmcp."""
    if not relpath.startswith("agent/"):
        return []
    tree = ast.parse(source)
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names = {a.name for a in node.names}
            bad = (
                module.startswith(("itops_console.mcp", "fastmcp"))
                or (node.level > 0 and (module.startswith("mcp") or "mcp" in names))
                or (module == "itops_console" and "mcp" in names)
            )
            if bad:
                problems.append(f"{relpath}:{node.lineno}: B4 forbids agent/ importing mcp")
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith(("itops_console.mcp", "fastmcp")):
                    problems.append(f"{relpath}:{node.lineno}: B4 forbids importing {alias.name}")
    return problems
