"""Recording with ffmpeg: where the sound goes in time, how a window is found again, and what the
recorder does when something is wrong. No ffmpeg runs: a small Python program stands in for it, or
the commands are only looked at.
"""

import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest

from recslot.blackpart import COLUMNS, ROWS, Cells
from recslot.captureerror import CaptureError
from recslot.crop import CropRect
from recslot.ffrecord import (
    SOUND_PART,
    VIDEO_PART,
    CaptureOptions,
    FfmpegRecorder,
    SoundTrack,
    check_tools,
)
from recslot.loopback import FRAME_BYTES, RATE
from recslot.screens import Display, Window, WindowTarget
from tests.conftest import PATIENCE, T0

PLAYER = Window(10, "demo.mp4 - Player", "player.exe", 100, 1280, 720)
NOTES = Window(20, "notes", "notes.exe", 200, 900, 600)
MAIN = Display(2, 1920, 1080, True, 7)
SIDE = Display(1, 1280, 1024, False, 8)


def sound(value: int, seconds: float) -> bytes:
    return bytes([value]) * (round(seconds * RATE) * FRAME_BYTES)


class Written:
    def __init__(self) -> None:
        self.data = b""
        self.track = SoundTrack(self._write)

    def _write(self, data: bytes) -> None:
        self.data += data

    @property
    def seconds(self) -> float:
        return len(self.data) / FRAME_BYTES / RATE

    def at(self, second: float) -> int:
        return self.data[round(second * RATE) * FRAME_BYTES]


class TestSoundTrack:
    def test_sound_before_the_recording_is_dropped(self) -> None:
        """Checks: two seconds of sound of which the first is before the first picture.
        Expected: only the second one is written.
        """
        written = Written()
        written.track.add(10.0, sound(1, 1))
        written.track.add(11.0, sound(2, 1))
        written.track.begin(11.0)
        assert written.seconds == pytest.approx(1.0)
        assert written.at(0) == 2

    def test_a_late_start_is_filled_with_silence(self) -> None:
        """Checks: the first sound half a second after the first picture.
        Expected: half a second of silence before it.
        """
        written = Written()
        written.track.begin(10.0)
        written.track.add(10.5, sound(3, 1))
        assert written.seconds == pytest.approx(1.5)
        assert (written.at(0.4), written.at(0.6)) == (0, 3)

    def test_a_gap_is_filled_and_an_overlap_is_cut(self) -> None:
        """Checks: a second of sound missing, then sound that comes 0.2 s too early.
        Expected: each second of sound ends where it belongs in time.
        """
        written = Written()
        written.track.begin(0.0)
        written.track.add(0.0, sound(1, 1))
        written.track.add(2.0, sound(2, 1))
        assert written.seconds == pytest.approx(3.0)
        written.track.add(2.8, sound(3, 1))
        assert written.seconds == pytest.approx(3.8)

    def test_small_differences_are_left_alone(self) -> None:
        """Checks: sound that comes 10 ms late.
        Expected: nothing is filled in: a click every few seconds would be worse.
        """
        written = Written()
        written.track.begin(0.0)
        written.track.add(0.0, sound(1, 1))
        written.track.add(1.01, sound(2, 1))
        assert written.seconds == pytest.approx(2.0)

    def test_ends_with_silence_up_to_the_stop(self) -> None:
        """Checks: a stop two seconds after the last sound, and sound that comes later still.
        Expected: silence up to the stop, and nothing after it.
        """
        written = Written()
        written.track.begin(0.0)
        written.track.add(0.0, sound(1, 1))
        written.track.end(3.0)
        written.track.add(3.0, sound(2, 1))
        assert written.seconds == pytest.approx(3.0)

    def test_keeps_only_the_last_seconds_until_the_start(self) -> None:
        """Checks: 30 seconds of sound before the first picture.
        Expected: at most the last 11 are kept, so waiting does not fill the memory.
        """
        written = Written()
        for second in range(30):
            written.track.add(float(second), sound(1, 1))
        written.track.begin(0.0)
        assert written.data.count(b"\1") <= 11 * RATE * FRAME_BYTES


class TestWindowTarget:
    def test_the_handle_finds_a_window_whose_title_changed(self) -> None:
        """Checks: a browser window that shows another page now.
        Expected: still the same window.
        """
        target = WindowTarget("old title", "player.exe", 10)
        assert target.find([NOTES, PLAYER]) is PLAYER

    def test_a_reused_handle_of_another_program_is_not_taken(self) -> None:
        """Checks: the handle now belongs to a window of another program.
        Expected: not found, so that no other window is recorded by mistake.
        """
        assert WindowTarget("x", "player.exe", 20).find([NOTES]) is None

    def test_a_window_opened_again_is_found_by_its_title(self) -> None:
        """Checks: the chosen window was closed and opened again, with a new handle.
        Expected: found by the program and the whole title, but not by a part of it.
        """
        assert WindowTarget("demo.mp4 - Player", "player.exe", 99).find([PLAYER]) is PLAYER
        assert WindowTarget("demo.mp4", "player.exe", 99).find([PLAYER]) is None


def recorder(tmp_path: Path, options: CaptureOptions, **kwargs: object) -> FfmpegRecorder:
    return FfmpegRecorder(
        options,
        tmp_path,
        ffmpeg="ffmpeg",
        windows=lambda: [NOTES, PLAYER],
        displays=lambda: [SIDE, MAIN],
        minimized=lambda handle: False,
        started_by=lambda: frozenset({3}),
        exists=lambda handle: True,
        **kwargs,  # type: ignore[arg-type]
    )


class TestSource:
    def test_window_and_displays(self, tmp_path: Path) -> None:
        """Checks: a window, no display given, and display 1.
        Expected: the handle of that window, of the main display, and of display 1.
        """
        wanted = [
            (CaptureOptions(WindowTarget("demo")), "gfxcapture=hwnd=10"),
            (CaptureOptions(), "gfxcapture=hmonitor=7"),
            (CaptureOptions(display=1), "gfxcapture=hmonitor=8"),
        ]
        for options, text in wanted:
            assert recorder(tmp_path, options)._source().text == text

    @pytest.mark.parametrize(
        ("options", "key"),
        [
            (CaptureOptions(WindowTarget("gone")), "window_missing"),
            (CaptureOptions(display=5), "display_missing"),
        ],
    )
    def test_missing(self, tmp_path: Path, options: CaptureOptions, key: str) -> None:
        """Checks: a window and a display that are not there.
        Expected: an error that says which.
        """
        with pytest.raises(CaptureError) as error:
            recorder(tmp_path, options)._source()
        assert error.value.key == key

    def test_which_window(self, tmp_path: Path) -> None:
        """Checks: the title in the terminal with the command (pid 3) too; then in two windows,
            one of them with this whole title.
        Expected: the player, and its program and size are kept for the log; the whole title wins.
        """
        terminal = Window(30, "recslot run --window demo", "wt.exe", 3, 800, 600)
        made = recorder(tmp_path, CaptureOptions(WindowTarget("DEMO")))
        made._windows = lambda: [terminal, NOTES, PLAYER]
        assert made._source().window is PLAYER
        assert made.chosen == f"player.exe, {PLAYER.width} x {PLAYER.height}"
        made = recorder(tmp_path, CaptureOptions(WindowTarget("notes")))
        made._windows = lambda: [Window(40, "my notes", "x.exe", 1), NOTES]
        assert made._source().window is NOTES

    def test_several_windows(self, tmp_path: Path) -> None:
        """Checks: a part of a title that two windows on the screen have.
        Expected: an error, not a guess.
        """
        made = recorder(tmp_path, CaptureOptions(WindowTarget("demo")))
        made._windows = lambda: [PLAYER, Window(40, "demo 2", "x.exe", 1)]
        with pytest.raises(CaptureError) as error:
            made._source()
        assert error.value.key == "window_ambiguous"

    def test_minimized(self, tmp_path: Path) -> None:
        """Checks: a minimized window at the start.
        Expected: an error, as no picture would come. The title is not in it, since the
            message also goes to Discord.
        """
        made = recorder(tmp_path, CaptureOptions(WindowTarget("demo")))
        made._minimized = lambda handle: True
        with pytest.raises(CaptureError) as error:
            made._source()
        assert error.value.key == "window_minimized"
        assert "demo" not in error.value.reason() + error.value.reason_en()


FAKE_FFMPEG = """
import sys, time
for line in {lines!r}:
    print(line, flush=True)
time.sleep({wait})
"""


@pytest.fixture
def fake_ffmpeg(monkeypatch: pytest.MonkeyPatch) -> object:
    """Make every ffmpeg command a Python program that prints ``lines`` and then waits."""
    import subprocess

    real = subprocess.Popen
    commands: list[list[str]] = []

    def use(lines: list[str], wait: float = 30) -> list[list[str]]:
        def popen(command: list[str], **kwargs: object) -> object:
            commands.append(command)
            code = FAKE_FFMPEG.format(lines=lines, wait=wait)
            return real([sys.executable, "-c", code], **kwargs)  # type: ignore[call-overload]

        monkeypatch.setattr("recslot.ffrecord.subprocess.Popen", popen)
        return commands

    return use


def looks(monkeypatch: pytest.MonkeyPatch, *pictures: Cells | None) -> list[object]:
    """Let these be the black cells of the next looks; the list grows with each look."""
    asked: list[object] = []
    left = list(pictures)

    def look(self: FfmpegRecorder, source: object) -> Cells | None:
        asked.append(source)
        return left.pop(0)

    monkeypatch.setattr(FfmpegRecorder, "_look", look)
    monkeypatch.setattr("recslot.ffrecord.PART_PAUSE", 0)
    monkeypatch.setattr("recslot.ffrecord.PART_INTERVAL", 0.01)
    return asked


LIGHT: Cells = ((False,) * COLUMNS,) * ROWS
# The middle half of the height is black, over the left half of the width.
PART: Cells = tuple(
    tuple(30 <= r < 75 and 20 <= c < 100 for c in range(COLUMNS)) for r in range(ROWS)
)


class TestBlackPart:
    def test_before_the_start(self, tmp_path: Path, fake_ffmpeg, monkeypatch) -> None:  # type: ignore[no-untyped-def]
        """Checks: a part that is black in every look, only in the first, and no more pictures.
        Expected: its share in percent for the first, and nothing for the others.
        """
        fake_ffmpeg(["lavfi.signalstats.YMAX=180"])
        for pictures, expected in (((PART,) * 3, 25), ((PART, LIGHT), None), ((PART, None), None)):
            asked = looks(monkeypatch, *pictures)
            made = recorder(tmp_path, CaptureOptions())
            made.check()
            assert (made.black_part, len(asked)) == (expected, len(pictures))

    def test_while_recording(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: a dark moment, then a part that stays black.
        Expected: only the second counts, and nobody looks after it.
        """
        asked = looks(monkeypatch, LIGHT, PART, LIGHT, PART, PART)
        made = recorder(tmp_path, CaptureOptions())
        made._keep_looking(made._source())
        assert made.black_part == 25 and len(asked) == 5

    def test_no_look_after_the_stop_or_while_minimized(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: the recording was stopped; and the window is minimized until the stop.
        Expected: nobody looks, and the thread ends.
        """
        asked = looks(monkeypatch)
        made = recorder(tmp_path, CaptureOptions(WindowTarget("demo")))
        source = made._source()
        made._handle = 1

        def minimized(handle: int) -> bool:
            made._over.set()
            return True

        made._minimized = minimized
        made._keep_looking(source)
        made._keep_looking(source)
        assert asked == []

    def test_a_picture_of_ffmpeg(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: _look with a program in place of ffmpeg that writes a whole picture, one and
            then does not end, half of one, and nothing for too long; with a crop region.
        Expected: the cells of the first two, None for the others; the region is cut out.
        Notes: ffmpeg does not end after the picture of a still window (seen on Windows).
        """
        real = subprocess.Popen
        commands: list[list[str]] = []
        code = ""

        def popen(command: list[str], **kwargs: object) -> object:
            commands.append(command)
            return real([sys.executable, "-c", code], **kwargs)  # type: ignore[call-overload]

        monkeypatch.setattr("recslot.ffrecord.subprocess.Popen", popen)
        options = CaptureOptions(WindowTarget("demo"), region=CropRect(640, 360, 10, 20))
        made = recorder(tmp_path, options)
        size = COLUMNS * ROWS * 4
        write = "import sys; sys.stdout.buffer.write(bytes({}))"
        code = write.format(size)
        assert made._look(made._source()) == ((True,) * COLUMNS,) * ROWS
        code = write.format(size) + "; sys.stdout.flush(); import time; time.sleep(120)"
        began = time.monotonic()
        assert made._look(made._source()) == ((True,) * COLUMNS,) * ROWS
        assert time.monotonic() - began < PATIENCE
        code = write.format(size // 2)
        assert made._look(made._source()) is None
        code = "import time; time.sleep(30)"
        monkeypatch.setattr("recslot.ffrecord.PART_TIMEOUT", 0.2)
        assert made._look(made._source()) is None
        assert "crop=640:360:10:20," in commands[0][commands[0].index("-filter_complex") + 1]


class TestCheck:
    @pytest.fixture(autouse=True)
    def no_black_part(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """No look for a black part, which has tests of its own."""
        monkeypatch.setattr(FfmpegRecorder, "_look", lambda self, source: None)

    def test_a_bright_picture_is_accepted_at_once(self, tmp_path: Path, fake_ffmpeg) -> None:  # type: ignore[no-untyped-def]
        """Checks: a black picture, then one that is not black.
        Expected: no error, long before the 3 seconds a black one takes.
        """
        fake_ffmpeg(["lavfi.signalstats.YMAX=16", "lavfi.signalstats.YMAX=180"])
        recorder(tmp_path, CaptureOptions()).check()

    def test_black_is_refused(self, tmp_path: Path, fake_ffmpeg, monkeypatch) -> None:  # type: ignore[no-untyped-def]
        """Checks: only black pictures.
        Expected: an error, and no file.
        """
        monkeypatch.setattr("recslot.ffrecord.BLACK_SECONDS", 0.3)
        fake_ffmpeg(["lavfi.signalstats.YMAX=16"])
        with pytest.raises(CaptureError) as error:
            recorder(tmp_path, CaptureOptions()).check()
        assert error.value.key == "black"
        assert list(tmp_path.iterdir()) == []

    def test_no_picture(self, tmp_path: Path, fake_ffmpeg) -> None:  # type: ignore[no-untyped-def]
        """Checks: ffmpeg ends without a picture.
        Expected: an error that says so.
        """
        fake_ffmpeg([], wait=0)
        with pytest.raises(CaptureError) as error:
            recorder(tmp_path, CaptureOptions()).check()
        assert error.value.key == "no_picture"

    def test_only_the_crop_region_is_looked_at(self, tmp_path: Path, fake_ffmpeg) -> None:  # type: ignore[no-untyped-def]
        """Checks: a crop region inside the window, and one that does not fit in it.
        Expected: the first is cut out before the look; the second is left out, so that the
            recording is still made.
        """
        commands = fake_ffmpeg(["lavfi.signalstats.YMAX=180"])
        window = WindowTarget("demo")
        for region in (CropRect(640, 360, 10, 20), CropRect(1920, 1080, 0, 0)):
            recorder(tmp_path, CaptureOptions(window, region=region)).check()
        graphs = [command[command.index("-filter_complex") + 1] for command in commands]
        assert "crop=640:360:10:20," in graphs[0]
        assert "1920" not in graphs[1]


class TestStart:
    def test_failure_leaves_no_file(self, tmp_path: Path, fake_ffmpeg) -> None:  # type: ignore[no-untyped-def]
        """Checks: ffmpeg ends before the first picture, with parts of files there.
        Expected: an error, and the parts are removed.
        """
        fake_ffmpeg([], wait=0)
        made = recorder(tmp_path, CaptureOptions(sound=False))
        stem = f"recslot {T0:%Y-%m-%d %H.%M.%S}"
        with pytest.raises(CaptureError):
            made.start(T0)
        assert made._stem == stem
        assert not (tmp_path / f"{stem}{VIDEO_PART}").exists()
        assert not (tmp_path / f"{stem}{SOUND_PART}").exists()

    def test_the_name_is_free(self, tmp_path: Path, fake_ffmpeg) -> None:  # type: ignore[no-untyped-def]
        """Checks: a recording of the same second is already there.
        Expected: another name, so nothing is overwritten.
        """
        fake_ffmpeg([], wait=0)
        now = datetime(2026, 12, 22, 21, 0, 0)
        (tmp_path / "recslot 2026-12-22 21.00.00.mp4").touch()
        made = recorder(tmp_path, CaptureOptions(sound=False))
        with pytest.raises(CaptureError):
            made.start(now)
        assert made._stem == "recslot 2026-12-22 21.00.00 (1)"


class TestJoin:
    @pytest.mark.parametrize(
        ("pictures", "last"),
        [
            ([0.0, 0.1, 1.0], 1.0),
            ([0.0, 0.1, 1.0, 5.4, 5.5], 1.0),
            ([0.0, 0.1, 1.0, 4.9995], 1.0),
            ([0.0, 5.3], 0.0),
        ],
    )
    def test_the_last_picture_is_held(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        pictures: list[float],
        last: float,
    ) -> None:
        """Checks: a still picture until the stop after 5 s, also when others came while ffmpeg
            ended or right at the stop.
        Expected: the last picture before the stop is held until 5 s, not one that came later;
            otherwise the recording would end where the picture began to stand still.
        """
        commands: list[list[str]] = []

        def run(command: list[str], timeout: float | None) -> "subprocess.CompletedProcess[str]":
            commands.append(command)
            Path(command[-1]).write_bytes(b"mp4")
            return subprocess.CompletedProcess(command, 0, "", "")

        monkeypatch.setattr("recslot.ffrecord._run", run)
        made = recorder(tmp_path, CaptureOptions(sound=False))
        made._stem = "demo"
        made._pictures.extend(pictures)
        assert made._join(5.0) == tmp_path / "demo.mp4"
        [command] = commands
        held = command[command.index("-bsf:v") + 1]
        assert f"gte(PTS*TB,{last - 0.002:.4f}),max(1,5.0000/TB-PTS)" in held
        assert command[command.index("-t") + 1] == "5.000"


class TestTools:
    def test_no_ffmpeg(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: no ffmpeg on the PC.
        Expected: an error that names the version to install.
        """
        monkeypatch.setattr("recslot.ffrecord.shutil.which", lambda name: None)
        with pytest.raises(CaptureError) as error:
            check_tools(None)
        assert "8.1" in error.value.reason()

    def test_old_ffmpeg(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: an ffmpeg without gfxcapture.
        Expected: an error that says so.
        """
        monkeypatch.setattr("recslot.ffrecord._output", lambda command: "crop scale")
        with pytest.raises(CaptureError) as error:
            check_tools("ffmpeg")
        assert error.value.key == "no_gfxcapture"
