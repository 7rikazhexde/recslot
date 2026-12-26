"""State file, stop requests and process liveness checks shared by ``run``/``stop``/``status``."""

import json
import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from recslot.i18n import t

STATE_FILE_NAME = "state.json"
STOP_REQUEST_FILE_NAME = "stop.request"
LAST_VIDEO_FILE_NAME = "last-video.txt"

ProcessChecker = Callable[[int], bool]

# On Windows a file cannot be replaced or deleted while another process (``recslot status``,
# ``recslot stop``, the GUI) has it open: PermissionError. The other one closes it within
# milliseconds, so recslot tries again for this long before it gives up.
REPLACE_RETRY_SECONDS = 2.0
REPLACE_RETRY_WAIT = 0.01


class Status(StrEnum):
    WAITING = "waiting"
    RECORDING = "recording"
    STOPPING = "stopping"


class StateError(RuntimeError):
    pass


@dataclass(frozen=True)
class RunState:
    pid: int
    status: Status
    start_at: datetime
    stop_at: datetime
    recording_started_at: datetime | None
    hotkey: str
    stop_hotkey: str
    updated_at: datetime
    # What recslot records itself: "window" or "display"; empty with NVIDIA App.
    source: str = ""
    sound: bool = True
    recorder: str = ""  # what records then; empty with NVIDIA App

    @property
    def records_itself(self) -> bool:
        """Whether recslot starts the recording itself. Only NVIDIA App needs a hotkey."""
        return not self.hotkey

    def describe_recorder(self) -> str:
        """The recorder and what it records. It names no window: ``/status`` leaves the PC."""
        if not self.records_itself:
            return "NVIDIA App"
        if self.source not in ("window", "display"):  # written by another version
            return "ffmpeg"
        name = "screencapturekit" if self.recorder == "screencapturekit" else "ffmpeg"
        sound = self.source if self.sound else "none"
        return t(
            f"recorder.{name}",
            source=t(f"recorder.source.{self.source}"),
            sound=t(f"recorder.sound.{sound}"),
        )

    def with_changes(self, **changes: object) -> "RunState":
        return replace(self, **changes)  # type: ignore[arg-type]

    def to_dict(self) -> dict[str, object]:
        def iso(value: datetime | None) -> str | None:
            return value.isoformat(timespec="seconds") if value else None

        return {
            "pid": self.pid,
            "status": str(self.status),
            "start_at": iso(self.start_at),
            "stop_at": iso(self.stop_at),
            "recording_started_at": iso(self.recording_started_at),
            "hotkey": self.hotkey,
            "stop_hotkey": self.stop_hotkey,
            "updated_at": iso(self.updated_at),
            "source": self.source,
            "sound": self.sound,
            "recorder": self.recorder,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "RunState":
        try:
            started = data.get("recording_started_at")
            return cls(
                pid=int(data["pid"]),  # type: ignore[arg-type]
                status=Status(data["status"]),
                start_at=datetime.fromisoformat(str(data["start_at"])),
                stop_at=datetime.fromisoformat(str(data["stop_at"])),
                recording_started_at=datetime.fromisoformat(str(started)) if started else None,
                hotkey=str(data["hotkey"]),
                stop_hotkey=str(data["stop_hotkey"]),
                updated_at=datetime.fromisoformat(str(data["updated_at"])),
                source=str(data.get("source") or ""),
                sound=data.get("sound") is not False,
                recorder=str(data.get("recorder") or ""),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise StateError(t("error.state.malformed", error=exc)) from exc


class AlreadyRunningError(RuntimeError):
    def __init__(self, state: RunState) -> None:
        super().__init__(f"another recslot run is active (PID {state.pid}, {state.status})")
        self.state = state


def default_state_dir() -> Path:
    local_appdata = os.environ.get("LOCALAPPDATA")
    base = Path(local_appdata) if local_appdata else Path.home() / ".local" / "state"
    return base / "recslot"


class StateStore:
    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or default_state_dir()

    @property
    def state_path(self) -> Path:
        return self.directory / STATE_FILE_NAME

    @property
    def stop_request_path(self) -> Path:
        return self.directory / STOP_REQUEST_FILE_NAME

    @property
    def last_video_path(self) -> Path:
        return self.directory / LAST_VIDEO_FILE_NAME

    def remember_video(self, video: Path) -> None:
        """Keep where the last finished video is, for ``recslot show``. Never an error."""
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            self.last_video_path.write_text(str(video.absolute()), encoding="utf-8")
        except (OSError, ValueError):
            pass  # the video itself is saved

    def last_video(self) -> Path | None:
        try:
            text = self.last_video_path.read_text(encoding="utf-8").strip()
        except (OSError, ValueError):
            return None
        return Path(text) if text else None

    def read(self) -> RunState | None:
        """Return the stored state, or ``None`` if there is none.

        Raises :class:`StateError` if the file exists but cannot be parsed.
        """
        try:
            text = self.state_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise StateError(t("error.state.unreadable", path=self.state_path, error=exc)) from exc
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise StateError(t("error.state.malformed", error=exc)) from exc
        if not isinstance(data, dict):
            raise StateError(t("error.state.not_object"))
        return RunState.from_dict(data)

    def write(self, state: RunState) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        temp_path = self.state_path.with_name(f"{STATE_FILE_NAME}.{os.getpid()}.tmp")
        temp_path.write_text(json.dumps(state.to_dict(), indent=2), encoding="utf-8")
        # os.replace is atomic, so readers never see a half-written file.
        replace_file(temp_path, self.state_path)

    def remove(self) -> None:
        while_busy(lambda: self.state_path.unlink(missing_ok=True))

    def request_stop(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        while_busy(self.stop_request_path.touch)

    def stop_requested(self) -> bool:
        return self.stop_request_path.exists()

    def consume_stop_request(self) -> bool:
        try:
            while_busy(self.stop_request_path.unlink)
        except FileNotFoundError:
            return False
        return True

    def clear_stop_request(self) -> None:
        while_busy(lambda: self.stop_request_path.unlink(missing_ok=True))

    def active_state(self, is_alive: ProcessChecker) -> RunState | None:
        """Return the state only if its owning process is still running."""
        try:
            state = self.read()
        except StateError:
            return None
        if state is None or not is_alive(state.pid):
            return None
        return state

    def acquire(self, state: RunState, is_alive: ProcessChecker) -> str | None:
        """Register ``state`` as the single active run.

        Raises :class:`AlreadyRunningError` if another live run owns the state file.
        If a stale state file was replaced, returns a warning describing it.
        """
        warning: str | None = None
        try:
            existing = self.read()
        except StateError as exc:
            existing = None
            warning = f"removed unreadable state file ({exc})"
        if existing is not None:
            if existing.pid != state.pid and is_alive(existing.pid):
                raise AlreadyRunningError(existing)
            warning = (
                f"removed stale state file left by PID {existing.pid} "
                f"(status {existing.status}); that process is no longer running"
            )
        self.write(state)
        return warning


def replace_file(
    source: Path,
    destination: Path,
    *,
    replace_func: Callable[[Path, Path], None] = os.replace,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Move ``source`` over ``destination``, waiting while a reader holds ``destination`` open."""
    while_busy(lambda: replace_func(source, destination), sleep=sleep, clock=clock)


def while_busy(
    action: Callable[[], None],
    *,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Do ``action`` with a file, again and again while another process has the file open."""
    deadline = clock() + REPLACE_RETRY_SECONDS
    while True:
        try:
            action()
            return
        except PermissionError:
            if clock() >= deadline:
                raise
            sleep(REPLACE_RETRY_WAIT)


def is_process_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        return _is_process_alive_windows(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _is_process_alive_windows(pid: int) -> bool:
    import ctypes
    from ctypes import wintypes

    process_query_limited_information = 0x1000
    still_active = 259
    error_access_denied = 5

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL

    handle = kernel32.OpenProcess(process_query_limited_information, False, pid)
    if not handle:
        # A process we may not inspect still exists; any other failure means it is gone.
        return ctypes.get_last_error() == error_access_denied
    try:
        exit_code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            return True
        return exit_code.value == still_active
    finally:
        kernel32.CloseHandle(handle)
