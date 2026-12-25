"""The dialogs of Linux for choosing a file or a folder.

They belong to the desktop, which shows them over D-Bus. A system without a desktop, such as
Ubuntu in WSL, lacks them until the packages are installed.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Any

# The names in the errors of D-Bus; SocketException: no D-Bus runs at all.
_MISSING = ("org.freedesktop.portal", "ServiceUnknown", "UnknownInterface", "SocketException")


class LinuxPicker:
    """``picker`` is the one of Flet; ``missing`` is called where the desktop has no dialogs."""

    def __init__(self, picker: Any, missing: Callable[[], None]) -> None:
        self._picker = picker
        self._missing = missing

    async def get_directory_path(self, **options: Any) -> str | None:
        return await self._ask(self._picker.get_directory_path(**options))

    async def pick_files(self, **options: Any) -> Sequence[Any]:
        return await self._ask(self._picker.pick_files(**options)) or []

    async def _ask(self, dialog: Awaitable[Any]) -> Any:
        try:
            return await dialog
        except Exception as exc:  # Flet has no type of its own for what its program reports
            if not any(name in str(exc) for name in _MISSING):
                raise
            self._missing()
            return None
