"""The check that every test file and test says what it checks and expects.

The script is loaded from scripts/ by path. Each test writes a small test file to a temporary
folder and reads the problems found in it.
"""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "check_test_docstrings", Path(__file__).parent.parent / "scripts" / "check_test_docstrings.py"
)
assert _spec and _spec.loader
check_test_docstrings = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_test_docstrings)

GOOD_TEST = '''
def test_one() -> None:
    """Checks: one thing.
    Expected: it works.
    """
'''


def problems_in(tmp_path: Path, source: str, name: str = "test_sample.py") -> list[str]:
    path = tmp_path / name
    path.write_text(source, encoding="utf-8")
    return list(check_test_docstrings.problems(path, name))


def test_described_file_passes(tmp_path: Path) -> None:
    """Checks: a file with a docstring whose test has Checks and Expected.
    Expected: no problem is found.
    """
    assert problems_in(tmp_path, '"""Tests for one thing."""\n' + GOOD_TEST) == []


def test_file_without_docstring(tmp_path: Path) -> None:
    """Checks: a test file that does not start with a docstring.
    Expected: one problem on line 1 that names the missing file docstring.
    """
    assert problems_in(tmp_path, GOOD_TEST) == [
        "test_sample.py:1: the file has no docstring that says what it tests"
    ]


def test_missing_fields_are_named(tmp_path: Path) -> None:
    """Checks: tests with no docstring, and with a docstring that has only Checks.
    Expected: each is reported with its line and the fields it lacks.
    """
    source = '''"""Tests."""


def test_bare() -> None:
    pass


def test_half() -> None:
    """Checks: something."""
'''
    assert problems_in(tmp_path, source) == [
        "test_sample.py:4: test_bare has no Checks: or Expected: in its docstring",
        "test_sample.py:8: test_half has no Expected: in its docstring",
    ]


def test_methods_of_test_classes_are_checked(tmp_path: Path) -> None:
    """Checks: a test method inside a Test class, and a helper outside any test.
    Expected: the method is reported; the helper and the non-test method are not.
    """
    source = '''"""Tests."""


def make() -> int:
    return 1


class TestThing:
    def helper(self) -> None:
        pass

    def test_method(self) -> None:
        pass
'''
    assert problems_in(tmp_path, source) == [
        "test_sample.py:12: test_method has no Checks: or Expected: in its docstring"
    ]


def test_conftest_needs_only_a_file_docstring(tmp_path: Path) -> None:
    """Checks: conftest.py with and without a file docstring.
    Expected: only the missing file docstring is a problem; fixtures need no fields.
    """
    fixture = "def test_like_name() -> None:\n    pass\n"
    assert problems_in(tmp_path, '"""Shared fixtures."""\n' + fixture, "conftest.py") == []
    assert len(problems_in(tmp_path, fixture, "conftest.py")) == 1


def test_files_to_check_finds_tests_and_conftest(tmp_path: Path) -> None:
    """Checks: which files under tests/ are read.
    Expected: test_*.py and conftest.py are, in any subfolder; other modules are not.
    """
    for name in ("test_a.py", "conftest.py", "helpers.py", "sub/test_b.py"):
        path = tmp_path / "tests" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    names = [
        p.relative_to(tmp_path).as_posix() for p in check_test_docstrings.files_to_check(tmp_path)
    ]
    assert sorted(names) == ["tests/conftest.py", "tests/sub/test_b.py", "tests/test_a.py"]
