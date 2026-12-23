"""Which programs started recslot. Only the last test looks at real processes."""

import os
import subprocess
import sys

from recslot.processes import ancestors


def test_up_to_the_first_process() -> None:
    """Checks: a terminal and a shell on a Mac; the same on Windows under Explorer; ids that go
        round in a circle; an id that is not known.
    Expected: all but the first process; all but Explorer, whose windows are folders; each once;
        that id alone.
    """
    mac = {40: (30, "python"), 30: (20, "zsh"), 20: (1, "Terminal"), 1: (0, "launchd")}
    assert ancestors(mac, 40) == {40, 30, 20}
    windows = {40: (30, "python.exe"), 30: (20, "pwsh.exe"), 20: (8, "Explorer.EXE")}
    assert ancestors(windows, 40) == {40, 30}
    assert ancestors({5: (6, "a"), 6: (5, "b")}, 5) == {5, 6}
    assert ancestors({}, 7) == {7}


def test_this_system() -> None:
    """Checks: the launchers seen from a program that this test started.
    Expected: this test is among them, and the first process of the system is not.
    """
    code = "from recslot.processes import launchers; print(*launchers())"
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    found = set(map(int, result.stdout.split()))
    assert os.getpid() in found and len(found) > 1 and not found & {0, 1}
