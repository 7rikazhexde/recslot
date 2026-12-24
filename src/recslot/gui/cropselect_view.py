"""The crop selection dialog: draw a rectangle on a frame of the video and adjust it.

The geometry and the frame extraction live in recslot.cropselect; this module
only builds the Flet controls and wires them together.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path

import flet as ft

from recslot import config as config_file
from recslot.config import Config
from recslot.crop import CropError, CropRect, check_preset_name, parse_crop
from recslot.cropdetect import CropDetector, DetectError
from recslot.cropselect import (
    WHOLE,
    FrameSource,
    Grip,
    Lens,
    Scale,
    VideoFacts,
    clamp_rect,
    grip_at,
    grip_point,
    move_rect,
    rect_between,
    rect_text,
)
from recslot.gui.window import WindowRoom
from recslot.home import hide_home
from recslot.i18n import t
from recslot.settings import save_crop_preset

# The largest frame, and how much a small video is magnified at most.
DISPLAY_WIDTH = 800
DISPLAY_HEIGHT = 520
MAX_SCALE = 2
# The column beside the frame is about this tall, so a lower frame would save nothing.
SIDE_HEIGHT = 370
# The dialog's content besides the frame, and the window besides that content.
CONTENT_WIDTH = 226
CONTENT_HEIGHT = 210
# The note about the corners (two lines), which is shown on a Mac only.
NOTE_HEIGHT = 46
OUTER_WIDTH = 104
OUTER_HEIGHT = 230
# Narrower, the slider would be too short. It is what the smallest window has room for.
MIN_CONTENT_WIDTH = 856
LENS = Lens(zoom=4, size=176)
SELECTION_COLOR = ft.Colors.RED
CHOSEN_COLOR = ft.Colors.AMBER  # the edges that the arrow keys move
CROSSHAIR_COLOR = ft.Colors.YELLOW
FIELD_KEYS = ("w", "h", "x", "y")
# A shorter drag is a click, which must not change the frame.
MIN_DRAG = 3
ARROWS = {
    "Arrow Left": (-1, 0),
    "Arrow Right": (1, 0),
    "Arrow Up": (0, -1),
    "Arrow Down": (0, 1),
}


def is_adjust_key(key: str) -> bool:
    """Whether ``key`` keeps a drag from drawing: Ctrl, or Command on a Mac."""
    # On a Mac, Ctrl and a click are a right click.
    return key.startswith("Meta" if config_file.on_mac() else "Control")


def pointer_for(grip: Grip | None) -> ft.MouseCursor:
    """The mouse pointer that shows what a drag will do; None draws a new frame."""
    if grip is None:
        return ft.MouseCursor.PRECISE
    if grip == WHOLE:
        return ft.MouseCursor.MOVE
    if not grip.vertical:
        return ft.MouseCursor.RESIZE_LEFT_RIGHT
    if not grip.horizontal:
        return ft.MouseCursor.RESIZE_UP_DOWN
    if grip.horizontal == grip.vertical:
        return ft.MouseCursor.RESIZE_UP_LEFT_DOWN_RIGHT
    return ft.MouseCursor.RESIZE_UP_RIGHT_DOWN_LEFT


def box_border(grip: Grip) -> ft.Border:
    """The frame's border, with the edges in ``grip`` in another color."""

    def side(chosen: bool) -> ft.BorderSide:
        return ft.BorderSide(2, CHOSEN_COLOR if chosen else SELECTION_COLOR)

    return ft.Border(
        left=side(grip.horizontal < 0),
        right=side(grip.horizontal > 0),
        top=side(grip.vertical < 0),
        bottom=side(grip.vertical > 0),
    )


def frame_size(
    video_width: int,
    video_height: int,
    room_width: float = DISPLAY_WIDTH,
    room_height: float = DISPLAY_HEIGHT,
) -> tuple[float, float]:
    """The size at which the whole frame is shown in the room there is for it."""
    factor = min(
        MAX_SCALE,
        min(room_width, DISPLAY_WIDTH) / video_width,
        min(room_height, DISPLAY_HEIGHT) / video_height,
    )
    return video_width * factor, video_height * factor


def corner_note() -> ft.Row | None:
    """On a Mac: why a recorded window has black corners, and how to leave them out."""
    if not config_file.on_mac():
        return None
    return ft.Row(
        [
            ft.Icon(ft.Icons.INFO_OUTLINE, size=18),
            ft.Text(t("select.corners"), size=12, expand=True),
        ],
        spacing=8,
    )


def content_size(
    frame_width: float, frame_height: float, note_height: float = 0
) -> tuple[float, float]:
    """The size of the dialog's content around a frame of this size."""
    return (
        max(frame_width + CONTENT_WIDTH, MIN_CONTENT_WIDTH),
        max(frame_height, SIDE_HEIGHT) + CONTENT_HEIGHT + note_height,
    )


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
        self.grip = WHOLE  # what the arrow keys move
        self.pressed: ft.Offset | None = None  # where the mouse button went down
        self.dragged: Grip | None = None  # what the drag moves, if there is a frame there
        self.draws = False  # whether the drag draws a new frame
        self.dragging = False
        self.before: CropRect | None = None  # the frame when the drag or the key began
        self.adjust_only = False
        self.typing = False
        self.keys_ready = False
        self.pointer: ft.Offset | None = None
        self.lens_center = (0, 0)
        self.position = 0.0
        self.overwrite_name = ""  # a preset name the user was warned about
        self.loading = False
        self.window = WindowRoom(page)
        self.closed = False
        self.note = corner_note()
        self.note_height = NOTE_HEIGHT if self.note is not None else 0

    # ------------------------------------------------------------------ build

    def open(self) -> None:
        # Hidden until the first frame arrives: an Image needs a source to show.
        self.frame = ft.Image(src=b"", fit=ft.BoxFit.FILL, gapless_playback=True, visible=False)
        self.box = ft.Container(border=box_border(WHOLE), visible=False, left=0, top=0)
        self.stack = ft.Stack([self.frame, self.box], width=DISPLAY_WIDTH, height=450)
        self.surface = ft.GestureDetector(
            content=self.stack,
            mouse_cursor=ft.MouseCursor.PRECISE,
            drag_interval=30,
            hover_interval=40,
            on_pan_down=self._on_pan_down,
            on_pan_update=self._on_pan_update,
            on_pan_end=self._on_pan_end,
            on_enter=self._on_enter,
            on_hover=self._on_hover,
        )
        # An unseen field has the focus while the frame is adjusted, so the arrow keys of the other
        # fields and of the slider stay theirs. A plain listener loses it to the next control at
        # the first arrow key, as Flutter moves the focus with them; a text field keeps them.
        self.key_field = ft.TextField(
            read_only=True,
            show_cursor=False,
            ignore_pointers=True,
            width=1,
            height=1,
            opacity=0,
            on_focus=self._on_keys_ready,
            on_blur=self._on_keys_gone,
        )
        self.arrow_keys = ft.KeyboardListener(
            content=ft.Stack([self.key_field, self.surface]),
            on_key_down=self._on_arrow,
            on_key_repeat=self._on_arrow,
            on_key_up=self._on_arrow_up,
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
                label=t(f"select.field.{key}"),
                dense=True,
                width=96,
                text_size=13,
                on_focus=self._on_typing,
                on_blur=self._on_field_left,
                on_submit=self._on_field,
            )
            for key in FIELD_KEYS
        }
        self.rect_text = ft.Text("", size=12, font_family="Consolas", selectable=True)
        self.name = ft.TextField(
            label=t("select.preset_name"),
            hint_text="game",
            dense=True,
            width=180,
            on_focus=self._on_typing,
            on_blur=self._on_typing_ended,
        )
        self.status = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.error = ft.Text("", size=12, color=ft.Colors.ERROR, visible=False)
        self.detect_button = ft.OutlinedButton(
            t("crop.auto_label"),
            icon=ft.Icons.AUTO_FIX_HIGH,
            on_click=self._on_detect,
            tooltip=t("select.detect_tooltip"),
        )
        self.save_button = ft.FilledButton(t("select.save"), on_click=self._on_save)

        def step(
            icon: ft.IconData, tooltip: str, seconds: float = 0, frames: int = 0
        ) -> ft.Control:
            def handler(e: ft.Event[ft.IconButton]) -> None:
                delta = seconds + frames * self._frame_seconds()
                self.page.run_task(self._load_at, self.position + delta)

            return ft.IconButton(icon, tooltip=tooltip, on_click=handler)

        controls = ft.Row(
            [
                step(ft.Icons.REPLAY_5, t("select.back_5s"), seconds=-5),
                step(ft.Icons.SKIP_PREVIOUS, t("select.back_frame"), frames=-1),
                self.slider,
                step(ft.Icons.SKIP_NEXT, t("select.next_frame"), frames=1),
                step(ft.Icons.FORWARD_5, t("select.forward_5s"), seconds=5),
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
            inset_padding=ft.Padding.symmetric(horizontal=16, vertical=16),
            title=ft.Text(t("select.title")),
            content=ft.Container(
                width=DISPLAY_WIDTH + CONTENT_WIDTH,
                content=ft.KeyboardListener(
                    autofocus=True,
                    on_key_down=lambda e: self._on_adjust_key(e.key, held=True),
                    on_key_up=lambda e: self._on_adjust_key(e.key, held=False),
                    content=ft.Column(
                        [
                            ft.Text(
                                hide_home(str(self.video)),
                                size=12,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                                selectable=True,
                            ),
                            ft.Text(
                                t("select.help", key="⌘" if config_file.on_mac() else "Ctrl"),
                                size=12,
                            ),
                            *([self.note] if self.note is not None else []),
                            ft.Row(
                                [self.arrow_keys, side],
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
            ),
            actions=[
                ft.TextButton(t("gui.button.close"), on_click=self._on_close),
                self.save_button,
            ],
        )
        self.page.show_dialog(self.dialog)
        self.page.run_task(self._start)

    # ------------------------------------------------------------- loading

    async def _start(self) -> None:
        self._set_status(t("select.loading_video"))
        try:
            self.facts = await asyncio.to_thread(self.source.facts)
        except DetectError as exc:
            self._show_error(str(exc))
            return
        facts = self.facts
        if self.closed:
            return
        width, height = self._fit(facts)
        self.scale = Scale(facts.width, facts.height, width)
        self.stack.width, self.stack.height = width, height
        self.frame.width, self.frame.height = width, height
        self.slider.max = max(facts.duration - facts.frame_seconds, 0.001)
        self.rect_text.value = t(
            "select.video_facts",
            width=facts.width,
            height=facts.height,
            seconds=f"{facts.duration:.1f}",
        )
        if self.rect is not None:
            self.rect = clamp_rect(self.rect, facts.width, facts.height)
        await self._load_at(facts.duration / 2)
        self._show_rect()

    def _fit(self, facts: VideoFacts) -> tuple[float, float]:
        """Fit the dialog to the video and the window to the dialog; return the frame's size."""
        content = content_size(*frame_size(facts.width, facts.height), self.note_height)
        window = self.window.enlarge(content[0] + OUTER_WIDTH, content[1] + OUTER_HEIGHT)
        # Less than asked for on a small screen.
        frame = frame_size(
            facts.width,
            facts.height,
            window[0] - OUTER_WIDTH - CONTENT_WIDTH,
            max(window[1] - OUTER_HEIGHT - CONTENT_HEIGHT - self.note_height, SIDE_HEIGHT),
        )
        assert isinstance(self.dialog.content, ft.Container)
        size = content_size(*frame, self.note_height)
        self.dialog.content.width, self.dialog.content.height = size
        return frame

    async def _load_at(self, seconds: float) -> None:
        if self.facts is None or self.loading:
            return
        seconds = min(max(seconds, 0.0), self.slider.max or 0.0)
        self.loading = True
        self._set_status(t("select.loading_frame"))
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

    def _on_pan_down(self, e: ft.DragDownEvent[ft.GestureDetector]) -> None:
        if self.scale is None:
            return
        if any(field.value for field in self.fields.values()):
            self._on_field()  # numbers typed just now count before the frame moves
        self.pressed = e.local_position
        self.dragging = False
        self.before = self.rect
        self.dragged = self._grip_at(e.local_position)
        self.draws = self.dragged is None and not self.adjust_only
        self.grip = self.dragged or WHOLE
        self._show_rect()
        self.page.run_task(self.key_field.focus)

    def _on_pan_update(self, e: ft.DragUpdateEvent[ft.GestureDetector]) -> None:
        start, now = self.pressed, e.local_position
        if self.scale is None or self.facts is None or start is None:
            return
        moved = now.x - start.x, now.y - start.y
        if not self.dragging and max(abs(moved[0]), abs(moved[1])) < MIN_DRAG:
            return
        self.dragging = True
        point = self.scale.to_video(now.x, now.y)
        if self.dragged is not None and self.before is not None:
            by = round(moved[0] / self.scale.factor), round(moved[1] / self.scale.factor)
            size = self.facts.width, self.facts.height
            self.rect = move_rect(self.before, self.dragged, by, *size)
            point = grip_point(self.rect, self.dragged, point)
        elif self.draws:
            self.rect = rect_between(self.scale.to_video(start.x, start.y), point) or self.rect
        self._move_lens(point)
        self._show_rect()

    def _on_pan_end(self, e: ft.DragEndEvent[ft.GestureDetector]) -> None:
        self.pressed = None
        if self.rect is not None and self.rect != self.before:
            self.log(f"select crop: drag {self.rect}")

    def _grip_at(self, position: ft.Offset) -> Grip | None:
        if self.scale is None or self.rect is None:
            return None
        return grip_at(self.scale, self.rect, position.x, position.y, self.adjust_only)

    def _on_adjust_key(self, key: str, held: bool) -> None:
        if is_adjust_key(key):
            self.adjust_only = held
            self._show_pointer()
            self.page.update()

    def release_keys(self) -> None:
        """Forget a held key: its release is not reported while another window is in front."""
        self.adjust_only = False

    def _on_arrow(self, e: ft.KeyDownEvent | ft.KeyRepeatEvent) -> None:
        # The listener can keep the focus without its field, after a click on the slider.
        if e.key not in ARROWS or not self.keys_ready:
            return
        if self.rect is None or self.facts is None:
            return
        size = self.facts.width, self.facts.height
        self.rect = move_rect(self.rect, self.grip, ARROWS[e.key], *size)
        self._move_lens(grip_point(self.rect, self.grip, self.lens_center))
        self._show_rect()

    def _on_arrow_up(self, e: ft.KeyUpEvent) -> None:
        if e.key in ARROWS and self.keys_ready and self.rect is not None:
            self.log(f"select crop: arrow keys {self.rect}")

    def _show_pointer(self) -> None:
        if self.pointer is not None:
            self.surface.mouse_cursor = pointer_for(self._grip_at(self.pointer))

    def _on_enter(self, e: ft.HoverEvent[ft.GestureDetector]) -> None:
        # Without the focus, Ctrl would not be noticed. A text field in use keeps it: the dialog
        # notices Ctrl there too.
        if not self.typing:
            self.page.run_task(self.key_field.focus)

    def _on_hover(self, e: ft.HoverEvent[ft.GestureDetector]) -> None:
        self.pointer = e.local_position
        point = self._video_point(e.local_position)
        if point is not None:
            self._show_pointer()
            self._move_lens(point)
            self.page.update()

    def _move_lens(self, point: tuple[int, int]) -> None:
        if self.facts is None:
            return
        self.lens_center = point
        left, top, width, height = LENS.placement(point, self.facts.width, self.facts.height)
        self.lens_frame.left, self.lens_frame.top = left, top
        self.lens_frame.width, self.lens_frame.height = width, height
        if self.rect is not None:
            self.lens_box.left = left + self.rect.x * LENS.zoom
            self.lens_box.top = top + self.rect.y * LENS.zoom
            self.lens_box.width = self.rect.width * LENS.zoom
            self.lens_box.height = self.rect.height * LENS.zoom
            self.lens_box.visible = True
        self.cursor_text.value = t("select.cursor", x=point[0], y=point[1])

    def _on_keys_ready(self, e: ft.Event[ft.TextField]) -> None:
        self.keys_ready = True

    def _on_keys_gone(self, e: ft.Event[ft.TextField]) -> None:
        self.keys_ready = False

    def _on_typing(self, e: ft.Event[ft.TextField]) -> None:
        self.typing = True

    def _on_typing_ended(self, e: ft.Event[ft.TextField]) -> None:
        self.typing = False

    def _on_field_left(self, e: ft.Event[ft.TextField]) -> None:
        self.typing = False
        self._on_field()

    def _on_field(self, e: ft.Event[ft.TextField] | None = None) -> None:
        if self.facts is None:
            return
        values = [(self.fields[key].value or "").strip() for key in ("w", "h", "x", "y")]
        try:
            rect = parse_crop(":".join(values))
        except CropError:
            self._show_error(t("select.bad_numbers"))
            return
        clamped = clamp_rect(rect, self.facts.width, self.facts.height)
        if clamped is None:
            self._show_error(t("select.outside"))
            return
        if clamped != self.rect:
            self.rect = clamped
            self.log(f"select crop: typed {self.rect}")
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
        self.box.border = box_border(self.grip)
        self.box.visible = True
        for key, value in zip("whxy", (rect.width, rect.height, rect.x, rect.y), strict=True):
            self.fields[key].value = str(value)
        self.rect_text.value = str(rect)
        self.page.update()

    # -------------------------------------------------------------- actions

    async def _on_detect(self, e: ft.Event[ft.OutlinedButton]) -> None:
        self.log("button: select crop auto detect")
        self.detect_button.disabled = True
        self._set_status(t("select.detecting"))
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
            self._show_error(t("select.not_found"))
            return
        self.rect = found.rect
        self.error.visible = False
        self._set_status(t("select.detected", method=found.method))
        self._show_rect()

    def _on_save(self, e: ft.Event[ft.Button]) -> None:
        name = (self.name.value or "").strip()
        if self.rect is None:
            self._show_error(t("select.no_rect"))
            return
        try:
            check_preset_name(name)
        except CropError:
            self._show_error(t("select.bad_name"))
            return
        if name in self.config.crop.presets and name != self.overwrite_name:
            self.overwrite_name = name
            self._show_error(t("select.exists", name=name, rect=self.config.crop.presets[name]))
            return
        try:
            config = save_crop_preset(self.config_path, name, rect_text(self.rect))
        except (OSError, ValueError) as exc:
            self._show_error(t("select.save_failed", error=exc))
            return
        self.log(f"button: select crop save ({name} = {self.rect})")
        self.closed = True
        self.page.pop_dialog()
        self.page.run_task(self.window.restore)
        self.on_saved(config, name)

    def _on_close(self, e: ft.Event[ft.TextButton]) -> None:
        self.log("button: select crop close")
        self.closed = True
        self.page.pop_dialog()
        self.page.run_task(self.window.restore)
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
