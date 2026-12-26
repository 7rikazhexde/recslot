"""Recording on a Linux desktop with Wayland.

The desktop hands out the picture through PipeWire, which ffmpeg cannot read. GStreamer reads it
and passes it on through a named pipe, and ffmpeg encodes it as on the other systems.

The desktop gives a new picture only when something changed. GStreamer repeats the last one, so
that a still screen does not look like the end.
"""

import contextlib
import os
import re
import shutil
import signal
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from recslot.captureerror import CaptureError
from recslot.childjob import tied
from recslot.ffrecord import CaptureOptions, FfmpegRecorder, SoundCapture, _Source
from recslot.loopback import OnSound
from recslot.portal import SCREEN, WINDOW, Cast, TokenStore, open_cast
from recslot.pulse import PulseCapture
from recslot.x11record import encode_args, find_encoder, picture_rate

ELEMENTS = ("pipewiresrc", "videoconvert", "videoscale", "videocrop", "videobox", "matroskamux")
REPEAT_MS = 200  # how long a picture may stand still before it is sent again
SIZE_TIMEOUT = 8.0
END_TIMEOUT = 2.0  # for GStreamer to end by itself
# GStreamer ends each line of a picture at a multiple of this, and ffmpeg does not know of the gap.
WIDTH_STEP = 8
_SIZE = re.compile(r"caps = video/x-raw.*?width=\(int\)(\d+).*?height=\(int\)(\d+)")


_SOLID_ONLY = bytes(255 * [0] + [255])
SHADOW = 200  # dots on both sides together, on a display with a scale of 2


@dataclass(frozen=True)
class Area:
    """The part of the picture that is wanted, and the size of the whole one."""

    left: int
    top: int
    width: int
    height: int
    whole_width: int
    whole_height: int


def window_area(data: bytes, width: int, height: int) -> Area | None:
    """Where the window is in a BGRA picture, or None if there is none.

    Its shadow is in the picture too, half transparent. A window may be that itself, such as a
    terminal: then the shadow stays.
    """
    everything = filled(data, width, height)
    solid = filled(data.translate(_SOLID_ONLY), width, height)
    if everything is None or solid is None:
        return everything
    most = solid.width * 4 > everything.width * 3 and solid.height * 4 > everything.height * 3
    small = max(everything.width - solid.width, everything.height - solid.height) <= SHADOW
    return solid if most or small else everything


def filled(data: bytes, width: int, height: int) -> Area | None:
    """The part of a BGRA picture that is not transparent, or None if there is none."""
    stride = len(data) // height
    if stride < width * 4:
        return None
    left, right, rows = width, 0, []
    for row in range(height):
        alpha = data[row * stride + 3 : row * stride + width * 4 : 4]
        end = len(alpha.rstrip(b"\0"))
        if end:
            rows.append(row)
            right = max(right, end)
            left = min(left, width - len(alpha.lstrip(b"\0")))
    if not rows:
        return None
    return Area(left, rows[0], right - left, rows[-1] + 1 - rows[0], width, height)


def _unboxed(source: _Source) -> str:
    """The filter that takes off again what ``videobox`` added to the width."""
    return f"crop={source.width // 2 * 2}:{source.height // 2 * 2}:0:0"


class WaylandRecorder(FfmpegRecorder):
    """``prepare`` shows the dialog, so it must be called while the user is there."""

    def __init__(
        self,
        options: CaptureOptions,
        folder: Path,
        *,
        ffmpeg: str | None = None,
        sound: Callable[[int, OnSound, bool], SoundCapture] | None = None,
        choose: Callable[[int, str], Cast] = open_cast,
        tokens: TokenStore | None = None,
    ) -> None:
        super().__init__(
            options,
            folder,
            ffmpeg=ffmpeg,
            sound=sound
            or (lambda pid, on_sound, exclude: PulseCapture(self._ffmpeg or "ffmpeg", on_sound)),
            exists=lambda handle: True,
            minimized=lambda handle: False,  # Wayland does not tell
        )
        self._choose = choose
        self._tokens = tokens or TokenStore()
        self._cast: Cast | None = None
        self._gst = "gst-launch-1.0"
        self._gpu = False
        self._pipes: Path | None = None
        self._area: Area | None = None
        self._sender: subprocess.Popen[bytes] | None = None

    # ---------------------------------------------------------------- before

    def _check_tools(self, ffmpeg: str | None) -> str:
        ffmpeg, self._gpu = find_encoder(ffmpeg)
        gst, inspect = shutil.which("gst-launch-1.0"), shutil.which("gst-inspect-1.0")
        if gst is None or inspect is None:
            raise CaptureError("no_gstreamer")
        for element in ELEMENTS:
            command = [inspect, "--exists", element]
            if subprocess.run(command, capture_output=True, check=False).returncode != 0:
                raise CaptureError("no_gst_element", name=element)
        self._gst = gst
        return ffmpeg

    def prepare(self) -> None:
        super().prepare()
        self._open_cast()

    def release(self) -> None:
        """Stop looking at the screen. Also needed when nothing is recorded after ``prepare``."""
        self._end_sender()
        cast, self._cast = self._cast, None
        if cast is not None:
            cast.close()
        pipes, self._pipes = self._pipes, None
        if pipes is not None:
            shutil.rmtree(pipes, ignore_errors=True)

    def _open_cast(self) -> Cast:
        """What was chosen. If the desktop ended it while waiting, the same again."""
        cast = self._cast
        if cast is not None and not cast.closed():
            return cast
        windows = self.options.window is not None
        token = cast.token if cast is not None else "" if windows else self._tokens.read()
        if cast is not None:
            cast.close()
        try:
            self._cast = cast = self._choose(WINDOW if windows else SCREEN, token)
        except CaptureError:
            self._cast = None
            if token and not windows:
                self._tokens.forget()  # it works once, and was used
            raise
        if not windows and cast.token:
            self._tokens.write(cast.token)
        return cast

    def _source(self) -> _Source:
        cast = self._open_cast()
        self._area = area = self._look_at_size(cast)
        kind = "window" if cast.kind == WINDOW else "display"
        self.chosen = f"{kind}, {area.width} x {area.height}"
        return _Source("", area.width, area.height)

    def _look_at_size(self, cast: Cast) -> Area:
        """Where the picture is in what the desktop sends, in real dots.

        GNOME sends a window in a picture as large as the screen, with nothing around it.
        """
        self._end_sender()  # one reader at a time: a second one gets nothing from a still screen
        frame = self._folder() / "frame"
        output = self._gstreamer(
            cast,
            *("num-buffers=1", "!", "videoconvert", "!", "video/x-raw,format=BGRA", "!"),
            *("filesink", f"location={frame}"),
            stdout=subprocess.PIPE,
        )
        try:
            text, _ = output.communicate(timeout=SIZE_TIMEOUT)
            data = frame.read_bytes()
        except (OSError, subprocess.TimeoutExpired):
            raise CaptureError("no_picture") from None
        finally:
            output.kill()
            output.wait()
            frame.unlink(missing_ok=True)
        found = _SIZE.search(text.decode("utf-8", "replace"))
        if found is None or not data:
            raise CaptureError("no_picture")
        width, height = int(found[1]), int(found[2])
        whole = Area(0, 0, width, height, width, height)
        return (window_area(data, width, height) or whole) if cast.kind == WINDOW else whole

    # ------------------------------------------------------------- pictures

    def ended(self) -> bool:
        """Also when the desktop ended it: the window was closed, or the sharing was stopped."""
        return super().ended() or (self._cast is not None and self._cast.closed())

    def _send_pictures(self, source: _Source) -> str:
        """Have GStreamer send the picture; returns the named pipe that ffmpeg is to read."""
        self._end_sender()
        pipe = self._folder() / "picture"
        pipe.unlink(missing_ok=True)
        os.mkfifo(pipe, 0o600)
        area = self._area
        assert area is not None
        # A window resized later is cut, or has black at the edge. The encoder needs an even size.
        width, height = source.width // 2 * 2, source.height // 2 * 2
        self._sender = self._gstreamer(
            self._open_cast(),
            *("do-timestamp=true", f"keepalive-time={REPEAT_MS}", "!"),
            *("queue", "max-size-buffers=4", "max-size-bytes=0", "!"),
            *("videocrop", f"left={area.left}", f"top={area.top}"),
            f"right={area.whole_width - area.left - width}",
            *(f"bottom={area.whole_height - area.top - height}", "!"),
            *("videoconvert", "!", "videoscale", "add-borders=true", "!"),
            f"video/x-raw,format=I420,colorimetry=bt709,width={width},height={height},"
            "pixel-aspect-ratio=1/1",
            *("!", "videobox", f"right=-{-width % WIDTH_STEP}"),
            *("!", "matroskamux", "streamable=true", "!"),
            *("filesink", f"location={pipe}", "buffer-mode=unbuffered"),
        )
        return str(pipe)

    def _gstreamer(
        self, cast: Cast, *pipeline: str, stdout: int = subprocess.DEVNULL
    ) -> "subprocess.Popen[bytes]":
        """Start GStreamer with the picture of ``cast``; ``pipeline`` is what to do with it."""
        remote = cast.remote()
        try:
            return subprocess.Popen(
                tied(
                    [
                        *(self._gst, "-v", "pipewiresrc", f"fd={remote}", f"path={cast.node}"),
                        *pipeline,
                    ]
                ),
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=subprocess.DEVNULL,
                pass_fds=(remote,),
                # It then sees that ffmpeg is gone as an error, instead of being killed by it.
                restore_signals=False,
                start_new_session=True,
            )
        except OSError as exc:
            raise CaptureError("no_picture") from exc
        finally:
            os.close(remote)

    def _folder(self) -> Path:
        if self._pipes is None:
            self._pipes = Path(tempfile.mkdtemp(prefix="recslot-"))  # for the user only
        return self._pipes

    def _end_sender(self) -> None:
        sender, self._sender = self._sender, None
        if sender is None:
            return
        # Not by force: GNOME then gives the next one no picture until something on it moves.
        with contextlib.suppress(OSError):
            sender.send_signal(signal.SIGINT)
        try:
            sender.wait(END_TIMEOUT)
        except subprocess.TimeoutExpired:
            sender.kill()
            sender.wait()

    def _picture_args(self, source: _Source, rate: int | None) -> tuple[list[str], str]:
        return self._read(self._send_pictures(source)), f"[0:v]{_unboxed(source)},format=bgra"

    @staticmethod
    def _read(pipe: str) -> list[str]:
        return ["-f", "matroska", "-analyzeduration", "0", "-fflags", "nobuffer", "-i", pipe]

    def _record_args(self, source: _Source) -> list[str]:
        pipe = self._send_pictures(source)
        # The desktop may give more pictures than are wanted. Those too close to the last one go.
        apart = 0.9 / picture_rate(self._gpu)
        graph = (
            f"[0:v]{_unboxed(source)},select='isnan(prev_selected_t)+gte(t-prev_selected_t,{apart:.4f})',"
            "showinfo=checksum=0"
        )
        return [
            *self._read(pipe),
            *("-filter_complex", graph, "-fps_mode", "passthrough"),
            *encode_args(self._gpu, source.width),
        ]

    def _keep_looking(self, source: _Source) -> None:
        """Not while recording: a second reader could disturb the first one."""

    # ------------------------------------------------------------------ end

    def _end_video(self) -> None:
        # First, as ffmpeg then has read everything: it does not react while it waits for more.
        self._end_sender()
        super()._end_video()
