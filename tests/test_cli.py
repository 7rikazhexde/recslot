"""The command line: parsing, the run, stop and status commands with fakes, the y/N prompt, and
end-to-end runs of recslot in subprocesses (marked e2e). Output is checked in English.
"""

import io
import os
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path

import pytest

from recslot.cli import UsageError, build_parser, cmd_run, cmd_status, cmd_stop, main
from recslot.config import Config
from recslot.detect import Detection
from recslot.hotkey import Hotkey
from recslot.i18n import set_language
from recslot.prompt import Answer, ConsolePrompter, interpret
from recslot.sender import HotkeyBlockedError
from recslot.state import RunState, StateStore, Status
from tests.conftest import PATIENCE, T0, TEST_HOME, FakeClock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# The CLI output these tests check is the English text.
pytestmark = pytest.mark.lang("en")


def parse(*argv: str):
    return build_parser().parse_args(argv)


def make_state(status: Status = Status.WAITING, pid: int = 4242) -> RunState:
    return RunState(
        pid=pid,
        status=status,
        start_at=T0 + timedelta(minutes=1),
        stop_at=T0 + timedelta(minutes=31),
        recording_started_at=None,
        hotkey="alt+f9",
        stop_hotkey="alt+f9",
        updated_at=T0,
    )


class TestParser:
    def test_start_and_now_are_exclusive(self) -> None:
        """Checks: run with both --start and --now.
        Expected: argparse exits with an error.
        """
        with pytest.raises(SystemExit):
            parse("run", "--start", "21:00", "--now", "--duration", "1m")

    def test_end_and_duration_are_exclusive(self) -> None:
        """Checks: run with both --end and --duration.
        Expected: argparse exits with an error.
        """
        with pytest.raises(SystemExit):
            parse("run", "--now", "--end", "21:00", "--duration", "1m")

    def test_start_is_required(self) -> None:
        """Checks: run with neither --start nor --now.
        Expected: argparse exits with an error.
        """
        with pytest.raises(SystemExit):
            parse("run", "--duration", "1m")


class TestRunCommand:
    def test_dry_run_now(self, tmp_path: Path) -> None:
        """Checks: run --now --duration 10s --dry-run with a fake clock.
        Expected: exit code 0; the log says the start and stop keys were not sent, the stop at 10
            seconds.
        """
        out = io.StringIO()
        clock = FakeClock()
        args = parse("run", "--now", "--duration", "10s", "--dry-run")
        code = cmd_run(args, Config(), clock=clock, store=StateStore(tmp_path), stdout=out)

        assert code == 0
        log = out.getvalue()
        assert "START hotkey not sent (dry-run: alt+f9)" in log
        assert "[2026-12-11 20:59:10] STOP hotkey not sent (dry-run: alt+f9)" in log

    def test_margin_from_cli_and_config(self, tmp_path: Path) -> None:
        """Checks: the margin from --margin (with a unit and as a plain number), from config.toml,
            and none.
        Expected: the stop is moved by the command line margin first, then the file's; a plain
            number is seconds.
        """
        for argv, config, expected in [
            (("--margin", "3s"), Config(margin=timedelta(seconds=9)), "20:59:13"),
            (("--margin", "2"), Config(), "20:59:12"),  # plain number = seconds
            ((), Config(margin=timedelta(seconds=2)), "20:59:12"),
            ((), Config(), "20:59:10"),
        ]:
            out = io.StringIO()
            args = parse("run", "--now", "--duration", "10s", "--dry-run", *argv)
            cmd_run(args, config, clock=FakeClock(), store=StateStore(tmp_path), stdout=out)
            assert f"[2026-12-11 {expected}] STOP" in out.getvalue()

    def test_output_requires_a_recording_folder(self, tmp_path: Path) -> None:
        """Checks: --output with no recording folder known.
        Expected: UsageError naming watch_dir.
        """
        args = parse("run", "--now", "--duration", "1s", "--dry-run", "--output", str(tmp_path))
        with pytest.raises(UsageError, match="watch_dir"):
            cmd_run(args, Config(), clock=FakeClock(), store=StateStore(tmp_path))

    def test_watch_dir_source_is_logged(self, tmp_path: Path) -> None:
        """Checks: a run whose recording folder comes from NVIDIA App.
        Expected: the log names the source, NVIDIA App's gallery location.
        """
        out = io.StringIO()
        args = parse("run", "--now", "--duration", "1s", "--dry-run")
        cmd_run(
            args,
            Config(),
            clock=FakeClock(),
            store=StateStore(tmp_path),
            stdout=out,
            gallery_reader=lambda: tmp_path / "missing",
        )
        assert "(NVIDIA App gallery location)" in out.getvalue()

    @pytest.mark.parametrize(
        ("watch", "warned"),
        [("Videos/test", True), ("Videos", False), ("Videos/Desktop", True), ("", False)],
    )
    def test_watch_dir_that_misses_nvidia_app_is_warned(
        self, tmp_path: Path, watch: str, warned: bool
    ) -> None:
        """Checks: --watch-dir set to a subfolder of NVIDIA App's folder, to that folder, to the
            Desktop subfolder, and not set.
        Expected: a warning when the folder does not hold the one NVIDIA App saves to (the
            subfolder, and Desktop); none for the folder itself or no option.
        Notes: reported: with --watch-dir Videos/test while NVIDIA App saves in Videos, the GUI
            showed "saving" forever.
        """
        # Reported: --watch-dir Videos\\test while NVIDIA App saves in Videos: "saving" forever.
        gallery = tmp_path / "Videos"
        (gallery / "test").mkdir(parents=True)
        out = io.StringIO()
        extra = ("--watch-dir", str(tmp_path / watch)) if watch else ()
        args = parse("run", "--now", "--duration", "1s", "--dry-run", *extra)
        cmd_run(
            args,
            Config(),
            clock=FakeClock(),
            store=StateStore(tmp_path / "state"),
            stdout=out,
            gallery_reader=lambda: gallery,
        )
        assert ("does not hold the folder NVIDIA App saves to" in out.getvalue()) is warned

    def test_log_file(self, tmp_path: Path) -> None:
        """Checks: run with --log-file in a folder that does not exist yet.
        Expected: the file is created and holds the scheduled, start and stop events.
        """
        log_file = tmp_path / "logs" / "recslot.log"
        args = parse("run", "--now", "--duration", "1s", "--dry-run", "--log-file", str(log_file))
        cmd_run(args, Config(), clock=FakeClock(), store=StateStore(tmp_path), stdout=io.StringIO())
        text = log_file.read_text(encoding="utf-8")
        assert "SCHEDULED" in text and "START" in text and "STOP" in text

    def test_rejects_second_run(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: run while a live process (the parent of the test) owns the state file.
        Expected: exit code 1, and the error shows the other run's status.
        """
        store = StateStore(tmp_path)
        # The parent process is alive and differs from ours, so it acts as the other run.
        store.write(make_state(pid=os.getppid()))
        args = parse("run", "--now", "--duration", "1s", "--dry-run")
        code = cmd_run(args, Config(), clock=FakeClock(), store=store, stdout=io.StringIO())

        assert code == 1
        err = capsys.readouterr().err
        assert "another recslot run is active" in err
        assert "Status:     waiting" in err

    def test_main_reports_errors(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: main with a duration of 0s.
        Expected: exit code 1 and an error that the duration must be greater than zero.
        """
        assert main(["run", "--now", "--duration", "0s", "--dry-run"]) == 1
        assert "greater than zero" in capsys.readouterr().err

    @pytest.mark.skipif(sys.platform == "win32", reason="checks the non-Windows error")
    def test_non_windows_requires_dry_run(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: run without --dry-run on another system than Windows.
        Expected: exit code 1 and an error that only Windows is supported.
        Notes: skipped on Windows.
        """
        assert main(["run", "--now", "--duration", "1s"]) == 1
        assert "only supported on Windows" in capsys.readouterr().err


class RecordingKeySender:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send(self, hotkey: Hotkey) -> None:
        self.sent.append(hotkey.text)


class TestStopCommand:
    def test_no_active_run(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: stop with no run.
        Expected: exit code 1, a message that no run is active, and no key sent.
        """
        sender = RecordingKeySender()
        code = cmd_stop(
            parse("stop"), Config(), store=StateStore(tmp_path), sender_factory=lambda: sender
        )
        assert code == 1
        assert "No recslot run is active" in capsys.readouterr().out
        assert sender.sent == []

    def test_force_sends_stop_hotkey(self, tmp_path: Path) -> None:
        """Checks: stop --force with no run and a stop hotkey in config.toml.
        Expected: exit code 0 and that hotkey sent.
        """
        sender = RecordingKeySender()
        code = cmd_stop(
            parse("stop", "--force"),
            Config(stop_hotkey="ctrl+f10"),
            store=StateStore(tmp_path),
            sender_factory=lambda: sender,
        )
        assert code == 0
        assert sender.sent == ["ctrl+f10"]

    @pytest.mark.parametrize(
        ("key_reached", "hint"),
        [(False, "run recslot stop --force again"), (True, "Check whether the recorder stopped")],
    )
    def test_force_blocked_explains_and_fails(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        key_reached: bool,
        hint: str,
    ) -> None:
        """Checks: stop --force when Windows refuses the key, before and after it may have reached
            the recorder.
        Expected: exit code 1, one try only, the program that blocked it, and a hint: try again, or
            check whether the recorder stopped.
        """
        calls: list[str] = []

        class Blocked:
            def send(self, hotkey: Hotkey) -> None:
                calls.append(hotkey.text)
                raise HotkeyBlockedError(hotkey, program="Taskmgr.exe", key_reached=key_reached)

        code = cmd_stop(
            parse("stop", "--force"), Config(), store=StateStore(tmp_path), sender_factory=Blocked
        )
        err = capsys.readouterr().err
        assert code == 1
        assert calls == ["alt+f9"]  # not retried
        assert "could not be sent" in err and "Taskmgr.exe" in err
        assert hint in err

    @pytest.mark.parametrize(
        ("status", "message"),
        [(Status.WAITING, "no hotkey was sent"), (Status.RECORDING, "the reservation has ended")],
    )
    def test_requests_stop_and_waits(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str], status: Status, message: str
    ) -> None:
        """Checks: stop --force while a run is waiting or recording, and the run ends.
        Expected: exit code 0 and the message for that state; no key is sent by stop itself.
        Notes: --force sends the key only when no run is active.
        """
        store = StateStore(tmp_path)
        store.write(make_state(status))
        sender = RecordingKeySender()

        def fake_run_finishes(seconds: float) -> None:
            assert store.consume_stop_request()
            store.remove()

        code = cmd_stop(
            parse("stop", "--force"),
            Config(),
            store=store,
            is_alive=lambda pid: True,
            sender_factory=lambda: sender,
            sleep=fake_run_finishes,
        )
        assert code == 0
        assert message in capsys.readouterr().out
        assert sender.sent == []  # --force does not send when a run is active

    def test_timeout(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: stop when the run does not end within 5 seconds.
        Expected: exit code 1 and an error saying so.
        """
        store = StateStore(tmp_path)
        store.write(make_state())
        ticks = iter(range(100))
        code = cmd_stop(
            parse("stop"),
            Config(),
            store=store,
            is_alive=lambda pid: True,
            sleep=lambda s: None,
            monotonic=lambda: float(next(ticks)),
            timeout=5,
        )
        assert code == 1
        assert "did not finish within 5 seconds" in capsys.readouterr().err


class TestStatusCommand:
    def test_no_active_run(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: status with no run.
        Expected: "No recslot run is active."
        """
        cmd_status(parse("status"), Config(), store=StateStore(tmp_path))
        assert "No recslot run is active." in capsys.readouterr().out

    def test_stale_state(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: status with a state file whose process is gone.
        Expected: no run is active, and the stale file and its PID are mentioned.
        """
        store = StateStore(tmp_path)
        store.write(make_state())
        cmd_status(parse("status"), Config(), store=store, is_alive=lambda pid: False)
        out = capsys.readouterr().out
        assert "No recslot run is active." in out
        assert "stale state file from PID 4242" in out

    def test_waiting(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: status while waiting.
        Expected: the status, PID, start and stop times, and the time until the start.
        """
        store = StateStore(tmp_path)
        store.write(make_state())
        cmd_status(
            parse("status"), Config(), clock=FakeClock(), store=store, is_alive=lambda pid: True
        )
        out = capsys.readouterr().out
        assert "Status:     waiting" in out
        assert "Recorder:   NVIDIA App" in out
        assert "PID:        4242" in out
        assert "Start at:   2026-12-11 21:00:00" in out
        assert "Stop at:    2026-12-11 21:30:00" in out
        assert "Remaining:  starts in 0:01:00" in out

    def test_recording_with_watch_dir(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Checks: status while recording, with a growing file in the recording folder.
        Expected: the status, the time until the stop, and recording likely, with no warning.
        """
        store = StateStore(tmp_path)
        store.write(
            make_state(Status.RECORDING).with_changes(
                recording_started_at=T0 + timedelta(minutes=1)
            )
        )
        clock = FakeClock(T0 + timedelta(minutes=11))
        cmd_status(
            parse("status", "--watch-dir", str(tmp_path)),
            Config(),
            clock=clock,
            store=store,
            is_alive=lambda pid: True,
            detector=lambda path: Detection.RECORDING_LIKELY,
        )
        out = capsys.readouterr().out
        assert "Status:     recording" in out
        assert "Remaining:  stops in 0:20:00" in out
        assert "recording_likely" in out
        assert "may have stopped" not in out

    def test_recording_without_a_growing_file(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Checks: status while waiting and while recording, with no growing file.
        Expected: "may have stopped" only while recording.
        """
        store = StateStore(tmp_path)
        for status, expected in ((Status.WAITING, False), (Status.RECORDING, True)):
            store.write(make_state(status))
            cmd_status(
                parse("status", "--watch-dir", str(tmp_path)),
                Config(),
                clock=FakeClock(),
                store=store,
                is_alive=lambda pid: True,
                detector=lambda path: Detection.NOT_DETECTED,
            )
            assert ("may have stopped" in capsys.readouterr().out) is expected


class TestPrompt:
    @pytest.mark.parametrize(("text", "answer"), [("y", Answer.YES), ("YES\n", Answer.YES),
                                                  ("n", Answer.NO), ("", Answer.NO),
                                                  ("maybe", Answer.NO)])  # fmt: skip
    def test_interpret(self, text: str, answer: Answer) -> None:
        """Checks: answers y, YES with a newline, n, empty and other text.
        Expected: yes only for y and yes, in any letter case.
        """
        assert interpret(text) is answer

    def test_non_tty_is_not_interactive(self) -> None:
        """Checks: a prompter reading from a StringIO.
        Expected: not interactive.
        """
        assert not ConsolePrompter(stdin=io.StringIO()).interactive

    def test_null_device_is_not_interactive(self) -> None:
        """Checks: a prompter reading from the null device.
        Expected: not interactive.
        Notes: on Windows, isatty() is true for NUL.
        """
        # On Windows, isatty() is true for NUL; it must still count as non-interactive.
        with open(os.devnull) as null:
            assert not ConsolePrompter(stdin=null).interactive


# --------------------------------------------------------------- end to end


def _env(tmp_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["LOCALAPPDATA"] = str(tmp_path / "local")
    env["APPDATA"] = str(tmp_path / "roaming")
    env["PYTHONUNBUFFERED"] = "1"
    # Subprocesses must not pick up a real webhook URL or config file.
    # Empty, not missing: a Mac looks in the keychain for a missing one.
    env["RECSLOT_DISCORD_WEBHOOK_URL"] = ""
    env["APPDATA"] = str(tmp_path / "appdata")
    # An explicit folder keeps the subprocesses away from the real NVIDIA App folder.
    # It does not exist, so detection returns "unknown" at once instead of sampling.
    env["RECSLOT_TEST_WATCH"] = str(tmp_path / "no-videos")
    return env


# recslot, but `stop` waits as long as the tests do for the run to end, not only 5 seconds.
PATIENT = f"""
import sys
from recslot import cli
cli.cmd_stop.__kwdefaults__["timeout"] = {PATIENCE}
sys.exit(cli.main())
"""


def _recslot(*args: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", PATIENT, *args],
        capture_output=True, text=True, env=env, cwd=PROJECT_ROOT, timeout=60,
    )  # fmt: skip


def _start_run(env: dict[str, str], *args: str) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, "-m", "recslot", "run", "--dry-run",
         "--watch-dir", env["RECSLOT_TEST_WATCH"], *args],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        text=True, env=env, cwd=PROJECT_ROOT,
    )  # fmt: skip


def _wait_for_status(tmp_path: Path, status: str, timeout: float = 60) -> None:
    state_path = tmp_path / "local" / "recslot" / "state.json"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if f'"status": "{status}"' in state_path.read_text(encoding="utf-8"):
                return
        except OSError:
            pass
        time.sleep(0.05)
    raise AssertionError(f"run did not reach status {status!r}")


# The subprocesses use the default recorder of this system: only NVIDIA App has a hotkey.
WITH_HOTKEY = sys.platform == "win32"


@pytest.mark.e2e
class TestEndToEnd:
    def test_stop_while_waiting_cancels(self, tmp_path: Path) -> None:
        """Checks: a reservation 5 minutes ahead in a subprocess, then status and stop in two more.
        Expected: status shows waiting; stop says it is cancelled, and
            that no key was sent where one would be; the run ends with exit code 3, a
            cancel line and no start; afterwards no run is active.
        Notes: skipped near midnight; e2e. These tests read the state file while the run writes it
            (issue 31).
        """
        env = _env(tmp_path)
        start = time.localtime(time.time() + 300)
        if start.tm_mday != time.localtime().tm_mday:
            pytest.skip("start time would cross midnight")
        process = _start_run(env, "--start", time.strftime("%H:%M:%S", start), "--duration", "1m")
        try:
            _wait_for_status(tmp_path, "waiting")
            status = _recslot("status", "--watch-dir", env["RECSLOT_TEST_WATCH"], env=env)
            assert "Status:     waiting" in status.stdout
            stop = _recslot("stop", env=env)
            output, _ = process.communicate(timeout=60)
        finally:
            process.kill()
        assert stop.returncode == 0, stop.stdout + stop.stderr
        assert "Reservation cancelled before recording" in stop.stdout
        assert ("no hotkey was sent" in stop.stdout) is WITH_HOTKEY
        assert process.returncode == 3, output
        nothing = "no hotkey sent" if WITH_HOTKEY else "nothing recorded"
        assert f"CANCEL reservation cancelled; {nothing}" in output
        assert "START" not in output
        assert (
            "No recslot run is active."
            in _recslot("status", "--watch-dir", env["RECSLOT_TEST_WATCH"], env=env).stdout
        )

    def test_stop_while_recording_sends_stop(self, tmp_path: Path) -> None:
        """Checks: a dry run started now in a subprocess, then status and stop.
        Expected: status shows recording; the run ends with exit code 0 and logs the start, the
            stop request and the stop.
        Notes: e2e. The words differ on a Mac, where no hotkey is involved.
        """
        env = _env(tmp_path)
        process = _start_run(env, "--now", "--duration", "1m")
        try:
            _wait_for_status(tmp_path, "recording")
            status = _recslot("status", "--watch-dir", env["RECSLOT_TEST_WATCH"], env=env)
            assert "Status:     recording" in status.stdout
            stop = _recslot("stop", env=env)
            output, _ = process.communicate(timeout=60)
        finally:
            process.kill()
        assert stop.returncode == 0, stop.stdout + stop.stderr
        assert process.returncode == 0, output
        if WITH_HOTKEY:
            assert "the reservation has ended" in stop.stdout
            assert "START hotkey not sent (dry-run: alt+f9)" in output
            assert "STOP hotkey not sent (dry-run: alt+f9)" in output
        else:
            assert "START recording not started (dry-run)" in output
            assert "STOP recording not stopped (dry-run)" in output
        assert "STOP_REQUEST stop requested while recording" in output

    def test_second_run_is_rejected(self, tmp_path: Path) -> None:
        """Checks: a second run started while the first is recording.
        Expected: the second exits with code 1 and says another run is active.
        Notes: e2e.
        """
        env = _env(tmp_path)
        process = _start_run(env, "--now", "--duration", "1m")
        try:
            _wait_for_status(tmp_path, "recording")
            second = _recslot(
                "run", "--now", "--duration", "1m", "--dry-run",
                "--watch-dir", env["RECSLOT_TEST_WATCH"], env=env,
            )  # fmt: skip
            _recslot("stop", env=env)
            process.communicate(timeout=60)
        finally:
            process.kill()
        assert second.returncode == 1
        assert "another recslot run is active" in second.stderr


class TestHelpOnAMac:
    @pytest.mark.parametrize("language", ["en", "ja"])
    def test_only_what_a_mac_has(
        self, mac: None, capsys: pytest.CaptureFixture[str], language: str
    ) -> None:
        """Checks: the help of recslot, run and stop on a Mac, in both languages.
        Expected: nothing about NVIDIA App, hotkeys, ffmpeg as a recorder or folders of Windows;
            the real place of the settings, without the user name.
        """
        shown = {}
        for command in ("", "run", "stop"):
            with pytest.raises(SystemExit) as info:
                main(["--lang", language, *command.split(), "--help"])
            assert info.value.code == 0
            shown[command] = capsys.readouterr().out
        text = "".join(shown.values())
        for word in ("NVIDIA", "nvidia", "APPDATA", "Windows", "otkey", "ホットキー", "--force"):
            assert word not in text, word
        assert "ffmpeg" not in shown["run"]
        assert "config.toml" in shown[""] and TEST_HOME not in text

    def test_windows_keeps_its_help(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: the help of run on Windows.
        Expected: the hotkeys and NVIDIA App are still explained.
        """
        with pytest.raises(SystemExit):
            main(["--lang", "en", "run", "--help"])
        out = capsys.readouterr().out
        assert "--stop-hotkey" in out and "NVIDIA App" in out and "--yes" in out

    def test_stop_without_a_run(
        self, mac: None, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Checks: stop with no run on a Mac, without and with --force.
        Expected: it says so, exit code 1; nothing about a hotkey, not even an error.
        """
        set_language("en")
        for force in ([], ["--force"]):
            args = build_parser().parse_args(["stop", *force])
            assert cmd_stop(args, Config(), store=StateStore(tmp_path)) == 1
            printed = capsys.readouterr()
            assert printed.out.strip() == "No recslot run is active." and not printed.err
