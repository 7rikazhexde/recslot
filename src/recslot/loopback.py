"""The sound the PC plays, taken with WASAPI process loopback.

Windows can hand out the sound of one program (with its child processes), or of everything but
one program. It needs no audio device such as a stereo mix, and gives silence while nothing plays.
Only ctypes is used: the few COM calls are not worth another package.
"""

import ctypes
import sys
import threading
import time
import uuid
from collections.abc import Callable
from typing import Any

from recslot.i18n import t

RATE = 48000
CHANNELS = 2
FRAME_BYTES = CHANNELS * 2  # 16 bit

# Called on the capture thread with the time of the first sample (time.perf_counter)
# and the samples.
OnSound = Callable[[float, bytes], None]

_ACTIVATE_TIMEOUT = 5.0
_BUFFER = 2_000_000  # 0.2 s, in units of 100 ns
_SHARED = 0
_STREAM_LOOPBACK = 0x00020000
_STREAM_EVENT = 0x00040000
_STREAM_CONVERT = 0x80000000  # let Windows convert to the format asked for
_PACKET_SILENT = 0x2
_VT_BLOB = 65
_E_NOINTERFACE = -2147467262


class LoopbackError(RuntimeError):
    """The sound could not be captured."""


class _Guid(ctypes.Structure):
    _fields_ = (("bytes", ctypes.c_ubyte * 16),)


class _LoopbackParams(ctypes.Structure):
    _fields_ = (("type", ctypes.c_int), ("pid", ctypes.c_uint32), ("mode", ctypes.c_int))


class _PropVariant(ctypes.Structure):
    _fields_ = (
        ("vt", ctypes.c_ushort),
        ("reserved", ctypes.c_ushort * 3),
        ("size", ctypes.c_uint32),
        ("data", ctypes.c_void_p),
    )


class _WaveFormat(ctypes.Structure):
    # 18 bytes without padding; every field is already aligned up to the last one.
    _fields_ = (
        ("tag", ctypes.c_ushort),
        ("channels", ctypes.c_ushort),
        ("rate", ctypes.c_uint32),
        ("bytes_per_second", ctypes.c_uint32),
        ("block", ctypes.c_ushort),
        ("bits", ctypes.c_ushort),
        ("extra", ctypes.c_ushort),
    )


def _guid(text: str) -> _Guid:
    return _Guid((ctypes.c_ubyte * 16)(*uuid.UUID(text).bytes_le))


_IID_UNKNOWN = "00000000-0000-0000-C000-000000000046"
_IID_AGILE = "94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90"
_IID_HANDLER = "41D949AB-9862-444A-80F6-C261334DA5EB"
_IID_AUDIO_CLIENT = "1CB9AD4C-DBFA-4C32-B178-C2F568A703B2"
_IID_CAPTURE_CLIENT = "C8ADBD64-E71E-48A0-A4DE-185C395CD317"


def _call(target: Any, index: int, *args: Any, types: tuple[Any, ...] = ()) -> int:
    """Call method ``index`` of a COM object; raises OSError for a failure."""
    table = ctypes.cast(target, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    method = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(table[index] or 0)
    return method(target, *args)


class _Handler:
    """The object Windows calls when the audio interface is ready."""

    def __init__(self) -> None:
        self.ready = threading.Event()
        known = {bytes(_guid(i).bytes) for i in (_IID_UNKNOWN, _IID_AGILE, _IID_HANDLER)}

        def query(this: int, iid: Any, out: Any) -> int:
            if bytes(iid[0].bytes) in known:
                out[0] = this
                return 0
            out[0] = None
            return _E_NOINTERFACE

        def completed(this: int, operation: int) -> int:
            self.ready.set()
            return 0

        pointer = ctypes.c_void_p
        count = ctypes.WINFUNCTYPE(ctypes.c_uint32, pointer)
        # Kept in self: Windows holds only the addresses.
        self._functions = (
            ctypes.WINFUNCTYPE(
                ctypes.c_long, pointer, ctypes.POINTER(_Guid), ctypes.POINTER(pointer)
            )(query),
            count(lambda this: 2),
            count(lambda this: 1),
            ctypes.WINFUNCTYPE(ctypes.c_long, pointer, pointer)(completed),
        )
        self._table = (pointer * 4)(*[ctypes.cast(f, pointer).value for f in self._functions])
        self._object = pointer(ctypes.addressof(self._table))
        self.address = ctypes.byref(self._object)


class LoopbackCapture:
    """Hands the sound of ``pid`` and its child processes to ``on_sound``.

    With ``exclude`` it is the sound of everything else instead.
    """

    def __init__(self, pid: int, on_sound: OnSound, *, exclude: bool = False) -> None:
        self._pid = pid
        self._exclude = exclude
        self._on_sound = on_sound
        self._stop = threading.Event()
        self._started = threading.Event()
        self._error: BaseException | None = None
        self._thread = threading.Thread(target=self._work, name="recslot-sound", daemon=True)

    def start(self) -> None:
        """Start the capture; raises LoopbackError if Windows does not give the sound."""
        if sys.platform != "win32":
            raise LoopbackError(t("error.sender.windows_only"))
        self._thread.start()
        if not self._started.wait(_ACTIVATE_TIMEOUT * 2):
            self._stop.set()
            raise LoopbackError("timed out")
        if self._error is not None:
            raise LoopbackError(str(self._error)) from self._error

    @property
    def error(self) -> BaseException | None:
        """Why the capture ended by itself, or None."""
        return self._error

    def stop(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(5)

    def _work(self) -> None:
        ole32 = ctypes.WinDLL("ole32")
        ole32.CoInitializeEx(None, 0)
        try:
            self._capture()
        except Exception as exc:
            self._error = exc
        finally:
            self._started.set()
            ole32.CoUninitialize()

    def _activate(self) -> ctypes.c_void_p:
        params = _LoopbackParams(1, self._pid, 1 if self._exclude else 0)
        variant = _PropVariant(
            vt=_VT_BLOB, size=ctypes.sizeof(params), data=ctypes.addressof(params)
        )
        handler = _Handler()
        operation = ctypes.c_void_p()
        activate = ctypes.OleDLL("mmdevapi").ActivateAudioInterfaceAsync
        activate(
            ctypes.c_wchar_p("VAD\\Process_Loopback"),
            ctypes.byref(_guid(_IID_AUDIO_CLIENT)),
            ctypes.byref(variant),
            handler.address,
            ctypes.byref(operation),
        )
        if not handler.ready.wait(_ACTIVATE_TIMEOUT):
            raise LoopbackError("timed out")
        result = ctypes.c_long()
        client = ctypes.c_void_p()
        pointer = ctypes.c_void_p
        _call(operation, 3, ctypes.byref(result), ctypes.byref(client), types=(pointer, pointer))
        _call_release(operation)
        if result.value < 0:
            raise ctypes.WinError(result.value)
        return client

    def _capture(self) -> None:
        pointer, uint = ctypes.c_void_p, ctypes.c_uint32
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateEventW.restype = pointer
        kernel32.WaitForSingleObject.argtypes = (pointer, uint)
        kernel32.CloseHandle.argtypes = (pointer,)
        client = self._activate()
        event = kernel32.CreateEventW(None, False, False, None)
        capture = pointer()
        try:
            wave = _WaveFormat(1, CHANNELS, RATE, RATE * FRAME_BYTES, FRAME_BYTES, 16, 0)
            longlong = ctypes.c_longlong
            _call(
                client,
                3,  # Initialize
                _SHARED,
                _STREAM_LOOPBACK | _STREAM_EVENT | _STREAM_CONVERT,
                _BUFFER,
                0,
                ctypes.byref(wave),
                None,
                types=(ctypes.c_int, uint, longlong, longlong, pointer, pointer),
            )
            _call(client, 13, event, types=(pointer,))  # SetEventHandle
            iid = _guid(_IID_CAPTURE_CLIENT)
            _call(client, 14, ctypes.byref(iid), ctypes.byref(capture), types=(pointer, pointer))
            _call(client, 10)  # Start
            self._started.set()
            try:
                while not self._stop.is_set():
                    kernel32.WaitForSingleObject(event, 200)
                    self._read(capture)
            finally:
                _call(client, 11)  # Stop
        finally:
            _call_release(capture)
            _call_release(client)
            kernel32.CloseHandle(event)

    def _read(self, capture: ctypes.c_void_p) -> None:
        pointer = ctypes.c_void_p
        waiting = ctypes.c_uint32()
        while True:
            _call(capture, 5, ctypes.byref(waiting), types=(pointer,))  # GetNextPacketSize
            if not waiting.value:
                return
            data, frames, flags = pointer(), ctypes.c_uint32(), ctypes.c_uint32()
            at = ctypes.c_uint64()  # the performance counter, in units of 100 ns
            _call(
                capture,
                3,  # GetBuffer
                ctypes.byref(data),
                ctypes.byref(frames),
                ctypes.byref(flags),
                None,
                ctypes.byref(at),
                types=(pointer,) * 5,
            )
            size = frames.value * FRAME_BYTES
            silent = flags.value & _PACKET_SILENT or not data.value
            sound = bytes(size) if silent else ctypes.string_at(data, size)
            _call(capture, 4, frames.value, types=(ctypes.c_uint32,))  # ReleaseBuffer
            # Both count the same performance counter.
            when = at.value / 10_000_000 if at.value else time.perf_counter()
            self._on_sound(when, sound)


def _call_release(target: ctypes.c_void_p) -> None:
    if target.value:
        table = ctypes.cast(target, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        ctypes.WINFUNCTYPE(ctypes.c_uint32, ctypes.c_void_p)(table[2] or 0)(target)
