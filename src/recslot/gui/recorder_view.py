"""The part of the form that chooses the recorder, and what recslot itself records and where."""

import time
from collections.abc import Callable

import flet as ft

from recslot.config import (
    FFMPEG,
    NVIDIA,
    SCREENCAPTUREKIT,
    RecorderConfig,
    default_recorder,
    recorders,
)
from recslot.gui.session import FormError, FormValues
from recslot.home import hide_home
from recslot.i18n import t
from recslot.screens import (
    Displays,
    Window,
    Windows,
    WindowTarget,
    list_displays,
    list_windows,
)

# How often the list of windows is read again.
REFRESH_SECONDS = 1.0
TITLE_LENGTH = 60
DISPLAY = "display"
WINDOW = "window"
SOUND_ON = "on"
SOUND_OFF = "off"
OWN_PROGRAM = "flet.exe"
RECORDER_NAMES = {
    NVIDIA: "NVIDIA App",
    FFMPEG: "ffmpeg",
    SCREENCAPTUREKIT: "ScreenCaptureKit",
}


def window_text(window: Window) -> str:
    """How a window is named in the list: its program, its title and its size."""
    title = window.title
    if len(title) > TITLE_LENGTH:
        title = title[: TITLE_LENGTH - 1] + "…"
    program = window.program.rsplit(".", 1)[0]
    name = f"{program}: {title}" if program else title
    if window.minimized:
        return t("gui.recorder.minimized", name=name)
    return t("gui.recorder.window_size", name=name, width=window.width, height=window.height)


class RecorderPanel:
    """The controls and their state. ``on_change`` is called when the form must be laid out anew."""

    def __init__(
        self,
        config: RecorderConfig,
        *,
        selector_width: int,
        on_event: Callable[[str], None],
        on_change: Callable[[], None],
        on_pick_folder: Callable[[ft.Event[ft.IconButton]], object],
        windows: Windows = list_windows,
        displays: Displays = list_displays,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._on_event = on_event
        self._on_change = on_change
        self._windows = windows
        self._displays = displays
        self._monotonic = monotonic
        self._next_refresh = 0.0
        self._chosen: Window | None = None
        self._shown: list[Window] | None = None
        self._closed = False

        self.recorder = ft.Dropdown(
            label=t("gui.recorder.recorder"),
            value=config.name,
            options=[
                ft.DropdownOption(key=name, text=RECORDER_NAMES[name]) for name in recorders()
            ],
            dense=True,
            expand=True,
            text_size=13,
            on_select=self._select_recorder,
        )
        self.kind = ft.SegmentedButton(
            segments=[
                ft.Segment(value=DISPLAY, label=ft.Text(t("gui.recorder.whole_screen"))),
                ft.Segment(value=WINDOW, label=ft.Text(t("gui.recorder.window"))),
            ],
            selected=[DISPLAY],
            on_change=self._select_kind,
            width=selector_width,
        )
        self.display = ft.Dropdown(
            label=t("gui.recorder.display"), dense=True, expand=True, text_size=13
        )
        self.window = ft.Dropdown(
            label=t("gui.recorder.window"),
            dense=True,
            expand=True,
            text_size=13,
            visible=False,
            tooltip=t("gui.recorder.window_hint"),
            on_select=self._select_window,
        )
        self.window_error = ft.Text(
            t("gui.recorder.closed"), color=ft.Colors.ERROR, size=12, visible=False
        )
        self.sound = ft.Dropdown(
            label=t("gui.recorder.sound"),
            value=SOUND_ON if config.sound else SOUND_OFF,
            dense=True,
            expand=True,
            text_size=13,
        )
        self.folder = ft.TextField(
            label=t("gui.form.recording_folder"),
            value=hide_home(str(config.save_folder)),
            dense=True,
            expand=True,
        )
        title = ft.Text(t("gui.recorder.source"), size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        # A row of its own for the name of the window, which is long.
        self.source = ft.Column(
            [
                title,
                ft.Row([self.kind, self.sound], spacing=12),
                ft.Row([self.display, self.window]),
                self.window_error,
            ],
            spacing=8,
        )
        self.folder_row = ft.Row(
            [
                self.folder,
                ft.IconButton(
                    ft.Icons.FOLDER_OPEN,
                    tooltip=t("gui.pick_folder"),
                    on_click=on_pick_folder,  # type: ignore[arg-type]
                ),
            ]
        )
        self._refresh_displays()
        self._layout()

    @property
    def records_itself(self) -> bool:
        """Whether recslot starts the recording itself, which is so without NVIDIA App."""
        return self.recorder.value != NVIDIA

    @property
    def _with_window(self) -> bool:
        return self.kind.selected == [WINDOW]

    def fill(self, values: FormValues) -> FormValues:
        """Put the choices into ``values``. Raises FormError if no window can be recorded."""
        values.recorder = self.recorder.value or default_recorder()
        if not self.records_itself:
            return values
        values.sound = self.sound.value != SOUND_OFF
        values.save_dir = self.folder.value or ""
        if not self._with_window:
            values.display = int(self.display.value or 0)
            return values
        self.refresh(force=True)
        if self._chosen is None:
            raise FormError(t("form.error.no_window"))
        if self._closed:
            raise FormError(t("gui.recorder.closed"))
        chosen = self._chosen
        values.window = WindowTarget(chosen.title, chosen.program, chosen.handle)
        return values

    def apply_config(self, before: RecorderConfig, after: RecorderConfig) -> None:
        """Follow new settings where the form still shows the old ones."""
        if self.recorder.value == before.name:
            self.recorder.value = after.name
        if (self.sound.value == SOUND_ON) == before.sound:
            self.sound.value = SOUND_ON if after.sound else SOUND_OFF
        if self.folder.value == hide_home(str(before.save_folder)):
            self.folder.value = hide_home(str(after.save_folder))
        self._layout()

    def refresh(self, force: bool = False) -> bool:
        """Follow windows being opened and closed; True if the list changed."""
        if not self.records_itself or not self._with_window:
            return False
        now = self._monotonic()
        if not force and now < self._next_refresh:
            return False
        self._next_refresh = now + REFRESH_SECONDS
        windows = [w for w in self._windows() if not _is_own(w)]
        # By name: the front-to-back order would change with every click.
        windows.sort(key=lambda w: (w.program.lower(), w.title.lower(), w.handle))
        if windows == self._shown:
            return False
        self._shown = windows
        options = [
            ft.DropdownOption(
                key=str(window.handle), text=window_text(window), disabled=window.minimized
            )
            for window in windows
        ]
        chosen = self._chosen
        if chosen is not None:
            now_there = next((w for w in windows if w.handle == chosen.handle), None)
            self._closed = now_there is None
            if now_there is not None:
                self._chosen = now_there  # its title may have changed
            else:
                name = window_text(chosen)
                options.insert(
                    0, ft.DropdownOption(key=str(chosen.handle), text=name, disabled=True)
                )
        self.window.options = options
        self.window_error.visible = self._closed
        return True

    def _refresh_displays(self) -> None:
        displays = self._displays()
        self.display.options = [
            ft.DropdownOption(
                key=str(display.number),
                text=t(
                    "gui.recorder.main_display" if display.primary else "gui.recorder.display_size",
                    number=display.number,
                    width=display.width,
                    height=display.height,
                ),
            )
            for display in displays
        ]
        main = next((d for d in displays if d.primary), displays[0] if displays else None)
        if self.display.value not in {str(d.number) for d in displays}:
            self.display.value = str(main.number) if main is not None else None

    def _layout(self) -> None:
        for control in (self.source, self.folder_row):
            control.visible = self.records_itself
        self.display.visible = not self._with_window
        self.window.visible = self._with_window
        self.window_error.visible = self._with_window and self._closed
        # Windows gives the sound per program, which nobody would guess from "This program".
        self.sound.tooltip = t("gui.recorder.sound_hint") if self._with_window else None
        what = "sound_program" if self._with_window else "sound_pc"
        self.sound.options = [
            ft.DropdownOption(key=SOUND_ON, text=t(f"gui.recorder.{what}")),
            ft.DropdownOption(key=SOUND_OFF, text=t("gui.recorder.no_sound")),
        ]

    def _changed(self) -> None:
        self._refresh_displays()
        self._shown = None
        self.refresh(force=True)
        self._layout()
        self._on_change()

    def _select_recorder(self, e: ft.Event[ft.Dropdown]) -> None:
        self._on_event(f"recorder: {self.recorder.value}")
        self._changed()

    def _select_kind(self, e: ft.Event[ft.SegmentedButton]) -> None:
        self._on_event(f"record: {self.kind.selected[0]}")
        self._changed()

    def _select_window(self, e: ft.Event[ft.Dropdown]) -> None:
        handle = self.window.value
        self._chosen = next((w for w in self._shown or [] if str(w.handle) == handle), self._chosen)
        self._shown = None  # drops the entry of a closed window
        self.refresh(force=True)
        self._on_change()


def _is_own(window: Window) -> bool:
    return window.program.lower() == OWN_PROGRAM and window.title == "recslot"
