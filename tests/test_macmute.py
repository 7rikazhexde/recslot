"""Muting a Mac while it records. Nothing is muted here: fake speakers stand in."""

import io
import os
import sys
import threading
import time

import pytest

from recslot import macmute
from recslot.macmute import Mute, guard

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="waits for a pipe as a Mac does")


class FakeSpeakers:
    def __init__(self, device: int = 7, answer: bool | None = True) -> None:
        self.device = device
        self.answer = answer
        self.calls: list[tuple[str, int]] = []
        self.looks = 0

    def current(self) -> int:
        self.looks += 1
        return self.device

    def wait_for_looks(self, count: int = 3) -> None:
        """Until the guard has looked ``count`` more times, however slow the computer is."""
        wanted, end = self.looks + count, time.monotonic() + 60
        while self.looks < wanted:
            assert time.monotonic() < end, "the guard does not look any more"
            time.sleep(0.001)

    def mute(self, device: int) -> bool | None:
        self.calls.append(("mute", device))
        return self.answer

    def restore(self, device: int) -> None:
        self.calls.append(("restore", device))


def run_guard(speakers: FakeSpeakers, plug_in: int | None = None) -> bytes:
    reading, writing = os.pipe()
    answers = io.BytesIO()
    with os.fdopen(reading, "rb") as requests:
        thread = threading.Thread(target=guard, args=(speakers, requests, answers))
        thread.start()
        try:
            speakers.wait_for_looks()
            if plug_in is not None:
                speakers.device = plug_in
                speakers.wait_for_looks()
        finally:
            os.close(writing)
            thread.join(60)
        assert not thread.is_alive()
    return answers.getvalue()


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(macmute, "LOOK_SECONDS", 0.01)


def test_the_sound_comes_back() -> None:
    """Checks: the pipe closes, as it does when recslot stops or is killed.
    Expected: muted once, although it looked many times, then restored.
    """
    speakers = FakeSpeakers()
    assert run_guard(speakers) == b"1"
    assert speakers.calls == [("mute", 7), ("restore", 7)]


def test_headphones_plugged_in_meanwhile() -> None:
    """Checks: another device plays from the middle of the recording on.
    Expected: that one is muted too, and both get their sound back.
    """
    speakers = FakeSpeakers()
    assert run_guard(speakers, plug_in=8) == b"1"
    assert speakers.calls == [("mute", 7), ("mute", 8), ("restore", 7), ("restore", 8)]


@pytest.mark.parametrize(
    ("device", "answer", "expected"), [(7, None, b"1"), (7, False, b"0"), (0, True, b"0")]
)
def test_what_it_answers(device: int, answer: bool | None, expected: bytes) -> None:
    """Checks: speakers that were silent already, that cannot be muted, and no device at all.
    Expected: fine, a problem, and a problem.
    """
    assert run_guard(FakeSpeakers(device, answer)) == expected


@pytest.mark.parametrize(
    ("code", "muted", "back"),
    [
        ("import sys; sys.stdout.write('1'); sys.stdout.flush(); sys.stdin.read()", True, True),
        ("import sys; sys.stdout.write('0'); sys.stdout.flush(); sys.stdin.read()", False, True),
        ("raise SystemExit(3)", False, False),
    ],
)
def test_the_process(code: str, muted: bool, back: bool) -> None:
    """Checks: a process that mutes, one that cannot, and one that ends with an error.
    Expected: start and stop say so, and stop leaves no process.
    """
    mute = Mute([sys.executable, "-c", code])
    assert mute.start() is muted
    assert mute.stop() is back
    assert mute.stop()  # nothing left to do


def test_a_program_that_is_missing() -> None:
    """Checks: a process that cannot be started.
    Expected: no error, only the word that nothing was muted.
    """
    assert not Mute(["/nonexistent"]).start()
