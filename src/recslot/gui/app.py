"""Flet GUI: set the ``recslot run`` options in a form and start the reservation."""

import asyncio
import os
import queue
import re
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import flet as ft

from recslot import __version__, capture
from recslot import config as config_module
from recslot.config import (
    DEFAULT_HOTKEY,
    DEFAULT_LEAD,
    Config,
    ConfigError,
    default_config_path,
    load_config,
    parse_config,
)
from recslot.crop import AUTO_CROP, JobStatus, preset_label
from recslot.discord_bot import (
    ENV_BOT_TOKEN,
    BotError,
    BotState,
    DiscordBot,
    resolve_bot_settings,
)
from recslot.gui import macapp, taskbar
from recslot.gui.cropselect_view import CropSelectDialog
from recslot.gui.linuxpicker import LinuxPicker
from recslot.gui.macpicker import MacPicker, cache_dir
from recslot.gui.queue_view import QueueView, Recording, RecordingState
from recslot.gui.recorder_view import RecorderPanel
from recslot.gui.session import (
    DEFAULT_LOG_LEVEL,
    DEFAULT_LOG_SOURCE,
    LOG_LEVELS,
    LOG_SOURCES,
    ConfirmRequest,
    FormError,
    FormValues,
    GuiPrompter,
    Progress,
    RunSession,
    checked_crop_preset,
    checked_resize_width,
    confirm_body,
    defaults_from_config,
    describe_config,
    describe_watch_dir,
    line_level,
    line_source,
    open_folder_command,
    reveal_command,
    shows,
    shows_source,
    split_link,
    start_file_manager,
    typed_path,
)
from recslot.gui.timecheck import Check, Mark, check_duration, check_end, check_start
from recslot.gui.update import newer_version, release_url
from recslot.gui.versions import as_text, ffmpeg_version, tool_versions
from recslot.home import hide_home
from recslot.i18n import (
    LANGUAGE_NAMES,
    LANGUAGES,
    LanguageError,
    choose_language,
    current_language,
    set_language,
    system_language,
    t,
)
from recslot.notify import (
    DEFAULT_USERNAME,
    ENV_WEBHOOK_URL,
    EVENT_KINDS,
    DiscordNotifier,
    DiscordSettings,
    Notification,
    NotifyError,
    mask_webhook_url,
    resolve_settings,
)
from recslot.runner import Outcome
from recslot.settings import (
    SettingsForm,
    UserEnvironment,
    apply_form,
    check_new_bot_token,
    check_new_bot_user_id,
    form_from_raw,
    read_raw,
    secrets_left_over,
    settle_left_over,
    update_bot_token_env,
    update_webhook_env,
    with_saved,
)
from recslot.settings import save as save_settings
from recslot.state import Status

TICK_SECONDS = 0.25
NOTICE_SECONDS = 8.0
# A line that already starts with the run log's "[YYYY-MM-DD HH:MM:SS] ".
_STAMPED = re.compile(r"^\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\] ")
ICON = Path(__file__).parent / "assets" / "recslot.ico"
CLOSE_WAIT_SECONDS = 15.0
REPOSITORY_URL = "https://github.com/7rikazhexde/recslot"
DOCS_URLS = {
    "en": "https://7rikazhexde.github.io/recslot/",
    "ja": "https://7rikazhexde.github.io/recslot/ja/",
}
# Message keys (recslot/locales/*.toml); looked up when used, after the language is set.
SOURCE_KEYS = {
    "NVIDIA App gallery location": "gui.source.nvidia",
    "config.toml": "gui.source.config",
}
STATUS_KEYS = {
    Status.WAITING: ("gui.status.waiting", ft.Icons.SCHEDULE),
    Status.RECORDING: ("gui.status.recording", ft.Icons.FIBER_MANUAL_RECORD),
    Status.STOPPING: ("gui.status.stopping", ft.Icons.SAVE),
}
# Room on the right of a scrolling dialog, so that its scrollbar does not cover the fields.
SCROLLBAR_GUTTER = 16
# Wide enough that no label, button or NVIDIA App file name ("Desktop 2026.12.19 -
# 21.00.00.01.mp4") wraps or is cut; half of a 1920 px screen.
MIN_WIDTH = 960
# The check mark on the chosen segment makes a selector as wide as its longest label plus the
# mark, so without a fixed width it grows and shrinks with the choice.
SELECTOR_WIDTH = 268 if config_module.on_linux() else 244  # the fonts of Ubuntu are wider

# What every character of a secret looks like in the settings.
MASK = "X"
# Where the settings scroll to when a field of the bot is wrong.
BOT_SECTION = "bot"


class SecretField:
    """An entry for a secret. A saved one is never put into the window, not even masked:
    only a stand-in shows that there is one, so nothing real can be copied out of it."""

    STAND_IN = MASK * 16

    def __init__(self, label: str, hint: str, saved: bool) -> None:
        self.resting = self.STAND_IN if saved else ""
        self.control = ft.TextField(
            label=label,
            hint_text=hint,
            value=self.resting,
            password=True,
            obscuring_character=MASK,
            on_focus=self._focus,
            error_max_lines=3,  # the reason is long, and the field half the width
            on_blur=self._blur,
            dense=True,
            expand=True,
        )

    def typed(self) -> str:
        """What was entered, or "" for no change."""
        # A paste can arrive before the stand-in is cleared.
        return (self.control.value or "").replace(self.STAND_IN, "").strip()

    def block(self, blocked: bool) -> None:
        self.control.disabled = blocked
        self.control.value = "" if blocked else self.resting

    def _focus(self, e: ft.Event[ft.TextField]) -> None:
        if self.control.value == self.STAND_IN:
            self.control.value = ""
            self.control.update()

    def _blur(self, e: ft.Event[ft.TextField]) -> None:
        if not self.control.value and not self.control.disabled:
            self.control.value = self.resting
            self.control.update()


# Below this page height the countdown is smaller, and an open log leaves the list of
# videos room for one line only: the list shrank to nothing at the minimum height.
SHORT_HEIGHT = 760

MARK_KEYS = {
    Mark.NEXT_DAY: "gui.form.mark_next_day",
    Mark.PAST: "gui.form.mark_past",
    Mark.ERROR: "gui.form.mark_error",
}
OUTCOME_KEYS = {
    Outcome.COMPLETED: "gui.outcome.completed",
    Outcome.STOPPED: "gui.outcome.stopped",
    Outcome.CANCELLED: "gui.outcome.cancelled",
    Outcome.INTERRUPTED: "gui.outcome.interrupted",
    Outcome.ENDED_EARLY: "gui.outcome.ended_early",
    Outcome.FAILED: "gui.outcome.failed",
}


def format_remaining(seconds: int) -> str:
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _keyed(key: str, control: ft.Column) -> ft.Column:
    """Give a control a key that the column around it can scroll to."""
    control.key = ft.ScrollKey(key)
    return control


def _section(title: str, *controls: ft.Control, gap: int = 6) -> ft.Column:
    """Return a titled group; ``gap`` is the space between its controls."""
    title_text = ft.Text(title, size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    if gap == 6:
        return ft.Column([title_text, *controls], spacing=6)
    return ft.Column([title_text, ft.Column(list(controls), spacing=gap)], spacing=6)


def _choice_row(selector: ft.SegmentedButton, *fields: ft.Control) -> ft.Row:
    """Return a selector with the field of its choice beside it.

    The height is fixed, so the form below stays where it is when a field appears.
    """
    return ft.Row([selector, *fields], spacing=12, height=40)


class RecslotApp:
    def __init__(
        self,
        page: ft.Page,
        config: Config,
        config_error: str | None,
        config_path: Path | None = None,
        environment: UserEnvironment | None = None,
    ) -> None:
        self.page = page
        self.config = config
        self.config_path = config_path or default_config_path()
        self.environment = environment or UserEnvironment()
        self.lines: queue.Queue[str] = queue.Queue()
        self.ask_queue: queue.Queue[ConfirmRequest] = queue.Queue()
        self.dismiss_queue: queue.Queue[ConfirmRequest] = queue.Queue()
        self.finished: queue.Queue[tuple[Outcome | None, str | None]] = queue.Queue()
        self.updates: queue.Queue[str] = queue.Queue()
        self.bot_events: queue.Queue[tuple[str, str]] = queue.Queue()
        self.bot: DiscordBot | None = None
        self.bot_problem = ""  # why the bot is off although a token is set
        self.bot_connected = False
        self.bot_notices = 0  # how many of the warnings shown are about the bot
        self.open_request: ConfirmRequest | None = None
        self.closing = False
        self.last_result = ""  # how the last run ended; the log may be closed

        self.session = RunSession(
            config,
            on_line=self.lines.put,
            on_finish=lambda outcome, error: self.finished.put((outcome, error)),
            prompter=GuiPrompter(ask=self.ask_queue.put, dismiss=self.dismiss_queue.put),
        )
        picker = ft.FilePicker()
        self.picker: Any = picker
        if config_module.on_mac():
            self.picker = MacPicker(picker)
        elif config_module.on_linux():
            self.picker = LinuxPicker(picker, lambda: self._show_error(t("gui.dialog.missing")))
        self._build(defaults_from_config(config))
        if config_error:
            self._log(t("gui.log.config_unreadable", error=config_error), "warn")
        if left := secrets_left_over(self.environment):
            self._log(t("gui.log.secrets_left", names=", ".join(left)), "warn")
        self._log_config("settings at startup")

    # ------------------------------------------------------------------ layout

    def _build(self, defaults: FormValues) -> None:
        page = self.page
        page.title = "recslot"
        page.theme = ft.Theme(color_scheme_seed=ft.Colors.INDIGO)
        page.dark_theme = ft.Theme(color_scheme_seed=ft.Colors.INDIGO)
        page.theme_mode = ft.ThemeMode.SYSTEM
        page.padding = 20
        # Wide enough for the log header (filter, copy and clear) on one line.
        page.window.width = 1000
        # Tall enough to show the whole form (down to the Discord checkbox) without scrolling.
        page.window.height = 960
        page.window.min_width = MIN_WIDTH
        page.window.min_height = 600
        page.window.prevent_close = True
        if ICON.is_file():
            page.window.icon = str(ICON)
        self.crop_select: CropSelectDialog | None = None
        page.window.on_event = self._on_window_event

        self.start_mode = ft.SegmentedButton(
            segments=[
                ft.Segment(value="now", label=ft.Text(t("gui.form.start_now"))),
                ft.Segment(value="time", label=ft.Text(t("gui.form.start_at_time"))),
            ],
            selected=["now"],
            on_change=self._on_mode_change,
            width=SELECTOR_WIDTH,
        )
        self.start_time = ft.TextField(
            label=t("gui.form.start_time"),
            hint_text="21:00 / 21:00:30",
            dense=True,
            expand=True,
            visible=False,
        )
        self.stop_mode = ft.SegmentedButton(
            segments=[
                ft.Segment(value="duration", label=ft.Text(t("gui.form.duration"))),
                ft.Segment(value="end", label=ft.Text(t("gui.form.end_time"))),
            ],
            selected=["duration"],
            on_change=self._on_mode_change,
            width=SELECTOR_WIDTH,
        )
        self.duration = ft.TextField(
            label=t("gui.form.duration"), hint_text="1h30m / 90m / 45s", dense=True, expand=True
        )
        self.end_time = ft.TextField(
            label=t("gui.form.end_time"), hint_text="22:30", dense=True, expand=True, visible=False
        )
        self.margin = ft.TextField(
            label=t("gui.form.margin"),
            value=defaults.margin,
            hint_text="2 / 1.5 / 2s",
            dense=True,
            expand=True,
        )
        self.hotkey = ft.TextField(
            label=t("gui.form.hotkey"),
            value=defaults.hotkey,
            hint_text="alt+f9",
            dense=True,
            expand=True,
        )
        self.stop_hotkey = ft.TextField(
            label=t("gui.form.stop_hotkey"),
            value=defaults.stop_hotkey,
            hint_text=t("gui.form.stop_hotkey_hint"),
            dense=True,
            expand=True,
        )
        self.recorder_panel = RecorderPanel(
            self.config.recorder,
            selector_width=SELECTOR_WIDTH,
            on_event=self._event,
            on_change=self._refresh_recorder,
            on_pick_folder=self._pick_save_folder,
        )
        # Where NVIDIA App saves; changed in NVIDIA App only (a hint says how).
        self.watch_dir_text = ft.Text(
            selectable=True, size=13, tooltip=t("gui.watch_dir.change_hint")
        )
        self.watch_dir_badge = ft.Container(
            content=ft.Text("", size=11),
            padding=ft.Padding.symmetric(horizontal=8, vertical=2),
            border_radius=8,
        )
        self.output_dir = ft.TextField(
            label=t("gui.form.output_dir"),
            hint_text=t("gui.form.output_dir_hint"),
            dense=True,
            expand=True,
        )
        self.assume_yes = ft.Checkbox(label=t("gui.form.assume_yes"), on_change=self._on_checkbox)
        self.dry_run = ft.Checkbox(label=t("gui.form.dry_run"), on_change=self._on_checkbox)
        self.crop = ft.Checkbox(label=t("gui.crop.crop"), on_change=self._on_crop_toggle)
        self.crop_preset = ft.Dropdown(
            label=t("gui.crop.preset"),
            dense=True,
            # Shares the row with the button: a fixed width pushed it off a narrow window.
            expand=True,
            text_size=13,
            on_select=lambda e: self._event(f"{t('gui.crop.preset')}: {self.crop_preset.value}"),
        )
        self.crop_select_button = ft.TextButton(
            t("gui.crop.select"),
            icon=ft.Icons.CROP,
            tooltip=t("gui.crop.select_hint"),
            on_click=self._open_crop_select,
        )
        self.crop_width = ft.TextField(
            label=t("gui.crop.width"),
            hint_text="640",
            tooltip=t("gui.crop.resize_hint"),
            value=str(self.config.resize.width or ""),
            dense=True,
            width=120,
            disabled=True,
        )
        self.resize = ft.Checkbox(
            label=t("gui.crop.resize"),
            tooltip=t("gui.crop.resize_hint"),
            on_change=self._on_crop_toggle,
        )
        self.video_target = ft.TextField(
            label=t("gui.crop.video_target"),
            hint_text=t("gui.crop.video_target_hint"),
            tooltip=t("gui.crop.video_target_tooltip"),
            dense=True,
            expand=True,
        )
        self.process_button = ft.FilledTonalButton(
            t("gui.crop.process"),
            icon=ft.Icons.MOVIE_EDIT,
            tooltip=t("gui.crop.process_tooltip"),
            on_click=self._on_process,
        )
        self.cancel_crops_button = ft.OutlinedButton(
            t("gui.crop.cancel"),
            icon=ft.Icons.CANCEL,
            tooltip=t("gui.crop.cancel_tooltip"),
            on_click=self._on_cancel_crops,
            disabled=True,
        )
        self._refresh_crop()
        self.notify = ft.Checkbox(label=t("gui.notify.checkbox"), on_change=self._on_checkbox)
        # The test send lives in the right-click menu so it is not pressed by accident.
        self.notify_menu = ft.ContextMenu(content=self.notify)
        self._refresh_notify()
        self.error = ft.Text("", color=ft.Colors.ERROR, size=13, visible=False)
        # Under the start row: the field itself has a fixed height, and its own error text
        # would squeeze it.
        self.start_time_error = ft.Text("", color=ft.Colors.ERROR, size=12, visible=False)
        # Blue and not red: an end time on the next day may well be what the user wants.
        self.next_day_info = ft.Row(
            [
                ft.Icon(ft.Icons.INFO_OUTLINE, size=18),
                ft.Text(t("gui.form.next_day_info"), size=13, expand=True),
            ],
            spacing=8,
            visible=False,
        )
        self.short_warning = ft.Row(
            [
                ft.Icon(ft.Icons.WARNING_AMBER, size=18, color=ft.Colors.ERROR),
                ft.Text(t("gui.form.short"), color=ft.Colors.ERROR, size=13, expand=True),
            ],
            spacing=8,
            visible=False,
        )

        self.nvidia_folder = _section(
            t("gui.form.recording_folder"),
            ft.Row([self.watch_dir_badge, self.watch_dir_text], spacing=8, wrap=True),
        )
        panel = self.recorder_panel
        form_fields = ft.Column(
            [
                ft.Row([panel.recorder]),
                panel.source,
                _section(
                    t("gui.form.start"),
                    _choice_row(self.start_mode, self.start_time),
                    self.start_time_error,
                ),
                _section(
                    t("gui.form.stop"), _choice_row(self.stop_mode, self.duration, self.end_time)
                ),
                ft.Row([self.margin, self.hotkey, self.stop_hotkey], spacing=8),
                self.nvidia_folder,
                panel.folder_row,
                ft.Row(
                    [
                        self.output_dir,
                        ft.IconButton(
                            ft.Icons.FOLDER_OPEN,
                            tooltip=t("gui.pick_folder"),
                            on_click=self._pick_output,
                        ),
                    ]
                ),
                _section(
                    t("gui.crop.section"),
                    # One row each: a single wrapping row took four lines at this width.
                    ft.Row(
                        [
                            self.crop,
                            self.crop_preset,
                            self.crop_select_button,
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Row(
                        [self.resize, self.crop_width],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Row(
                        [
                            self.video_target,
                            ft.IconButton(
                                ft.Icons.VIDEO_FILE,
                                tooltip=t("gui.pick_video"),
                                on_click=self._pick_video_file,
                            ),
                            ft.IconButton(
                                ft.Icons.FOLDER_OPEN,
                                tooltip=t("gui.pick_folder"),
                                on_click=self._pick_video_folder,
                            ),
                        ]
                    ),
                    ft.Row([self.process_button, self.cancel_crops_button]),
                    gap=8,
                ),
                ft.Column(
                    [
                        self.assume_yes,
                        self.dry_run,
                        self.notify_menu,
                    ],
                    spacing=0,
                ),
            ],
            spacing=16,
        )
        # Always visible, as in the settings screen: on a short window the lower part
        # of the form is below the fold.
        form = ft.Column(
            [
                ft.Container(
                    content=form_fields,
                    # Room at the top for the label on the border of the first field.
                    padding=ft.Padding.only(right=SCROLLBAR_GUTTER, top=8),
                )
            ],
            scroll=ft.ScrollMode.ALWAYS,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

        self.status_icon = ft.Icon(ft.Icons.SCHEDULE, size=16, color=ft.Colors.ON_SURFACE_VARIANT)
        self.status_label = ft.Text(
            t("gui.status.idle"), size=13, color=ft.Colors.ON_SURFACE_VARIANT
        )
        self.countdown = ft.Text(
            "--:--:--", size=44, weight=ft.FontWeight.W_500, font_family="Consolas"
        )
        self.times = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.status_panel = ft.Container(
            content=ft.Column(
                [
                    ft.Row([self.status_icon, self.status_label], spacing=6),
                    self.countdown,
                    self.times,
                ],
                spacing=4,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            border_radius=16,
            padding=20,
            alignment=ft.Alignment.CENTER,
        )
        self.start_button = ft.FilledButton(
            t("gui.button.start"),
            icon=ft.Icons.PLAY_ARROW,
            on_click=self._on_start,
            expand=True,
            height=44,
        )
        self.stop_button = ft.OutlinedButton(
            t("gui.button.stop"),
            icon=ft.Icons.STOP,
            on_click=self._on_stop,
            expand=True,
            height=44,
            disabled=True,
        )
        # The whole log is one Text (of spans): a selection over separate Texts is copied
        # without line breaks, while one Text keeps the "\n" between lines.
        self.log_text = ft.Text(spans=[], size=12, font_family="Consolas")
        self.log_view = ft.ListView([self.log_text], auto_scroll=True, expand=True)
        self.log_entries: list[tuple[str, str, str]] = []  # (level, source, line)
        self.log_level = DEFAULT_LOG_LEVEL
        self.log_source = DEFAULT_LOG_SOURCE
        self.log_open = False
        self.log_toggle = ft.TextButton(
            t("gui.log.show"), icon=ft.Icons.CHEVRON_RIGHT, on_click=self._toggle_log
        )
        self.log_level_select = ft.Dropdown(
            value=DEFAULT_LOG_LEVEL,
            options=[
                ft.DropdownOption(key=key, text=t(f"gui.log_level.{key}")) for key in LOG_LEVELS
            ],
            tooltip=t("gui.log.filter_tooltip"),
            dense=True,
            expand=True,
            text_size=12,
            on_select=self._on_log_level,
        )
        self.log_source_select = ft.Dropdown(
            value=DEFAULT_LOG_SOURCE,
            options=[
                ft.DropdownOption(key=key, text=t(f"gui.log_source.{key}")) for key in LOG_SOURCES
            ],
            tooltip=t("gui.log.source_tooltip"),
            dense=True,
            expand=True,
            text_size=12,
            on_select=self._on_log_source,
        )
        self.copy_button = ft.TextButton(
            t("gui.log.copy"),
            icon=ft.Icons.CONTENT_COPY,
            tooltip=t("gui.log.copy_tooltip"),
            on_click=self._copy_log,
        )
        self.clear_button = ft.TextButton(
            t("gui.log.clear"),
            icon=ft.Icons.CLEAR_ALL,
            tooltip=t("gui.log.clear_tooltip"),
            on_click=self._clear_log,
        )
        self.clipboard = ft.Clipboard()
        self.log_buttons = ft.Row(
            [self.copy_button, self.clear_button],
            spacing=4,
            visible=False,
        )
        self.log_filters = ft.Row(
            [self.log_level_select, self.log_source_select], spacing=8, visible=False
        )
        # A closed log must not hide a warning, such as a stop key that was not sent.
        self.notice_icon = ft.Icon(ft.Icons.WARNING_AMBER, size=18)
        self.notice_text = ft.Text(
            "",
            size=12,
            max_lines=3,
            overflow=ft.TextOverflow.ELLIPSIS,
            expand=True,
        )
        self.notice_count = 0  # warnings since the log was last open
        self.notice_until: float | None = None  # when a message goes away by itself
        self.notice = ft.Container(
            content=ft.Row(
                [
                    self.notice_icon,
                    self.notice_text,
                    ft.IconButton(
                        ft.Icons.CLOSE,
                        icon_size=16,
                        tooltip=t("gui.notice.dismiss"),
                        on_click=self._dismiss_notice,
                    ),
                ],
                spacing=8,
            ),
            border_radius=12,
            padding=ft.Padding.only(left=12, right=4, top=4, bottom=4),
            visible=False,
        )
        self.saving = False  # the stop hotkey is sent, but the run has not ended
        self.queue_view = QueueView(
            on_open=lambda output: self._reveal(hide_home(str(output))),
            on_clear=self._clear_finished,
            on_cancel=self._cancel_video,
            on_copy=self._copy_name,
        )
        self.log_box = ft.Container(
            # The selection area lets a drag select across several lines.
            content=ft.SelectionArea(content=self.log_view),
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            border_radius=12,
            padding=10,
            expand=True,
            visible=False,
        )
        self.error.expand = True
        self.error_row = ft.Row(
            [
                self.error,
                ft.IconButton(
                    ft.Icons.CLOSE,
                    icon_size=16,
                    tooltip=t("gui.notice.close"),
                    on_click=self._dismiss_error,
                ),
            ],
            spacing=8,
            visible=False,
        )
        side = ft.Column(
            [
                self.status_panel,
                ft.Row([self.start_button, self.stop_button], spacing=8),
                self.next_day_info,
                self.short_warning,
                self.error_row,
                self.notice,
                self.queue_view.control,
                ft.Row(
                    [self.log_toggle, ft.Container(expand=True), self.log_buttons],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                self.log_filters,
                self.log_box,
            ],
            spacing=12,
            expand=True,
        )

        self.update_link = ft.TextButton(t("gui.update.available"), visible=False)
        header = ft.Row(
            [
                ft.Icon(ft.Icons.VIDEOCAM, color=ft.Colors.PRIMARY),
                ft.Text("recslot", size=20, weight=ft.FontWeight.W_500),
                ft.Text(t("gui.subtitle"), size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Container(expand=True),
                self.update_link,
                ft.IconButton(
                    ft.Icons.INFO_OUTLINE, tooltip=t("gui.about.title"), on_click=self._open_about
                ),
                ft.IconButton(
                    ft.Icons.SETTINGS, tooltip=t("gui.settings.title"), on_click=self._open_settings
                ),
                ft.IconButton(
                    ft.Icons.DARK_MODE,
                    tooltip=t("gui.theme_tooltip"),
                    on_click=self._toggle_theme,
                ),
            ],
            spacing=10,
        )
        body = ft.Row(
            [
                ft.Container(
                    content=form,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
                    border_radius=16,
                    padding=20,
                    expand=11,
                ),
                ft.Container(content=side, expand=10),
            ],
            spacing=16,
            expand=True,
            vertical_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        page.add(header, body)
        page.on_resize = self._on_resize
        self._fit_to_height(page.height or page.window.height)
        self._show_queue()
        self.field_values: dict[int, str] = {}
        # The time field with the cursor: the beginning of a valid time is no error there yet.
        self.typing_in: ft.TextField | None = None
        # The time field whose "(past)" reason is shown under the start button, kept up to date.
        self.error_from: ft.TextField | None = None
        for field in (self.start_time, self.end_time, self.duration):
            field.on_focus = self._on_time_focus
        self._track_fields(
            self.start_time,
            self.duration,
            self.end_time,
            self.margin,
            self.hotkey,
            self.stop_hotkey,
            self.output_dir,
            self.crop_width,
            self.video_target,
            self.recorder_panel.folder,
        )
        self._refresh_watch_dir()
        self._refresh_recorder()

    # ------------------------------------------------------------- form logic

    def _form(self) -> FormValues:
        """The form's values. Raises FormError for a checked crop/resize box left empty."""
        return FormValues(
            start_now=self.start_mode.selected == ["now"],
            start_time=self.start_time.value or "",
            use_duration=self.stop_mode.selected == ["duration"],
            duration=self.duration.value or "",
            end_time=self.end_time.value or "",
            margin=self.margin.value or "",
            hotkey=self.hotkey.value or "",
            stop_hotkey=self.stop_hotkey.value or "",
            output_dir=self.output_dir.value or "",
            assume_yes=bool(self.assume_yes.value),
            dry_run=bool(self.dry_run.value),
            notify=bool(self.notify.value),
            crop_preset=checked_crop_preset(bool(self.crop.value), self.crop_preset.value or ""),
            resize_width=checked_resize_width(
                bool(self.resize.value), self.crop_width.value or "", self.config
            ),
        )

    def _refresh_recorder(self) -> None:
        """Show what the chosen recorder needs: ffmpeg has no hotkey and nothing to confirm."""
        records_itself = self.recorder_panel.records_itself
        self.hotkey.visible = self.stop_hotkey.visible = not records_itself
        self.nvidia_folder.visible = self.assume_yes.visible = not records_itself
        self.dry_run.label = t("gui.form.dry_run_ffmpeg" if records_itself else "gui.form.dry_run")
        self.page.update()

    def _refresh_crop(self) -> None:
        """Offer the registered presets, then auto detect (always available)."""
        names = sorted(self.config.crop.presets)
        self.crop_preset.options = [
            ft.DropdownOption(key=name, text=name, tooltip=str(self.config.crop.presets[name]))
            for name in names
        ] + [
            ft.DropdownOption(
                key=AUTO_CROP, text=preset_label(AUTO_CROP), tooltip=t("gui.crop.auto_hint")
            )
        ]
        if self.crop_preset.value not in [*names, AUTO_CROP]:
            self.crop_preset.value = names[0] if names else AUTO_CROP
        self.crop.tooltip = t("gui.crop.crop_hint")
        self.crop_preset.disabled = not self.crop.value

    def _on_crop_toggle(self, e: ft.Event[ft.Checkbox]) -> None:
        self._on_checkbox(e)
        self.crop_preset.disabled = not self.crop.value
        self.crop_width.disabled = not self.resize.value
        self.page.update()

    def _on_checkbox(self, e: ft.Event[ft.Checkbox]) -> None:
        box = e.control
        self._event(f"{box.label}: {'on' if box.value else 'off'}")
        self.page.update()

    def _track_fields(self, *fields: ft.TextField) -> None:
        """Log a text field's value when the user leaves it, if it changed."""
        for text_field in fields:
            # Keyed by id(): controls are not guaranteed to be hashable.
            self.field_values[id(text_field)] = text_field.value or ""
            text_field.on_blur = self._on_field_blur

    def _on_time_focus(self, e: ft.Event[ft.TextField]) -> None:
        self.typing_in = e.control

    def _on_field_blur(self, e: ft.Event[ft.TextField]) -> None:
        if self.typing_in is e.control:
            self.typing_in = None
        self._field_changed(e.control)

    def _field_changed(self, text_field: ft.TextField) -> None:
        value = text_field.value or ""
        if self.field_values.get(id(text_field)) == value:
            return
        self.field_values[id(text_field)] = value
        self._event(f"{text_field.label}: {value or t('gui.empty')}")
        self.page.update()

    def _on_mode_change(self, e: ft.Event[ft.SegmentedButton]) -> None:
        start = "now" if self.start_mode.selected == ["now"] else "time"
        stop = "duration" if self.stop_mode.selected == ["duration"] else "end"
        self._event(f"start: {start}, stop: {stop}")
        self.start_time.visible = self.start_mode.selected == ["time"]
        use_duration = self.stop_mode.selected == ["duration"]
        self.duration.visible = use_duration
        self.end_time.visible = not use_duration
        self.page.update()

    def _refresh_watch_dir(self) -> None:
        path, source = describe_watch_dir(self.config, capture.read_gallery_dir)
        badge: ft.Text = self.watch_dir_badge.content  # type: ignore[assignment]
        if path:
            # A link that opens the folder in Explorer.
            self.watch_dir_text.value = ""
            self.watch_dir_text.spans = [
                ft.TextSpan(
                    path,
                    style=ft.TextStyle(
                        color=ft.Colors.PRIMARY, decoration=ft.TextDecoration.UNDERLINE
                    ),
                    on_click=lambda e, shown=path: self._open_folder(shown),
                )
            ]
            badge.value = t(SOURCE_KEYS[source]) if source in SOURCE_KEYS else source
            badge.color = ft.Colors.ON_SECONDARY_CONTAINER
            self.watch_dir_badge.bgcolor = ft.Colors.SECONDARY_CONTAINER
        else:
            self.watch_dir_text.spans = []
            self.watch_dir_text.value = t("gui.watch_dir.unknown")
            badge.value = t("gui.not_set")
            badge.color = ft.Colors.ON_ERROR_CONTAINER
            self.watch_dir_badge.bgcolor = ft.Colors.ERROR_CONTAINER
        self.page.update()

    def _refresh_notify(self) -> None:
        self.notify_settings, problem = self._notify_settings()
        self.notify_problem = problem
        configured = self.notify_settings is not None
        self.notify.label = t("gui.notify.checkbox" if configured else "gui.notify.not_set")
        self.notify.value = configured
        self.notify.disabled = not configured
        self.notify.tooltip = problem or t(
            "gui.notify.test_hint" if configured else "gui.notify.hint"
        )
        self.notify_menu.secondary_items = (
            [
                ft.PopupMenuItem(
                    content=t("gui.notify.test"),
                    icon=ft.Icons.SEND,
                    on_click=self._confirm_test_notification,
                )
            ]
            if configured
            else []
        )

    # --------------------------------------------------------------- settings

    def _open_about(self, e: ft.Event[ft.IconButton]) -> None:
        def close(e: ft.Event[ft.TextButton]) -> None:
            self.page.pop_dialog()

        links = [
            (t("gui.about.docs"), ft.Icons.MENU_BOOK, DOCS_URLS[current_language()]),
            (t("gui.about.releases"), ft.Icons.NEW_RELEASES_OUTLINED, f"{REPOSITORY_URL}/releases"),
            ("GitHub", ft.Icons.CODE, REPOSITORY_URL),
        ]
        self.page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(t("gui.about.title")),
                content=ft.Container(
                    width=520,
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Image(
                                        src=str(ICON.with_suffix(".png")), width=56, height=56
                                    ),
                                    ft.Column(
                                        [
                                            ft.Text("recslot", size=20, weight=ft.FontWeight.W_500),
                                            ft.Text(
                                                t("gui.about.version", version=__version__),
                                                selectable=True,
                                            ),
                                        ],
                                        spacing=0,
                                    ),
                                ],
                                spacing=16,
                            ),
                            ft.Text(t("gui.about.description")),
                            ft.Text(
                                t("gui.about.license", name="MIT"),
                                size=13,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                            ft.Row(
                                [
                                    *(
                                        ft.TextButton(label, icon=icon, url=url, tooltip=url)
                                        for label, icon, url in links
                                    ),
                                    ft.TextButton(
                                        t("gui.versions.title"),
                                        icon=ft.Icons.BUILD_OUTLINED,
                                        on_click=self._open_versions,
                                    ),
                                ],
                                spacing=4,
                            ),
                        ],
                        spacing=16,
                        tight=True,
                    ),
                ),
                actions=[ft.TextButton(t("gui.about.close"), on_click=close)],
            )
        )

    async def _open_versions(self, e: ft.Event[ft.TextButton]) -> None:
        """Show the versions of recslot and the tools it uses, above "About recslot"."""
        # Asking ffmpeg starts a process: keep the window responsive meanwhile.
        versions = tool_versions(await asyncio.to_thread(ffmpeg_version))
        missing = t("gui.versions.missing")

        async def copy(e: ft.Event[ft.TextButton]) -> None:
            await self.clipboard.set(as_text(versions, missing))
            # Confirm on the button: a SnackBar would lie on top of this dialog, and
            # "Close" would then close the SnackBar.
            copy_button.content = t("gui.versions.copied")
            copy_button.icon = ft.Icons.CHECK
            self.page.update()

        def close(e: ft.Event[ft.TextButton]) -> None:
            self.page.pop_dialog()

        copy_button = ft.TextButton(
            t("gui.versions.copy"), icon=ft.Icons.CONTENT_COPY, on_click=copy
        )
        self.page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(t("gui.versions.title")),
                content=ft.Container(
                    width=400,
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text(name, width=90, color=ft.Colors.ON_SURFACE_VARIANT),
                                    ft.Text(version or missing, selectable=True, expand=True),
                                ]
                            )
                            for name, version in versions
                        ],
                        spacing=8,
                        tight=True,
                    ),
                ),
                actions=[copy_button, ft.TextButton(t("gui.about.close"), on_click=close)],
            )
        )

    def _open_settings(self, e: ft.Event[ft.IconButton]) -> None:
        self._event("button: settings")
        try:
            raw = read_raw(self.config_path)
            problem = ""
        except ConfigError as exc:
            raw, problem = {}, t("gui.settings.unreadable", error=exc)
        values = form_from_raw(raw)

        def field(label: str, value: str, hint: str = "", tooltip: str = "") -> ft.TextField:
            # expand: share the row's width instead of overflowing the dialog.
            return ft.TextField(
                label=label,
                value=value,
                hint_text=hint,
                tooltip=tooltip or None,
                dense=True,
                expand=True,
            )

        hotkey = field(t("gui.settings.hotkey"), values.hotkey, DEFAULT_HOTKEY, "hotkey")
        stop_hotkey = field(
            t("gui.form.stop_hotkey"),
            values.stop_hotkey,
            t("gui.settings.stop_hotkey_hint"),
            "stop_hotkey",
        )
        watch_dir = field(
            t("gui.form.recording_folder"),
            values.watch_dir,
            t("gui.settings.watch_dir_hint"),
            "watch_dir",
        )
        lead = field(t("gui.settings.lead"), values.lead, str(DEFAULT_LEAD), "lead")
        margin = field(t("gui.settings.margin"), values.margin, "2 / 1.5 / 2s", "margin")
        username = field(
            t("gui.settings.username"), values.discord_username, DEFAULT_USERNAME, "username"
        )
        mention = field(
            t("gui.settings.mention"),
            values.discord_mention,
            t("gui.settings.mention_hint"),
            "mention",
        )
        events = {
            kind: ft.Checkbox(label=t(f"gui.event.{kind}"), value=kind in values.discord_events)
            for kind in EVENT_KINDS
        }
        language = ft.Dropdown(
            label=t("gui.settings.language"),
            value=values.language,
            options=[ft.DropdownOption(key="", text=t("gui.settings.language_auto"))]
            + [ft.DropdownOption(key=code, text=LANGUAGE_NAMES[code]) for code in LANGUAGES],
            tooltip=t("gui.settings.language_hint"),
            dense=True,
            width=260,
            text_size=13,
        )
        env_url = self.environment.read(ENV_WEBHOOK_URL)
        env_token = self.environment.read(ENV_BOT_TOKEN)
        # On Linux only the user can set these variables, so there are no fields for them.
        can_save = not config_module.on_linux()
        left = secrets_left_over(self.environment)
        left_choice = ft.Dropdown(
            label=t("gui.settings.left"),
            value="",
            options=[
                ft.DropdownOption(key="", text=t("gui.settings.left_keep")),
                ft.DropdownOption(key="move", text=t("gui.settings.left_move")),
                ft.DropdownOption(key="delete", text=t("gui.settings.left_delete")),
            ],
            dense=True,
            text_size=13,
            visible=bool(left),
        )
        file_url = self.config.discord.webhook_url if self.config.discord else None
        new_url = ft.TextField(
            label=t("gui.settings.new_url"),
            hint_text=t("gui.settings.new_url_hint"),
            password=True,
            obscuring_character=MASK,
            dense=True,
            visible=can_save,
        )

        def remove_url_changed(e: ft.Event[ft.Checkbox]) -> None:
            # Either a new one or none: never both at once.
            new_url.disabled = bool(remove_url.value)
            new_url.value = ""
            self.page.update()

        remove_url = ft.Checkbox(
            label=t("gui.settings.remove_url"),
            visible=can_save and env_url is not None,
            on_change=remove_url_changed,
        )
        new_token = SecretField(
            t("gui.settings.new_token"),
            t("gui.settings.new_url_hint"),
            saved=bool(env_token or self.config.bot.token),
        )
        new_token.control.visible = can_save
        bot_user_id = SecretField(
            t("gui.settings.bot_user_id"),
            t("gui.settings.new_url_hint"),
            saved=bool(values.bot_user_id),
        )

        def remove_bot_changed(e: ft.Event[ft.Checkbox]) -> None:
            for secret in (new_token, bot_user_id):
                secret.block(bool(remove_bot.value))
            self.page.update()

        remove_bot = ft.Checkbox(
            label=t("gui.settings.remove_bot"),
            visible=bool((can_save and env_token) or values.bot_user_id),
            on_change=remove_bot_changed,
        )

        def chosen_user_id() -> str:
            if remove_bot.value:
                return ""
            return bot_user_id.typed() or values.bot_user_id

        error = ft.Text(problem, color=ft.Colors.ERROR, size=13, visible=bool(problem))
        crop_width = field(
            t("gui.settings.resize_width"),
            values.resize_width,
            t("gui.settings.resize_width_hint"),
            "width",
        )
        preset_rows: list[tuple[ft.TextField, ft.TextField]] = []
        preset_list = ft.Column(spacing=6)

        def add_preset_row(name: str = "", rect: str = "") -> None:
            name_field = ft.TextField(
                label=t("gui.settings.preset_name"),
                value=name,
                hint_text="ip",
                dense=True,
                width=140,
            )
            rect_field = field(t("gui.settings.preset_rect"), rect, "912:509:44:314")
            pair = (name_field, rect_field)

            def remove(e: ft.Event[ft.IconButton]) -> None:
                preset_rows.remove(pair)
                preset_list.controls.remove(row)
                self.page.update()

            row = ft.Row(
                [
                    name_field,
                    rect_field,
                    ft.IconButton(
                        ft.Icons.DELETE_OUTLINE, tooltip=t("gui.settings.delete"), on_click=remove
                    ),
                ],
                spacing=8,
            )
            preset_rows.append(pair)
            preset_list.controls.append(row)

        for name, rect in values.crop_presets:
            add_preset_row(name, rect)

        def add_preset(e: ft.Event[ft.TextButton]) -> None:
            add_preset_row()
            self.page.update()

        def url_status() -> str:
            env = mask_webhook_url(env_url) if env_url else t("gui.not_set")
            lines = [t("gui.settings.url_env", url=env)]
            if file_url:
                lines.append(t("gui.settings.url_file", url=mask_webhook_url(file_url)))
            return "\n".join(lines)

        def cancel(e: ft.Event[ft.TextButton]) -> None:
            self._event("button: settings cancel")
            self.page.pop_dialog()
            self.page.update()

        def save(e: ft.Event[ft.Button]) -> None:
            self._event("button: settings save")
            form = SettingsForm(
                hotkey=hotkey.value or "",
                stop_hotkey=stop_hotkey.value or "",
                watch_dir=watch_dir.value or "",
                lead=lead.value or "",
                margin=margin.value or "",
                discord_username=username.value or "",
                discord_events={kind for kind, box in events.items() if box.value},
                discord_mention=mention.value or "",
                resize_width=crop_width.value or "",
                crop_presets=[(n.value or "", r.value or "") for n, r in preset_rows],
                language=language.value or "",
                bot_user_id=chosen_user_id(),
            )
            # The fields for the bot are checked one by one, so that the wrong one is marked.
            wrong_bot = False
            for secret, check in (
                (new_token, check_new_bot_token),
                (bot_user_id, check_new_bot_user_id),
            ):
                try:
                    check(secret.typed())
                    secret.control.error = None
                except ConfigError as exc:
                    secret.control.error = str(exc)
                    wrong_bot = True
            if wrong_bot:
                error.value = t("gui.settings.bot_wrong")
                error.visible = True
                self.page.update()

                async def show_bot() -> None:
                    await scrolled.scroll_to(scroll_key=BOT_SECTION, duration=300)

                self.page.run_task(show_bot)
                return
            try:
                data = apply_form(raw, form)
                # Check everything before writing anything.
                parse_config(data, source=t("gui.settings.title"))
                env_messages = [
                    update_webhook_env(
                        new_url.value or "", bool(remove_url.value), self.environment
                    ),
                    update_bot_token_env(
                        new_token.typed(), bool(remove_bot.value), self.environment
                    ),
                ]
                if left_choice.value:
                    env_messages += settle_left_over(left_choice.value == "move", self.environment)
                config = save_settings(self.config_path, data)
            except (ConfigError, OSError) as exc:
                error.value = str(exc)
                error.visible = True
                self.page.update()
                return
            self.page.pop_dialog()
            for env_message in filter(None, env_messages):
                self._log(env_message)
            language_changed = (config.language or "") != (self.config.language or "")
            # First, so that a warning it closes does not take the answer with it.
            self._apply_config(config)
            self._announce(t("gui.log.settings_saved", path=self.config_path))
            if language_changed:
                self._announce(t("gui.log.language_restart"))
            self._log_config("settings saved")
            self.page.update()

        settings_controls: list[ft.Control] = [
            self._settings_file_line(),
            ft.Text(t("gui.settings.blank_default"), size=12),
            _section(t("gui.settings.display"), ft.Row([language])),
            _section(
                t("gui.settings.recording"),
                # Only NVIDIA App uses these; saving keeps what they hold.
                ft.Row([hotkey, stop_hotkey], spacing=8, visible=config_module.with_hotkey()),
                ft.Row([watch_dir], visible=config_module.with_hotkey()),
                ft.Row([lead, margin], spacing=8),
            ),
            _section(
                t("gui.settings.discord"),
                ft.Text(url_status(), size=12, selectable=False),
                ft.Text(t("gui.settings.url_by_hand"), size=12, visible=not can_save),
                ft.Text(
                    t("gui.settings.left_help", names=", ".join(left)), size=12, visible=bool(left)
                ),
                left_choice,
                new_url,
                remove_url,
                ft.Row([username, mention], spacing=8),
                ft.Text(t("gui.settings.events"), size=12),
                ft.Row(list(events.values()), wrap=True, spacing=4),
            ),
            _keyed(
                BOT_SECTION,
                _section(
                    t("gui.settings.bot"),
                    ft.Text(t("gui.settings.bot_help"), size=12),
                    ft.Text(
                        spans=[
                            ft.TextSpan(t("gui.settings.bot_state")),
                            ft.TextSpan(
                                self._bot_status(),
                                style=ft.TextStyle(color=self._bot_status_color()),
                            ),
                        ],
                        size=12,
                    ),
                    ft.Text(t("gui.settings.token_by_hand"), size=12, visible=not can_save),
                    ft.Row(
                        [new_token.control, bot_user_id.control],
                        spacing=8,
                        # Tops in line, when the reason under one of them makes it taller.
                        vertical_alignment=ft.CrossAxisAlignment.START,
                    ),
                    remove_bot,
                ),
            ),
            _section(
                t("gui.settings.crop"),
                ft.Text(t("gui.settings.crop_help"), size=12),
                ft.Row([crop_width]),
                preset_list,
                ft.Row(
                    [
                        ft.TextButton(
                            t("gui.settings.add_preset"),
                            icon=ft.Icons.ADD,
                            on_click=add_preset,
                        )
                    ]
                ),
            ),
        ]
        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(t("gui.settings.title")),
                content=ft.Container(
                    width=600 + SCROLLBAR_GUTTER,
                    height=max(320, (self.page.window.height or 800) - 230),
                    # Always visible: the lower sections are below the fold, and a
                    # scrollbar that appears only on hover hides that there is more.
                    content=ft.Column(
                        [
                            scrolled := ft.Column(
                                [
                                    ft.Container(
                                        padding=ft.Padding.only(right=SCROLLBAR_GUTTER),
                                        content=ft.Column(
                                            settings_controls,
                                            spacing=12,
                                            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                        ),
                                    )
                                ],
                                scroll=ft.ScrollMode.ALWAYS,
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                expand=True,
                            ),
                            # Outside the scrolled part: seen wherever the user has scrolled to.
                            error,
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    ),
                ),
                actions=[
                    ft.TextButton(t("gui.button.cancel"), on_click=cancel),
                    ft.FilledButton(t("gui.button.save"), on_click=save, disabled=bool(problem)),
                ],
            )
        )

    def _apply_config(self, config: Config) -> None:
        old = defaults_from_config(self.config)
        new = defaults_from_config(config)
        # Fields still showing the old default follow the new one; edits are left alone.
        for control, before, after in (
            (self.hotkey, old.hotkey, new.hotkey),
            (self.stop_hotkey, old.stop_hotkey, new.stop_hotkey),
            (self.margin, old.margin, new.margin),
        ):
            if (control.value or "") == before:
                control.value = after
        if (self.crop_width.value or "") == str(self.config.resize.width or ""):
            self.crop_width.value = str(config.resize.width or "")
        self.recorder_panel.apply_config(self.config.recorder, config.recorder)
        self.config = config
        self.session.update_config(config)
        self._refresh_recorder()
        self._refresh_notify()
        self._refresh_crop()
        self._refresh_watch_dir()
        self.start_bot()
        self.page.update()

    def _notify_settings(self) -> tuple[DiscordSettings | None, str | None]:
        try:
            return resolve_settings(self.config.discord, self._secret_environ()), None
        except NotifyError as exc:
            return None, str(exc)

    def _confirm_test_notification(self, e: ft.Event[ft.PopupMenuItem]) -> None:
        settings = self.notify_settings
        if settings is None:
            return

        def cancel(e: ft.Event[ft.TextButton]) -> None:
            self.page.pop_dialog()

        async def send(e: ft.Event[ft.Button]) -> None:
            self._event("button: test notification")
            self.page.pop_dialog()
            await self._send_test_notification()

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                icon=ft.Icon(ft.Icons.SEND),
                title=ft.Text(t("gui.test.title")),
                content=ft.Text(t("gui.test.confirm", url=settings.masked_url)),
                actions=[
                    ft.TextButton(t("gui.button.no"), on_click=cancel),
                    ft.FilledButton(t("gui.button.yes"), on_click=send),
                ],
            )
        )

    async def _send_test_notification(self) -> None:
        if self.notify_settings is None:
            return
        notifier = DiscordNotifier(self.notify_settings)
        note = Notification(
            "complete",
            t("notify.test.title"),
            ((t("notify.field.sender"), "recslot GUI"),),
            t("notify.test.body"),
        )
        try:
            await asyncio.to_thread(notifier.deliver, note)
        except NotifyError as exc:
            self._log(t("gui.log.test_failed", error=exc), "warn")
        else:
            self._announce(t("gui.log.test_sent", url=self.notify_settings.masked_url))
        self.page.update()

    async def _pick_output(self, e: ft.Event[ft.IconButton]) -> None:
        path = await self.picker.get_directory_path(dialog_title=t("gui.dialog.output"))
        if path:
            self.output_dir.value = path
            self._field_changed(self.output_dir)

    async def _pick_save_folder(self, e: ft.Event[ft.IconButton]) -> None:
        path = await self.picker.get_directory_path(dialog_title=t("gui.dialog.save_folder"))
        if path:
            self.recorder_panel.folder.value = hide_home(path)
            self._field_changed(self.recorder_panel.folder)

    async def _pick_video_file(self, e: ft.Event[ft.IconButton]) -> None:
        files = await self.picker.pick_files(
            dialog_title=t("gui.dialog.video"),
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["mp4", "mov"],
        )
        if files and files[0].path:
            self.video_target.value = files[0].path
            self._field_changed(self.video_target)

    async def _open_crop_select(self, e: ft.Event[ft.TextButton] | None) -> None:
        self._event("button: select crop")
        target = Path(typed_path(self.video_target.value or "").strip())
        if not (target.is_file() and target.suffix.lower() in (".mp4", ".mov")):
            files = await self.picker.pick_files(
                dialog_title=t("gui.dialog.select_video"),
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["mp4", "mov"],
            )
            if not files or not files[0].path:
                return
            target = Path(files[0].path)
        self._event(f"select crop video: {target}")
        self.crop_select = CropSelectDialog(
            self.page,
            target,
            self.config,
            self.config_path,
            on_saved=self._on_preset_saved,
            log=self._event,
            initial=self.config.crop.presets.get(self.crop_preset.value or ""),
        )
        self.crop_select.open()

    def _on_preset_saved(self, config: Config, name: str) -> None:
        self._announce(t("gui.log.preset_saved", name=name, path=self.config_path))
        self._apply_config(config)
        self.crop_preset.value = name
        self.crop.value = True
        self.crop_preset.disabled = False
        self._log_config("preset saved")
        self.page.update()

    async def _pick_video_folder(self, e: ft.Event[ft.IconButton]) -> None:
        path = await self.picker.get_directory_path(dialog_title=t("gui.dialog.video_folder"))
        if path:
            self.video_target.value = path
            self._field_changed(self.video_target)

    def _is_dark(self) -> bool:
        if self.page.theme_mode is ft.ThemeMode.SYSTEM:
            return self.page.platform_brightness == ft.Brightness.DARK
        return self.page.theme_mode is ft.ThemeMode.DARK

    def _toggle_theme(self, e: ft.Event[ft.IconButton]) -> None:
        self.page.theme_mode = ft.ThemeMode.LIGHT if self._is_dark() else ft.ThemeMode.DARK
        self._event(f"button: theme -> {self.page.theme_mode.value}")
        self.page.update()

    # ---------------------------------------------------------------- actions

    def _on_start(self, e: ft.Event[ft.Button]) -> None:
        self._event("button: start")
        self._show_error(None)
        self.typing_in = None  # an unfinished time is wrong from here on
        self._check_times()
        for field, name, check in self._time_checks():
            if check.mark is Mark.ERROR:
                self._show_error(t("gui.form.error_in", name=t(name), reason=check.reason))
                return
            if check.mark is Mark.PAST:  # names the start time itself
                self._show_error(check.reason, from_field=field)
                return
        try:
            self.session.start(self.recorder_panel.fill(self._form()))
        except FormError as exc:
            self._show_error(str(exc))
            return
        self.last_result = ""
        self._set_running(True)

    def _on_process(self, e: ft.Event[ft.Button]) -> None:
        """Crop/resize existing videos; independent of the reservation."""
        self._event("button: process videos")
        self._show_error(None)
        try:
            values = self._form()
            notifier = None
            if values.notify and self.notify_settings is not None:
                notifier = DiscordNotifier(
                    self.notify_settings,
                    # Called on the notify thread: go through the queue like the run's lines.
                    on_error=lambda message: self.lines.put(
                        f"WARN Discord notification failed: {message}"
                    ),
                )
            count = self.session.process_videos(
                typed_path(self.video_target.value or ""),
                values.crop_preset,
                values.resize_width,
                notifier,
            )
        except FormError as exc:
            self._show_error(str(exc))
            return
        self._log(t("gui.log.videos_queued", count=count), source="processing")
        self._show_queue()
        self.page.update()

    def _on_cancel_crops(self, e: ft.Event[ft.OutlinedButton]) -> None:
        self._event("button: cancel processing")
        count = self.session.crop_queue.cancel_all()
        self.cancel_crops_button.disabled = True
        self._log(t("gui.log.cancelled", count=count), source="processing")
        self.page.update()

    def _cancel_video(self, job: JobStatus) -> None:
        self._event("button: cancel one video")
        if self.session.crop_queue.cancel(job.number):
            name = job.job.source.name
            self._log(t("gui.log.cancelled_one", name=name), source="processing")
        self._show_queue()
        self.page.update()

    def _on_stop(self, e: ft.Event[ft.OutlinedButton]) -> None:
        self._event("button: stop")
        if self.session.running:
            self.session.stop()
            self.stop_button.disabled = True
            self.page.update()

    def _set_running(self, running: bool) -> None:
        self.start_button.disabled = running
        self.stop_button.disabled = not running
        self.page.update()

    def _show_error(self, message: str | None, from_field: ft.TextField | None = None) -> None:
        # A "(past)" reason from the start button is also shown under the start row.
        self.error_from = from_field
        self._show_start_time_error(message if from_field is self.start_time else None)
        self.error.value = hide_home(message or "")
        self.error.visible = self.error_row.visible = bool(message)
        self.page.update()

    def _dismiss_error(self, e: ft.Event[ft.IconButton]) -> None:
        self._show_error(None)

    def _log(
        self, line: str, level: str | None = None, source: str = "app", *, notice: bool = True
    ) -> None:
        """Add a line; ``level`` defaults to what the line itself says (warn or info).

        Every line is kept, so changing the filter later shows the hidden ones too.
        While the log is closed a warning is also shown above it, unless ``notice`` is
        False because the window already shows it.
        """
        line = hide_home(line)
        if not _STAMPED.match(line):
            # GUI and VIDEO lines get the run log's time stamp, so all lines look alike.
            line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {line}"
        level = level or line_level(line)
        self.log_entries.append((level, source, line))
        if self._in_log(level, source):
            self._append_spans(line)
        if level == "warn" and notice and not self.log_open:
            self._show_notice(line)

    def _in_log(self, level: str, source: str) -> bool:
        return shows(level, self.log_level) and shows_source(level, source, self.log_source)

    def _show_notice(self, line: str) -> None:
        self.notice_count += 1
        text = _STAMPED.sub("", line)
        self.notice_text.value = (
            t("gui.notice.more", text=text, count=self.notice_count - 1)
            if self.notice_count > 1
            else text
        )
        self.notice_until = None
        self._style_notice(
            line, ft.Icons.WARNING_AMBER, ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER
        )

    def _announce(self, message: str) -> None:
        """Log the answer to something the user did, and show it if the log is closed."""
        message = hide_home(message)
        self._log(message)
        if self.log_open or self.notice_count:  # a warning is not replaced
            return
        self.notice_text.value = message
        self.notice_until = time.monotonic() + NOTICE_SECONDS
        self._style_notice(
            message,
            ft.Icons.INFO_OUTLINE,
            ft.Colors.SECONDARY_CONTAINER,
            ft.Colors.ON_SECONDARY_CONTAINER,
        )

    def _style_notice(
        self, tooltip: str, icon: ft.IconData, background: ft.Colors, foreground: ft.Colors
    ) -> None:
        self.notice_icon.icon = icon
        self.notice_icon.color = self.notice_text.color = foreground
        self.notice_text.tooltip = tooltip
        self.notice.bgcolor = background
        self.notice.visible = True

    def _hide_notice(self) -> None:
        self.notice_count = self.bot_notices = 0
        self.notice_until = None
        self.notice.visible = False

    def _dismiss_notice(self, e: ft.Event[ft.IconButton]) -> None:
        self._hide_notice()
        self.page.update()

    def _toggle_log(self, e: ft.Event[ft.TextButton] | None = None) -> None:
        self.log_open = not self.log_open
        self._event(f"log: {'shown' if self.log_open else 'hidden'}")
        self.log_toggle.content = t("gui.log.hide" if self.log_open else "gui.log.show")
        self.log_toggle.icon = ft.Icons.EXPAND_MORE if self.log_open else ft.Icons.CHEVRON_RIGHT
        for control in (self.log_buttons, self.log_filters, self.log_box):
            control.visible = self.log_open
        if self.log_open:
            self._hide_notice()
        self._show_queue()
        self.page.update()

    def _show_queue(self) -> None:
        paths = list(self.session.earlier_recordings)
        if self.session.recording_file is not None:
            paths.append(self.session.recording_file)
        recordings = [Recording(path, self._recording_state(path)) for path in paths]
        growing = self.session.growing
        if growing is not None:  # recslot records itself
            state = RecordingState.SAVING if self.saving else RecordingState.RECORDING
            recordings.append(Recording(growing.with_suffix(".mp4"), state, growing))
        self.queue_view.show(
            self.session.crop_queue.snapshot(), recordings, self.log_open and self.short
        )

    def _recording_state(self, path: Path) -> RecordingState:
        outcome = self.session.recording_outcomes.get(path)
        if outcome is Outcome.FAILED:
            return RecordingState.NOT_STOPPED
        if outcome in (Outcome.STOPPED, Outcome.INTERRUPTED, Outcome.ENDED_EARLY):
            return RecordingState.STOPPED
        if outcome is None and path == self.session.recording_file and self.session.running:
            return RecordingState.SAVING if self.saving else RecordingState.RECORDING
        return RecordingState.RECORDED

    def _clear_finished(self) -> None:
        self._event("button: clear finished videos")
        self.session.crop_queue.forget_finished()
        self.session.earlier_recordings.clear()
        if not self.session.running:
            self.session.recording_file = None
        self._show_queue()
        self.page.update()

    def _settings_file_line(self) -> ft.Text:
        """Where the settings are saved, as a link that shows the file in Explorer."""
        shown = hide_home(str(self.config_path))
        spans = [
            ft.TextSpan(t("gui.settings.file")),
            ft.TextSpan(
                shown,
                style=ft.TextStyle(color=ft.Colors.PRIMARY, decoration=ft.TextDecoration.UNDERLINE),
                on_click=lambda e: self._reveal(shown),
            ),
        ]
        if not self.config_path.is_file():
            spans.append(ft.TextSpan(t("gui.settings.file_not_yet")))
        return ft.Text(spans=spans, size=12, color=ft.Colors.ON_SURFACE_VARIANT)

    def _append_spans(self, line: str) -> None:
        """Add a line as spans; an output path becomes a link that shows it in Explorer."""
        spans = self.log_text.spans
        if spans is None:
            spans = self.log_text.spans = []
        if spans:
            spans.append(ft.TextSpan("\n"))
        link = split_link(line)
        if link is None:
            spans.append(ft.TextSpan(line))
            return
        before, path, after = link
        spans.append(ft.TextSpan(before))
        spans.append(
            ft.TextSpan(
                path,
                style=ft.TextStyle(color=ft.Colors.PRIMARY, decoration=ft.TextDecoration.UNDERLINE),
                on_click=lambda e, shown=path: self._reveal(shown),
            )
        )
        if after:
            spans.append(ft.TextSpan(after))

    def _reveal(self, shown_path: str) -> None:
        """Show an output in Explorer: the file selected in its folder, never opened."""
        self._event(f"link: {shown_path}")
        command = reveal_command(shown_path)
        if command is None:
            self._log(t("gui.log.folder_missing", path=shown_path), "warn")
            self.page.update()
            return
        try:
            start_file_manager(command)
        except OSError as exc:
            self._log(t("gui.log.explorer_failed", error=exc), "warn")
            self.page.update()

    def _open_folder(self, shown_path: str) -> None:
        """Open a folder (the recording folder) in Explorer."""
        self._event(f"link: {shown_path}")
        command = open_folder_command(shown_path)
        if command is None:
            self._log(t("gui.log.folder_missing", path=shown_path), "warn")
            self.page.update()
            return
        try:
            start_file_manager(command)
        except OSError as exc:
            self._log(t("gui.log.explorer_failed", error=exc), "warn")
            self.page.update()

    def _show_log(self) -> None:
        self.log_text.spans = []
        for line in self._visible_log():
            self._append_spans(line)

    def _stamped(self, kind: str, message: str, level: str) -> None:
        """A line in the run log's format: "[date time] KIND message"."""
        self._log(f"{kind} {message}", level)

    def _event(self, message: str) -> None:
        """A GUI operation; shown only with the debug filter."""
        self._stamped("UI", message, "debug")

    def _log_config(self, reason: str) -> None:
        if self.notify_settings is not None:
            notify = self.notify_settings.describe()
        else:
            notify = "off" + (f" ({self.notify_problem})" if self.notify_problem else "")
        self._stamped("CONFIG", reason, "info")
        for line in describe_config(self.config, self.config_path, notify):
            self._stamped("CONFIG", line, "info")

    def _visible_log(self) -> list[str]:
        return [line for level, source, line in self.log_entries if self._in_log(level, source)]

    def _on_log_level(self, e: ft.Event[ft.Dropdown]) -> None:
        self.log_level = self.log_level_select.value or DEFAULT_LOG_LEVEL
        self._show_log()
        self.page.update()

    def _on_log_source(self, e: ft.Event[ft.Dropdown]) -> None:
        self.log_source = self.log_source_select.value or DEFAULT_LOG_SOURCE
        self._show_log()
        self.page.update()

    def _clear_log(self, e: ft.Event[ft.TextButton] | None = None) -> None:
        """Empty the log view; the run itself is not touched."""
        self.log_entries.clear()
        self._show_log()
        self.page.update()

    async def _copy_log(self, e: ft.Event[ft.TextButton]) -> None:
        """Copy what the filter shows, with CRLF so every paste target keeps the breaks."""
        lines = self._visible_log()
        await self.clipboard.set("\r\n".join(lines))
        self.page.show_dialog(
            ft.SnackBar(ft.Text(t("gui.log.copied", count=len(lines))), duration=2000)
        )

    async def _copy_name(self, name: str) -> None:
        """Copy a video's file name from the list, to search for it or to use it elsewhere."""
        await self.clipboard.set(name)
        self.page.show_dialog(ft.SnackBar(ft.Text(t("gui.queue.copied", name=name)), duration=2000))

    # -------------------------------------------------------------- dialogs

    def _show_confirm(self, request: ConfirmRequest) -> None:
        def answer(yes: bool) -> None:
            request.answer(yes)
            self.open_request = None
            self.page.pop_dialog()

        dialog = ft.AlertDialog(
            modal=True,
            icon=ft.Icon(ft.Icons.WARNING_AMBER, color=ft.Colors.ERROR),
            title=ft.Text(t("gui.confirm.title")),
            content=ft.Text(confirm_body(request)),
            actions=[
                ft.TextButton(t("gui.confirm.cancel"), on_click=lambda e: answer(False)),
                ft.FilledButton(t("gui.confirm.go"), on_click=lambda e: answer(True)),
            ],
        )
        self.open_request = request
        self.page.show_dialog(dialog)

    # ---------------------------------------------------------------- ticker

    def start_bot(self, make: Callable[..., DiscordBot] = DiscordBot) -> None:
        """Answer ``/status`` as the settings say; keeps a running bot they do not change."""
        try:
            settings, problem = resolve_bot_settings(self.config.bot, self._secret_environ()), ""
        except BotError as exc:
            settings, problem = None, str(exc)
        if problem and problem != self.bot_problem:
            self._log_bot(t("bot.stopped", error=problem), "warn")
        elif not problem and settings is None:
            self._forget_bot_notice()  # turned off
        self.bot_problem = problem
        if self.bot is not None:
            # Saving the settings again is the way to try at once, after the network is back.
            if self.bot.settings == settings and self.bot.state is BotState.CONNECTED:
                return
            self.bot.close()
            self.bot = None
        if settings is not None:
            self.bot = make(
                settings,
                lambda: self.session.report(self.last_result),
                lambda message, level: self.bot_events.put((message, level)),
            )
            self.bot.start()

    def _secret_environ(self) -> dict[str, str]:
        """The environment, with the webhook and the token saved for the user filled in.

        A window started from a shell opened before they were saved has an environment
        without them, while the settings screen reads them where they are saved.
        """
        return with_saved((ENV_WEBHOOK_URL, ENV_BOT_TOKEN), self.environment)

    def _log_bot(self, message: str, level: str) -> None:
        before = self.notice_count
        self._log(message, level)
        self.bot_notices += self.notice_count - before

    def _forget_bot_notice(self) -> None:
        """Close a warning about the bot that no longer holds, unless others are shown with it."""
        if self.bot_notices and self.bot_notices == self.notice_count:
            self._hide_notice()

    def _bot_status_color(self) -> str | None:
        """Green once connected, the error color when it cannot run; else the usual text."""
        if self.bot is not None and self.bot.state is BotState.CONNECTED:
            # A darker green on the light theme, so that it stays readable.
            return ft.Colors.GREEN_300 if self._is_dark() else ft.Colors.GREEN_800
        if self.bot_problem or (self.bot is not None and self.bot.state is BotState.FAILED):
            return ft.Colors.ERROR
        return None

    def _bot_status(self) -> str:
        if self.bot is not None:
            return t(f"gui.settings.bot_{self.bot.state.value}")
        return self.bot_problem or t("gui.settings.bot_off")

    def check_for_update(self, find: Callable[[], str | None] = newer_version) -> threading.Thread:
        """Look for a newer release without delaying the window, or its closing."""

        def check() -> None:
            version = find()
            if version is not None:
                self.updates.put(version)

        thread = threading.Thread(target=check, name="recslot-update", daemon=True)
        thread.start()
        return thread

    def _show_update(self, version: str) -> None:
        self.update_link.url = release_url(version)
        self.update_link.tooltip = t("gui.update.tooltip", version=version)
        self.update_link.visible = True

    def _time_checks(self) -> list[tuple[ft.TextField, str, Check]]:
        """Judge the times in use: each field, the key of its name, and the result."""
        now = datetime.now().astimezone()
        start = None
        checks = []
        if self.start_mode.selected == ["time"]:
            start = self.start_time.value or ""
            result = check_start(now, start, typing=self.typing_in is self.start_time)
            checks.append((self.start_time, "gui.form.start_time", result))
        if self.stop_mode.selected == ["duration"]:
            text = self.duration.value or ""
            result = check_duration(text, typing=self.typing_in is self.duration)
            checks.append((self.duration, "gui.form.duration", result))
        else:
            text = self.end_time.value or ""
            result = check_end(now, start, text, typing=self.typing_in is self.end_time)
            checks.append((self.end_time, "gui.form.end_time", result))
        return checks

    def _check_times(self) -> None:
        """Mark the time fields with how the start button will read them."""
        if self.session.running:
            self.short_warning.visible = self.next_day_info.visible = False
            return  # the status card shows the planned stop
        checks = self._time_checks()
        for field, name, check in checks:
            self._mark_field(field, name, check)
        if self.error_from is not None:
            # The reason names the current time: follow it, or drop it once it no longer holds.
            now_check = next((c for f, _, c in checks if f is self.error_from), None)
            if now_check is not None and now_check.mark is Mark.PAST:
                self.error.value = now_check.reason
                self._show_start_time_error(now_check.reason)
            else:
                self._show_start_time_error(None)
                self.error.value, self.error.visible, self.error_from = "", False, None
        self.short_warning.visible = any(check.short for _, _, check in checks)
        self.next_day_info.visible = any(check.mark is Mark.NEXT_DAY for _, _, check in checks)
        blue = ft.Colors.BLUE_300 if self._is_dark() else ft.Colors.BLUE_700
        for part in self.next_day_info.controls:
            part.color = blue  # type: ignore[attr-defined]

    def _show_start_time_error(self, message: str | None) -> None:
        self.start_time_error.value = message or ""
        self.start_time_error.visible = bool(message)

    def _mark_field(self, field: ft.TextField, name: str, check: Check) -> None:
        # In the label: an error text under the field would move the form while typing.
        label = t(name)
        if check.mark is not Mark.NONE:
            label = t(MARK_KEYS[check.mark], name=label)
        wrong = check.mark in (Mark.PAST, Mark.ERROR)
        field.label = label
        field.tooltip = check.reason or None
        field.border_color = field.focused_border_color = ft.Colors.ERROR if wrong else None
        # Smaller than the default 16, so the longest label stays on one line at MIN_WIDTH.
        field.label_style = ft.TextStyle(color=ft.Colors.ERROR, size=14) if wrong else None

    async def tick(self) -> None:
        while True:
            self._drain()
            await asyncio.sleep(TICK_SECONDS)

    def _drain(self) -> None:
        self._check_times()
        if not self.session.running:
            self.recorder_panel.refresh()
        while not self.updates.empty():
            self._show_update(self.updates.get_nowait())
        while not self.bot_events.empty():
            self._log_bot(*self.bot_events.get_nowait())
        connected = self.bot is not None and self.bot.state is BotState.CONNECTED
        if connected and not self.bot_connected:
            self._forget_bot_notice()
        self.bot_connected = connected
        while not self.lines.empty():
            line = self.lines.get_nowait()
            self._log(line, source=line_source(line))
        while not self.ask_queue.empty():
            self._show_confirm(self.ask_queue.get_nowait())
        while not self.dismiss_queue.empty():
            if self.dismiss_queue.get_nowait() is self.open_request:
                self.open_request = None
                self.page.pop_dialog()
        while not self.finished.empty():
            outcome, error = self.finished.get_nowait()
            if error:
                self._show_error(error)
                self._log(t("gui.log.error", error=error), "warn", "recording", notice=False)
            # A recording that stopped early has both: it was made, but not as planned.
            if outcome is not None and (not error or outcome is Outcome.ENDED_EARLY):
                label = t(OUTCOME_KEYS[outcome]) if outcome in OUTCOME_KEYS else outcome.name
                self._log(f"— {label}", source="recording")
                self.last_result = t(
                    "gui.status.last", time=f"{datetime.now():%H:%M:%S}", result=label
                )
            self._set_running(False)
        if self.notice_until is not None and time.monotonic() >= self.notice_until:
            self._hide_notice()
        progress = self.session.progress()
        if progress.status is not None:  # None while the run ends: still saving then
            self.saving = progress.status is Status.STOPPING
        self._show_progress(progress)
        self.cancel_crops_button.disabled = not self.session.crop_queue.pending
        self._show_queue()
        self.page.update()

    def _show_progress(self, progress: Progress) -> None:
        if progress.status is None or not self.session.running:
            self.status_label.value = t("gui.status.idle")
            self.status_icon.icon = ft.Icons.SCHEDULE
            self.status_icon.color = ft.Colors.ON_SURFACE_VARIANT
            self.countdown.value = "--:--:--"
            self.times.value = self.last_result
            return
        key, icon = STATUS_KEYS[progress.status]
        self.status_label.value = t(key)
        self.status_icon.icon = icon
        self.status_icon.color = (
            ft.Colors.RED if progress.status is Status.RECORDING else ft.Colors.PRIMARY
        )
        if progress.status is Status.STOPPING:
            # Nothing is left to count: the planned stop time means nothing after "Stop".
            self.countdown.value = "--:--:--"
            self.times.value = t("gui.status.saving_file")
            return
        self.countdown.value = (
            format_remaining(progress.remaining_seconds)
            if progress.remaining_seconds is not None
            else "--:--:--"
        )
        if progress.start_at and progress.stop_at:
            stop = f"{progress.stop_at:%H:%M:%S}"
            # An end time before the start is taken as the next day: without a word about it,
            # a mistyped time would record for almost 24 hours unnoticed.
            if progress.stop_at.date() > progress.start_at.date():
                stop = t("gui.status.next_day", time=stop)
            self.times.value = t(
                "gui.status.times", start=f"{progress.start_at:%H:%M:%S}", stop=stop
            )

    # --------------------------------------------------------------- closing

    def _on_resize(self, e: ft.PageResizeEvent) -> None:
        self._fit_to_height(e.height)
        self._show_queue()
        self.page.update()

    def _fit_to_height(self, height: float | None) -> None:
        self.short = height is not None and height < SHORT_HEIGHT
        self.status_panel.padding = 8 if self.short else 20
        self.countdown.size = 28 if self.short else 44

    async def _on_window_event(self, e: ft.WindowEvent) -> None:
        if e.type is ft.WindowEventType.BLUR and self.crop_select is not None:
            self.crop_select.release_keys()
        if e.type is not ft.WindowEventType.CLOSE or self.closing:
            return
        self.closing = True
        if self.session.running:
            # Unlike closing a terminal, closing the window stops cleanly:
            # a recording in progress gets its stop hotkey.
            self._announce(t("gui.log.closing_stop"))
            self.page.update()
            self.session.stop()
            await asyncio.to_thread(self.session.wait, CLOSE_WAIT_SECONDS)
        if self.session.crop_queue.pending:
            self._confirm_close_while_cropping()
            return
        await self.page.window.destroy()

    def _confirm_close_while_cropping(self) -> None:
        crops = self.session.crop_queue

        def cancel(e: ft.Event[ft.TextButton]) -> None:
            self.closing = False
            self.page.pop_dialog()

        async def close_now(e: ft.Event[ft.TextButton]) -> None:
            self.page.pop_dialog()
            # End the ffmpeg too: it used to keep running after the window closed.
            crops.cancel_all()
            await asyncio.to_thread(crops.wait, CLOSE_WAIT_SECONDS)
            await self.page.window.destroy()

        async def close_after(e: ft.Event[ft.Button]) -> None:
            self.page.pop_dialog()
            self._announce(t("gui.log.close_after"))
            self.page.update()
            await asyncio.to_thread(crops.wait)
            await self.page.window.destroy()

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(t("gui.close.title")),
                content=ft.Text(t("gui.close.body", count=crops.pending)),
                actions=[
                    ft.TextButton(t("gui.button.cancel"), on_click=cancel),
                    ft.TextButton(t("gui.close.now"), on_click=close_now),
                    ft.FilledButton(t("gui.close.after"), on_click=close_after),
                ],
            )
        )


def main(config_path: Path | None = None, language: str | None = None) -> None:
    """Open the window; ``language`` (from ``--lang``) wins over RECSLOT_LANG and the config."""
    config_error: str | None = None
    try:
        config = load_config(config_path)
    except ConfigError as exc:
        config, config_error = Config(), str(exc)
    try:
        set_language(choose_language(language, os.environ, config.language))
    except LanguageError as exc:
        set_language(system_language())
        config_error = f"{config_error}; {exc}" if config_error else str(exc)

    async def start(page: ft.Page) -> None:
        app = RecslotApp(page, config, config_error, config_path)
        app.check_for_update()
        app.start_bot()
        await app.tick()

    # The window belongs to the Flet client process; give it recslot's taskbar identity
    # so that pinning it keeps the recslot icon instead of Flet's.
    threading.Thread(
        target=taskbar.tag_window,
        args=(taskbar.default_identity(ICON),),
        name="recslot-taskbar",
        daemon=True,
    ).start()
    if config_module.on_mac():
        macapp.use_named_app(ICON.with_suffix(".icns"), cache_dir())
    ft.run(start)


if __name__ == "__main__":
    main()
