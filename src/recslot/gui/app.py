"""Flet GUI: set the ``recslot run`` options in a form and start the reservation."""

import asyncio
import os
import queue
import re
import subprocess
import threading
from datetime import datetime
from pathlib import Path

import flet as ft

from recslot import nvidia
from recslot.config import (
    DEFAULT_HOTKEY,
    DEFAULT_LEAD,
    Config,
    ConfigError,
    default_config_path,
    load_config,
    parse_config,
)
from recslot.crop import AUTO_CROP, AUTO_CROP_LABEL
from recslot.gui import taskbar
from recslot.gui.cropselect_view import CropSelectDialog
from recslot.gui.session import (
    DEFAULT_LOG_LEVEL,
    LOG_LEVEL_LABELS,
    ConfirmRequest,
    FormError,
    FormValues,
    GuiPrompter,
    Progress,
    RunSession,
    checked_crop_preset,
    checked_resize_width,
    defaults_from_config,
    describe_config,
    describe_watch_dir,
    line_level,
    reveal_command,
    shows,
    split_link,
)
from recslot.home import hide_home
from recslot.notify import (
    DEFAULT_USERNAME,
    ENV_WEBHOOK_URL,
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
    form_from_raw,
    read_raw,
    update_webhook_env,
)
from recslot.settings import save as save_settings
from recslot.state import Status

TICK_SECONDS = 0.25
# A line that already starts with the run log's "[YYYY-MM-DD HH:MM:SS] ".
_STAMPED = re.compile(r"^\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\] ")
NOTIFY_TEST_HINT = "右クリックでテスト送信できます"
NOTIFY_HINT = "環境変数 RECSLOT_DISCORD_WEBHOOK_URL か config.toml の [notify.discord] で設定します"
CROP_HINT = (
    "選んだプリセットの範囲を裏でクロップします"
    "（name_crop.mp4、resize処理と一緒なら name_crop_resize.mp4）。"
    "プリセットは設定の「crop処理・resize処理」で登録します"
)
AUTO_CROP_HINT = (
    "動画ごとに、映像が動いている範囲を解析してクロップします。"
    "画面に動画のウィンドウが 1 つだけの録画が前提です。"
    "思った範囲にならないときは、プリセットを使ってください"
)
CROP_SELECT_HINT = (
    "動画のフレームを見ながら、ドラッグで範囲を選んでプリセットに保存します"
    "（下の「処理する動画」のファイルを使います。空ならファイルを選びます）"
)
RESIZE_HINT = (
    "縦横比を保ってこの幅に縮小します"
    "（crop処理と一緒なら 1 回で処理、単独なら resized\\name_resize.mp4）"
)
ICON = Path(__file__).parent / "assets" / "recslot.ico"
CLOSE_WAIT_SECONDS = 15.0
SOURCE_LABELS = {
    "NVIDIA App gallery location": "NVIDIA App から自動",
    "config.toml": "config.toml",
    "manual": "手動で指定",
}
STATUS_LABELS = {
    Status.WAITING: ("開始まで", ft.Icons.SCHEDULE),
    Status.RECORDING: ("停止まで", ft.Icons.FIBER_MANUAL_RECORD),
    Status.STOPPING: ("停止中", ft.Icons.STOP),
}
OUTCOME_LABELS = {
    Outcome.COMPLETED: "録画が終わりました",
    Outcome.STOPPED: "停止しました",
    Outcome.CANCELLED: "取り消しました",
    Outcome.INTERRUPTED: "中断しました",
}


def format_remaining(seconds: int) -> str:
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _section(title: str, *controls: ft.Control, gap: int = 6) -> ft.Column:
    """Return a titled group; ``gap`` is the space between its controls."""
    title_text = ft.Text(title, size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    if gap == 6:
        return ft.Column([title_text, *controls], spacing=6)
    return ft.Column([title_text, ft.Column(list(controls), spacing=gap)], spacing=6)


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
        self.open_request: ConfirmRequest | None = None
        self.closing = False

        self.session = RunSession(
            config,
            on_line=self.lines.put,
            on_finish=lambda outcome, error: self.finished.put((outcome, error)),
            prompter=GuiPrompter(ask=self.ask_queue.put, dismiss=self.dismiss_queue.put),
        )
        self.picker = ft.FilePicker()
        self._build(defaults_from_config(config))
        if config_error:
            self._log(f"config.toml を読めませんでした: {config_error}", "warn")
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
        # Tall enough to show the whole form (down to "Discord に通知") without scrolling.
        page.window.height = 960
        page.window.min_width = 760
        page.window.min_height = 600
        page.window.prevent_close = True
        if ICON.is_file():
            page.window.icon = str(ICON)
        page.window.on_event = self._on_window_event

        self.start_mode = ft.SegmentedButton(
            segments=[
                ft.Segment(value="now", label=ft.Text("今すぐ")),
                ft.Segment(value="time", label=ft.Text("時刻を指定")),
            ],
            selected=["now"],
            on_change=self._on_mode_change,
        )
        self.start_time = ft.TextField(
            label="開始時刻", hint_text="21:00 / 21:00:30", dense=True, width=150, visible=False
        )
        self.stop_mode = ft.SegmentedButton(
            segments=[
                ft.Segment(value="duration", label=ft.Text("録画時間")),
                ft.Segment(value="end", label=ft.Text("終了時刻")),
            ],
            selected=["duration"],
            on_change=self._on_mode_change,
        )
        self.duration = ft.TextField(
            label="録画時間", hint_text="1h30m / 90m / 45s", dense=True, width=150
        )
        self.end_time = ft.TextField(
            label="終了時刻", hint_text="22:30", dense=True, width=150, visible=False
        )
        self.margin = ft.TextField(
            label="マージン（秒）",
            value=defaults.margin,
            hint_text="2 / 1.5 / 2s",
            dense=True,
            expand=True,
        )
        self.hotkey = ft.TextField(
            label="ホットキー", value=defaults.hotkey, hint_text="alt+f9", dense=True, expand=True
        )
        self.stop_hotkey = ft.TextField(
            label="停止キー",
            value=defaults.stop_hotkey,
            hint_text="開始と同じ",
            dense=True,
            expand=True,
        )
        self.watch_dir_text = ft.Text(selectable=True, size=13)
        self.watch_dir_badge = ft.Container(
            content=ft.Text("", size=11),
            padding=ft.Padding.symmetric(horizontal=8, vertical=2),
            border_radius=8,
        )
        self.watch_dir = ft.TextField(
            label="保存先を手動で指定（任意）",
            hint_text="空欄なら自動",
            dense=True,
            expand=True,
            on_change=lambda e: self._refresh_watch_dir(),
        )
        self.output_dir = ft.TextField(
            label="移動先（--output、任意）",
            hint_text="空欄なら移動しない",
            dense=True,
            expand=True,
        )
        self.assume_yes = ft.Checkbox(
            label="録画中でも確認せずに開始する（--yes）", on_change=self._on_checkbox
        )
        self.dry_run = ft.Checkbox(
            label="キーを送らずに試す（--dry-run）", on_change=self._on_checkbox
        )
        self.crop = ft.Checkbox(label="crop処理", on_change=self._on_crop_toggle)
        self.crop_preset = ft.Dropdown(
            label="プリセット",
            dense=True,
            width=200,
            text_size=13,
            on_select=lambda e: self._event(f"プリセット: {self.crop_preset.value}"),
        )
        self.crop_width = ft.TextField(
            label="幅（px）",
            hint_text="640",
            tooltip=RESIZE_HINT,
            value=str(self.config.resize.width or ""),
            dense=True,
            width=120,
            disabled=True,
        )
        self.resize = ft.Checkbox(
            label="resize処理", tooltip=RESIZE_HINT, on_change=self._on_crop_toggle
        )
        self.video_target = ft.TextField(
            label="処理する動画（ファイルまたはフォルダ）",
            hint_text="録画済みの mp4 / mov",
            tooltip="フォルダなら、直下の動画をまとめて処理します（cropped / resized に出力）",
            dense=True,
            expand=True,
        )
        self.process_button = ft.FilledTonalButton(
            "動画処理を開始",
            icon=ft.Icons.MOVIE_EDIT,
            tooltip="選んだ動画に、チェックした crop処理・resize処理を実行します"
            "（予約とは別に動きます）",
            on_click=self._on_process,
        )
        self._refresh_crop()
        self.notify = ft.Checkbox(label="Discord に通知", on_change=self._on_checkbox)
        # The test send lives in the right-click menu so it is not pressed by accident.
        self.notify_menu = ft.ContextMenu(content=self.notify)
        self._refresh_notify()
        self.error = ft.Text("", color=ft.Colors.ERROR, size=13, visible=False)

        form = ft.Column(
            [
                # The segmented buttons get the same gap as the form rows below them.
                _section("開始", self.start_mode, self.start_time, gap=16),
                _section("停止", self.stop_mode, ft.Row([self.duration, self.end_time]), gap=16),
                ft.Row([self.margin, self.hotkey, self.stop_hotkey], spacing=8),
                _section(
                    "録画の保存先",
                    ft.Row([self.watch_dir_badge, self.watch_dir_text], spacing=8, wrap=True),
                    ft.Row(
                        [
                            self.watch_dir,
                            ft.IconButton(
                                ft.Icons.FOLDER_OPEN,
                                tooltip="フォルダを選ぶ",
                                on_click=self._pick_watch_dir,
                            ),
                        ]
                    ),
                ),
                ft.Row(
                    [
                        self.output_dir,
                        ft.IconButton(
                            ft.Icons.FOLDER_OPEN,
                            tooltip="フォルダを選ぶ",
                            on_click=self._pick_output,
                        ),
                    ]
                ),
                _section(
                    "crop処理・resize処理（録画後と「動画処理を開始」で使います）",
                    # One row each: a single wrapping row took four lines at this width.
                    ft.Row(
                        [
                            self.crop,
                            self.crop_preset,
                            ft.TextButton(
                                "範囲を選ぶ",
                                icon=ft.Icons.CROP,
                                tooltip=CROP_SELECT_HINT,
                                on_click=self._open_crop_select,
                            ),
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
                                tooltip="動画ファイルを選ぶ",
                                on_click=self._pick_video_file,
                            ),
                            ft.IconButton(
                                ft.Icons.FOLDER_OPEN,
                                tooltip="フォルダを選ぶ",
                                on_click=self._pick_video_folder,
                            ),
                        ]
                    ),
                    ft.Row([self.process_button]),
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
            scroll=ft.ScrollMode.AUTO,
        )

        self.status_icon = ft.Icon(ft.Icons.SCHEDULE, size=16, color=ft.Colors.ON_SURFACE_VARIANT)
        self.status_label = ft.Text("待機していません", size=13, color=ft.Colors.ON_SURFACE_VARIANT)
        self.countdown = ft.Text(
            "--:--:--", size=44, weight=ft.FontWeight.W_500, font_family="Consolas"
        )
        self.times = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        status_panel = ft.Container(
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
            "予約を開始", icon=ft.Icons.PLAY_ARROW, on_click=self._on_start, expand=True, height=44
        )
        self.stop_button = ft.OutlinedButton(
            "停止",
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
        self.log_entries: list[tuple[str, str]] = []  # (level, line)
        self.log_level = DEFAULT_LOG_LEVEL
        self.log_level_select = ft.Dropdown(
            value=DEFAULT_LOG_LEVEL,
            options=[
                ft.DropdownOption(key=key, text=text) for key, text in LOG_LEVEL_LABELS.items()
            ],
            tooltip="ログに表示する内容（隠した行も残っていて、切り替えると表示されます）",
            dense=True,
            width=190,
            text_size=12,
            on_select=self._on_log_level,
        )
        self.clipboard = ft.Clipboard()
        log_box = ft.Container(
            # The selection area lets a drag select across several lines.
            content=ft.SelectionArea(content=self.log_view),
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            border_radius=12,
            padding=10,
            expand=True,
        )
        side = ft.Column(
            [
                status_panel,
                ft.Row([self.start_button, self.stop_button], spacing=8),
                self.error,
                ft.Row(
                    [
                        ft.Text("ログ", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        self.log_level_select,
                        ft.Container(expand=True),
                        ft.TextButton(
                            "すべてコピー",
                            icon=ft.Icons.CONTENT_COPY,
                            tooltip="ログ全体をクリップボードにコピーします",
                            on_click=self._copy_log,
                        ),
                        ft.TextButton(
                            "クリア",
                            icon=ft.Icons.CLEAR_ALL,
                            tooltip="ログの表示を消します（録画には影響しません）",
                            on_click=self._clear_log,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                log_box,
            ],
            spacing=12,
            expand=True,
        )

        header = ft.Row(
            [
                ft.Icon(ft.Icons.VIDEOCAM, color=ft.Colors.PRIMARY),
                ft.Text("recslot", size=20, weight=ft.FontWeight.W_500),
                ft.Text("録画予約", size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Container(expand=True),
                ft.IconButton(ft.Icons.SETTINGS, tooltip="設定", on_click=self._open_settings),
                ft.IconButton(
                    ft.Icons.DARK_MODE,
                    tooltip="ライト/ダークを切り替え",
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
        self.field_values: dict[int, str] = {}
        self._track_fields(
            self.start_time,
            self.duration,
            self.end_time,
            self.margin,
            self.hotkey,
            self.stop_hotkey,
            self.watch_dir,
            self.output_dir,
            self.crop_width,
            self.video_target,
        )
        self._refresh_watch_dir()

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
            watch_dir=self.watch_dir.value or "",
            output_dir=self.output_dir.value or "",
            assume_yes=bool(self.assume_yes.value),
            dry_run=bool(self.dry_run.value),
            notify=bool(self.notify.value),
            crop_preset=checked_crop_preset(bool(self.crop.value), self.crop_preset.value or ""),
            resize_width=checked_resize_width(
                bool(self.resize.value), self.crop_width.value or "", self.config
            ),
        )

    def _refresh_crop(self) -> None:
        """Offer the registered presets, then 自動解析 (always available)."""
        names = sorted(self.config.crop.presets)
        self.crop_preset.options = [
            ft.DropdownOption(key=name, text=name, tooltip=str(self.config.crop.presets[name]))
            for name in names
        ] + [ft.DropdownOption(key=AUTO_CROP, text=AUTO_CROP_LABEL, tooltip=AUTO_CROP_HINT)]
        if self.crop_preset.value not in [*names, AUTO_CROP]:
            self.crop_preset.value = names[0] if names else AUTO_CROP
        self.crop.tooltip = CROP_HINT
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

    def _on_field_blur(self, e: ft.Event[ft.TextField]) -> None:
        self._field_changed(e.control)

    def _field_changed(self, text_field: ft.TextField) -> None:
        value = text_field.value or ""
        if self.field_values.get(id(text_field)) == value:
            return
        self.field_values[id(text_field)] = value
        self._event(f"{text_field.label}: {value or '（空欄）'}")
        self.page.update()

    def _on_mode_change(self, e: ft.Event[ft.SegmentedButton]) -> None:
        start = "今すぐ" if self.start_mode.selected == ["now"] else "時刻を指定"
        stop = "録画時間" if self.stop_mode.selected == ["duration"] else "終了時刻"
        self._event(f"開始: {start}, 停止: {stop}")
        self.start_time.visible = self.start_mode.selected == ["time"]
        use_duration = self.stop_mode.selected == ["duration"]
        self.duration.visible = use_duration
        self.end_time.visible = not use_duration
        self.page.update()

    def _refresh_watch_dir(self) -> None:
        path, source = describe_watch_dir(
            self.watch_dir.value or "", self.config, nvidia.read_gallery_dir
        )
        badge: ft.Text = self.watch_dir_badge.content  # type: ignore[assignment]
        if path:
            self.watch_dir_text.value = path
            badge.value = SOURCE_LABELS.get(source, source)
            badge.color = ft.Colors.ON_SECONDARY_CONTAINER
            self.watch_dir_badge.bgcolor = ft.Colors.SECONDARY_CONTAINER
        else:
            self.watch_dir_text.value = "分かりません（手動録画の検出と --output は使えません）"
            badge.value = "未設定"
            badge.color = ft.Colors.ON_ERROR_CONTAINER
            self.watch_dir_badge.bgcolor = ft.Colors.ERROR_CONTAINER
        self.page.update()

    async def _pick_watch_dir(self, e: ft.Event[ft.IconButton]) -> None:
        path = await self.picker.get_directory_path(dialog_title="録画の保存先")
        if path:
            self.watch_dir.value = path
            self._field_changed(self.watch_dir)
            self._refresh_watch_dir()

    def _refresh_notify(self) -> None:
        self.notify_settings, problem = self._notify_settings()
        self.notify_problem = problem
        configured = self.notify_settings is not None
        self.notify.label = "Discord に通知" + ("" if configured else "（未設定）")
        self.notify.value = configured
        self.notify.disabled = not configured
        self.notify.tooltip = problem or (NOTIFY_TEST_HINT if configured else NOTIFY_HINT)
        self.notify_menu.secondary_items = (
            [
                ft.PopupMenuItem(
                    content="テスト送信",
                    icon=ft.Icons.SEND,
                    on_click=self._confirm_test_notification,
                )
            ]
            if configured
            else []
        )

    # --------------------------------------------------------------- settings

    def _open_settings(self, e: ft.Event[ft.IconButton]) -> None:
        self._event("button: 設定")
        try:
            raw = read_raw(self.config_path)
            problem = ""
        except ConfigError as exc:
            raw, problem = {}, f"今の設定ファイルを読めないため、保存できません: {exc}"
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

        hotkey = field("開始キー", values.hotkey, DEFAULT_HOTKEY, "hotkey")
        stop_hotkey = field("停止キー", values.stop_hotkey, "開始キーと同じ", "stop_hotkey")
        watch_dir = field(
            "録画の保存先", values.watch_dir, "空欄なら NVIDIA App から自動", "watch_dir"
        )
        lead = field("事前チェック（秒）", values.lead, str(DEFAULT_LEAD), "lead")
        margin = field("マージン", values.margin, "2 / 1.5 / 2s", "margin")
        username = field("表示名", values.discord_username, DEFAULT_USERNAME, "username")
        mention = field("メンション（任意）", values.discord_mention, "<@ユーザー ID>", "mention")
        events = {
            kind: ft.Checkbox(label=label, value=kind in values.discord_events)
            for kind, label in EVENT_LABELS.items()
        }
        env_url = self.environment.read(ENV_WEBHOOK_URL)
        file_url = self.config.discord.webhook_url if self.config.discord else None
        new_url = ft.TextField(
            label="新しい Webhook URL",
            hint_text="変更するときだけ入力",
            password=True,
            dense=True,
        )
        remove_env = ft.Checkbox(
            label=f"環境変数 {ENV_WEBHOOK_URL} を削除する",
            visible=env_url is not None,
        )
        error = ft.Text(problem, color=ft.Colors.ERROR, size=13, visible=bool(problem))
        crop_width = field(
            "resize処理の幅（px）", values.resize_width, "空欄なら縮小しない", "width"
        )
        preset_rows: list[tuple[ft.TextField, ft.TextField]] = []
        preset_list = ft.Column(spacing=6)

        def add_preset_row(name: str = "", rect: str = "") -> None:
            name_field = ft.TextField(
                label="名前", value=name, hint_text="ip", dense=True, width=140
            )
            rect_field = field("範囲 W:H:X:Y", rect, "912:509:44:314")
            pair = (name_field, rect_field)

            def remove(e: ft.Event[ft.IconButton]) -> None:
                preset_rows.remove(pair)
                preset_list.controls.remove(row)
                self.page.update()

            row = ft.Row(
                [
                    name_field,
                    rect_field,
                    ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="削除", on_click=remove),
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
            lines = [
                f"環境変数: {mask_webhook_url(env_url)}" if env_url else "環境変数: 未設定",
            ]
            if file_url:
                lines.append(f"config.toml: {mask_webhook_url(file_url)}（環境変数が優先）")
            return "\n".join(lines)

        def cancel(e: ft.Event[ft.TextButton]) -> None:
            self._event("button: 設定をキャンセル")
            self.page.pop_dialog()
            self.page.update()

        def save(e: ft.Event[ft.FilledButton]) -> None:
            self._event("button: 設定を保存")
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
            )
            try:
                data = apply_form(raw, form)
                parse_config(data, source="設定")  # check everything before writing anything
                env_message = update_webhook_env(
                    new_url.value or "", bool(remove_env.value), self.environment
                )
                config = save_settings(self.config_path, data)
            except (ConfigError, OSError) as exc:
                error.value = str(exc)
                error.visible = True
                self.page.update()
                return
            self.page.pop_dialog()
            if env_message:
                self._log(env_message)
            self._log(f"設定を保存しました: {self.config_path}")
            self._apply_config(config)
            self._log_config("settings saved")
            self.page.update()

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("設定"),
                content=ft.Container(
                    width=600,
                    height=max(320, (self.page.window.height or 800) - 230),
                    content=ft.Column(
                        [
                            ft.Text(
                                f"保存先: {self.config_path}",
                                size=12,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                                selectable=True,
                            ),
                            ft.Text("空欄の項目は既定値を使います。", size=12),
                            _section(
                                "録画",
                                ft.Row([hotkey, stop_hotkey], spacing=8),
                                ft.Row([watch_dir]),
                                ft.Row([lead, margin], spacing=8),
                            ),
                            _section(
                                "Discord 通知",
                                ft.Text(url_status(), size=12, selectable=False),
                                new_url,
                                remove_env,
                                ft.Row([username, mention], spacing=8),
                                ft.Text("通知するイベント", size=12),
                                ft.Row(list(events.values()), wrap=True, spacing=4),
                            ),
                            _section(
                                "crop処理・resize処理",
                                ft.Text(
                                    "crop処理の範囲をプリセットとして登録します。"
                                    "範囲は元の動画の座標で、幅:高さ:左上X:左上Y です。"
                                    "幅は resize処理の初期値です。",
                                    size=12,
                                ),
                                ft.Row([crop_width]),
                                preset_list,
                                ft.Row(
                                    [
                                        ft.TextButton(
                                            "プリセットを追加",
                                            icon=ft.Icons.ADD,
                                            on_click=add_preset,
                                        )
                                    ]
                                ),
                            ),
                            error,
                        ],
                        spacing=12,
                        scroll=ft.ScrollMode.AUTO,
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    ),
                ),
                actions=[
                    ft.TextButton("キャンセル", on_click=cancel),
                    ft.FilledButton("保存", on_click=save, disabled=bool(problem)),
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
        self.config = config
        self.session.update_config(config)
        self._refresh_notify()
        self._refresh_crop()
        self._refresh_watch_dir()
        self.page.update()

    def _notify_settings(self) -> tuple[DiscordSettings | None, str | None]:
        try:
            return resolve_settings(self.config.discord, os.environ), None
        except NotifyError as exc:
            return None, str(exc)

    def _confirm_test_notification(self, e: ft.Event[ft.PopupMenuItem]) -> None:
        settings = self.notify_settings
        if settings is None:
            return

        def cancel(e: ft.Event[ft.TextButton]) -> None:
            self.page.pop_dialog()

        async def send(e: ft.Event[ft.FilledButton]) -> None:
            self._event("button: テスト送信")
            self.page.pop_dialog()
            await self._send_test_notification()

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                icon=ft.Icon(ft.Icons.SEND),
                title=ft.Text("テスト通知"),
                content=ft.Text(f"{settings.masked_url} に送信します。\n送信しますか？"),
                actions=[
                    ft.TextButton("いいえ", on_click=cancel),
                    ft.FilledButton("はい", on_click=send),
                ],
            )
        )

    async def _send_test_notification(self) -> None:
        if self.notify_settings is None:
            return
        notifier = DiscordNotifier(self.notify_settings)
        note = Notification(
            "complete",
            "recslot のテスト通知です",
            (("送信元", "recslot GUI"),),
            "この通知が届いていれば、Discord への通知は正しく設定されています。",
        )
        try:
            await asyncio.to_thread(notifier.deliver, note)
        except NotifyError as exc:
            self._log(f"テスト通知を送れませんでした: {exc}", "warn")
        else:
            self._log(f"テスト通知を送りました（{self.notify_settings.masked_url}）")
        self.page.update()

    async def _pick_output(self, e: ft.Event[ft.IconButton]) -> None:
        path = await self.picker.get_directory_path(dialog_title="移動先")
        if path:
            self.output_dir.value = path
            self._field_changed(self.output_dir)

    async def _pick_video_file(self, e: ft.Event[ft.IconButton]) -> None:
        files = await self.picker.pick_files(
            dialog_title="処理する動画",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["mp4", "mov"],
        )
        if files and files[0].path:
            self.video_target.value = files[0].path
            self._field_changed(self.video_target)

    async def _open_crop_select(self, e: ft.Event[ft.TextButton]) -> None:
        self._event("button: 範囲を選ぶ")
        target = Path((self.video_target.value or "").strip())
        if not (target.is_file() and target.suffix.lower() in (".mp4", ".mov")):
            files = await self.picker.pick_files(
                dialog_title="範囲を選ぶ動画",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["mp4", "mov"],
            )
            if not files or not files[0].path:
                return
            target = Path(files[0].path)
        self._event(f"範囲を選ぶ動画: {target}")
        CropSelectDialog(
            self.page,
            target,
            self.config,
            self.config_path,
            on_saved=self._on_preset_saved,
            log=self._event,
            initial=self.config.crop.presets.get(self.crop_preset.value or ""),
        ).open()

    def _on_preset_saved(self, config: Config, name: str) -> None:
        self._log(f"プリセット「{name}」を保存しました: {self.config_path}")
        self._apply_config(config)
        self.crop_preset.value = name
        self.crop.value = True
        self.crop_preset.disabled = False
        self._log_config("preset saved")
        self.page.update()

    async def _pick_video_folder(self, e: ft.Event[ft.IconButton]) -> None:
        path = await self.picker.get_directory_path(dialog_title="処理する動画のフォルダ")
        if path:
            self.video_target.value = path
            self._field_changed(self.video_target)

    def _toggle_theme(self, e: ft.Event[ft.IconButton]) -> None:
        dark = self.page.platform_brightness == ft.Brightness.DARK
        if self.page.theme_mode is ft.ThemeMode.DARK or (
            self.page.theme_mode is ft.ThemeMode.SYSTEM and dark
        ):
            self.page.theme_mode = ft.ThemeMode.LIGHT
        else:
            self.page.theme_mode = ft.ThemeMode.DARK
        self._event(f"button: ライト/ダーク -> {self.page.theme_mode.value}")
        self.page.update()

    # ---------------------------------------------------------------- actions

    def _on_start(self, e: ft.Event[ft.FilledButton]) -> None:
        self._event("button: 予約を開始")
        self._show_error(None)
        try:
            self.session.start(self._form())
        except FormError as exc:
            self._show_error(str(exc))
            return
        self._set_running(True)

    def _on_process(self, e: ft.Event[ft.FilledTonalButton]) -> None:
        """Crop/resize existing videos; independent of the reservation."""
        self._event("button: 動画処理を開始")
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
                self.video_target.value or "", values.crop_preset, values.resize_width, notifier
            )
        except FormError as exc:
            self._show_error(str(exc))
            return
        self._log(f"動画処理を {count} 本受け付けました（順番に処理します）")
        self.page.update()

    def _on_stop(self, e: ft.Event[ft.OutlinedButton]) -> None:
        self._event("button: 停止")
        if self.session.running:
            self.session.stop()
            self.stop_button.disabled = True
            self.page.update()

    def _set_running(self, running: bool) -> None:
        self.start_button.disabled = running
        self.stop_button.disabled = not running
        self.page.update()

    def _show_error(self, message: str | None) -> None:
        self.error.value = message or ""
        self.error.visible = bool(message)
        self.page.update()

    def _log(self, line: str, level: str | None = None) -> None:
        """Add a line; ``level`` defaults to what the line itself says (warn or info).

        Every line is kept, so changing the filter later shows the hidden ones too.
        """
        line = hide_home(line)
        if not _STAMPED.match(line):
            # GUI and VIDEO lines get the run log's time stamp, so all lines look alike.
            line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {line}"
        level = level or line_level(line)
        self.log_entries.append((level, line))
        if shows(level, self.log_level):
            self._append_spans(line)

    def _append_spans(self, line: str) -> None:
        """Add a line as spans; an output path becomes a link that shows it in Explorer."""
        spans = self.log_text.spans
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
            self._log(f"フォルダが見つかりません: {shown_path}", "warn")
            self.page.update()
            return
        try:
            subprocess.Popen(command)  # a string: explorer parses /select, itself
        except OSError as exc:
            self._log(f"エクスプローラーを開けませんでした: {exc}", "warn")
            self.page.update()

    def _show_log(self) -> None:
        self.log_text.spans = []
        for line in self._visible_log():
            self._append_spans(line)

    def _stamped(self, kind: str, message: str, level: str) -> None:
        """A line in the run log's format: "[date time] KIND message"."""
        self._log(f"{kind} {message}", level)

    def _event(self, message: str) -> None:
        """A GUI operation; shown only with the "詳細" filter."""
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
        return [line for level, line in self.log_entries if shows(level, self.log_level)]

    def _on_log_level(self, e: ft.Event[ft.Dropdown]) -> None:
        self.log_level = self.log_level_select.value or DEFAULT_LOG_LEVEL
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
            ft.SnackBar(ft.Text(f"ログを {len(lines)} 行コピーしました"), duration=2000)
        )

    # -------------------------------------------------------------- dialogs

    def _show_confirm(self, request: ConfirmRequest) -> None:
        def answer(yes: bool) -> None:
            request.answer(yes)
            self.open_request = None
            self.page.pop_dialog()

        dialog = ft.AlertDialog(
            modal=True,
            icon=ft.Icon(ft.Icons.WARNING_AMBER, color=ft.Colors.ERROR),
            title=ft.Text("すでに録画中かもしれません"),
            content=ft.Text(
                "このまま開始キーを送ると、今の録画が止まる可能性があります。\n"
                f"続けますか？（{int(request.timeout)} 秒で自動的に取り消します）\n\n"
                f"{request.message}"
            ),
            actions=[
                ft.TextButton("取り消す", on_click=lambda e: answer(False)),
                ft.FilledButton("続ける", on_click=lambda e: answer(True)),
            ],
        )
        self.open_request = request
        self.page.show_dialog(dialog)

    # ---------------------------------------------------------------- ticker

    async def tick(self) -> None:
        while True:
            self._drain()
            await asyncio.sleep(TICK_SECONDS)

    def _drain(self) -> None:
        while not self.lines.empty():
            self._log(self.lines.get_nowait())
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
                self._log(f"エラー: {error}", "warn")
            elif outcome is not None:
                self._log(f"— {OUTCOME_LABELS.get(outcome, outcome.name)}")
            self._set_running(False)
        self._show_progress(self.session.progress())
        self.page.update()

    def _show_progress(self, progress: Progress) -> None:
        if progress.status is None or not self.session.running:
            self.status_label.value = "待機していません"
            self.status_icon.name = ft.Icons.SCHEDULE
            self.status_icon.color = ft.Colors.ON_SURFACE_VARIANT
            self.countdown.value = "--:--:--"
            self.times.value = ""
            return
        label, icon = STATUS_LABELS[progress.status]
        self.status_label.value = label
        self.status_icon.name = icon
        self.status_icon.color = (
            ft.Colors.RED if progress.status is Status.RECORDING else ft.Colors.PRIMARY
        )
        self.countdown.value = (
            format_remaining(progress.remaining_seconds)
            if progress.remaining_seconds is not None
            else "--:--:--"
        )
        if progress.start_at and progress.stop_at:
            self.times.value = (
                f"{progress.start_at:%H:%M:%S} 開始 → {progress.stop_at:%H:%M:%S} 停止"
            )

    # --------------------------------------------------------------- closing

    async def _on_window_event(self, e: ft.WindowEvent) -> None:
        if e.type is not ft.WindowEventType.CLOSE or self.closing:
            return
        self.closing = True
        if self.session.running:
            # Unlike closing a terminal, closing the window stops cleanly:
            # a recording in progress gets its stop hotkey.
            self._log("ウィンドウを閉じるため停止します")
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
            await self.page.window.destroy()

        async def close_after(e: ft.Event[ft.FilledButton]) -> None:
            self.page.pop_dialog()
            self._log("crop処理・resize処理が終わったら閉じます")
            self.page.update()
            await asyncio.to_thread(crops.wait)
            await self.page.window.destroy()

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("crop処理・resize処理の実行中です"),
                content=ft.Text(
                    f"処理が {crops.pending} 本残っています。\n"
                    "今すぐ閉じると、残りは処理されず、完了の通知も送られません。"
                    "処理中のファイルは途中で終わることがあります。"
                ),
                actions=[
                    ft.TextButton("キャンセル", on_click=cancel),
                    ft.TextButton("今すぐ閉じる", on_click=close_now),
                    ft.FilledButton("終わってから閉じる", on_click=close_after),
                ],
            )
        )


EVENT_LABELS = {
    "start": "開始",
    "complete": "完了",
    "warn": "警告",
    "error": "エラー",
}


def main(config_path: Path | None = None) -> None:
    config_error: str | None = None
    try:
        config = load_config(config_path)
    except ConfigError as exc:
        config, config_error = Config(), str(exc)

    async def start(page: ft.Page) -> None:
        app = RecslotApp(page, config, config_error, config_path)
        await app.tick()

    # The window belongs to the Flet client process; give it recslot's taskbar identity
    # so that pinning it keeps the recslot icon instead of Flet's.
    threading.Thread(
        target=taskbar.tag_window,
        args=(taskbar.default_identity(ICON),),
        name="recslot-taskbar",
        daemon=True,
    ).start()
    ft.run(start)


if __name__ == "__main__":
    main()
