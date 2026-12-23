"""Keeping the computer awake. On a Mac the real tool runs for a moment."""

import subprocess
import sys

import pytest

from recslot import power
from recslot.power import prevent_sleep


@pytest.mark.skipif(sys.platform != "darwin", reason="asks macOS")
def test_a_mac_stays_awake() -> None:
    """Checks: what macOS says about a program that keeps the Mac and the display awake, inside
        the block and after it.
    Expected: caffeinate holds both inside; its process is gone afterwards.
    """

    def held(pid: int) -> set[str]:
        command = ["/usr/bin/pmset", "-g", "assertions"]
        listed = subprocess.run(command, capture_output=True, text=True, timeout=10).stdout
        lines = [line for line in listed.splitlines() if f"pid {pid}(caffeinate)" in line]
        kinds = ("PreventUserIdleDisplaySleep", "PreventUserIdleSystemSleep")
        return {kind for kind in kinds if any(kind in line for line in lines)}

    started: list[subprocess.Popen[bytes]] = []
    popen = subprocess.Popen

    class Noted(popen):  # type: ignore[misc, valid-type]
        def __init__(self, *args: object, **kwargs: object) -> None:
            super().__init__(*args, **kwargs)
            started.append(self)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(power.subprocess, "Popen", Noted)
        with prevent_sleep():
            process = started[0]
            patch.undo()
            for _ in range(50):
                if len(held(process.pid)) == 2:
                    break
            assert len(held(process.pid)) == 2
    assert process.returncode is not None and held(process.pid) == set()


@pytest.mark.skipif(sys.platform != "darwin", reason="for macOS only")
def test_without_the_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: a Mac on which caffeinate cannot be started.
    Expected: the block runs all the same.
    """
    monkeypatch.setattr(power, "CAFFEINATE", "/nonexistent/caffeinate")
    ran = False
    with prevent_sleep():
        ran = True
    assert ran
