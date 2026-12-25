"""The part of the form that chooses the recorder, and what recslot itself records and where."""

import time
from collections.abc import Callable

import flet as ft

from recslot import config as config_module
from recslot import x11
from recslot.captureerror import CaptureError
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
from recslot.portal import TokenStore, on_wayland
from recslot.sckrecord import check_allowed, mac_screen
from recslot.screens import (
    Display,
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
OWN_PROGRAMS = ("flet.exe", "flet", "recslot")  # Windows, then macOS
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
    program = window.program
    if program.lower().endswith(".exe"):
        program = program[:-4]
    name = f"{program}: {title}" if program else title
    if window.minimized:
        # macOS does not tell a minimized window from one on another desktop.
        away = "hidden" if config_module.on_mac() else "minimized"
        return t(f"gui.recorder.{away}", name=name)
    return t("gui.recorder.window_size", name=name, width=window.width, height=window.height)


def mac_sources() -> tuple[Windows, Displays]:
    """The lists on a Mac. They raise CaptureError if recslot may not look at the screen.

    macOS is made to ask the user at most once, not each time the list is read again.
    """
    screen = mac_screen()
    refused: list[CaptureError] = []

    def check() -> None:
        # A program must be started again to get the permission, so the answer stays.
        if refused:
            raise refused[0]
        try:
            check_allowed(screen)
        except CaptureError as exc:
            refused.append(exc)
            raise

    def windows() -> list[Window]:
        check()
        return screen.windows()

    def displays() -> list[Display]:
        check()
        return screen.displays()

    return windows, displays


def system_sources() -> tuple[Windows, Displays]:
    """What lists the windows and displays of this system."""
    if config_module.on_mac():
        return mac_sources()
    if on_wayland():  # it tells no program; the dialog of the desktop lets the user choose
        return list, list
    if config_module.on_linux():
        return x11.list_windows, x11.list_displays
    return list_windows, list_displays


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
        windows: Windows | None = None,
        displays: Displays | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        tokens: TokenStore | None = None,
    ) -> None:
        self._on_event = on_event
        self._on_change = on_change
        if windows is None or displays is None:
            windows, displays = system_sources()
        self._by_dialog = on_wayland()
        self._tokens = tokens or TokenStore()
        self._windows = windows
        self._displays = displays
        self._problem = ""  # why nothing can be listed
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
        self.dialog_note = ft.Text(
            size=12, color=ft.Colors.ON_SURFACE_VARIANT, expand=True, visible=False
        )
        self.choose_again = ft.TextButton(
            t("gui.recorder.choose_again"), visible=False, on_click=self._forget_screen
        )
        self.window_error = ft.Text("", color=ft.Colors.ERROR, size=12, visible=False)
        self.sound = ft.Dropdown(
            label=t("gui.recorder.sound"),
            value=SOUND_ON if config.sound else SOUND_OFF,
            on_select=self._select_sound,
            dense=True,
            expand=True,
            text_size=13,
        )
        self.mute = ft.Checkbox(
            label=t("gui.recorder.mute"),
            value=config.mute,
            tooltip=t("gui.recorder.mute_hint"),
            visible=config_module.on_mac(),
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
                ft.Row([self.dialog_note, self.choose_again], visible=self._by_dialog),
                self.window_error,
                self.mute,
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
        values.mute = bool(self.mute.value) if config_module.on_mac() else None
        values.save_dir = self.folder.value or ""
        if self._by_dialog:
            values.window = WindowTarget("") if self._with_window else None
            return values
        if not self._with_window:
            if self._problem:
                raise FormError(self._problem)
            values.display = int(self.display.value or 0)
            return values
        self.refresh(force=True)
        if self._problem:
            raise FormError(self._problem)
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
        if bool(self.mute.value) == before.mute:
            self.mute.value = after.mute
        if self.folder.value == hide_home(str(before.save_folder)):
            self.folder.value = hide_home(str(after.save_folder))
        self._layout()

    def refresh(self, force: bool = False) -> bool:
        """Follow windows being opened and closed; True if the list changed."""
        if self._by_dialog:  # a screen may have been chosen since
            before_note = self.dialog_note.value
            self._show_dialog_note()
            return self.dialog_note.value != before_note
        if not self.records_itself or not self._with_window:
            return False
        now = self._monotonic()
        if not force and now < self._next_refresh:
            return False
        self._next_refresh = now + REFRESH_SECONDS
        before, self._problem = self._problem, ""
        try:
            windows = [w for w in self._windows() if not _is_own(w)]
        except CaptureError as exc:
            self._problem = exc.reason()
            self._show_note()
            return self._problem != before
        # By name: the front-to-back order would change with every click.
        windows.sort(key=lambda w: (w.program.lower(), w.title.lower(), w.handle))
        if windows == self._shown and not before:
            return False
        self._shown = windows
        options = [
            ft.DropdownOption(
                key=str(window.handle),
                text=window_text(window),
                # On a Mac it may be a window in full screen, which has a desktop of its own.
                disabled=window.minimized and not config_module.on_mac(),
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
        self._show_note()
        return True

    def _show_note(self) -> None:
        """What stands in the way of recording the choice, if anything does."""
        note, color = self._problem, ft.Colors.ERROR
        if not note and self._with_window and self._chosen is not None:
            if self._closed:
                note = t("gui.recorder.closed")
            elif self._chosen.minimized and config_module.on_mac():
                note, color = t("gui.recorder.show_it"), ft.Colors.TERTIARY
        self.window_error.value = note
        self.window_error.color = color
        self.window_error.visible = bool(note)

    def _refresh_displays(self) -> None:
        self._problem = ""
        try:
            displays = self._displays()
        except CaptureError as exc:
            self._problem = exc.reason()
            displays = []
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
        self.display.visible = not self._with_window and not self._by_dialog
        self.window.visible = self._with_window and not self._by_dialog
        if self._by_dialog:
            self._show_dialog_note()
        self._show_note()
        self._show_sound_hint()
        # Linux has no sound per program here.
        per_program = self._with_window and not config_module.on_linux()
        what = "sound_program" if per_program else "sound_pc"
        self.sound.options = [
            ft.DropdownOption(key=SOUND_ON, text=t(f"gui.recorder.{what}")),
            ft.DropdownOption(key=SOUND_OFF, text=t("gui.recorder.no_sound")),
        ]

    def _show_dialog_note(self) -> None:
        """When the dialog of the desktop asks what to record."""
        known = not self._with_window and bool(self._tokens.read())
        which = "window" if self._with_window else "same_screen" if known else "screen"
        self.dialog_note.value = t(f"gui.recorder.dialog_{which}")
        self.dialog_note.visible = True
        self.choose_again.visible = known

    def _forget_screen(self, e: ft.Event[ft.TextButton]) -> None:
        self._on_event("choose the screen again")
        self._tokens.forget()
        self._show_dialog_note()
        self._on_change()

    def _show_sound_hint(self) -> None:
        # Windows gives the sound per program, which nobody would guess from "This program".
        # On Linux it is always the sound of everything.
        everything = config_module.on_mac() or config_module.on_linux()
        per_program = self._with_window and not config_module.on_linux()
        hint = t("gui.recorder.sound_hint") if per_program else None
        if hint is None and everything and self.sound.value == SOUND_ON:
            hint = t("gui.recorder.sound_all_hint")
        self.sound.tooltip = hint

    def _select_sound(self, e: ft.Event[ft.Dropdown]) -> None:
        self._show_sound_hint()
        self._on_change()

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
    return window.program.lower() in OWN_PROGRAMS and window.title == "recslot"
