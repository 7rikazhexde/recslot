# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "pyobjc-framework-AVFoundation>=12",
#     "pyobjc-framework-Quartz>=12",
#     "pyobjc-framework-ScreenCaptureKit>=12",
# ]
# ///
"""Trial for issue 30: record the screen of a Mac with ScreenCaptureKit.

Not part of recslot. It shows what works on a real Mac before the recorder is written:
the permission, a display, one window, the sound, and a long recording.

    uv run scripts/macos/sck_trial.py permission
    uv run scripts/macos/sck_trial.py list
    uv run scripts/macos/sck_trial.py record --display 1 --seconds 10
    uv run scripts/macos/sck_trial.py record --window 1234 --seconds 10

Needs macOS 15 or later (SCRecordingOutput).
"""

import argparse
import platform
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import AppKit  # pyright: ignore[reportMissingImports]
import AVFoundation  # pyright: ignore[reportMissingImports]
import CoreMedia  # pyright: ignore[reportMissingImports]
import Foundation  # pyright: ignore[reportMissingImports]
import objc  # pyright: ignore[reportMissingImports]
import Quartz  # pyright: ignore[reportMissingImports]
import ScreenCaptureKit as SCK  # pyright: ignore[reportMissingImports]

ANSWER_TIMEOUT = 60.0  # macOS may be asking the user for the permission
FINISH_TIMEOUT = 120.0
REPORT_SECONDS = 10.0
H264_MAX_WIDTH = 4096


class TrialError(Exception):
    """Something that ends the trial; the message is shown."""


def describe(error: Any) -> str:
    return f"{error.domain()} {error.code()}: {error.localizedDescription()}"


class Answer:
    """Waits for a completion handler, which macOS calls on another thread."""

    def __init__(self, what: str) -> None:
        self.what = what
        self.value: Any = None
        self.error: Any = None
        self.event = threading.Event()

    def done(self, error: Any) -> None:
        self.error = error
        self.event.set()

    def done_with(self, value: Any, error: Any) -> None:
        self.value = value
        self.done(error)

    def wait(self, timeout: float = ANSWER_TIMEOUT) -> Any:
        if not self.event.wait(timeout):
            raise TrialError(f"{self.what}: no answer within {timeout:.0f} s")
        if self.error is not None:
            raise TrialError(f"{self.what}: {describe(self.error)}")
        return self.value


class Watcher(  # pyright: ignore[reportGeneralTypeIssues]
    Foundation.NSObject,
    protocols=[  # pyright: ignore[reportCallIssue]
        objc.protocolNamed("SCStreamDelegate"),
        objc.protocolNamed("SCRecordingOutputDelegate"),
    ],
):
    """Told by macOS when the recording starts, fails, is stopped or is finished."""

    def init(self) -> Any:
        self = objc.super(Watcher, self).init()
        if self is not None:
            self.started = threading.Event()
            self.ended = threading.Event()  # macOS ended it, not this script
            self.finished = threading.Event()  # the file is complete
            self.problem = ""
        return self

    def recordingOutputDidStartRecording_(self, _output: Any) -> None:
        self.started.set()

    def recordingOutput_didFailWithError_(self, _output: Any, error: Any) -> None:
        self.problem = self.problem or f"recording failed: {describe(error)}"
        self.ended.set()
        self.finished.set()

    def recordingOutputDidFinishRecording_(self, _output: Any) -> None:
        self.finished.set()

    def stream_didStopWithError_(self, _stream: Any, error: Any) -> None:
        self.problem = self.problem or f"stream stopped: {describe(error)}"
        self.ended.set()


def say(text: str) -> None:
    print(f"{datetime.now():%H:%M:%S}  {text}", flush=True)


def shareable() -> Any:
    """The displays and windows; the first call makes macOS ask for the permission."""
    answer = Answer("list the displays and windows")
    get = "getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_"
    getattr(SCK.SCShareableContent, get)(True, True, answer.done_with)
    return answer.wait()


def permission(_args: argparse.Namespace) -> int:
    allowed = bool(Quartz.CGPreflightScreenCaptureAccess())
    print(f"macOS {platform.mac_ver()[0]}, {platform.machine()}, Python {sys.version.split()[0]}")
    print(f"screen recording allowed: {'yes' if allowed else 'no'}")
    if not allowed:
        Quartz.CGRequestScreenCaptureAccess()
        print("Allow it in System Settings > Privacy & Security, then restart the terminal.")
    return 0 if allowed else 1


def show_list(_args: argparse.Namespace) -> int:
    content = shareable()
    for number, display in enumerate(content.displays(), 1):
        print(f"display {number}: {display.width()} x {display.height()} points")
    for window in content.windows():
        app = window.owningApplication()
        size = window.frame().size
        # Layer 0 holds the normal windows; the others are menus, the Dock and the like.
        if app is not None and window.windowLayer() == 0 and min(size.width, size.height) > 50:
            print(
                f"window {window.windowID()}: {app.applicationName()} | {window.title() or ''} | "
                f"{size.width:.0f} x {size.height:.0f} points"
            )
    return 0


def content_filter(args: argparse.Namespace) -> Any:
    content = shareable()
    if args.window is not None:
        for window in content.windows():
            if window.windowID() == args.window:
                return SCK.SCContentFilter.alloc().initWithDesktopIndependentWindow_(window)
        raise TrialError(f"no window {args.window}; see the list command")
    displays = content.displays()
    if not 1 <= args.display <= len(displays):
        raise TrialError(f"no display {args.display}; see the list command")
    make = SCK.SCContentFilter.alloc().initWithDisplay_excludingWindows_
    return make(displays[args.display - 1], [])


def configuration(chosen: Any, args: argparse.Namespace) -> Any:
    size, scale = chosen.contentRect().size, chosen.pointPixelScale()
    config = SCK.SCStreamConfiguration.alloc().init()
    # Sizes are given in points, but the picture is in pixels: without the scale a
    # Retina display is recorded at half its size. Encoders need even numbers.
    config.setWidth_(int(size.width * scale) // 2 * 2)
    config.setHeight_(int(size.height * scale) // 2 * 2)
    config.setMinimumFrameInterval_(CoreMedia.CMTimeMake(1, args.fps))
    config.setShowsCursor_(args.cursor)
    config.setCapturesAudio_(args.sound)
    if args.sound:
        config.setSampleRate_(48000)
        config.setChannelCount_(2)
    return config


def attach_file(stream: Any, watcher: Any, path: Path, width: int) -> Any:
    setup = SCK.SCRecordingOutputConfiguration.alloc().init()
    setup.setOutputURL_(Foundation.NSURL.fileURLWithPath_(str(path)))
    mp4 = path.suffix == ".mp4"
    setup.setOutputFileType_(
        AVFoundation.AVFileTypeMPEG4 if mp4 else AVFoundation.AVFileTypeQuickTimeMovie
    )
    hevc = width > H264_MAX_WIDTH
    setup.setVideoCodecType_(
        AVFoundation.AVVideoCodecTypeHEVC if hevc else AVFoundation.AVVideoCodecTypeH264
    )
    output = SCK.SCRecordingOutput.alloc().initWithConfiguration_delegate_(setup, watcher)
    added, error = stream.addRecordingOutput_error_(output, None)
    if not added:
        raise TrialError(f"attach the file: {describe(error)}")
    return output


def follow(path: Path, seconds: float, ended: Callable[[], bool]) -> str:
    """Wait for the end and report how the file grows; says why it ended."""
    began = reported = time.monotonic()
    try:
        while (now := time.monotonic()) - began < seconds:
            if ended():
                return "ended by macOS"
            if now - reported >= REPORT_SECONDS:
                reported = now
                size = path.stat().st_size if path.exists() else 0
                say(f"{now - began:.0f} s, {size / 1e6:.1f} MB")
            time.sleep(0.2)
    except KeyboardInterrupt:
        return "stopped with Ctrl+C"
    return "reached the end"


def record(args: argparse.Namespace) -> int:
    if int(platform.mac_ver()[0].split(".")[0]) < 15:
        raise TrialError("macOS 15 or later is needed")
    # A window filter needs a connection to the window server, which a program without
    # a window of its own does not have yet.
    AppKit.NSApplication.sharedApplication()
    chosen = content_filter(args)
    config = configuration(chosen, args)
    folder = args.folder.expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"recslot-trial {datetime.now():%Y-%m-%d %H.%M.%S}.{args.format}"
    # Kept in this function until the end: macOS does not hold the delegate itself.
    watcher = Watcher.alloc().init()
    make = SCK.SCStream.alloc().initWithFilter_configuration_delegate_
    stream = make(chosen, config, watcher)
    output = attach_file(stream, watcher, path, config.width())

    awake = subprocess.Popen(["/usr/bin/caffeinate", "-di"])
    try:
        asked = time.monotonic()
        starting = Answer("start the recording")
        stream.startCaptureWithCompletionHandler_(starting.done)
        starting.wait()
        if not watcher.started.wait(10):
            say("WARNING: macOS did not say that the recording started")
        say(f"recording {config.width()} x {config.height()}, sound {args.sound}")
        say(f"it took {time.monotonic() - asked:.2f} s to start")
        reason = follow(path, args.seconds, watcher.ended.is_set)
        say(reason)
        if not watcher.ended.is_set():
            stopping = Answer("stop the recording")
            stream.stopCaptureWithCompletionHandler_(stopping.done)
            stopping.wait()
        # The file cannot be played before this: its index is written last.
        if not watcher.finished.wait(FINISH_TIMEOUT):
            say("WARNING: macOS did not say that the file is complete")
        length = output.recordedDuration()
    finally:
        awake.terminate()
    if watcher.problem:
        say(f"PROBLEM: {watcher.problem}")
    size = path.stat().st_size if path.exists() else 0
    say(f"saved {path.name}: {CoreMedia.CMTimeGetSeconds(length):.2f} s, {size / 1e6:.1f} MB")
    print(f"folder: {folder}")
    return 1 if watcher.problem or not size else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Record a Mac with ScreenCaptureKit (trial)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "permission", help="show whether recording is allowed, and ask"
    ).set_defaults(run=permission)
    commands.add_parser("list", help="list the displays and windows").set_defaults(run=show_list)
    recording = commands.add_parser("record", help="record a display or a window")
    what = recording.add_mutually_exclusive_group()
    what.add_argument("--display", type=int, default=1, help="number from the list (default: 1)")
    what.add_argument("--window", type=int, help="window number from the list")
    recording.add_argument("--seconds", type=float, default=10.0)
    recording.add_argument("--fps", type=int, default=60)
    recording.add_argument("--no-sound", dest="sound", action="store_false")
    recording.add_argument("--cursor", action="store_true", help="show the mouse pointer")
    recording.add_argument("--format", choices=("mp4", "mov"), default="mp4")
    recording.add_argument("--folder", type=Path, default=Path("~/Movies/recslot-trial"))
    recording.set_defaults(run=record)
    args = parser.parse_args()
    try:
        return args.run(args)
    except TrialError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
