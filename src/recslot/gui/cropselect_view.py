"""The "crop範囲を選ぶ" dialog: drag a rectangle on a frame of the video.

The geometry and the frame extraction live in recslot.cropselect; this module
only builds the Flet controls and wires them together.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path

import flet as ft

from recslot.config import Config
from recslot.crop import CropError, CropRect, check_preset_name, parse_crop
from recslot.cropdetect import CropDetector, DetectError
from recslot.cropselect import (
    FrameSource,
    Lens,
    Scale,
    VideoFacts,
    clamp_rect,
    rect_between,
    rect_text,
)
from recslot.home import hide_home
from recslot.settings import save_crop_preset

DISPLAY_WIDTH = 800
LENS = Lens(zoom=4, size=176)
SELECTION_COLOR = ft.Colors.RED
CROSSHAIR_COLOR = ft.Colors.YELLOW
FIELD_LABELS = (("w", "幅 W"), ("h", "高さ H"), ("x", "左上 X"), ("y", "左上 Y"))
HELP_TEXT = (
    "画像の上をドラッグして範囲を選びます。"
    "数値を直接書き換えても選べます（元の動画の座標です）。"
    "右の拡大表示で、カーソル付近を 4 倍で確かめられます。"
)
BAD_NUMBERS = "範囲は 0 以上の整数で入力してください（幅と高さは 1 以上）"
NOT_FOUND = "範囲が見つかりませんでした。ドラッグで選んでください"
BAD_NAME = "プリセット名は英数字、- と _ で入力してください（auto は使えません）"


class CropSelectDialog:
    """One dialog for one video; ``on_saved`` gets the new config and the preset name."""

    def __init__(
        self,
        page: ft.Page,
        video: Path,
        config: Config,
        config_path: Path,
        on_saved: Callable[[Config, str], None],
        log: Callable[[str], None],
        initial: CropRect | None = None,
        source: FrameSource | None = None,
    ) -> None:
        self.page = page
        self.video = video
        self.config = config
        self.config_path = config_path
        self.on_saved = on_saved
        self.log = log
        self.source = source or FrameSource(video)
        self.facts: VideoFacts | None = None
        self.scale: Scale | None = None
        self.rect = initial
        self.anchor: tuple[int, int] | None = None
        self.position = 0.0
        self.overwrite_name = ""  # a preset name the user was warned about
        self.loading = False

    # ------------------------------------------------------------------ build

    def open(self) -> None:
        # Hidden until the first frame arrives: an Image needs a source to show.
        self.frame = ft.Image(src=b"", fit=ft.BoxFit.FILL, gapless_playback=True, visible=False)
        self.box = ft.Container(
            border=ft.Border.all(2, SELECTION_COLOR), visible=False, left=0, top=0
        )
        self.stack = ft.Stack([self.frame, self.box], width=DISPLAY_WIDTH, height=450)
        self.surface = ft.GestureDetector(
            content=self.stack,
            mouse_cursor=ft.MouseCursor.PRECISE,
            drag_interval=30,
            hover_interval=40,
            on_pan_start=self._on_pan_start,
            on_pan_update=self._on_pan_update,
            on_pan_end=self._on_pan_end,
            on_hover=self._on_hover,
        )
        self.lens_frame = ft.Image(
            src=b"",
            fit=ft.BoxFit.FILL,
            filter_quality=ft.FilterQuality.NONE,  # show the pixels as squares
            left=0,
            top=0,
            visible=False,
        )
        self.lens_box = ft.Container(
            border=ft.Border.all(1, SELECTION_COLOR), visible=False, left=0, top=0
        )
        half = LENS.size // 2
        self.lens = ft.Container(
            width=LENS.size,
            height=LENS.size,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            border=ft.Border.all(1, ft.Colors.OUTLINE),
            content=ft.Stack(
                [
                    self.lens_frame,
                    self.lens_box,
                    ft.Container(
                        left=half, top=0, width=1, height=LENS.size, bgcolor=CROSSHAIR_COLOR
                    ),
                    ft.Container(
                        left=0, top=half, width=LENS.size, height=1, bgcolor=CROSSHAIR_COLOR
                    ),
                ],
                width=LENS.size,
                height=LENS.size,
            ),
        )
        self.cursor_text = ft.Text("", size=12, font_family="Consolas")
        self.slider = ft.Slider(
            min=0,
            max=1,
            value=0,
            expand=True,
            on_change=self._on_slide,
            on_change_end=self._on_slide_end,
        )
        self.time_text = ft.Text("0:00.000", size=12, font_family="Consolas", width=90)
        self.fields = {
            key: ft.TextField(
                label=label,
                dense=True,
                width=96,
                text_size=13,
                on_blur=self._on_field,
                on_submit=self._on_field,
            )
            for key, label in FIELD_LABELS
        }
        self.rect_text = ft.Text("", size=12, font_family="Consolas", selectable=True)
        self.name = ft.TextField(label="プリセット名", hint_text="game", dense=True, width=180)
        self.status = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.error = ft.Text("", size=12, color=ft.Colors.ERROR, visible=False)
        self.detect_button = ft.OutlinedButton(
            "自動解析",
            icon=ft.Icons.AUTO_FIX_HIGH,
            on_click=self._on_detect,
            tooltip="映像が動いている範囲を解析して、選択に入れます",
        )
        self.save_button = ft.FilledButton("プリセットに保存", on_click=self._on_save)

        def step(
            icon: ft.IconData, tooltip: str, seconds: float = 0, frames: int = 0
        ) -> ft.Control:
            def handler(e: ft.Event[ft.IconButton]) -> None:
                delta = seconds + frames * self._frame_seconds()
                self.page.run_task(self._load_at, self.position + delta)

            return ft.IconButton(icon, tooltip=tooltip, on_click=handler)

        controls = ft.Row(
            [
                step(ft.Icons.REPLAY_5, "5 秒戻る", seconds=-5),
                step(ft.Icons.SKIP_PREVIOUS, "1 フレーム戻る", frames=-1),
                self.slider,
                step(ft.Icons.SKIP_NEXT, "1 フレーム進む", frames=1),
                step(ft.Icons.FORWARD_5, "5 秒進む", seconds=5),
                self.time_text,
            ],
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        side = ft.Column(
            [
                self.lens,
                self.cursor_text,
                ft.Row([self.fields["w"], self.fields["h"]], spacing=6),
                ft.Row([self.fields["x"], self.fields["y"]], spacing=6),
                self.rect_text,
                self.detect_button,
            ],
            spacing=10,
            width=LENS.size + 22,
        )
        self.dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("crop範囲を選ぶ"),
            content=ft.Container(
                width=DISPLAY_WIDTH + LENS.size + 50,
                content=ft.Column(
                    [
                        ft.Text(
                            hide_home(str(self.video)),
                            size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                            selectable=True,
                        ),
                        ft.Text(HELP_TEXT, size=12),
                        ft.Row(
                            [self.surface, side],
                            spacing=16,
                            vertical_alignment=ft.CrossAxisAlignment.START,
                        ),
                        controls,
                        ft.Row([self.name, self.status], spacing=12),
                        self.error,
                    ],
                    spacing=10,
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                ),
            ),
            actions=[
                ft.TextButton("閉じる", on_click=self._on_close),
                self.save_button,
            ],
        )
        self.page.show_dialog(self.dialog)
        self.page.run_task(self._start)

    # ------------------------------------------------------------- loading

    async def _start(self) -> None:
        self._set_status("動画を読み込んでいます…")
        try:
            self.facts = await asyncio.to_thread(self.source.facts)
        except DetectError as exc:
            self._show_error(str(exc))
            return
        facts = self.facts
        self.scale = Scale(facts.width, facts.height, DISPLAY_WIDTH)
        height = self.scale.display_height
        self.stack.height = height
        self.frame.width, self.frame.height = DISPLAY_WIDTH, height
        self.slider.max = max(facts.duration - facts.frame_seconds, 0.001)
        self.rect_text.value = f"動画 {facts.width}x{facts.height}, {facts.duration:.1f} 秒"
        if self.rect is not None:
            self.rect = clamp_rect(self.rect, facts.width, facts.height)
        await self._load_at(facts.duration / 2)
        self._show_rect()

    async def _load_at(self, seconds: float) -> None:
        if self.facts is None or self.loading:
            return
        seconds = min(max(seconds, 0.0), self.slider.max or 0.0)
        self.loading = True
        self._set_status("フレームを読み込んでいます…")
        try:
            png = await asyncio.to_thread(self.source.frame, seconds)
        except DetectError as exc:
            self._show_error(str(exc))
            return
        finally:
            self.loading = False
        self.position = seconds
        self.slider.value = seconds
        self.time_text.value = _clock(seconds)
        self.frame.src = png
        self.lens_frame.src = png
        self.frame.visible = self.lens_frame.visible = True
        self._set_status("")

    def _frame_seconds(self) -> float:
        return self.facts.frame_seconds if self.facts is not None else 1 / 30

    def _on_slide(self, e: ft.Event[ft.Slider]) -> None:
        self.time_text.value = _clock(float(self.slider.value or 0))
        self.page.update()

    async def _on_slide_end(self, e: ft.Event[ft.Slider]) -> None:
        await self._load_at(float(self.slider.value or 0))

    # ------------------------------------------------------------ selection

    def _video_point(self, position: ft.Offset | None) -> tuple[int, int] | None:
        if self.scale is None or position is None:
            return None
        return self.scale.to_video(position.x, position.y)

    def _on_pan_start(self, e: ft.DragStartEvent[ft.GestureDetector]) -> None:
        self.anchor = self._video_point(e.local_position)

    def _on_pan_update(self, e: ft.DragUpdateEvent[ft.GestureDetector]) -> None:
        point = self._video_point(e.local_position)
        if self.anchor is None or point is None:
            return
        rect = rect_between(self.anchor, point)
        if rect is not None:
            self.rect = rect
        self._move_lens(point)
        self._show_rect()

    def _on_pan_end(self, e: ft.DragEndEvent[ft.GestureDetector]) -> None:
        self.anchor = None
        if self.rect is not None:
            self.log(f"範囲を選択: {self.rect}")

    def _on_hover(self, e: ft.HoverEvent[ft.GestureDetector]) -> None:
        point = self._video_point(e.local_position)
        if point is not None:
            self._move_lens(point)
            self.page.update()

    def _move_lens(self, point: tuple[int, int]) -> None:
        if self.facts is None:
            return
        left, top, width, height = LENS.placement(point, self.facts.width, self.facts.height)
        self.lens_frame.left, self.lens_frame.top = left, top
        self.lens_frame.width, self.lens_frame.height = width, height
        if self.rect is not None:
            self.lens_box.left = left + self.rect.x * LENS.zoom
            self.lens_box.top = top + self.rect.y * LENS.zoom
            self.lens_box.width = self.rect.width * LENS.zoom
            self.lens_box.height = self.rect.height * LENS.zoom
            self.lens_box.visible = True
        self.cursor_text.value = f"カーソル X {point[0]}, Y {point[1]}"

    def _on_field(self, e: ft.Event[ft.TextField]) -> None:
        if self.facts is None:
            return
        values = [(self.fields[key].value or "").strip() for key in ("w", "h", "x", "y")]
        try:
            rect = parse_crop(":".join(values))
        except CropError:
            self._show_error(BAD_NUMBERS)
            return
        clamped = clamp_rect(rect, self.facts.width, self.facts.height)
        if clamped is None:
            self._show_error("範囲が動画の外にあります")
            return
        if clamped != self.rect:
            self.rect = clamped
            self.log(f"範囲を入力: {self.rect}")
        self.error.visible = False
        self._show_rect()

    def _show_rect(self) -> None:
        rect = self.rect
        if rect is None or self.scale is None:
            self.box.visible = False
            self.page.update()
            return
        left, top, width, height = self.scale.to_display(rect)
        self.box.left, self.box.top, self.box.width, self.box.height = left, top, width, height
        self.box.visible = True
        for key, value in zip("whxy", (rect.width, rect.height, rect.x, rect.y), strict=True):
            self.fields[key].value = str(value)
        self.rect_text.value = str(rect)
        self.page.update()

    # -------------------------------------------------------------- actions

    async def _on_detect(self, e: ft.Event[ft.OutlinedButton]) -> None:
        self.log("button: 自動解析（範囲を選ぶ）")
        self.detect_button.disabled = True
        self._set_status("範囲を解析しています…")
        try:
            found = await asyncio.to_thread(CropDetector().detect, self.video)
        except DetectError as exc:
            self._show_error(str(exc))
            found = None
        finally:
            self.detect_button.disabled = False
        if found is None:
            return
        for attempt in found.attempts:
            mark = "ok" if attempt.accepted else "--"
            found_rect = attempt.rect or "none"
            self.log(f"auto crop [{mark}] {attempt.method}: {found_rect}: {attempt.reason}")
        if found.rect is None:
            self._set_status("")
            self._show_error(NOT_FOUND)
            return
        self.rect = found.rect
        self.error.visible = False
        self._set_status(f"自動解析の結果（{found.method}）を入れました")
        self._show_rect()

    def _on_save(self, e: ft.Event[ft.FilledButton]) -> None:
        name = (self.name.value or "").strip()
        if self.rect is None:
            self._show_error("先に範囲を選んでください")
            return
        try:
            check_preset_name(name)
        except CropError:
            self._show_error(BAD_NAME)
            return
        if name in self.config.crop.presets and name != self.overwrite_name:
            self.overwrite_name = name
            self._show_error(
                f"プリセット「{name}」はすでにあります"
                f"（{self.config.crop.presets[name]}）。もう一度押すと上書きします"
            )
            return
        try:
            config = save_crop_preset(self.config_path, name, rect_text(self.rect))
        except (OSError, ValueError) as exc:
            self._show_error(f"保存できませんでした: {exc}")
            return
        self.log(f"button: プリセットに保存（{name} = {self.rect}）")
        self.page.pop_dialog()
        self.on_saved(config, name)

    def _on_close(self, e: ft.Event[ft.TextButton]) -> None:
        self.log("button: 範囲を選ぶを閉じる")
        self.page.pop_dialog()
        self.page.update()

    # -------------------------------------------------------------- helpers

    def _set_status(self, text: str) -> None:
        self.status.value = text
        self.page.update()

    def _show_error(self, text: str) -> None:
        self.error.value = text
        self.error.visible = True
        self.status.value = ""
        self.page.update()


def _clock(seconds: float) -> str:
    minutes, rest = divmod(max(seconds, 0.0), 60)
    hours, minutes = divmod(int(minutes), 60)
    if hours:
        return f"{hours}:{minutes:02d}:{rest:06.3f}"
    return f"{minutes}:{rest:06.3f}"
