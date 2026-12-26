"""Recording a window or a display with ffmpeg, which recslot starts and stops itself.

Windows gives a new picture only when something changed. A paused video or a minimized window
gives none, and ffmpeg then reacts to nothing, not even to ``q``. So the pictures are written as
they come, with their times, to a file that stays readable when ffmpeg is ended by force
(MPEG-TS). The sound is written to a file of its own. Both become one MP4 at the end, without
encoding again.
"""

import contextlib
import os
import re
import shutil
import subprocess
import threading
import time
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from recslot import blackpart, config
from recslot.blackpart import Cells
from recslot.captureerror import CaptureError
from recslot.childjob import end_with_recslot, tied
from recslot.crop import CropRect
from recslot.loopback import FRAME_BYTES, RATE, LoopbackCapture, LoopbackError, OnSound
from recslot.mover import unique_destination
from recslot.processes import launchers
from recslot.screens import (
    Display,
    Displays,
    Window,
    Windows,
    WindowTarget,
    list_displays,
    list_windows,
    window_exists,
    window_minimized,
)
from recslot.windowchoice import find

FPS = 60
# A black picture for this long means that the window cannot be recorded.
BLACK_SECONDS = 3.0
# The brightest dot of a black picture (black is 16 in video levels; 1 for rounding).
BLACK_LEVEL = 17
# Not looked at: the round corners of a black window show a few dots of what is behind it.
BLACK_EDGE = 8
# A black part counts when it is there in this many pictures, a second apart.
PART_LOOKS = 3
PART_PAUSE = 1.0
PART_TIMEOUT = 2.0  # for one of these pictures; a still window may give none
# While recording, a part must be black in two pictures in a row, this far apart.
PART_INTERVAL = 30.0
FIRST_PICTURE_TIMEOUT = 8.0
QUIT_TIMEOUT = 1.5  # for ffmpeg to end by itself, before it is ended by force
TOOL_TIMEOUT = 20.0
# h264_nvenc takes pictures up to this wide.
H264_MAX_WIDTH = 4096
# The sound may be this far from where it belongs before it is put right.
SOUND_TOLERANCE = 0.05
# Sound kept until the first picture tells where the recording begins.
SOUND_KEPT_SECONDS = 10.0
# The times of so many pictures are kept, more than can come while the recording ends.
PICTURES_KEPT = 20 * FPS
# Not extensions of videos, so nothing takes the parts for finished recordings.
VIDEO_PART = ".recslot-video"
SOUND_PART = ".recslot-sound"
WHOLE_PART = ".recslot-whole"

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Ctrl+C in a terminal reaches only recslot, which then ends ffmpeg. Windows ignores this one.
_OWN_SESSION = True
_PICTURE = re.compile(r"\bn: *\d+ .*?pts_time:([0-9.]+)")
_BRIGHTEST = re.compile(r"YMAX=([0-9.]+)")


@dataclass(frozen=True)
class CaptureOptions:
    """What to record: ``window``, or the display ``display`` (0 is the main one)."""

    window: WindowTarget | None = None
    display: int = 0
    sound: bool = True
    mute: bool = False  # the speakers meanwhile, on a Mac
    # The part that is kept later (the crop preset): only this part must not be black.
    region: CropRect | None = None

    def describe(self) -> str:
        """For the log."""
        if self.window is not None:
            # Without a title it is chosen in the dialog of a Wayland desktop.
            where = f"window {self.window.title!r}" if self.window.title else "window"
            what = "sound of the PC" if config.on_linux() else "sound of the program"
        else:
            where = f"display {self.display}" if self.display else "main display"
            what = "sound of the Mac" if config.on_mac() else "sound of the PC"
        return f"{where}, {what if self.sound else 'no sound'}"


class SoundCapture(Protocol):
    def start(self) -> None: ...
    def stop(self) -> None: ...


SoundFactory = Callable[[int, OnSound, bool], SoundCapture]


def _loopback(pid: int, on_sound: OnSound, exclude: bool) -> SoundCapture:
    return LoopbackCapture(pid, on_sound, exclude=exclude)


@dataclass(frozen=True)
class _Source:
    """What ffmpeg captures now. ``text`` is the filter gfxcapture with what it needs."""

    text: str
    width: int
    height: int
    window: Window | None = None
    inputs: tuple[str, ...] = ()  # the options of ffmpeg for an input, where it is no filter


def check_tools(ffmpeg: str | None) -> str:
    """The ffmpeg to use; raises CaptureError if it cannot record on this PC."""
    ffmpeg = ffmpeg or shutil.which("ffmpeg")
    if ffmpeg is None:
        raise CaptureError("no_ffmpeg")
    if "gfxcapture" not in _output([ffmpeg, "-hide_banner", "-filters"]):
        raise CaptureError("no_gfxcapture")
    if not can_encode(ffmpeg, "h264_nvenc"):
        raise CaptureError("no_nvenc")
    return ffmpeg


def can_encode(ffmpeg: str, codec: str) -> bool:
    """Whether the encoder works here, not only whether ffmpeg knows it."""
    test = "color=size=256x256:rate=1:duration=1"
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", test]
    return _run([*command, "-c:v", codec, "-f", "null", "-"]).returncode == 0


def nvenc_args(width: int) -> list[str]:
    """How an NVIDIA GPU encodes a recording."""
    codec = "h264_nvenc" if width <= H264_MAX_WIDTH else "hevc_nvenc"
    return [
        *("-c:v", codec, "-preset", "p4", "-rc", "vbr", "-cq", "23", "-b:v", "0"),
        # Each picture is written at once: none is held back for the ones after it.
        *("-bf", "0", "-rc-lookahead", "0", "-delay", "0", "-zerolatency", "1"),
        *("-forced-idr", "1"),
    ]


def _run(
    command: Sequence[str], timeout: float | None = TOOL_TIMEOUT
) -> "subprocess.CompletedProcess[str]":
    try:
        return subprocess.run(
            list(command),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_NO_WINDOW,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CaptureError("ffmpeg_failed", error=type(exc).__name__) from exc


def _output(command: Sequence[str]) -> str:
    return _run(command).stdout


class SoundTrack:
    """Writes sound so that each sample is where it belongs in time.

    Sound that came before the recording is dropped, and a gap is filled with silence: over
    hours the clock of the sound and that of the PC drift apart.
    """

    def __init__(self, write: Callable[[bytes], None]) -> None:
        self._write = write
        self._lock = threading.Lock()
        self._early: deque[tuple[float, bytes]] = deque()
        self._origin: float | None = None
        self._frames = 0
        self._closed = False

    def begin(self, origin: float) -> None:
        """The recording begins at ``origin`` (time.perf_counter)."""
        with self._lock:
            self._origin = origin
            for when, sound in self._early:
                self._put(when, sound)
            self._early.clear()

    def add(self, when: float, sound: bytes) -> None:
        with self._lock:
            if self._closed:
                return
            if self._origin is None:
                self._early.append((when, sound))
                while when - self._early[0][0] > SOUND_KEPT_SECONDS:
                    self._early.popleft()
            else:
                self._put(when, sound)

    def end(self, at: float) -> None:
        """Nothing after ``at``; silence up to it, so that a still picture is not cut short."""
        with self._lock:
            if self._origin is not None and not self._closed:
                missing = round((at - self._origin) * RATE) - self._frames
                self._silence(max(0, missing))
            self._closed = True

    def _put(self, when: float, sound: bytes) -> None:
        assert self._origin is not None
        place = round((when - self._origin) * RATE)
        ahead = self._frames - place  # samples already written past this place
        if ahead > SOUND_TOLERANCE * RATE or not self._frames:
            sound = sound[max(0, ahead) * FRAME_BYTES :]
        if -ahead > SOUND_TOLERANCE * RATE or not self._frames:
            self._silence(max(0, -ahead))
        self._write(sound)
        self._frames += len(sound) // FRAME_BYTES

    def _silence(self, frames: int) -> None:
        self._frames += frames
        while frames > 0:
            count = min(frames, RATE)
            self._write(bytes(count * FRAME_BYTES))
            frames -= count


class FfmpegRecorder:
    """One recording. ``check`` first, then ``start``, then ``stop``."""

    name = "ffmpeg"

    def __init__(
        self,
        options: CaptureOptions,
        folder: Path,
        *,
        ffmpeg: str | None = None,
        windows: Windows = list_windows,
        displays: Displays = list_displays,
        sound: SoundFactory = _loopback,
        exists: Callable[[int], bool] = window_exists,
        minimized: Callable[[int], bool] = window_minimized,
        started_by: Callable[[], frozenset[int]] = launchers,
    ) -> None:
        self.options = options
        self.folder = folder
        self.path: Path | None = None  # the finished recording
        self.chosen = ""  # the program and size, without the title, which may be private
        self.sound_problem: str | None = None  # why there is no sound
        self.unchecked: str | None = None  # ffmpeg always gives a picture or an error
        self.speaker_problem: str | None = None  # only a Mac mutes them
        self.black_part: int | None = None  # percent of the picture, once a part of it is black
        self._ffmpeg = ffmpeg
        self._windows = windows
        self._displays = displays
        self._make_sound = sound
        self._exists = exists
        self._minimized = minimized
        self._started_by = started_by
        self._handle = 0
        self._stem = ""
        self._video: subprocess.Popen[bytes] | None = None
        self._encoder: subprocess.Popen[bytes] | None = None
        self._capture: SoundCapture | None = None
        self._track: SoundTrack | None = None
        self._reader: threading.Thread | None = None
        self._first = threading.Event()
        self._origin: float | None = None
        self._first_time = 0.0
        self._pictures: deque[float] = deque(maxlen=PICTURES_KEPT)  # seconds from the start
        self._errors: deque[str] = deque(maxlen=3)
        self._over = threading.Event()  # no more looks for a black part

    @property
    def source(self) -> str:
        return "display" if self.options.window is None else "window"

    @property
    def sound(self) -> bool:
        return self.options.sound

    # ---------------------------------------------------------------- before

    def prepare(self) -> None:
        """Whether ffmpeg can record here at all; raises CaptureError."""
        self._ffmpeg = self._check_tools(self._ffmpeg)
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise CaptureError("no_folder", folder=self.folder) from exc

    def _check_tools(self, ffmpeg: str | None) -> str:
        return check_tools(ffmpeg)

    def _picture_args(self, source: _Source, rate: int | None) -> tuple[list[str], str]:
        """The inputs for ffmpeg and the first filters, which give pictures without the pointer."""
        limit = f":max_framerate={rate}" if rate else ""
        return [], f"{source.text}:capture_cursor=0{limit},hwdownload,format=bgra"

    def check(self) -> None:
        """Look at the picture without saving it; raises CaptureError if it cannot be recorded.

        Returns with the first picture that is not black, so only a black one takes long.
        """
        assert self._ffmpeg is not None
        source = self._source()
        region = self._region(source)
        crop = f"{region}," if region is not None else ""
        inner = f"crop=iw-{2 * BLACK_EDGE}:ih-{2 * BLACK_EDGE},"
        # The pointer would be a bright dot on a black picture.
        inputs, picture = self._picture_args(source, 10)
        graph = (
            f"{picture},{crop}{inner}"
            "format=yuv420p,signalstats,"
            "metadata=mode=print:key=lavfi.signalstats.YMAX:file='pipe\\:1':direct=1"
        )
        command = [self._ffmpeg, "-hide_banner", "-loglevel", "error"]
        process = subprocess.Popen(
            tied([*command, *inputs, "-filter_complex", graph, "-f", "null", "-"]),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=_NO_WINDOW,
            start_new_session=_OWN_SESSION,
        )
        end_with_recslot(process)
        seen = threading.Event()  # a picture came
        bright = threading.Event()
        over = threading.Event()

        def read() -> None:
            assert process.stdout is not None
            for line in process.stdout:
                match = _BRIGHTEST.search(line.decode("utf-8", "replace"))
                if match:
                    seen.set()
                    if float(match[1]) > BLACK_LEVEL:
                        bright.set()
                        break
            over.set()

        reader = threading.Thread(target=read, name="recslot-look", daemon=True)
        reader.start()
        try:
            deadline = time.monotonic() + FIRST_PICTURE_TIMEOUT
            while not seen.wait(0.05) and not over.is_set() and time.monotonic() < deadline:
                pass
            if seen.is_set():
                deadline = time.monotonic() + BLACK_SECONDS
                while not over.wait(0.05) and time.monotonic() < deadline:
                    pass
        finally:
            with contextlib.suppress(OSError):
                process.kill()
            _, errors = process.communicate()
            reader.join(5)
        if bright.is_set():
            self._look_for_black_part(source, PART_LOOKS, PART_PAUSE)
            return
        if seen.is_set():
            raise CaptureError("black")
        detail = errors.decode("utf-8", "replace").strip().splitlines()
        if detail:
            raise CaptureError("ffmpeg_failed", error=detail[-1])
        raise CaptureError("no_picture")

    def _region(self, source: _Source) -> CropRect | None:
        region = self.options.region
        if region is not None and not _fits(region, source):
            return None  # the crop reports that itself; the recording is still good
        return region

    def _look_for_black_part(self, source: _Source, looks: int, pause: float) -> None:
        """Set ``black_part`` if the same part is black in all of the pictures."""
        black: Cells | None = None
        for look in range(looks):
            if look and self._over.wait(pause):
                return
            cells = self._look(source)
            if cells is None:
                return
            black = cells if black is None else blackpart.in_both(black, cells)
            share = blackpart.black_share(black)
            if share is None:
                return
        self.black_part = share

    def _look(self, source: _Source) -> Cells | None:
        """The black cells of one picture, or None if there is none in time."""
        assert self._ffmpeg is not None
        region = self._region(source)
        crop = f"{region}," if region is not None else ""
        width, height = blackpart.COLUMNS, blackpart.ROWS
        # Averages: a cell with something bright in it is not black.
        inputs, picture = self._picture_args(source, None)
        graph = f"{picture},{crop}scale={width}:{height}:flags=area,format=bgra"
        command = [self._ffmpeg, "-hide_banner", "-loglevel", "error", *inputs]
        command += ["-filter_complex", graph]
        try:
            process = subprocess.Popen(
                tied([*command, "-frames:v", "1", "-f", "rawvideo", "pipe:1"]),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=_NO_WINDOW,
                start_new_session=_OWN_SESSION,
            )
        except OSError:
            return None
        end_with_recslot(process)
        size = width * height * 4
        pictures: list[bytes] = []
        output = process.stdout
        assert output is not None
        # A still window gives one picture, and ffmpeg then waits for the next one before it ends.
        # So it is not waited for: the picture is complete once all its bytes are there.
        reader = threading.Thread(
            target=lambda: pictures.append(output.read(size)), name="recslot-part", daemon=True
        )
        reader.start()
        reader.join(PART_TIMEOUT)
        with contextlib.suppress(OSError):
            process.kill()
        process.wait()
        reader.join(5)
        output.close()
        if not pictures or len(pictures[0]) != size:
            return None
        return blackpart.black_cells(pictures[0], width * 4, 0, 0, width, height)

    def _keep_looking(self, source: _Source) -> None:
        """While recording, in a thread of its own: the stop must never wait for a look."""
        while self.black_part is None and not self._over.wait(PART_INTERVAL):
            if not self.paused():
                self._look_for_black_part(source, 2, PART_INTERVAL)

    def _source(self) -> _Source:
        target = self.options.window
        if target is not None:
            window = find(target, self._windows(), self._started_by)
            if window.minimized or self._minimized(window.handle):
                raise CaptureError("window_minimized")
            self.chosen = f"{window.program}, {window.width} x {window.height}"
            return _Source(f"gfxcapture=hwnd={window.handle}", window.width, window.height, window)
        display = _pick_display(self._displays(), self.options.display)
        if display is None:
            raise CaptureError("display_missing", number=self.options.display or 1)
        self.chosen = f"display {display.number}, {display.width} x {display.height}"
        return _Source(f"gfxcapture=hmonitor={display.handle}", display.width, display.height)

    # ------------------------------------------------------------- recording

    def start(self, now: datetime) -> None:
        """Begin to record; returns once the first picture is there. Raises CaptureError."""
        assert self._ffmpeg is not None
        source = self._source()
        self._handle = source.window.handle if source.window is not None else 0
        self._stem = _free_stem(self.folder, f"recslot {now:%Y-%m-%d %H.%M.%S}")
        if self.options.sound:
            self._start_sound(source)
        self._video = subprocess.Popen(
            tied(
                [
                    self._ffmpeg,
                    *("-hide_banner", "-loglevel", "info", "-nostats", "-y"),
                    *self._record_args(source),
                    *("-force_key_frames", "expr:gte(t,n_forced*2)"),
                    *("-flush_packets", "1", "-muxdelay", "0", "-muxpreload", "0"),
                    *("-f", "mpegts", str(self._part(VIDEO_PART))),
                ]
            ),
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=_NO_WINDOW,
            start_new_session=_OWN_SESSION,
        )
        end_with_recslot(self._video)
        self._reader = threading.Thread(
            target=self._read_pictures, args=(self._video,), name="recslot-video", daemon=True
        )
        self._reader.start()
        deadline = time.monotonic() + FIRST_PICTURE_TIMEOUT
        while not self._first.wait(0.02):
            if self._video.poll() is not None or time.monotonic() >= deadline:
                break
        if not self._first.is_set():
            self._abandon()
            if self._errors:
                raise CaptureError("ffmpeg_failed", error=self._errors[-1])
            raise CaptureError("no_picture")
        threading.Thread(
            target=self._keep_looking, args=(source,), name="recslot-black-part", daemon=True
        ).start()

    def _record_args(self, source: _Source) -> list[str]:
        """What to capture, and how to encode it."""
        # An even size, as the encoder needs one. A window resized later is fitted into it.
        graph = (
            f"{source.text}:max_framerate={FPS}:width=-2:height=-2:resize_mode=scale_aspect,"
            "showinfo=checksum=0"
        )
        return ["-filter_complex", graph, "-fps_mode", "passthrough", *nvenc_args(source.width)]

    def _start_sound(self, source: _Source) -> None:
        """A recording without sound is better than none, so a problem here is only noted."""
        assert self._ffmpeg is not None
        window = source.window
        # For the display: everything but recslot itself.
        pid = window.pid if window is not None else os.getpid()
        self._encoder = subprocess.Popen(
            tied(
                [
                    self._ffmpeg,
                    *("-hide_banner", "-loglevel", "error", "-y"),
                    *("-f", "s16le", "-ar", str(RATE), "-ac", "2", "-i", "pipe:0"),
                    *("-c:a", "aac", "-b:a", "192k", "-flush_packets", "1"),
                    *("-f", "matroska", str(self._part(SOUND_PART))),
                ]
            ),
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_NO_WINDOW,
            start_new_session=_OWN_SESSION,
        )
        end_with_recslot(self._encoder)
        pipe = self._encoder.stdin
        assert pipe is not None

        def write(sound: bytes) -> None:
            try:
                pipe.write(sound)
            except (OSError, ValueError) as exc:
                self.sound_problem = self.sound_problem or type(exc).__name__

        self._track = SoundTrack(write)
        self._capture = self._make_sound(pid, self._track.add, window is None)
        try:
            self._capture.start()
        except (LoopbackError, OSError) as exc:
            self.sound_problem = str(exc) or type(exc).__name__
            self._capture = None

    def _read_pictures(self, process: "subprocess.Popen[bytes]") -> None:
        assert process.stderr is not None
        for raw in process.stderr:
            now = time.perf_counter()
            line = raw.decode("utf-8", "replace").strip()
            match = _PICTURE.search(line)
            if match is None:
                if "error" in line.lower() or "failed" in line.lower():
                    self._errors.append(line)
                continue
            at = float(match[1])
            if self._origin is None:
                self._first_time = at  # not 0 with GStreamer; in the MP4 it is
            at -= self._first_time
            self._pictures.append(at)
            if self._origin is None:
                self._origin = now - at
                if self._track is not None:
                    self._track.begin(self._origin)
                self._first.set()

    def ended(self) -> bool:
        """Whether the recording is over although nobody stopped it (the window was closed)."""
        if self._video is None or self._video.poll() is not None:
            return True
        return bool(self._handle) and not self._exists(self._handle)

    def paused(self) -> bool:
        """Whether the window is minimized, so that its picture stands still."""
        return bool(self._handle) and self._minimized(self._handle)

    @property
    def writing(self) -> Path | None:
        """The file that grows while recording, or None."""
        return self._part(VIDEO_PART) if self._video is not None and self.path is None else None

    def stop(self) -> Path:
        """End the recording and save it as an MP4; raises CaptureError if that fails."""
        ended_at = time.perf_counter()
        self._over.set()
        if self._track is not None:
            self._track.end(ended_at)  # first: ending the picture can take a while
        self._end_video()
        if self._capture is not None:
            self._capture.stop()
        self._end_encoder()
        length = ended_at - self._origin if self._origin is not None else 0.0
        self.path = self._join(length)
        return self.path

    def _end_video(self) -> None:
        process = self._video
        if process is None:
            return
        with contextlib.suppress(OSError, ValueError):
            assert process.stdin is not None
            process.stdin.write(b"q")
            process.stdin.flush()
        try:
            process.wait(QUIT_TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill()  # no new picture comes; what was written is complete
            process.wait()
        if self._reader is not None:
            self._reader.join(5)
        for stream in (process.stdin, process.stderr):
            with contextlib.suppress(OSError, ValueError):
                if stream is not None:
                    stream.close()

    def _end_encoder(self) -> None:
        process = self._encoder
        if process is None:
            return
        with contextlib.suppress(OSError, ValueError):
            assert process.stdin is not None
            process.stdin.close()
        try:
            process.wait(TOOL_TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    def _join(self, length: float) -> Path:
        """Put the picture and the sound into one MP4, without encoding again."""
        assert self._ffmpeg is not None
        video, sound = self._part(VIDEO_PART), self._part(SOUND_PART)
        whole = self._part(WHOLE_PART)
        command = [self._ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
        command += ["-f", "mpegts", "-i", str(video)]
        with_sound = self._capture is not None and _size(sound) > 0
        if with_sound:
            command += ["-f", "matroska", "-i", str(sound), "-map", "0:v:0", "-map", "1:a:0"]
        # The last picture stays until the end of the recording. That is not always the last one
        # that came: ffmpeg takes a moment to end, and a window can change meanwhile.
        last = max((at for at in list(self._pictures) if at < length - 0.002), default=0.0)
        still = f"if(gte(PTS*TB,{last - 0.002:.4f}),max(1,{length:.4f}/TB-PTS),DURATION)"
        command += ["-c", "copy", "-bsf:v", f"setts=duration='{still}'"]
        command += ["-t", f"{length:.3f}"]  # without the pictures that came while ending
        # No time limit: a long recording takes as long as copying the file.
        result = _run([*command, "-f", "mp4", str(whole)], timeout=None)
        if result.returncode != 0 or not _size(whole):
            with contextlib.suppress(OSError):
                whole.unlink()
            raise CaptureError("not_joined", file=video)
        path = unique_destination(self.folder, f"{self._stem}.mp4")
        whole.replace(path)
        for part in (video, sound):
            with contextlib.suppress(OSError):
                part.unlink(missing_ok=True)
        return path

    def _abandon(self) -> None:
        """End everything and leave no file."""
        if self._capture is not None:
            self._capture.stop()
        self._end_video()
        self._end_encoder()
        for suffix in (VIDEO_PART, SOUND_PART):
            with contextlib.suppress(OSError):
                self._part(suffix).unlink(missing_ok=True)

    def release(self) -> None:
        """Give back what was held for the recording. Always the last call, also after an error."""

    def _part(self, suffix: str) -> Path:
        return self.folder / f"{self._stem}{suffix}"


def _pick_display(displays: Sequence[Display], number: int) -> Display | None:
    for display in displays:
        if display.number == number or (not number and display.primary):
            return display
    return None


def _fits(region: CropRect, source: _Source) -> bool:
    """Whether the region is inside the picture, and large enough to look at."""
    return (
        region.x + region.width <= source.width
        and region.y + region.height <= source.height
        and min(region.width, region.height) > 4 * BLACK_EDGE
    )


def _free_stem(folder: Path, stem: str) -> str:
    free, index = stem, 1
    while any((folder / f"{free}{s}").exists() for s in (".mp4", VIDEO_PART, SOUND_PART)):
        free = f"{stem} ({index})"
        index += 1
    return free


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0
