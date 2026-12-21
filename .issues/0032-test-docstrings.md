---
id: 32
title: Describe every test file and test
status: done
labels: [test, docs]
created: 2026-12-21
---

## Summary

Most tests say what they check only through their names. Of the 33 test files,
11 have a module docstring; of the 650 test functions (1414 tests with the
parametrized cases), one has a docstring. A reader has to work out from the
code what each test sets up, what it expects and why it exists.

## Proposal

- Every test file starts with a module docstring: what part of recslot it
  tests, and any shared setup, fakes or fixtures it uses.
- Every test function has a docstring with:
  - **Checks**: what is tested and under which conditions.
  - **Expected**: the result the test asserts.
  - **Notes** (when there are any): why the case matters, the issue or bug it
    guards (for example issue 31), platform limits, timing, or a marker such as
    `e2e`.
- Docstrings are in English, like the code.
- Parametrized tests describe the cases in the docstring, or with `ids`.

Example:

```python
def test_write_while_another_thread_reads(self, store: StateStore) -> None:
    """Write the state file 300 times while another thread keeps reading it.

    Checks: StateStore.write when a reader holds state.json open.
    Expected: no PermissionError; the last state (recording) is read back.
    Notes: Windows only fails here; this is the race behind issue 31.
    """
```

## Tasks

- [x] Agree on the docstring format (the example above)
- [x] Module docstrings for the 22 files without one
- [x] Docstrings for all test functions
- [x] Keep it so: enable ruff's pydocstyle rules for the tests (D100, D103,
      and D102 for test methods), or a check in `scripts/`
- [x] Mention the format in the developer docs (en/ja)

## Resolution

The 34 test files and `conftest.py` have a module docstring, and every test has a
docstring with Checks, Expected and, where there is something to add, Notes.
The first line of each test docstring is `Checks:`, so the summary line of the
example is not used. Only docstrings were added: the code of the tests is the
same.

`scripts/check_test_docstrings.py` keeps it so. It runs as a prek hook and in
CI (`prek run --all-files`), and stops a test file without a module docstring
and a test without Checks or Expected. It was chosen over ruff's pydocstyle
rules, which can check that a docstring is there but not what it says.

The developer docs (en/ja) describe the format under "Tests".
