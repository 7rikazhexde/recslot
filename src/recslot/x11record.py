"""Recording on a Linux desktop with X11: ffmpeg takes the picture with ``x11grab``.

Unlike Windows, X11 gives a picture whenever ffmpeg asks for one, also of a still window.
"""

import os
import shutil
from collections.abc import Callable
from pathlib import Path

from recslot import x11
from recslot.captureerror import CaptureError
from recslot.ffrecord import (
    FPS,
    CaptureOptions,
    FfmpegRecorder,
    SoundCapture,
    _output,
    _pick_display,
    _Source,
    can_encode,
    nvenc_args,
)
from recslot.loopback import OnSound
from recslot.processes import launchers
from recslot.pulse import PulseCapture
from recslot.screens import Displays, Windows
from recslot.windowchoice import find

# Without a GPU the CPU encodes, which has enough to do with the program that is recorded.
CPU_FPS = 30
# ffmpeg would first collect pictures to learn what they look like. The first one would then be old
# when it comes, up to 0.3 seconds for a small window, and the sound would be early by that.
_AT_ONCE = ("-probesize", "32", "-analyzeduration", "0")
# The colors of HD video, named in the file, so that players do not guess.
COLORS = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
_COLOR_NAMES = ("-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709")


def find_encoder(ffmpeg: str | None) -> tuple[str, bool]:
    """The ffmpeg to use, and whether an NVIDIA GPU encodes. Raises CaptureError."""
    ffmpeg = ffmpeg or shutil.which("ffmpeg")
    if ffmpeg is None:
        raise CaptureError("no_ffmpeg")
    gpu = can_encode(ffmpeg, "h264_nvenc")
    if not gpu and not can_encode(ffmpeg, "libx264"):
        raise CaptureError("no_encoder")
    return ffmpeg, gpu


def picture_rate(gpu: bool) -> int:
    return FPS if gpu else CPU_FPS


def encode_args(gpu: bool, width: int) -> list[str]:
    """How a recording is encoded: each picture is written at once."""
    cpu = ("-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-crf", "23")
    return [*(nvenc_args(width) if gpu else cpu), *_COLOR_NAMES]


class X11Recorder(FfmpegRecorder):
    def __init__(
        self,
        options: CaptureOptions,
        folder: Path,
        *,
        ffmpeg: str | None = None,
        windows: Windows = x11.list_windows,
        displays: Displays = x11.list_displays,
        sound: Callable[[int, OnSound, bool], SoundCapture] | None = None,
        exists: Callable[[int], bool] = x11.window_exists,
        minimized: Callable[[int], bool] = x11.window_minimized,
        started_by: Callable[[], frozenset[int]] = launchers,
        place: Callable[[int], tuple[int, int] | None] = x11.display_place,
    ) -> None:
        super().__init__(
            options,
            folder,
            ffmpeg=ffmpeg,
            windows=windows,
            displays=displays,
            sound=sound or (lambda pid, on_sound, exclude: PulseCapture(self._tool, on_sound)),
            exists=exists,
            minimized=minimized,
            started_by=started_by,
        )
        self._place = place
        self._gpu = False
        self._whole: x11.WholeWindow | None = None

    @property
    def _tool(self) -> str:
        return self._ffmpeg or "ffmpeg"

    def _check_tools(self, ffmpeg: str | None) -> str:
        ffmpeg, self._gpu = find_encoder(ffmpeg)
        if "x11grab" not in _output([ffmpeg, "-hide_banner", "-devices"]):
            raise CaptureError("no_x11grab")
        return ffmpeg

    def _source(self) -> _Source:
        screen = os.environ.get("DISPLAY", "")
        target = self.options.window
        if target is not None:
            window = find(target, self._windows(), self._started_by)
            if window.minimized or self._minimized(window.handle):
                raise CaptureError("window_minimized")
            self.chosen = f"{window.program}, {window.width} x {window.height}"
            where = ("-window_id", str(window.handle), "-i", screen)
            self._keep_whole(window.handle)
            return _Source("", window.width, window.height, window, where)
        display = _pick_display(self._displays(), self.options.display)
        place = self._place(display.number) if display is not None else None
        if display is None or place is None:
            raise CaptureError("display_missing", number=self.options.display or 1)
        self.chosen = f"display {display.number}, {display.width} x {display.height}"
        size = f"{display.width}x{display.height}"
        where = ("-video_size", size, "-i", f"{screen}+{place[0]},{place[1]}")
        return _Source("", display.width, display.height, None, where)

    def _keep_whole(self, handle: int) -> None:
        self._let_go()
        self._whole = x11.WholeWindow(handle)

    def _let_go(self) -> None:
        whole, self._whole = self._whole, None
        if whole is not None:
            whole.close()

    def _picture_args(self, source: _Source, rate: int | None) -> tuple[list[str], str]:
        grab = ["-f", "x11grab", *_AT_ONCE, "-draw_mouse", "0", "-framerate", str(rate or 10)]
        return [*grab, *source.inputs], "[0:v]format=bgra"

    def _record_args(self, source: _Source) -> list[str]:
        # An even size, as the encoder needs one.
        graph = f"[0:v]crop=trunc(iw/2)*2:trunc(ih/2)*2:0:0,{COLORS},showinfo=checksum=0"
        return [
            *(
                "-f",
                "x11grab",
                *_AT_ONCE,
                "-framerate",
                str(picture_rate(self._gpu)),
                *source.inputs,
            ),
            *("-filter_complex", graph, "-fps_mode", "passthrough"),
            *encode_args(self._gpu, source.width),
        ]

    def release(self) -> None:
        self._let_go()
