"""The calls to ScreenCaptureKit, Apple's framework for recording the screen of a Mac.

Everything here needs macOS and pyobjc, so this module is imported only where a Mac records.
What to do with it is decided in ``sckrecord``.
"""

import platform
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import AppKit  # pyright: ignore[reportMissingImports]
import AVFoundation  # pyright: ignore[reportMissingImports]
import CoreMedia  # pyright: ignore[reportMissingImports]
import Foundation  # pyright: ignore[reportMissingImports]
import objc  # pyright: ignore[reportMissingImports]
import Quartz  # pyright: ignore[reportMissingImports]
import ScreenCaptureKit as SCK  # pyright: ignore[reportMissingImports]

from recslot.captureerror import CaptureError
from recslot.processes import launchers
from recslot.sckrecord import ASK_AGAIN, FPS, Picture, ask_again
from recslot.screens import Display, Window

ANSWER_TIMEOUT = 60.0  # macOS may be asking the user for the permission
START_TIMEOUT = 10.0
PICTURE_TIMEOUT = 4.5  # it takes a tenth of a second; the recording starts soon after
# The index of the file is written last; after hours of recording that takes a while.
FINISH_TIMEOUT = 120.0
H264_MAX_WIDTH = 4096
MOST_DISPLAYS = 32
SMALLEST_WINDOW = 50  # points; smaller ones are parts of a program, not windows
_BGRA = int.from_bytes(b"BGRA", "big")
# Not failures: the window was closed, or the user or macOS ended the recording.
_ENDED = frozenset(
    {
        SCK.SCStreamErrorNoCaptureSource,
        SCK.SCStreamErrorUserStopped,
        SCK.SCStreamErrorSystemStoppedStream,
    }
)


def _describe(error: Any) -> str:
    return f"{error.domain()} {error.code()}: {error.localizedDescription()}"


def _failed(error: Any) -> CaptureError:
    if error.code() == SCK.SCStreamErrorUserDeclined:
        return CaptureError("no_permission")
    return CaptureError("sck_failed", error=_describe(error))


class _Answer:
    """Waits for a completion handler, which macOS calls on another thread."""

    def __init__(self) -> None:
        self._value: Any = None
        self._error: Any = None
        self._event = threading.Event()

    def done(self, error: Any) -> None:
        self._error = error
        self._event.set()

    def done_with(self, value: Any, error: Any) -> None:
        self._value = value
        self.done(error)

    def came(self, timeout: float) -> bool:
        return self._event.wait(timeout)

    def wait(self, timeout: float = ANSWER_TIMEOUT, or_when: threading.Event | None = None) -> Any:
        """The answer. ``or_when`` tells the same in another way, in case the answer is lost."""
        end = time.monotonic() + timeout
        while not self.came(0.2):
            if or_when is not None and or_when.is_set():
                return None
            if time.monotonic() >= end:
                raise CaptureError("no_answer")
        if self._error is not None:
            raise _failed(self._error)
        return self._value


class StreamWatcher(  # pyright: ignore[reportGeneralTypeIssues]
    Foundation.NSObject,
    protocols=[  # pyright: ignore[reportCallIssue]
        objc.protocolNamed("SCStreamDelegate"),
        objc.protocolNamed("SCRecordingOutputDelegate"),
    ],
):
    """Told by macOS when the recording starts, fails, is ended or is finished."""

    def init(self) -> Any:
        self = objc.super(StreamWatcher, self).init()
        if self is not None:
            self.started = threading.Event()
            self.ended = threading.Event()  # macOS ended it, not recslot
            self.finished = threading.Event()  # the file is complete
            self.problem = None
        return self

    def recordingOutputDidStartRecording_(self, _output: Any) -> None:
        self.started.set()

    def recordingOutput_didFailWithError_(self, _output: Any, error: Any) -> None:
        self._note(error)
        self.finished.set()

    def recordingOutputDidFinishRecording_(self, _output: Any) -> None:
        self.finished.set()

    def stream_didStopWithError_(self, _stream: Any, error: Any) -> None:
        self._note(error)

    @objc.python_method
    def _note(self, error: Any) -> None:
        if error.code() not in _ENDED:
            self.problem = self.problem or _describe(error)
        self.ended.set()


class MacStream:
    """One recording into one file."""

    def __init__(self, chosen: Any, path: Path, sound: bool) -> None:
        config = _configuration(chosen)
        config.setMinimumFrameInterval_(CoreMedia.CMTimeMake(1, FPS))
        config.setCapturesAudio_(sound)
        if sound:
            config.setSampleRate_(48000)
            config.setChannelCount_(2)
        # Kept here, as macOS does not hold the delegate itself.
        self._watcher = StreamWatcher.alloc().init()
        make = SCK.SCStream.alloc().initWithFilter_configuration_delegate_
        self._stream = make(chosen, config, self._watcher)
        setup = SCK.SCRecordingOutputConfiguration.alloc().init()
        setup.setOutputURL_(Foundation.NSURL.fileURLWithPath_(str(path)))
        setup.setOutputFileType_(AVFoundation.AVFileTypeMPEG4)
        setup.setVideoCodecType_(
            AVFoundation.AVVideoCodecTypeH264
            if config.width() <= H264_MAX_WIDTH
            else AVFoundation.AVVideoCodecTypeHEVC
        )
        make_output = SCK.SCRecordingOutput.alloc().initWithConfiguration_delegate_
        self._output = make_output(setup, self._watcher)
        added, error = self._stream.addRecordingOutput_error_(self._output, None)
        if not added:
            raise _failed(error)

    def start(self) -> None:
        """Returns once macOS says that it records."""
        answer = _Answer()
        self._stream.startCaptureWithCompletionHandler_(answer.done)
        answer.wait(or_when=self._watcher.started)
        if not self._watcher.started.wait(START_TIMEOUT):
            raise CaptureError("no_picture")

    def ended(self) -> bool:
        """Whether it ended without ``stop``.

        macOS (seen on 27.2) also completes the file when another program of the same
        executable, such as Python, ends its own recording. The stream goes on then and no
        error is reported, only the file is finished.
        """
        return self._watcher.ended.is_set() or self._watcher.finished.is_set()

    def problem(self) -> str | None:
        return self._watcher.problem

    def stop(self) -> bool:
        """End it; whether the file is complete."""
        if not self._watcher.ended.is_set():
            answer = _Answer()
            self._stream.stopCaptureWithCompletionHandler_(answer.done)
            try:
                answer.wait(or_when=self._watcher.finished)
            except CaptureError:
                # The window may have been closed at this very moment.
                if not self.ended():
                    raise
        if not self._watcher.started.is_set():
            return False  # there is no file to wait for
        return self._watcher.finished.wait(FINISH_TIMEOUT)


class MacScreen:
    """What can be recorded on this Mac."""

    def version(self) -> int:
        return int(platform.mac_ver()[0].split(".")[0])

    def allowed(self) -> bool:
        return bool(Quartz.CGPreflightScreenCaptureAccess())

    def ask(self) -> None:
        """Make macOS ask the user, which it does once for each program."""
        Quartz.CGRequestScreenCaptureAccess()

    def displays(self) -> list[Display]:
        main = Quartz.CGMainDisplayID()
        found = []
        for number, handle in enumerate(
            Quartz.CGGetActiveDisplayList(MOST_DISPLAYS, None, None)[1], 1
        ):
            size = Quartz.CGDisplayBounds(handle).size
            found.append(Display(number, int(size.width), int(size.height), handle == main, handle))
        return found

    def windows(self) -> list[Window]:
        """``minimized`` is also set for a window on another desktop: macOS does not tell.

        Not asked of ScreenCaptureKit, although it knows them too: a list is read again and
        again, and its answers get lost when several programs ask at once.
        """
        found = []
        option = Quartz.kCGWindowListOptionAll | Quartz.kCGWindowListExcludeDesktopElements
        for window in Quartz.CGWindowListCopyWindowInfo(option, Quartz.kCGNullWindowID) or []:
            title, size = window.get(Quartz.kCGWindowName), window[Quartz.kCGWindowBounds]
            # Layer 0 holds the normal windows; the others are menus, the Dock and the like.
            if window[Quartz.kCGWindowLayer] != 0 or not title:
                continue
            if min(size["Width"], size["Height"]) <= SMALLEST_WINDOW:
                continue
            found.append(
                Window(
                    int(window[Quartz.kCGWindowNumber]),
                    str(title),
                    str(window.get(Quartz.kCGWindowOwnerName, "")),
                    int(window[Quartz.kCGWindowOwnerPID]),
                    int(size["Width"]),
                    int(size["Height"]),
                    not window.get(Quartz.kCGWindowIsOnscreen, False),
                )
            )
        return found

    def launchers(self) -> frozenset[int]:
        """The programs that started recslot: the shell, the terminal and so on."""
        return launchers()

    def hidden(self, handle: int) -> bool:
        """Whether a window is open but not on the screen. Asked often, so it must be quick."""
        option = Quartz.kCGWindowListOptionIncludingWindow
        found = Quartz.CGWindowListCopyWindowInfo(option, handle) or []
        return any(not info.get(Quartz.kCGWindowIsOnscreen, False) for info in found)

    def picture(self, source: Window | Display) -> Picture:
        """What a recording would show now."""
        chosen = _filter(source)
        config = _configuration(chosen)
        config.setPixelFormat_(_BGRA)
        take = SCK.SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_
        image = _asked(lambda done: take(chosen, config, done), PICTURE_TIMEOUT, every=1.5)
        if image is None or Quartz.CGImageGetBitsPerPixel(image) != 32:
            raise CaptureError("no_picture")
        return Picture(
            Quartz.CGImageGetWidth(image),
            Quartz.CGImageGetHeight(image),
            Quartz.CGImageGetBytesPerRow(image),
            bytes(Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(image))),
        )

    def open(self, source: Window | Display, path: Path, sound: bool) -> MacStream:
        return MacStream(_filter(source), path, sound)


def _asked(
    request: Callable[[Callable[[Any, Any], None]], None], timeout: float, every: float = ASK_AGAIN
) -> Any:
    """The answer to a question that does no harm when it is asked twice."""
    answer = _Answer()
    ask_again(lambda: request(answer.done_with), answer.came, timeout, every)
    return answer.wait(0)


def _shareable() -> Any:
    """The displays and windows, also those that are not on the screen now."""
    name = "getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_"
    get = getattr(SCK.SCShareableContent, name)
    return _asked(lambda done: get(True, False, done), ANSWER_TIMEOUT)


def _filter(source: Window | Display) -> Any:
    content = _shareable()
    if isinstance(source, Window):
        # It needs a connection to the window server, which a program without a window of its
        # own does not have yet.
        AppKit.NSApplication.sharedApplication()
        for window in content.windows():
            if window.windowID() == source.handle:
                return SCK.SCContentFilter.alloc().initWithDesktopIndependentWindow_(window)
        raise CaptureError("window_missing")
    for display in content.displays():
        if display.displayID() == source.handle:
            make = SCK.SCContentFilter.alloc().initWithDisplay_excludingWindows_
            return make(display, [])
    raise CaptureError("display_missing", number=source.number)


def _configuration(chosen: Any) -> Any:
    size, scale = chosen.contentRect().size, chosen.pointPixelScale()
    config = SCK.SCStreamConfiguration.alloc().init()
    # Sizes are given in points, but the picture is in pixels: without the scale a Retina
    # display is recorded at half its size. Encoders need even numbers.
    config.setWidth_(int(size.width * scale) // 2 * 2)
    config.setHeight_(int(size.height * scale) // 2 * 2)
    config.setShowsCursor_(False)
    return config
