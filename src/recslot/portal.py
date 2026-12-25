"""Asking a Linux desktop for the picture of a screen or a window (Wayland), and to stay awake.

On Wayland no program sees the screen by itself. It asks the desktop
(``org.freedesktop.portal.ScreenCast``), which shows a dialog of its own where the user chooses.
The answer comes with a token that opens the same choice again without the dialog. **The token
lets a program see the screen without asking**, so it is kept in a file only the user can read,
and never put in a log. It works once: each answer brings the next one.
"""

import contextlib
import os
import time
from collections.abc import Callable, Generator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from recslot import config
from recslot.captureerror import CaptureError
from recslot.state import default_state_dir

_BUS_NAME = "org.freedesktop.portal.Desktop"
_PATH = "/org/freedesktop/portal/desktop"
_CAST = "org.freedesktop.portal.ScreenCast"
_REQUEST = "org.freedesktop.portal.Request"
_SESSION = "org.freedesktop.portal.Session"
SCREEN, WINDOW = 1, 2
_POINTER_IN_PICTURE = 2
_KEEP_UNTIL_REVOKED = 2
_OLDEST_WITH_TOKEN = 4
_CANCELLED = 1
_INHIBIT = "org.freedesktop.portal.Inhibit"
_SUSPEND, _IDLE = 4, 8
ANSWER_TIMEOUT = 10.0
# For the user to choose in the dialog.
CHOICE_TIMEOUT = 180.0
TOKEN_FILE = "screen-token"


def on_wayland() -> bool:
    """Whether the desktop is a Wayland one. XWayland sets DISPLAY there too."""
    if not config.on_linux():
        return False
    if os.environ.get("WAYLAND_DISPLAY"):
        return True
    return os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"


class TokenStore:
    """The token for the screen that was chosen last. A window is chosen anew each time."""

    def __init__(self, directory: Path | None = None) -> None:
        self._path = (directory or default_state_dir()) / TOKEN_FILE

    def read(self) -> str:
        try:
            return self._path.read_text("ascii").strip()
        except (OSError, UnicodeError):
            return ""

    def write(self, token: str) -> None:
        """Without it the dialog comes again, so a problem here is not worth an error."""
        with contextlib.suppress(OSError):
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._path.with_name(f"{TOKEN_FILE}.{os.getpid()}")
            temporary.unlink(missing_ok=True)
            # The mode is given when the file is made: there is no moment when others can read it.
            handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(handle, "w", encoding="ascii") as file:
                file.write(token)
            temporary.replace(self._path)

    def forget(self) -> None:
        with contextlib.suppress(OSError):
            self._path.unlink(missing_ok=True)


@dataclass
class Cast:
    """What the user chose. It is open, and shown as such by the desktop, until ``close``."""

    node: int  # of PipeWire
    kind: int
    token: str = field(repr=False)
    session: str = field(repr=False)
    _bus: "_Bus" = field(repr=False)

    def remote(self) -> int:
        """A file descriptor for PipeWire that shows only this choice. The caller closes it."""
        reply = self._bus.call(_CAST, "OpenPipeWireRemote", "oa{sv}", (self.session, {}))
        return reply[0].to_raw_fd()

    def closed(self) -> bool:
        """Whether the desktop ended it, such as when the user stops the sharing."""
        return self._bus.saw_closed(self.session)

    def close(self) -> None:
        self._bus.close(self.session)


class _Bus:
    """A connection to the desktop. For one thread at a time."""

    def __init__(self) -> None:
        try:
            from jeepney.io.blocking import open_dbus_connection

            self._connection = open_dbus_connection(bus="SESSION", enable_fds=True)
        except (ImportError, OSError, KeyError, ValueError) as exc:
            raise CaptureError("no_portal", error=type(exc).__name__) from exc
        self._closed: set[str] = set()
        self._responses: dict[str, tuple[int, dict[str, Any]]] = {}
        self._ended = False

    def call(
        self, interface: str, method: str, signature: str, body: tuple[object, ...], path: str = ""
    ) -> tuple[Any, ...]:
        from jeepney import DBusAddress, HeaderFields, MessageType, new_method_call

        address = DBusAddress(path or _PATH, bus_name=_BUS_NAME, interface=interface)
        message = new_method_call(address, method, signature, body)
        serial = next(self._connection.outgoing_serial)
        try:
            self._connection.send(message, serial=serial)
            deadline = time.monotonic() + ANSWER_TIMEOUT
            while True:
                got = self._connection.receive(timeout=max(0.0, deadline - time.monotonic()))
                self._note(got)
                if got.header.fields.get(HeaderFields.reply_serial) == serial:
                    break
        except (OSError, TimeoutError) as exc:
            raise CaptureError("no_portal", error=type(exc).__name__) from exc
        if got.header.message_type is MessageType.error:
            name = str(got.header.fields.get(HeaderFields.error_name, "")).rsplit(".", 1)[-1]
            raise CaptureError("no_portal", error=name)
        return got.body

    def _note(self, message: Any) -> None:
        """Keep the signals that come while something else is waited for."""
        from jeepney import HeaderFields

        fields = message.header.fields
        path = fields.get(HeaderFields.path)
        interface, member = fields.get(HeaderFields.interface), fields.get(HeaderFields.member)
        if (interface, member) == (_REQUEST, "Response"):
            code, results = message.body
            self._responses[path] = (code, {key: value for key, (_, value) in results.items()})
        elif (interface, member) == (_SESSION, "Closed"):
            self._closed.add(path)

    def ask(
        self,
        method: str,
        signature: str,
        make: Callable[[dict[str, Any]], tuple[object, ...]],
        options: dict[str, Any],
        timeout: float = ANSWER_TIMEOUT,
    ) -> dict[str, Any]:
        """Call a method that answers later, with a signal."""
        name = f"recslot{uuid4().hex}"
        path = self.call(_CAST, method, signature, make({**options, "handle_token": ("s", name)}))[
            0
        ]
        deadline = time.monotonic() + timeout
        while path not in self._responses:
            try:
                self._note(self._connection.receive(timeout=max(0.0, deadline - time.monotonic())))
            except TimeoutError:
                raise CaptureError("not_chosen") from None
            except OSError as exc:
                raise CaptureError("no_portal", error=type(exc).__name__) from exc
        code, results = self._responses.pop(path)
        if code:
            raise CaptureError("not_chosen" if code == _CANCELLED else "cast_ended")
        return results

    def number(self, name: str) -> int:
        interface = "org.freedesktop.DBus.Properties"
        return int(self.call(interface, "Get", "ss", (_CAST, name))[0][1])

    def saw_closed(self, session: str) -> bool:
        while not self._ended:
            try:
                self._note(self._connection.receive(timeout=0))
            except TimeoutError:
                break
            except OSError:
                self._ended = True
        return self._ended or session in self._closed

    def close(self, session: str = "") -> None:
        with contextlib.suppress(CaptureError, OSError):
            if session and not self._ended and session not in self._closed:
                self.call(_SESSION, "Close", "", (), session)
        self._ended = True
        with contextlib.suppress(OSError):
            self._connection.close()


@contextlib.contextmanager
def awake() -> Generator[None, None, None]:
    """Ask the desktop not to sleep, lock or turn off the display until the block exits.

    It ends with the connection, so also if recslot is killed.
    """
    bus = None
    with contextlib.suppress(CaptureError):  # a recording that may be cut short is better than none
        bus = _Bus()
        reason = {"reason": ("s", "recslot")}
        # One by one: without GNOME's session manager the desktop refuses both if one is refused.
        for what in (_IDLE, _SUSPEND):
            bus.call(_INHIBIT, "Inhibit", "sua{sv}", ("", what, reason))
    try:
        yield
    finally:
        if bus is not None:
            bus.close()


def open_cast(kind: int, token: str = "") -> Cast:
    """Have the user choose a screen or a window; with a token, the one it stands for.

    Returns when the user has chosen. Raises CaptureError if nothing was.
    """
    bus = _Bus()
    try:
        version = bus.number("version")
        if not bus.number("AvailableSourceTypes") & kind:
            raise CaptureError("cast_kind")
        session = bus.ask(
            "CreateSession",
            "a{sv}",
            lambda options: (options,),
            {"session_handle_token": ("s", f"recslot{uuid4().hex}")},
        )["session_handle"]
        choice: dict[str, Any] = {"types": ("u", kind), "multiple": ("b", False)}
        if bus.number("AvailableCursorModes") & _POINTER_IN_PICTURE:
            choice["cursor_mode"] = ("u", _POINTER_IN_PICTURE)
        if version >= _OLDEST_WITH_TOKEN:
            choice["persist_mode"] = ("u", _KEEP_UNTIL_REVOKED)
            if token:
                choice["restore_token"] = ("s", token)
        bus.ask("SelectSources", "oa{sv}", lambda options: (session, options), choice)
        results = bus.ask(
            "Start", "osa{sv}", lambda options: (session, "", options), {}, CHOICE_TIMEOUT
        )
        streams = results.get("streams") or []
        if not streams:
            raise CaptureError("not_chosen")
        node, _ = streams[0]
        return Cast(int(node), kind, str(results.get("restore_token", "")), session, bus)
    except BaseException:
        bus.close()
        raise
