"""Shared setup for all tests. Every test gets a fixed home folder, Japanese as its language (unless
marked with lang), no NVIDIA App settings of this machine, and no way to reach Discord or the
user environment. The Harness runs a reservation with a fake clock, a fake key sender and a fake
detector, so a whole run takes no real time.
"""

import io
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from recslot.detect import Detection
from recslot.hotkey import Hotkey, parse_hotkey
from recslot.i18n import ENV_LANGUAGE, set_language
from recslot.log import EventLogger
from recslot.prompt import Answer
from recslot.runner import Runner, RunOptions
from recslot.schedule import Schedule
from recslot.state import StateStore

JST = timezone(timedelta(hours=9))
T0 = datetime(2026, 12, 11, 20, 59, 0, tzinfo=JST)
# How long a test waits for a thread or a process, in seconds. The computers of the CI can stand
# still for seconds. A long limit costs nothing: each wait ends as soon as the thing happens.
PATIENCE = 60.0
# Not a parent of tmp_path, so output about test files keeps their real paths.
TEST_HOME = "C:\\Users\\recslot-test-home"


@pytest.fixture(autouse=True)
def _test_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Output hides the home folder; give tests a fixed one instead of the real one."""
    monkeypatch.setenv("USERPROFILE", TEST_HOME)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))  # what recslot remembers
    monkeypatch.setenv("HOME", TEST_HOME)
    monkeypatch.setattr("recslot.home.HOME_VARIABLE", "%USERPROFILE%")  # as on Windows


@pytest.fixture(autouse=True)
def _patience(monkeypatch: pytest.MonkeyPatch) -> None:
    """recslot gives up on a process after a few seconds; in the tests a slow start is no failure.

    A test about giving up sets a short limit itself.
    """
    for limit in (
        "macmute.ANSWER_SECONDS",
        "ffrecord.FIRST_PICTURE_TIMEOUT",
        "ffrecord.PART_TIMEOUT",
        "sckhelper.PICTURE_LIMIT",
        "sckhelper.START_LIMIT",
        "sckhelper.ASK_LIMIT",
    ):
        monkeypatch.setattr(f"recslot.{limit}", PATIENCE)


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "lang(code): display language of the test (default ja)")


@pytest.fixture(autouse=True)
def _language(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Japanese unless marked otherwise, whatever the machine's language is.

    RECSLOT_LANG is set too, so ``main()`` and subprocesses choose the same language.
    """
    marker = request.node.get_closest_marker("lang")
    language = marker.args[0] if marker else "ja"
    monkeypatch.setenv(ENV_LANGUAGE, language)
    set_language(language)


class FakeClock:
    """Clock whose sleep() advances time instantly and runs registered hooks."""

    def __init__(self, start: datetime = T0) -> None:
        self.current = start
        self.hooks: list[tuple[datetime, Callable[[], None]]] = []

    def now(self) -> datetime:
        return self.current

    def sleep(self, seconds: float) -> None:
        self.current += timedelta(seconds=seconds)
        due = [hook for hook in self.hooks if hook[0] <= self.current]
        for hook in due:
            self.hooks.remove(hook)
            hook[1]()

    def at(self, when: datetime, action: Callable[[], None]) -> None:
        self.hooks.append((when, action))


class RecordingSender:
    def __init__(self, clock: FakeClock) -> None:
        self.clock = clock
        self.sent: list[tuple[datetime, str]] = []

    def send(self, hotkey: Hotkey) -> None:
        self.sent.append((self.clock.now(), hotkey.text))


class FakePrompter:
    def __init__(self, answer: Answer = Answer.YES, interactive: bool = True) -> None:
        self.answer = answer
        self._interactive = interactive
        self.asked = 0

    @property
    def interactive(self) -> bool:
        return self._interactive

    def confirm(self, message: str, timeout: float, should_abort: Callable[[], bool]) -> Answer:
        self.asked += 1
        return self.answer


class FakeDetector:
    def __init__(self, *results: Detection) -> None:
        self.results = list(results) or [Detection.NOT_DETECTED]
        self.calls: list[Path | None] = []

    def __call__(self, watch_dir: Path | None) -> Detection:
        self.calls.append(watch_dir)
        if watch_dir is None:
            return Detection.UNKNOWN
        return self.results.pop(0) if len(self.results) > 1 else self.results[0]


class Harness:
    def __init__(self, tmp_path: Path) -> None:
        self.clock = FakeClock()
        self.sender = RecordingSender(self.clock)
        self.store = StateStore(tmp_path / "state")
        self.output = io.StringIO()
        self.prompter = FakePrompter()
        self.detector = FakeDetector()
        self.alive_pids: set[int] = {1000}
        self.state_snapshots: list[str] = []

    def is_alive(self, pid: int) -> bool:
        return pid in self.alive_pids

    def runner(
        self,
        schedule: Schedule,
        *,
        hotkey: str = "alt+f9",
        stop_hotkey: str | None = None,
        watch_dir: Path | None = None,
        assume_yes: bool = False,
        output_dir: Path | None = None,
        dry_run: bool = False,
        notifier: object = None,
        crop: object = None,
        crop_skipped: str = "",
        crop_queue: object = None,
        watcher: object = None,
    ) -> Runner:
        options = RunOptions(
            crop=crop,  # type: ignore[arg-type]
            crop_skipped=crop_skipped,
            schedule=schedule,
            hotkey=parse_hotkey(hotkey),
            stop_hotkey=parse_hotkey(stop_hotkey or hotkey),
            watch_dir=watch_dir,
            assume_yes=assume_yes,
            lead=10,
            output_dir=output_dir,
            dry_run=dry_run,
        )
        return Runner(
            options,
            sender=self.sender,
            clock=self.clock,
            store=self.store,
            logger=EventLogger(self.clock, self.output),
            prompter=self.prompter,
            detector=self.detector,
            is_alive=self.is_alive,
            pid=1000,
            notifier=notifier,  # type: ignore[arg-type]
            crop_queue=crop_queue,  # type: ignore[arg-type]
            watcher=watcher,  # type: ignore[arg-type]
        )

    @property
    def log(self) -> str:
        return self.output.getvalue()

    def sent_keys(self) -> list[str]:
        return [key for _, key in self.sender.sent]


@pytest.fixture(autouse=True)
def not_on_a_mac(monkeypatch: pytest.MonkeyPatch) -> None:
    """The recorders of Windows on every system; tests about a Mac ask for the ``mac`` fixture."""
    monkeypatch.setattr("recslot.config.on_mac", lambda: False)


@pytest.fixture(autouse=True)
def _large_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    """Room for every recording, however full the disk of the machine running the tests is."""
    monkeypatch.setattr("recslot.space.free_space", lambda folder: 10**15)


@pytest.fixture
def mac(not_on_a_mac: None, monkeypatch: pytest.MonkeyPatch) -> None:
    """The recorder and folders of a Mac, on every system."""
    monkeypatch.setattr("recslot.config.on_mac", lambda: True)


@pytest.fixture(autouse=True)
def not_on_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    """The recorders and folders of Windows, also when the tests run on Linux."""
    monkeypatch.setattr("recslot.config.on_linux", lambda: False)


@pytest.fixture
def linux(not_on_linux: None, monkeypatch: pytest.MonkeyPatch) -> None:
    """The recorder and folders of Linux with X11, on every system."""
    monkeypatch.setattr("recslot.config.on_linux", lambda: True)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setenv("XDG_SESSION_TYPE", "x11")


@pytest.fixture
def wayland(linux: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The same with Wayland, and with no screen chosen before."""
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.setattr("recslot.portal.default_state_dir", lambda: tmp_path / "portal")


@pytest.fixture(autouse=True)
def no_nvidia_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests independent of the NVIDIA App settings of the machine running them."""
    monkeypatch.setattr("recslot.capture.read_gallery_dir", lambda: None)


@pytest.fixture(autouse=True)
def no_discord_webhook(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never post to a real Discord channel from the tests."""
    monkeypatch.delenv("RECSLOT_DISCORD_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("RECSLOT_DISCORD_BOT_TOKEN", raising=False)

    def refuse(url: str, body: bytes, timeout: float):  # type: ignore[no-untyped-def]
        raise AssertionError("tests must not send real Discord notifications")

    def refuse_bot(*args: object) -> None:
        raise AssertionError("tests must not connect to the real Discord")

    monkeypatch.setattr("recslot.discord_bot.connect_gateway", refuse_bot)
    monkeypatch.setattr("recslot.discord_bot.urllib_request", refuse_bot)
    monkeypatch.setattr("recslot.notify.urllib_post", refuse)
    monkeypatch.setattr("recslot.cli.urllib_post", refuse)

    def refuse_keychain(*args: object, **kwargs: object) -> None:
        raise AssertionError("tests must not use the real keychain")

    monkeypatch.setattr("recslot.keychain._security", refuse_keychain)
    monkeypatch.setattr("recslot.credentials._advapi32", refuse_keychain)

    # Nor read or change what is saved for the user on this PC (HKCU\Environment too).
    saved: dict[str, str] = {}
    monkeypatch.setattr("recslot.settings.UserEnvironment.read", lambda self, name: saved.get(name))

    def keep(self: object, name: str, value: str | None) -> None:
        if value is None:
            saved.pop(name, None)
        else:
            saved[name] = value

    monkeypatch.setattr("recslot.settings.UserEnvironment.write", keep)
    monkeypatch.setattr("recslot.settings.UserEnvironment.left_over", lambda self, name: None)


@pytest.fixture
def harness(tmp_path: Path) -> Harness:
    return Harness(tmp_path)
