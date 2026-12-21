import contextlib
import json
import os
import subprocess
import sys
import threading
from datetime import timedelta
from pathlib import Path

import pytest

from recslot.state import (
    REPLACE_RETRY_SECONDS,
    AlreadyRunningError,
    RunState,
    StateError,
    StateStore,
    Status,
    is_process_alive,
    replace_file,
)
from tests.conftest import T0


def make_state(pid: int = 1000, status: Status = Status.WAITING) -> RunState:
    return RunState(
        pid=pid,
        status=status,
        start_at=T0,
        stop_at=T0 + timedelta(hours=1),
        recording_started_at=None,
        hotkey="alt+f9",
        stop_hotkey="alt+f9",
        updated_at=T0,
    )


@pytest.fixture
def store(tmp_path: Path) -> StateStore:
    return StateStore(tmp_path / "recslot")


class TestStateFile:
    def test_round_trip(self, store: StateStore) -> None:
        state = make_state().with_changes(
            status=Status.RECORDING, recording_started_at=T0 + timedelta(minutes=1)
        )
        store.write(state)
        assert store.read() == state

    def test_json_format(self, store: StateStore) -> None:
        store.write(make_state())
        data = json.loads(store.state_path.read_text(encoding="utf-8"))
        assert data == {
            "pid": 1000,
            "status": "waiting",
            "start_at": "2026-12-11T20:59:00+09:00",
            "stop_at": "2026-12-11T21:59:00+09:00",
            "recording_started_at": None,
            "hotkey": "alt+f9",
            "stop_hotkey": "alt+f9",
            "updated_at": "2026-12-11T20:59:00+09:00",
        }

    def test_write_leaves_no_temp_files(self, store: StateStore) -> None:
        store.write(make_state())
        store.write(make_state(status=Status.RECORDING))
        assert sorted(p.name for p in store.directory.iterdir()) == ["state.json"]

    def test_read_missing_returns_none(self, store: StateStore) -> None:
        assert store.read() is None

    def test_read_malformed_raises(self, store: StateStore) -> None:
        store.directory.mkdir(parents=True)
        store.state_path.write_text('{"pid": 1}', encoding="utf-8")
        with pytest.raises(StateError):
            store.read()

    def test_remove(self, store: StateStore) -> None:
        store.write(make_state())
        store.remove()
        store.remove()  # idempotent
        assert store.read() is None


class TestReplaceFile:
    def test_tries_again_while_a_reader_holds_the_file(self, tmp_path: Path) -> None:
        calls: list[int] = []
        waits: list[float] = []

        def busy_twice(source: Path, destination: Path) -> None:
            calls.append(1)
            if len(calls) <= 2:
                raise PermissionError(13, "Access is denied")
            os.replace(source, destination)

        source = tmp_path / "new.tmp"
        source.write_text("new", encoding="utf-8")
        destination = tmp_path / "state.json"
        replace_file(source, destination, replace_func=busy_twice, sleep=waits.append)
        assert destination.read_text(encoding="utf-8") == "new"
        assert len(calls) == 3
        assert len(waits) == 2

    def test_gives_up_when_the_file_stays_busy(self, tmp_path: Path) -> None:
        now = [0.0]

        def always_busy(source: Path, destination: Path) -> None:
            raise PermissionError(13, "Access is denied")

        def wait(seconds: float) -> None:
            now[0] += seconds

        with pytest.raises(PermissionError):
            replace_file(
                tmp_path / "a", tmp_path / "b",
                replace_func=always_busy, sleep=wait, clock=lambda: now[0],
            )  # fmt: skip
        assert now[0] >= REPLACE_RETRY_SECONDS

    def test_other_errors_are_not_retried(self, tmp_path: Path) -> None:
        waits: list[float] = []
        with pytest.raises(FileNotFoundError):
            replace_file(tmp_path / "missing", tmp_path / "b", sleep=waits.append)
        assert waits == []

    def test_write_while_another_thread_reads(self, store: StateStore) -> None:
        # The race behind the flaky end-to-end tests: a reader (``recslot status``, the GUI)
        # holds state.json open at the moment the run replaces it.
        store.write(make_state())
        done = threading.Event()

        def read_until_done() -> None:
            while not done.is_set():
                with contextlib.suppress(OSError):
                    store.state_path.read_bytes()

        reader = threading.Thread(target=read_until_done)
        reader.start()
        try:
            for _ in range(300):
                store.write(make_state(status=Status.RECORDING))
        finally:
            done.set()
            reader.join()
        state = store.read()
        assert state is not None
        assert state.status is Status.RECORDING


class TestAcquire:
    def test_creates_state(self, store: StateStore) -> None:
        assert store.acquire(make_state(), lambda pid: True) is None
        assert store.read() == make_state()

    def test_rejects_live_owner(self, store: StateStore) -> None:
        store.write(make_state(pid=2000))
        with pytest.raises(AlreadyRunningError):
            store.acquire(make_state(pid=1000), lambda pid: True)
        assert store.read() == make_state(pid=2000)

    def test_replaces_dead_owner(self, store: StateStore) -> None:
        store.write(make_state(pid=2000))
        warning = store.acquire(make_state(pid=1000), lambda pid: pid != 2000)
        assert warning is not None and "2000" in warning
        assert store.read() == make_state(pid=1000)


class TestStopRequest:
    def test_request_and_consume(self, store: StateStore) -> None:
        assert not store.consume_stop_request()
        store.request_stop()
        assert store.stop_requested()
        assert store.consume_stop_request()
        assert not store.stop_requested()

    def test_clear(self, store: StateStore) -> None:
        store.request_stop()
        store.clear_stop_request()
        store.clear_stop_request()
        assert not store.stop_requested()


class TestActiveState:
    def test_returns_live_state(self, store: StateStore) -> None:
        store.write(make_state())
        assert store.active_state(lambda pid: True) == make_state()

    def test_ignores_dead_or_corrupt(self, store: StateStore) -> None:
        store.write(make_state())
        assert store.active_state(lambda pid: False) is None
        store.state_path.write_text("garbage", encoding="utf-8")
        assert store.active_state(lambda pid: True) is None


class TestIsProcessAlive:
    def test_current_process(self) -> None:
        assert is_process_alive(os.getpid())

    def test_invalid_pid(self) -> None:
        assert not is_process_alive(0)
        assert not is_process_alive(-1)

    def test_exited_process(self) -> None:
        process = subprocess.Popen([sys.executable, "-c", "pass"])
        process.wait()
        assert not is_process_alive(process.pid)
