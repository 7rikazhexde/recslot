"""Recording on Linux: what the desktop is asked for, the commands made for ffmpeg and GStreamer,
and what the window and the commands offer. No desktop is needed: a fake one answers, and no ffmpeg
or GStreamer runs.
"""

import argparse
import asyncio
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from recslot import portal, waylandrecord, x11, x11record
from recslot.captureerror import CaptureError
from recslot.childjob import tied
from recslot.cli import build_parser, choose_window, cmd_windows, main, resolve_recorder
from recslot.config import Config, RecorderConfig, recorders, videos_folder
from recslot.crop import CropJob, Cropper, CropRect, VideoInfo
from recslot.ffrecord import CaptureOptions
from recslot.gui import session
from recslot.gui.linuxpicker import LinuxPicker
from recslot.gui.session import open_folder_command, reveal_command, start_file_manager
from recslot.i18n import set_language, t
from recslot.portal import SCREEN, WINDOW, Cast, TokenStore, on_wayland, open_cast
from recslot.screens import Display, Window, WindowTarget
from recslot.waylandrecord import Area, WaylandRecorder, filled, window_area
from recslot.x11record import X11Recorder

PLAYER = Window(10, "demo.mp4 - Player", "player", 100, 1281, 721)
MAIN = Display(1, 1920, 1080, True)
SIDE = Display(2, 1280, 1024, False)
on_linux_only = pytest.mark.skipif(sys.platform != "linux", reason="for Linux only")


class TestSystem:
    def test_which_recorder(self, linux: None) -> None:
        """Checks: the recorders of Linux.
        Expected: only ffmpeg: there is no NVIDIA App.
        """
        assert recorders() == ("ffmpeg",)

    @pytest.mark.parametrize(
        ("text", "folder"),
        [
            ('XDG_VIDEOS_DIR="$HOME/ビデオ"\n', "home/ビデオ"),
            ('XDG_VIDEOS_DIR="$HOME/"\n', "home/Videos"),
            ("", "home/Videos"),
        ],
    )
    def test_videos_folder(
        self, linux: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str, folder: str
    ) -> None:
        """Checks: the folder for videos, with a Japanese name, with none set, and with no file.
        Expected: the folder of the user; Videos in the home folder where none is set.
        """
        monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
        (tmp_path / "user-dirs.dirs").write_text(text, encoding="utf-8")
        assert videos_folder() == tmp_path / folder

    def test_on_wayland(self, linux: None, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: an X11 desktop, a Wayland one, and another system with the same variable.
        Expected: only the second is taken for Wayland.
        """
        assert not on_wayland()
        monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
        assert on_wayland()
        monkeypatch.setattr("recslot.config.on_linux", lambda: False)
        assert not on_wayland()

    @on_linux_only
    def test_a_program_ends_with_recslot(self) -> None:
        """Checks: how a program that records is started.
        Expected: the command itself is kept; before it stands the tool that ties it to recslot.
        """
        command = tied(["ffmpeg", "-version"])
        assert command[-2:] == ["ffmpeg", "-version"]
        assert len(command) == 2 or command[1:4] == ["--pdeathsig", "KILL", "--"]

    @on_linux_only
    def test_no_screen(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: the lists of X11 where no X server runs.
        Expected: nothing is listed and nothing fails.
        """
        monkeypatch.delenv("DISPLAY", raising=False)
        assert x11.list_windows() == [] and x11.list_displays() == []
        assert not x11.window_exists(1)

    def test_the_file_manager(self, linux: None, tmp_path: Path) -> None:
        """Checks: a file and a folder shown from the log.
        Expected: only the folder is opened, never the file.
        """
        video = tmp_path / "a.mp4"
        video.write_bytes(b"v")
        opened = ["xdg-open", str(tmp_path)]
        assert reveal_command(str(video)) == open_folder_command(str(tmp_path)) == opened

    @pytest.mark.parametrize(
        ("wsl", "missing", "expected"),
        [
            (True, (), ["explorer.exe"]),
            (True, ("explorer.exe",), ["explorer.exe", "xdg-open"]),
            (False, (), ["xdg-open"]),
        ],
    )
    def test_which_file_manager(
        self,
        linux: None,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        wsl: bool,
        missing: tuple[str, ...],
        expected: list[str],
    ) -> None:
        """Checks: a folder with quotes and spaces in its name in WSL, in WSL without programs of
            Windows, and on Ubuntu.
        Expected: Explorer, with the folder as its working directory only; then xdg-open, with the
            name as one argument.
        """
        folder = tmp_path / "a 'b' $(c); d"
        folder.mkdir()
        calls: list[tuple[list[str], Any]] = []

        def popen(command: list[str], cwd: str | None = None) -> None:
            calls.append((command, cwd))
            if Path(command[0]).name in missing:
                raise PermissionError

        monkeypatch.setattr(session, "_on_wsl", lambda: wsl)
        monkeypatch.setattr(session.shutil, "which", lambda name: None)
        monkeypatch.setattr(session.subprocess, "Popen", popen)
        command = open_folder_command(str(folder))
        assert command is not None
        start_file_manager(command)
        known = {"explorer.exe": (["."], str(folder)), "xdg-open": ([str(folder)], None)}
        assert [(Path(c[0]).name, c[1:], cwd) for c, cwd in calls] == [
            (name, *known[name]) for name in expected
        ]

    @pytest.mark.parametrize(("wsl", "word"), [(True, "wsl.conf"), (False, "xdg-utils")])
    def test_no_file_manager(
        self, linux: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, wsl: bool, word: str
    ) -> None:
        """Checks: opening a folder where neither Explorer nor xdg-open can be started.
        Expected: the error says what to change in WSL, and what to install on Ubuntu.
        Notes: seen on Ubuntu 26.04 in WSL, which has no xdg-open.
        """

        def popen(command: list[str], cwd: str | None = None) -> None:
            raise FileNotFoundError(command[0])

        monkeypatch.setattr(session, "_on_wsl", lambda: wsl)
        monkeypatch.setattr(session.subprocess, "Popen", popen)
        with pytest.raises(OSError, match=word):
            start_file_manager(["xdg-open", str(tmp_path)])

    def test_crop_without_a_gpu(self, linux: None, tmp_path: Path) -> None:
        """Checks: a crop where the GPU does not work.
        Expected: the CPU then does everything, without NVENC.
        """
        commands: list[list[str]] = []

        def run(command: Any) -> int:
            commands.append(list(command))
            return 0 if "libx264" in command else 1

        info = VideoInfo("h264", 1920, 1080, 5.0)
        cropper = Cropper(
            ffmpeg="ffmpeg", runner=run, echo=lambda text: None, prober=lambda path: info
        )
        job = CropJob(tmp_path / "a.mp4", tmp_path / "b.mp4", CropRect(640, 360, 0, 0))
        assert cropper.run(job)
        assert len(commands) == 2 and "h264_nvenc" not in commands[1]


class FakeBus:
    """The desktop: it notes what it is asked, and the user chooses at once."""

    token = "next-token"

    def __init__(self) -> None:
        self.asked: dict[str, dict[str, Any]] = {}
        self.over = False

    def number(self, name: str) -> int:
        return {"version": 5, "AvailableSourceTypes": 3, "AvailableCursorModes": 7}[name]

    def ask(
        self,
        method: str,
        signature: str,
        make: Callable[[dict[str, Any]], tuple[object, ...]],
        options: dict[str, Any],
        timeout: float = 0,
    ) -> dict[str, Any]:
        self.asked[method] = options
        if method == "CreateSession":
            return {"session_handle": "/session"}
        streams = [(42, {})]
        return {"streams": streams, "restore_token": self.token} if method == "Start" else {}

    def close(self, session: str = "") -> None:
        self.over = True


class TestPortal:
    def test_choose_a_screen_again(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: a screen asked for with the token of the last time.
        Expected: the token is handed over, the next one comes back, and neither is shown when
            the result is printed, as it opens the screen without asking.
        """
        bus = FakeBus()
        monkeypatch.setattr(portal, "_Bus", lambda: bus)
        cast = open_cast(SCREEN, "old-token")
        assert bus.asked["SelectSources"]["restore_token"] == ("s", "old-token")
        assert (cast.node, cast.kind, cast.token) == (42, SCREEN, "next-token")
        assert "token" not in repr(cast)

    def test_nothing_chosen(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: a dialog that the user closes, and a desktop that offers screens only.
        Expected: an error that says so; the connection is closed.
        """

        class Refusing(FakeBus):
            def ask(self, method: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
                if method == "Start":
                    raise CaptureError("not_chosen")
                return super().ask(method, *args, **kwargs)

        class ScreensOnly(FakeBus):
            def number(self, name: str) -> int:
                return SCREEN

        for bus, key in ((Refusing(), "not_chosen"), (ScreensOnly(), "cast_kind")):
            monkeypatch.setattr(portal, "_Bus", lambda bus=bus: bus)
            with pytest.raises(CaptureError) as info:
                open_cast(WINDOW)
            assert info.value.key == key and bus.over

    def test_token_store(self, tmp_path: Path) -> None:
        """Checks: a token written, read, replaced and forgotten.
        Expected: the last one is read; the file is for the user only; nothing is left over.
        """
        store = TokenStore(tmp_path / "state")
        assert store.read() == ""
        store.write("one")
        store.write("two")
        assert store.read() == "two"
        files = list((tmp_path / "state").iterdir())
        assert len(files) == 1
        if os.name == "posix":
            assert files[0].stat().st_mode & 0o777 == 0o600
        store.forget()
        assert store.read() == "" and not files[0].exists()

    def test_no_desktop(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: keeping the PC awake where no desktop answers.
        Expected: the block runs all the same.
        """

        def none() -> None:
            raise CaptureError("no_portal", error="x")

        monkeypatch.setattr(portal, "_Bus", none)
        ran = False
        with portal.awake():
            ran = True
        assert ran


class FakeWhole:
    def __init__(self, handle: int) -> None:
        self.handle = handle
        self.open = True

    def close(self) -> None:
        self.open = False


class TestX11:
    def recorder(self, tmp_path: Path, options: CaptureOptions) -> X11Recorder:
        return X11Recorder(
            options,
            tmp_path,
            windows=lambda: [PLAYER],
            displays=lambda: [MAIN, SIDE],
            minimized=lambda handle: False,
            started_by=frozenset,
            place=lambda number: {1: (0, 0), 2: (1920, 56)}[number],
        )

    def test_display(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: the second display, without a GPU.
        Expected: ffmpeg takes that part of the screen, and the CPU encodes 30 pictures a second.
        """
        monkeypatch.setenv("DISPLAY", ":1")
        recorder = self.recorder(tmp_path, CaptureOptions(display=2))
        args = recorder._record_args(recorder._source())
        assert args[args.index("-i") + 1] == ":1+1920,56"
        assert args[args.index("-video_size") + 1] == "1280x1024"
        assert args[args.index("-framerate") + 1] == "30" and "libx264" in args

    def test_window(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: a window of an odd size.
        Expected: ffmpeg takes the window itself and makes the size even; the window is kept
            whole behind others until the recorder is released.
        """
        kept: list[FakeWhole] = []
        monkeypatch.setattr(
            x11record.x11, "WholeWindow", lambda handle: kept.append(FakeWhole(handle)) or kept[-1]
        )
        recorder = self.recorder(tmp_path, CaptureOptions(WindowTarget("demo.mp4 - Player")))
        args = recorder._record_args(recorder._source())
        assert args[args.index("-window_id") + 1] == "10"
        assert "crop=trunc(iw/2)*2" in args[args.index("-filter_complex") + 1]
        assert kept[0].handle == 10 and kept[0].open
        recorder.release()
        assert not kept[0].open

    def test_tools(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: no ffmpeg; one that can encode nothing; one with NVENC; one without.
        Expected: an error for the first two; the GPU only where it works.
        """
        monkeypatch.setattr(x11record.shutil, "which", lambda name: None)
        with pytest.raises(CaptureError) as info:
            x11record.find_encoder(None)
        assert info.value.key == "no_ffmpeg"
        works: set[str] = set()
        monkeypatch.setattr(x11record, "can_encode", lambda ffmpeg, name: name in works)
        with pytest.raises(CaptureError) as info:
            x11record.find_encoder("ffmpeg")
        assert info.value.key == "no_encoder"
        works.add("libx264")
        assert x11record.find_encoder("ffmpeg") == ("ffmpeg", False)
        works.add("h264_nvenc")
        assert x11record.find_encoder("ffmpeg") == ("ffmpeg", True)


class FakeCast:
    def __init__(self, kind: int, token: str) -> None:
        self.kind = kind
        self.token = token
        self.node = 42
        self.ended = False
        self.open = True

    def closed(self) -> bool:
        return self.ended

    def close(self) -> None:
        self.open = False


class Desktop:
    def __init__(self) -> None:
        self.asked: list[tuple[int, str]] = []
        self.casts: list[FakeCast] = []

    def choose(self, kind: int, token: str) -> Cast:
        self.asked.append((kind, token))
        self.casts.append(FakeCast(kind, f"token{len(self.asked)}"))
        return self.casts[-1]  # type: ignore[return-value]


class TestWayland:
    def recorder(self, tmp_path: Path, desktop: Desktop, window: bool = False) -> WaylandRecorder:
        options = CaptureOptions(window=WindowTarget("") if window else None)
        return WaylandRecorder(
            options, tmp_path, choose=desktop.choose, tokens=TokenStore(tmp_path / "state")
        )

    def test_the_screen_is_chosen_once(self, tmp_path: Path) -> None:
        """Checks: two reservations for a screen, and a choice that the desktop ends meanwhile.
        Expected: each uses the token of the one before; the choice is given back at the end.
        """
        desktop = Desktop()
        recorder = self.recorder(tmp_path, desktop)
        recorder._open_cast()
        recorder._open_cast()
        assert desktop.asked == [(SCREEN, "")]
        desktop.casts[0].ended = True
        recorder._open_cast()
        assert desktop.asked[1:] == [(SCREEN, "token1")]
        recorder.release()
        assert not any(cast.open for cast in desktop.casts)
        self.recorder(tmp_path, desktop)._open_cast()
        assert desktop.asked[2:] == [(SCREEN, "token2")]

    def test_a_used_token_is_not_kept(self, tmp_path: Path) -> None:
        """Checks: a kept screen that the desktop does not open again, with nothing chosen instead.
        Expected: an error; the token, which works once, is gone.
        """
        desktop = Desktop()
        self.recorder(tmp_path, desktop)._open_cast()

        def refuse(kind: int, token: str) -> Cast:
            raise CaptureError("not_chosen")

        desktop.choose = refuse  # type: ignore[method-assign]
        with pytest.raises(CaptureError):
            self.recorder(tmp_path, desktop)._open_cast()
        assert TokenStore(tmp_path / "state").read() == ""

    def test_a_window_is_chosen_each_time(self, tmp_path: Path) -> None:
        """Checks: two reservations for a window.
        Expected: the dialog comes both times, and no token is kept.
        """
        desktop = Desktop()
        for _ in range(2):
            recorder = self.recorder(tmp_path, desktop, window=True)
            recorder._open_cast()
            recorder.release()
        assert desktop.asked == [(WINDOW, "")] * 2
        assert TokenStore(tmp_path / "state").read() == ""

    def test_the_window_in_a_larger_picture(self) -> None:
        """Checks: a picture as GNOME sends it for a window: the rest is transparent.
        Expected: the place of the window; None for a picture with nothing in it.
        """
        width, height = 8, 6
        data = bytearray(width * height * 4)
        for row in range(1, 4):
            for column in range(2, 7):
                data[(row * width + column) * 4 + 3] = 255
        assert filled(bytes(data), width, height) == Area(2, 1, 5, 3, 8, 6)
        assert filled(bytes(len(data)), width, height) is None

    def test_the_shadow_of_a_window(self) -> None:
        """Checks: a window with a half-transparent shadow around it, and one that is itself half
            transparent but for a small part.
        Expected: the window without the shadow; all of the second one.
        """
        width, height = 1000, 600

        def picture(window: int, solid: tuple[int, int, int, int]) -> bytes:
            rows = []
            for y in range(height):
                line = bytearray(width)
                if 90 <= y < 510:
                    line[90:910] = bytes([40]) * 820
                if 100 <= y < 500:
                    line[100:900] = bytes([window]) * 800
                left, top, right, bottom = solid
                if top <= y < bottom:
                    line[left:right] = b"\xff" * (right - left)
                rows.append(b"".join(bytes((9, 9, 9, a)) for a in line))
            return b"".join(rows)

        shadowed = picture(255, (100, 100, 900, 500))
        assert window_area(shadowed, width, height) == Area(100, 100, 800, 400, width, height)
        terminal = picture(200, (100, 100, 900, 130))
        assert window_area(terminal, width, height) == Area(90, 90, 820, 420, width, height)

    def test_the_desktop_ends_it(self, tmp_path: Path) -> None:
        """Checks: a recording whose window is closed: the desktop ends the sharing, while GStreamer
            repeats the last picture.
        Expected: ended.
        """
        recorder = self.recorder(tmp_path, Desktop(), window=True)

        class Running:
            def poll(self) -> None: ...

        class Shared:
            over = False

            def closed(self) -> bool:
                return self.over

        shared = Shared()
        recorder._video, recorder._cast = Running(), shared
        assert not recorder.ended()
        shared.over = True
        assert recorder.ended()

    @pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs named pipes")
    def test_the_rest_is_cut_off(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: the command for GStreamer for a window of 5 x 3 in a picture of 8 x 6.
        Expected: what is around the window goes, down to an even size; the pipe is for the user
            only and goes at the end.
        """
        recorder = self.recorder(tmp_path, Desktop(), window=True)
        recorder._area = Area(2, 1, 5, 3, 8, 6)
        made: list[tuple[str, ...]] = []

        class Sender:
            def send_signal(self, number: int) -> None: ...
            def wait(self, timeout: float) -> None: ...

        def gstreamer(cast: object, *pipeline: str) -> Sender:
            made.append(pipeline)
            return Sender()

        monkeypatch.setattr(recorder, "_gstreamer", gstreamer)
        source = waylandrecord._Source("", 5, 3)
        pipe = Path(recorder._send_pictures(source))
        assert {"left=2", "top=1", "right=2", "bottom=3"} <= set(made[0])
        # 4 dots wide, but a line ends at a multiple of 8.
        assert "right=-4" in made[0]
        assert recorder._picture_args(source, None)[1].startswith("[0:v]crop=4:2:0:0,")
        assert pipe.stat().st_mode & 0o777 == 0o600
        assert pipe.parent.stat().st_mode & 0o777 == 0o700
        recorder.release()
        assert not pipe.parent.exists()

    def test_no_gstreamer(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: a PC without GStreamer.
        Expected: an error that names the packages, before the dialog comes.
        """
        monkeypatch.setattr(waylandrecord, "find_encoder", lambda ffmpeg: ("ffmpeg", False))
        monkeypatch.setattr(waylandrecord.shutil, "which", lambda name: None)
        desktop = Desktop()
        with pytest.raises(CaptureError) as info:
            self.recorder(tmp_path, desktop).prepare()
        assert "gstreamer1.0-pipewire" in info.value.reason() and not desktop.asked


def arguments(*words: str) -> argparse.Namespace:
    return build_parser().parse_args(["run", "--now", "--duration", "1m", *words])


class TestCommands:
    @pytest.mark.parametrize("language", ["en", "ja"])
    def test_help(self, linux: None, capsys: pytest.CaptureFixture[str], language: str) -> None:
        """Checks: the help of recslot, run and stop on Linux, in both languages.
        Expected: nothing about NVIDIA App, hotkeys, Windows or a Mac.
        """
        for command in ("", "run", "stop"):
            with pytest.raises(SystemExit):
                main(["--lang", language, *command.split(), "--help"])
        text = capsys.readouterr().out
        for word in ("NVIDIA App", "APPDATA", "Windows", "otkey", "ホットキー", "--mute", "Mac"):
            assert word not in text, word
        assert "--choose-screen" in text

    def test_wayland_has_no_titles(self, wayland: None) -> None:
        """Checks: a title, a display number and a window without a title on Wayland.
        Expected: the first two are refused, as no program knows them there; the third is left to
            the dialog of the desktop, without a list.
        """
        for words in (["--window", "demo"], ["--display", "2"]):
            with pytest.raises(ValueError, match="Wayland"):
                resolve_recorder(arguments(*words), Config())
        args = arguments("--window")
        assert resolve_recorder(args, Config()) == "ffmpeg"
        assert choose_window(args, look=lambda: pytest.fail("there is no list"))
        assert args.window_target == WindowTarget("")

    def test_choose_screen(self, linux: None, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: --choose-screen on X11 and on Wayland.
        Expected: refused where there is no dialog.
        """
        with pytest.raises(ValueError, match="Wayland"):
            resolve_recorder(arguments("--choose-screen"), Config())
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        assert resolve_recorder(arguments("--choose-screen"), Config()) == "ffmpeg"

    def test_windows_on_x11(
        self, linux: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Checks: the list of windows and displays on X11.
        Expected: both, as X11 tells them.
        """
        monkeypatch.setattr("recslot.x11.list_windows", lambda: [PLAYER])
        monkeypatch.setattr("recslot.x11.list_displays", lambda: [MAIN, SIDE])
        assert cmd_windows() == 0
        out = capsys.readouterr().out
        assert "demo.mp4 - Player" in out and "1920x1080" in out and "1280x1024" in out

    def test_words(self, linux: None) -> None:
        """Checks: messages with words of their own for Linux.
        Expected: they say how Ubuntu installs ffmpeg; the sound of a window is that of the PC.
        """
        set_language("en")
        assert "apt install" in t("error.capture.no_ffmpeg")
        assert t("recorder.sound.window") == "sound of the PC"


class TestPanel:
    def panel(self, tokens: TokenStore, **lists: Any) -> Any:
        view = pytest.importorskip("recslot.gui.recorder_view")
        return view.RecorderPanel(
            RecorderConfig("ffmpeg"),
            selector_width=244,
            on_event=lambda text: None,
            on_change=lambda: None,
            on_pick_folder=lambda e: None,
            tokens=tokens,
            **lists,
        )

    def test_wayland(self, wayland: None, tmp_path: Path) -> None:
        """Checks: the form on Wayland: a screen, the same after one was chosen before, chosen
            anew and recorded, and a window.
        Expected: no lists, but what the dialog will ask; the button only where a choice is kept,
            also right after the first recording, and pressing it forgets that.
        """
        from recslot.gui.session import FormValues

        tokens = TokenStore(tmp_path)
        tokens.write("kept")
        panel = self.panel(tokens)
        assert not panel.display.visible and panel.choose_again.visible
        assert panel.dialog_note.value == t("gui.recorder.dialog_same_screen")
        panel._forget_screen(None)
        assert tokens.read() == "" and not panel.choose_again.visible
        assert panel.dialog_note.value == t("gui.recorder.dialog_screen")
        assert panel.fill(FormValues()).window is None
        assert not panel.refresh()
        tokens.write("chosen while reserving")
        assert panel.refresh() and panel.choose_again.visible
        panel.kind.selected = ["window"]
        panel._select_kind(None)
        assert not panel.window.visible
        assert panel.dialog_note.value == t("gui.recorder.dialog_window")
        assert panel.fill(FormValues()).window == WindowTarget("")

    def test_x11(self, linux: None, tmp_path: Path) -> None:
        """Checks: the form on X11 with a window.
        Expected: the lists are there; the sound is called that of the whole PC.
        """
        panel = self.panel(
            TokenStore(tmp_path), windows=lambda: [PLAYER], displays=lambda: [MAIN, SIDE]
        )
        assert panel.display.visible and not panel.dialog_note.visible
        panel.kind.selected = ["window"]
        panel._select_kind(None)
        assert panel.window.visible and len(panel.window.options) == 1
        assert panel.sound.options[0].text == t("gui.recorder.sound_pc")


class TestPicker:
    @pytest.mark.parametrize("method", ["pick_files", "get_directory_path"])
    def test_no_dialogs(self, method: str) -> None:
        """Checks: choosing a file and a folder on a system without the dialogs of a desktop.
        Expected: nothing is chosen, and the window is told once.
        Notes: seen on Ubuntu 26.04 in WSL, where the error of D-Bus came up instead.
        """

        class Failing:
            async def ask(self, dialog_title: str) -> None:
                raise RuntimeError(
                    "org.freedesktop.DBus.Error.ServiceUnknown: The name "
                    "org.freedesktop.portal.Desktop was not provided by any .service files"
                )

            pick_files = get_directory_path = ask

        told: list[bool] = []
        picker = LinuxPicker(Failing(), lambda: told.append(True))
        assert not asyncio.run(getattr(picker, method)(dialog_title="x"))
        assert told == [True]

    def test_other_errors(self) -> None:
        """Checks: a dialog that fails for another reason.
        Expected: the error is passed on.
        """

        class Failing:
            async def pick_files(self) -> None:
                raise RuntimeError("closed")

        with pytest.raises(RuntimeError, match="closed"):
            asyncio.run(LinuxPicker(Failing(), lambda: None).pick_files())
