"""The GUI's logic without a window: links and levels in the log, the form turned into a run
command, the recording folder shown, the confirm dialog, and a RunSession that runs a reservation
in a thread.
"""

import os
import queue
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from recslot.config import Config, parse_config
from recslot.detect import Detection
from recslot.gui.session import (
    ConfirmRequest,
    FormError,
    FormValues,
    GuiPrompter,
    RunSession,
    confirm_body,
    defaults_from_config,
    describe_config,
    describe_watch_dir,
    find_recording_file,
    line_level,
    open_folder_command,
    reveal_command,
    shows,
    split_link,
    typed_path,
)
from recslot.hotkey import Hotkey
from recslot.i18n import t
from recslot.prompt import Answer
from recslot.runner import Outcome
from recslot.sender import DryRunSender, HotkeyBlockedError
from recslot.state import RunState, StateStore, Status
from recslot.watch import Watched
from tests.conftest import T0, FakeClock

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class TestLogLinks:
    @pytest.mark.parametrize(
        ("line", "parts"),
        [
            (
                "[2026-12-13 21:56:28] CROP done: %USERPROFILE%\\s\\a_crop.mp4 (1.5 MB, 2.0 s)",
                (
                    "[2026-12-13 21:56:28] CROP done: ",
                    "%USERPROFILE%\\s\\a_crop.mp4",
                    " (1.5 MB, 2.0 s)",
                ),
            ),
            (
                "[2026-12-13 21:56:28] VIDEO done: D:\\v\\b (1)_crop.mp4 (38.5 MB, 5.1 s)",
                (
                    "[2026-12-13 21:56:28] VIDEO done: ",
                    "D:\\v\\b (1)_crop.mp4",
                    " (38.5 MB, 5.1 s)",
                ),
            ),
            (
                "[2026-12-13 21:56:26] MOVE C:\\in\\a.mp4 -> D:\\out\\a.mp4",
                ("[2026-12-13 21:56:26] MOVE C:\\in\\a.mp4 -> ", "D:\\out\\a.mp4", ""),
            ),
        ],
    )
    def test_split_link(self, line: str, parts: tuple[str, str, str]) -> None:
        """Checks: log lines that end in a path: a crop output under %USERPROFILE%, a name with
            spaces and brackets, and the destination of a move.
        Expected: the line split into the text before, the path, and the text after.
        """
        assert split_link(line) == parts

    @pytest.mark.parametrize(
        "line",
        [
            "[2026-12-13 21:56:28] CROP [gpu] done in 1.4 s",
            "[2026-12-13 21:56:26] CROP queued a.mp4 -> a_crop.mp4 (crop=1:1:0:0)",
            "VIDEO failed: a.mp4: ffmpeg failed",
        ],
    )
    def test_no_link(self, line: str) -> None:
        """Checks: log lines with no finished output: a timing line, a queued job, and a failure.
        Expected: None.
        """
        assert split_link(line) is None

    def test_reveal_selects_an_existing_file(self, tmp_path: Path) -> None:
        """Checks: reveal_command for a file that exists, with a space in its name.
        Expected: Explorer with the file selected.
        """
        video = tmp_path / "a b_crop.mp4"
        video.write_bytes(b"v")
        assert reveal_command(str(video)) == f'explorer /select,"{video}"'

    def test_reveal_opens_the_folder_of_a_missing_file(self, tmp_path: Path) -> None:
        """Checks: reveal_command for a missing file in a folder that exists, and in one that does
            not.
        Expected: Explorer on the folder; None when the folder is gone too.
        """
        assert reveal_command(str(tmp_path / "gone.mp4")) == f'explorer "{tmp_path}"'
        assert reveal_command(str(tmp_path / "no" / "gone.mp4")) is None

    def test_open_folder_opens_it_or_says_none(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: open_folder_command for %USERPROFILE%/Videos and for a missing folder.
        Expected: Explorer on the expanded folder; None for the missing one.
        """
        monkeypatch.setenv("USERPROFILE", str(tmp_path))
        (tmp_path / "Videos").mkdir()
        shown = "%USERPROFILE%\\Videos" if os.name == "nt" else "$USERPROFILE/Videos"
        assert open_folder_command(shown) == f'explorer "{tmp_path / "Videos"}"'
        assert open_folder_command(str(tmp_path / "gone")) is None

    def test_the_finder_on_a_mac(self, mac: None, tmp_path: Path) -> None:
        """Checks: on a Mac, a file that exists, a missing one, and a folder.
        Expected: the file is selected in the Finder; the folders are opened by the Finder, which
            starts nothing. The parts are separate, so a quote in a name does no harm.
        """
        video = tmp_path / ("a b.mp4" if os.name == "nt" else 'a "b".mp4')
        video.touch()
        finder = ["/usr/bin/open", "-a", "Finder", str(tmp_path)]
        assert reveal_command(str(video)) == ["/usr/bin/open", "-R", str(video)]
        assert reveal_command(str(tmp_path / "gone.mp4")) == finder
        assert open_folder_command(str(tmp_path)) == finder

    def test_reveal_expands_userprofile(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: reveal_command for a path shown with %USERPROFILE%.
        Expected: Explorer with the real file selected.
        """
        monkeypatch.setenv("USERPROFILE", str(tmp_path))
        (tmp_path / "a.mp4").write_bytes(b"v")
        shown = "%USERPROFILE%\\a.mp4" if os.name == "nt" else "$USERPROFILE/a.mp4"
        assert reveal_command(shown) == f'explorer /select,"{tmp_path / "a.mp4"}"'


class TestLogLevels:
    @pytest.mark.parametrize(
        ("line", "level"),
        [
            ("[2026-12-13 21:25:22] START hotkey sent (alt+f9)", "info"),
            ("[2026-12-13 21:25:22] WARN no new recording found", "warn"),
            ("[2026-12-13 21:25:22] ERROR something broke", "warn"),
            ("VIDEO failed: a.mp4: ffmpeg failed", "warn"),
            ("VIDEO notification not sent: RuntimeError", "warn"),
            ("VIDEO done: a_crop.mp4 (4.0 MB, 4.1 s)", "info"),
            ("動画処理を 1 本受け付けました（順番に処理します）", "info"),
            # Only the kind counts, not a word inside the message.
            ("[2026-12-13 21:25:22] CROP processing WARN.mp4", "info"),
        ],
    )
    def test_line_level(self, line: str, level: str) -> None:
        """Checks: log lines of each kind, a failure, a notice that was not sent, a done line, a
            Japanese line, and a file named WARN.mp4.
        Expected: warn for WARN, ERROR, failures and unsent notices; info for the rest. Only the
            kind counts, not a word in the message.
        """
        assert line_level(line) == level

    def test_filter(self) -> None:
        """Checks: shows() for each line level and filter.
        Expected: a filter shows its own level and the levels above it.
        """
        assert shows("warn", "warn") and not shows("info", "warn")
        assert shows("info", "info") and not shows("debug", "info")
        assert shows("warn", "debug") and shows("debug", "debug")

    def test_describe_config(self, tmp_path: Path) -> None:
        """Checks: describe_config with a hotkey, a margin, a preset and a resize width.
        Expected: the file, the hotkeys, the margin with the default lead, the preset, the width and
            the notifications.
        """
        config = parse_config(
            {
                "hotkey": "alt+f9",
                "margin": "1s",
                "crop": {"presets": {"sample": "912:509:44:314"}},
                "resize": {"width": 640},
            }
        )
        path = tmp_path / "config.toml"
        path.write_text("", encoding="utf-8")
        lines = describe_config(config, path, "Discord https://discord.com/api/webhooks/****/****")
        assert lines[0] == f"file {path}"
        assert "hotkey alt+f9, stop hotkey same as hotkey" in lines
        assert "margin 1 s, lead 10 s (default)" in lines
        assert "crop presets sample (crop=912:509:44:314)" in lines
        assert "resize width 640" in lines
        assert lines[-1].startswith("notify Discord")

    def test_describe_config_on_a_mac(self, mac: None, tmp_path: Path) -> None:
        """Checks: describe_config on a Mac.
        Expected: nothing about hotkeys or NVIDIA App; the recorder and its folder.
        """
        text = "\n".join(describe_config(Config(), tmp_path / "missing.toml", "off"))
        assert "hotkey" not in text and "NVIDIA" not in text
        assert "screencapturekit saves to" in text

    def test_describe_default_config(self, tmp_path: Path) -> None:
        """Checks: describe_config with no config.toml.
        Expected: the file marked as not found, with the defaults, no presets and no width.
        """
        lines = describe_config(Config(), tmp_path / "missing.toml", "off")
        assert lines[0].endswith("(not found: defaults are used)")
        assert "hotkey alt+f9 (default), stop hotkey same as hotkey" in lines
        assert "crop presets none" in lines
        assert "resize width not set" in lines


class TestFormValues:
    def test_minimal_now_and_duration(self) -> None:
        """Checks: a form with only a duration.
        Expected: run --now --duration.
        """
        assert FormValues(duration="90m").to_argv() == ["run", "--now", "--duration", "90m"]

    def test_all_fields(self) -> None:
        """Checks: a form with every field set.
        Expected: the run command with each option, the margin trimmed.
        """
        form = FormValues(
            start_now=False,
            start_time="21:00",
            use_duration=False,
            end_time="22:30",
            margin=" 1s ",
            hotkey="alt+f9",
            stop_hotkey="alt+f10",
            output_dir="D:/out",
            assume_yes=True,
            dry_run=True,
        )
        assert form.to_argv() == [
            "run", "--start", "21:00", "--end", "22:30",
            "--margin", "1s", "--hotkey", "alt+f9", "--stop-hotkey", "alt+f10",
            "--output", "D:/out", "--yes", "--dry-run",
        ]  # fmt: skip

    def test_parses_with_the_cli_parser(self) -> None:
        """Checks: to_args() of a form.
        Expected: the CLI parser reads it: now, the duration and the output folder.
        """
        args = FormValues(duration="45s", output_dir="D:/out").to_args()
        assert args.now and args.duration == "45s" and args.output == Path("D:/out")

    @pytest.mark.parametrize(
        ("form", "field"),
        [
            (FormValues(duration=""), "録画時間"),
            (FormValues(start_now=False, duration="1m"), "開始時刻"),
            (FormValues(use_duration=False), "終了時刻"),
        ],
    )
    def test_required_fields(self, form: FormValues, field: str) -> None:
        """Checks: an empty duration, no start time, and no end time.
        Expected: FormError naming the field (in Japanese).
        """
        with pytest.raises(FormError, match=field):
            form.to_argv()

    def test_defaults_from_config(self) -> None:
        """Checks: defaults_from_config with a hotkey and a margin.
        Expected: the hotkey, the margin as "2s", and no stop hotkey.
        """
        config = Config(hotkey="ctrl+f9", margin=timedelta(seconds=2))
        form = defaults_from_config(config)
        assert (form.hotkey, form.margin, form.stop_hotkey) == ("ctrl+f9", "2s", "")


class TestDescribeWatchDir:
    def test_nvidia(self) -> None:
        """Checks: the recording folder when NVIDIA App's can be read.
        Expected: that folder, from NVIDIA App's gallery location.
        """
        path, source = describe_watch_dir(Config(), lambda: Path("C:/v"))
        assert (path, source) == (str(Path("C:/v")), "NVIDIA App gallery location")

    def test_config_when_nvidia_cannot_be_read(self) -> None:
        """Checks: the recording folder when only config.toml has one.
        Expected: config.toml's folder.
        """
        config = Config(watch_dir=Path("D:/rec"))
        assert describe_watch_dir(config, lambda: None) == (str(Path("D:/rec")), "config.toml")

    def test_unknown(self) -> None:
        """Checks: no folder anywhere.
        Expected: empty text for both.
        """
        assert describe_watch_dir(Config(), lambda: None) == ("", "")

    def test_home_is_shown_as_variable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: NVIDIA App's folder inside the home folder.
        Expected: shown with %USERPROFILE%.
        """
        monkeypatch.setenv("USERPROFILE", r"C:\Users\someone")
        gallery = Path(r"C:\Users\someone\Videos")
        path, source = describe_watch_dir(Config(), lambda: gallery)
        assert (path, source) == (r"%USERPROFILE%\Videos", "NVIDIA App gallery location")

    def test_other_folders_are_shown_as_they_are(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: a folder on another drive.
        Expected: shown as it is.
        """
        monkeypatch.setenv("USERPROFILE", r"C:\Users\someone")
        path, _ = describe_watch_dir(Config(), lambda: Path(r"D:\Recordings"))
        assert path == str(Path(r"D:\Recordings"))


class TestGuiPrompter:
    def make(self) -> tuple[GuiPrompter, list[ConfirmRequest], list[ConfirmRequest], list[float]]:
        asked: list[ConfirmRequest] = []
        dismissed: list[ConfirmRequest] = []
        now = [0.0]
        prompter = GuiPrompter(asked.append, dismissed.append, monotonic=lambda: now[0])
        prompter.POLL_INTERVAL = 0.001
        return prompter, asked, dismissed, now

    def test_answer_from_dialog(self) -> None:
        """Checks: confirm() answered yes from the dialog by another thread.
        Expected: YES; the dialog had the message and was not dismissed; the prompter is
            interactive.
        """
        prompter, asked, dismissed, _ = self.make()

        def answer_later() -> None:
            while not asked:
                time.sleep(0.001)
            asked[0].answer(True)

        thread = threading.Thread(target=answer_later)
        thread.start()
        assert prompter.confirm("msg", 60, lambda: False) is Answer.YES
        thread.join()
        assert asked[0].message == "msg" and dismissed == []
        assert prompter.interactive

    def test_timeout_dismisses_dialog(self) -> None:
        """Checks: confirm() when the time runs out.
        Expected: TIMEOUT, and the dialog is dismissed.
        """
        prompter, asked, dismissed, now = self.make()

        def later() -> bool:
            now[0] += 30
            return False

        assert prompter.confirm("msg", 60, later) is Answer.TIMEOUT
        assert dismissed == asked

    def test_stop_request_aborts(self) -> None:
        """Checks: confirm() when a stop is requested.
        Expected: ABORTED, and the dialog is dismissed.
        """
        prompter, asked, dismissed, _ = self.make()
        assert prompter.confirm("msg", 60, lambda: True) is Answer.ABORTED
        assert dismissed == asked


class TestRunSession:
    def make(
        self, tmp_path: Path, clock: FakeClock | None = None, watch_dir: Path | None = None
    ) -> tuple[RunSession, list]:
        """A session whose \"NVIDIA App\" saves in ``watch_dir`` (None: unknown)."""
        lines: list[str] = []
        finished: list = []
        session = RunSession(
            Config(),
            on_line=lines.append,
            on_finish=lambda outcome, error: finished.append((outcome, error)),
            prompter=GuiPrompter(lambda r: None, lambda r: None),
            store=StateStore(tmp_path / "state"),
            clock=clock,
            gallery_reader=lambda: watch_dir,
        )
        return session, finished

    @staticmethod
    def wait_until_recording(session: RunSession) -> None:
        """A stop before the recording starts is a cancelled run, not a stopped one."""
        deadline = time.monotonic() + 60
        while session.progress().status is not Status.RECORDING and time.monotonic() < deadline:
            time.sleep(0.02)
        assert session.progress().status is Status.RECORDING

    def test_dry_run_completes(self, tmp_path: Path) -> None:
        """Checks: a one second dry run.
        Expected: it completes without an error and the session is no longer running.
        """
        session, finished = self.make(tmp_path, watch_dir=tmp_path / "missing")
        session.start(FormValues(duration="1s", dry_run=True))
        session.wait(60)
        assert finished == [(Outcome.COMPLETED, None)]
        assert not session.running

    def test_blocked_hotkey_is_reported_as_an_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: a run whose start key is refused because of an administrator window.
        Expected: failed, with a one-line error that the recording could not start and names the
            program.
        """

        def blocked(self: object, hotkey: Hotkey) -> None:
            raise HotkeyBlockedError(hotkey, program="Taskmgr.exe")

        monkeypatch.setattr(DryRunSender, "send", blocked)
        session, finished = self.make(tmp_path)
        session.start(FormValues(duration="1s", dry_run=True))
        session.wait(60)
        ((outcome, error),) = finished
        assert outcome is Outcome.FAILED
        assert error is not None
        assert error.startswith("録画を開始できませんでした")
        assert "Taskmgr.exe" in error and "\n" not in error

    def test_stop_button_ends_the_recording(self, tmp_path: Path) -> None:
        """Checks: the stop button while the run records.
        Expected: stopped, without an error.
        """
        session, finished = self.make(tmp_path)
        session.start(FormValues(duration="1h", dry_run=True))
        self.wait_until_recording(session)
        session.stop()
        session.wait(60)
        assert finished == [(Outcome.STOPPED, None)]

    def test_reported_case_82m_with_margin_2(self, tmp_path: Path) -> None:
        """Checks: a duration of 82m with a margin of "2", stopped while recording.
        Expected: stopped, without an error.
        Notes: reported from the GUI: it failed with "invalid duration '2'".
        """
        # Reported from the GUI: "82m" with margin "2" failed with "invalid duration '2'".
        session, finished = self.make(tmp_path)
        session.start(FormValues(duration="82m", margin="2", dry_run=True))
        self.wait_until_recording(session)
        session.stop()
        session.wait(60)
        assert finished == [(Outcome.STOPPED, None)]

    @pytest.mark.lang("en")  # the message is checked in English
    def test_bad_margin_names_the_field(self, tmp_path: Path) -> None:
        """Checks: a margin of "2 sec".
        Expected: FormError "invalid margin".
        Notes: checked in English.
        """
        session, _ = self.make(tmp_path)
        with pytest.raises(FormError, match="invalid margin"):
            session.start(FormValues(duration="82m", margin="2 sec", dry_run=True))

    @pytest.mark.lang("en")  # the message is checked in English
    def test_invalid_input_is_a_form_error(self, tmp_path: Path) -> None:
        """Checks: a duration that cannot be read, and an unknown key in the hotkey.
        Expected: FormError for both, and no run is started.
        Notes: checked in English.
        """
        session, _ = self.make(tmp_path)
        with pytest.raises(FormError, match="duration"):
            session.start(FormValues(duration="soon", dry_run=True))
        with pytest.raises(FormError):
            session.start(FormValues(duration="1m", hotkey="alt+nope", dry_run=True))
        assert not session.running

    def test_refuses_when_another_run_is_active(self, tmp_path: Path) -> None:
        """Checks: starting while another live run owns the state file.
        Expected: FormError saying another recslot is running.
        """
        session, _ = self.make(tmp_path)
        StateStore(tmp_path / "state").write(_state(pid=_alive_pid()))
        with pytest.raises(FormError, match="別の recslot"):
            session.start(FormValues(duration="1m", dry_run=True))

    def test_progress_counts_down_to_start_then_stop(self, tmp_path: Path) -> None:
        """Checks: progress() with no state, while waiting, and while recording.
        Expected: no status; then waiting with the seconds until the start; then recording with the
            seconds until the stop and the real start time.
        """
        clock = FakeClock()
        session, _ = self.make(tmp_path, clock)
        store = StateStore(tmp_path / "state")
        assert session.progress().status is None

        store.write(_state(pid=_alive_pid()))
        progress = session.progress()
        assert progress.status is Status.WAITING
        assert progress.remaining_seconds == 60  # start is T0 + 1 min

        started = T0 + timedelta(minutes=1, seconds=4)
        store.write(
            _state(pid=_alive_pid()).with_changes(
                status=Status.RECORDING, recording_started_at=started
            )
        )
        progress = session.progress()
        assert progress.status is Status.RECORDING
        assert progress.remaining_seconds == 600
        assert progress.start_at == started


def _alive_pid() -> int:
    import os

    return os.getpid()


def _state(pid: int) -> RunState:
    return RunState(
        pid=pid,
        status=Status.WAITING,
        start_at=T0 + timedelta(minutes=1),
        stop_at=T0 + timedelta(minutes=10),
        recording_started_at=None,
        hotkey="alt+f9",
        stop_hotkey="alt+f9",
        updated_at=T0,
    )


def test_cli_does_not_import_the_gui_package() -> None:
    """Checks: importing recslot.cli in a new process.
    Expected: neither flet nor recslot.gui is loaded.
    Notes: the CLI must work without the GUI's packages.
    """
    code = "import sys, recslot.cli; print('flet' in sys.modules, 'recslot.gui' in sys.modules)"
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, cwd=PROJECT_ROOT
    )
    assert result.stdout.strip() == "False False"


def test_gui_command_reports_missing_dependency(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """Checks: recslot gui when flet cannot be imported.
    Expected: exit code 1, and the error says to install recslot[gui].
    """
    import builtins

    from recslot import gui

    real_import = builtins.__import__

    def fake_import(name: str, *args, **kwargs):  # type: ignore[no-untyped-def]
        if name == "recslot.gui.app":
            raise ModuleNotFoundError("No module named 'flet'", name="flet")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    assert gui.main() == 1
    assert "recslot[gui]" in capsys.readouterr().err


def test_confirm_dialog_does_not_repeat_the_console_prompt() -> None:
    """Checks: the dialog text for a question that ends with the console's [y/N].
    Expected: no [y/N], and the time after which it cancels.
    Notes: issue 8.
    """
    # Issue #8: the dialog showed "Continue? [y/N]" under its own question.
    request = ConfirmRequest("Continue? [y/N] ", 60.0, queue.Queue())
    body = confirm_body(request)
    assert "[y/N]" not in body
    assert "60 秒で自動的に取り消します" in body


needs_hotkeys = pytest.mark.skipif(
    sys.platform != "win32", reason="records with the hotkey of NVIDIA App, which is Windows only"
)


class TestRecordingFile:
    NAME = "Desktop 2026.12.19 - 21.00.00.01.mp4"

    def test_finds_the_new_recording_only(self, tmp_path: Path) -> None:
        """Checks: a folder with a video of another name and a crop output, then a new recording,
            then a start time after it.
        Expected: nothing at first; then the recording; nothing for a file older than the start.
        """
        folder = tmp_path / "Desktop"
        folder.mkdir()
        (folder / "holiday.mp4").write_bytes(b"x")  # not a name NVIDIA App gives
        (folder / self.NAME.replace(".mp4", "_crop.mp4")).write_bytes(b"x")
        now = datetime.now()
        assert find_recording_file(tmp_path, now) is None
        (folder / self.NAME).write_bytes(b"x")
        assert find_recording_file(tmp_path, now) == folder / self.NAME
        # Made long before this recording started.
        assert find_recording_file(tmp_path, now + timedelta(minutes=1)) is None

    def test_a_missing_folder_is_no_error(self, tmp_path: Path) -> None:
        """Checks: find_recording_file on a missing folder.
        Expected: None.
        """
        assert find_recording_file(tmp_path / "missing", datetime.now()) is None

    @needs_hotkeys
    def test_the_session_finds_it_while_recording(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: a session whose start key makes the recording file.
        Expected: the session finds the file while recording.
        Notes: runs with real time.
        """
        video = tmp_path / self.NAME
        # No key is sent in this test: the "recorder" makes the file.
        monkeypatch.setattr(
            "recslot.sender.SendInputSender.send", lambda self, hotkey: video.write_bytes(b"x")
        )
        monkeypatch.setattr("recslot.cli.detect_recording", lambda *a, **k: Detection.NOT_DETECTED)
        session, _ = TestRunSession().make(tmp_path, watch_dir=tmp_path)
        session.start(FormValues(duration="1h"))
        deadline = time.monotonic() + 60
        while session.recording_file is None and time.monotonic() < deadline:
            session.progress()
            time.sleep(0.05)
        session.stop()
        session.wait(60)
        assert session.recording_file == video

    @needs_hotkeys
    def test_a_recording_that_stopped_by_itself_is_reported(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: a recording that no program holds right after it starts.
        Expected: ended early, with an error that it stopped part way; only the start key was sent.
        Notes: runs with real time.
        """
        sent: list[str] = []

        def send(self: object, hotkey: Hotkey) -> None:
            sent.append(hotkey.text)
            (tmp_path / TestRecordingFile.NAME).write_bytes(b"x")  # and closed at once

        monkeypatch.setattr("recslot.sender.SendInputSender.send", send)
        monkeypatch.setattr("recslot.cli.detect_recording", lambda *a, **k: Detection.NOT_DETECTED)
        monkeypatch.setattr("recslot.watch.file_holders", lambda path: [])
        session, finished = TestRunSession().make(tmp_path, watch_dir=tmp_path)
        session.start(FormValues(duration="2s"))
        session.wait(60)
        ((outcome, error),) = finished
        assert outcome is Outcome.ENDED_EARLY
        assert error is not None and "途中で止まりました" in error
        assert len(sent) == 1

    @needs_hotkeys
    def test_it_is_followed_to_where_output_moves_it(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: a recording moved to the output folder, then a new dry run.
        Expected: the file and its outcome point to the moved file; the next run lists it as an
            earlier recording and starts with none.
        Notes: runs with real time.
        """
        watch, output = tmp_path / "watch", tmp_path / "out"
        watch.mkdir()
        video = watch / self.NAME
        monkeypatch.setattr(
            "recslot.sender.SendInputSender.send", lambda self, hotkey: video.write_bytes(b"x")
        )
        monkeypatch.setattr("recslot.cli.detect_recording", lambda *a, **k: Detection.NOT_DETECTED)
        # Nothing has the "recording" open, which would look like one that stopped by itself.
        monkeypatch.setattr("recslot.watch.RecordingWatch.check", lambda self: Watched.ONGOING)
        session, _ = TestRunSession().make(tmp_path, watch_dir=watch)
        session.start(FormValues(duration="1h", output_dir=str(output)))
        deadline = time.monotonic() + 60
        while session.recording_file is None and time.monotonic() < deadline:
            session.progress()
            time.sleep(0.05)
        session.stop()
        session.wait(60)
        assert session.recording_file == output / self.NAME
        assert session.recording_outcomes == {output / self.NAME: Outcome.STOPPED}
        assert (output / self.NAME).is_file()

        session.start(FormValues(duration="1h", dry_run=True))
        assert session.earlier_recordings == [output / self.NAME]
        assert session.recording_file is None
        session.stop()
        session.wait(60)


class TestReport:
    def test_an_idle_session(self, tmp_path: Path) -> None:
        """Checks: the report of a session with no reservation.
        Expected: the idle title and the last result.
        """
        session, _ = TestRunSession().make(tmp_path)
        report = session.report("ended")
        assert report.title == t("report.idle")
        assert (t("report.last"), "ended") in report.fields

    def test_a_waiting_reservation_goes_on(self, tmp_path: Path) -> None:
        """Checks: the report while a reservation waits.
        Expected: a waiting or recording title, and the reservation keeps going.
        """
        session, finished = TestRunSession().make(tmp_path)
        session.start(FormValues(duration="1h", margin="0", dry_run=True))
        deadline = time.monotonic() + 60
        while session.progress().status is None and time.monotonic() < deadline:
            time.sleep(0.02)
        assert session.report().title in (t("report.waiting"), t("report.recording"))
        assert session.running and finished == []
        session.stop()
        session.wait(60)


def test_typed_path_knows_home_on_a_mac(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Checks: $HOME/Movies typed into a field, and an empty field, on a Mac.
    Expected: the folder in the home folder, which the window shows that way; empty stays empty.
    """
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("recslot.config.on_mac", lambda: True)
    assert Path(typed_path(" $HOME/Movies ")) == tmp_path / "Movies"
    assert typed_path("") == ""


def test_typed_path_is_left_alone_on_windows() -> None:
    """Checks: a path with a variable typed into a field on Windows.
    Expected: unchanged, as before.
    """
    assert typed_path("%USERPROFILE%/Videos") == "%USERPROFILE%/Videos"
