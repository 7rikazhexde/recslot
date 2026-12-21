"""Make every test say what it checks and what it expects.

Run by prek on every commit and in CI. Each test file starts with a docstring that says what
part of recslot it tests. Each test function has a docstring with these fields:

    Checks: what is tested, and under which conditions.
    Expected: the result the test asserts.
    Notes: why the case matters, the issue it guards, platform or timing limits (optional).

A finding names the file, the line and the test.
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_FIELDS = ("Checks:", "Expected:")


def files_to_check(root: Path) -> list[Path]:
    tests = root / "tests"
    return sorted([*tests.rglob("test_*.py"), *tests.rglob("conftest.py")])


def _tests_in(body: Sequence[ast.stmt]) -> Iterator[ast.FunctionDef | ast.AsyncFunctionDef]:
    for node in body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith(
            "test"
        ):
            yield node
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            yield from _tests_in(node.body)


def problems(path: Path, name: str) -> Iterator[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=name)
    if not ast.get_docstring(tree):
        yield f"{name}:1: the file has no docstring that says what it tests"
    if path.name == "conftest.py":
        return
    for node in _tests_in(tree.body):
        doc = ast.get_docstring(node) or ""
        lines = [line.strip() for line in doc.splitlines()]
        missing = [f for f in REQUIRED_FIELDS if not any(x.startswith(f) for x in lines)]
        if missing:
            fields = " or ".join(missing)
            yield f"{name}:{node.lineno}: {node.name} has no {fields} in its docstring"


def main(argv: Sequence[str] | None = None) -> int:
    del argv  # prek passes file names; every test file is checked anyway
    found = [
        problem
        for path in files_to_check(ROOT)
        for problem in problems(path, path.relative_to(ROOT).as_posix())
    ]
    for line in found:
        print(line)
    if found:
        print(f"{len(found)} test docstring problem(s). See scripts/check_test_docstrings.py.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
