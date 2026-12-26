"""The helper process that records on a Mac: the talk between both sides, with a made up screen."""

import io
import pickle
import sys
from pathlib import Path

import pytest

from recslot.captureerror import CaptureError
from recslot.sckhelper import Helper, HelperScreen, serve
from tests.test_sckrecord import BROWSER, FakeScreen

# A helper in a real process, whose screen is made up. "hang" never answers.
PROGRAM = """
import sys, time
from recslot.sckhelper import serve
from tests.test_sckrecord import FakeScreen
if sys.argv[1] == "hang":
    time.sleep(60)
serve(FakeScreen(), sys.stdin.buffer, sys.stdout.buffer, 20.0)
"""


def helper(kind: str = "good") -> Helper:
    return Helper([sys.executable, "-c", PROGRAM, kind])


def talk(screen: FakeScreen, *requests: tuple[object, ...]) -> list[tuple[object, ...]]:
    sent, got = io.BytesIO(b"".join(pickle.dumps(r) for r in requests)), io.BytesIO()
    serve(screen, sent, got, 5.0)
    got.seek(0)
    answers = []
    while got.tell() < len(got.getvalue()):
        answers.append(pickle.load(got))
    return answers


class TestServe:
    def test_a_recording(self, tmp_path: Path) -> None:
        """Checks: start, a look whether it is over, and stop.
        Expected: each is answered; the helper stops the recording once and is done.
        """
        screen = FakeScreen()
        path = tmp_path / "a.mp4"
        answers = talk(screen, ("start", BROWSER, path, True), ("ended",), ("stop",))
        assert answers == [(True, None), (True, False), (True, (True, None))]
        assert screen.stream is not None and screen.stream.stops == 1

    def test_recslot_is_killed(self, tmp_path: Path) -> None:
        """Checks: the pipe closes while recording.
        Expected: the recording is stopped, so that its file is complete.
        """
        screen = FakeScreen()
        talk(screen, ("start", BROWSER, tmp_path / "a.mp4", True))
        assert screen.stream is not None and screen.stream.stops == 1

    def test_an_error_comes_back(self, tmp_path: Path) -> None:
        """Checks: macOS refuses to start.
        Expected: the same error, with its key, on recslot's side.
        """
        screen = FakeScreen()
        screen.refuse = "no_permission"
        assert talk(screen, ("start", BROWSER, tmp_path / "a", True)) == [
            (False, "no_permission", {})
        ]


class TestHelperScreen:
    def test_through_a_real_process(self, tmp_path: Path) -> None:
        """Checks: a picture and a recording through a process.
        Expected: the picture arrives, the file is written by the process, which then ends.
        """
        made: list[Helper] = []

        def make() -> Helper:
            made.append(helper())
            return made[-1]

        screen = HelperScreen(FakeScreen(), make)
        assert not screen.picture(BROWSER).is_black()
        stream = screen.open(BROWSER, tmp_path / "a.mp4", True)
        stream.start()
        assert not stream.ended()
        assert stream.stop() and stream.problem() is None
        assert (tmp_path / "a.mp4").read_bytes() == b"video"
        assert len(made) == 1 and not made[0].alive()

    def test_a_helper_that_hangs(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: the first helper never answers and the second does; then none does.
        Expected: it is replaced by another one; after two there is an error, and none is left.
        """
        made: list[Helper] = []
        kinds = iter(["hang", "good", "hang", "hang"])

        def make() -> Helper:
            kind = next(kinds)
            one = helper(kind)
            if kind == "hang":  # only this one is not waited for
                ask = one.ask
                monkeypatch.setattr(one, "ask", lambda limit, *request: ask(0.2, *request))
            made.append(one)
            return one

        HelperScreen(FakeScreen(), make).picture(BROWSER)
        assert not made[0].alive()
        made[1].close()
        with pytest.raises(CaptureError) as info:
            HelperScreen(FakeScreen(), make).picture(BROWSER)
        assert info.value.key == "no_answer"
        assert len(made) == 4 and not any(one.alive() for one in made)

    def test_the_helper_dies_while_recording(self, tmp_path: Path) -> None:
        """Checks: the process is gone in the middle of a recording.
        Expected: the recording counts as over, with a problem, and stopping does not hang.
        """
        made: list[Helper] = []

        def make() -> Helper:
            made.append(helper())
            return made[-1]

        stream = HelperScreen(FakeScreen(), make).open(BROWSER, tmp_path / "a.mp4", True)
        stream.start()
        made[0].close()
        assert stream.ended() and stream.problem()
        assert not stream.stop()
