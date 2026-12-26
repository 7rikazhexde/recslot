"""Secrets in the Credential Manager of Windows, through its own functions.

Unlike an environment variable, a credential is not handed to every program that starts, and
does not show in a list of the variables. Windows encrypts it. Other programs of the same user can
still ask Windows for it by its name.
"""

import ctypes
from ctypes import wintypes
from typing import Any

from recslot.config import ConfigError
from recslot.i18n import t

PREFIX = "recslot:"
_TYPE_GENERIC = 1
_PERSIST_LOCAL_MACHINE = 2  # kept after signing out, and never copied to another computer
_ERROR_NOT_FOUND = 1168


class _Credential(ctypes.Structure):
    """CREDENTIALW"""

    _fields_ = (
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    )


_CredentialPointer = ctypes.POINTER(_Credential)


def _advapi32() -> Any:
    api = ctypes.WinDLL("advapi32", use_last_error=True)
    api.CredReadW.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(_CredentialPointer),
    )
    api.CredReadW.restype = wintypes.BOOL
    api.CredWriteW.argtypes = (_CredentialPointer, wintypes.DWORD)
    api.CredWriteW.restype = wintypes.BOOL
    api.CredDeleteW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD)
    api.CredDeleteW.restype = wintypes.BOOL
    api.CredFree.argtypes = (ctypes.c_void_p,)
    api.CredFree.restype = None
    return api


def _last_error() -> int:
    return ctypes.get_last_error()


def read(name: str) -> str | None:
    """The secret saved as ``name``; None if there is none, or Windows does not give it."""
    api = _advapi32()
    found = _CredentialPointer()
    if not api.CredReadW(PREFIX + name, _TYPE_GENERIC, 0, ctypes.byref(found)):
        return None
    try:
        credential = found.contents
        blob = ctypes.string_at(credential.CredentialBlob, credential.CredentialBlobSize)
    finally:
        api.CredFree(found)
    try:
        return blob.decode() or None
    except UnicodeDecodeError:
        return None  # not written by recslot


def write(name: str, value: str | None) -> None:
    """Save a secret, or remove it (None). Raises ConfigError, which never shows the secret."""
    api = _advapi32()
    if value is None:
        if not api.CredDeleteW(PREFIX + name, _TYPE_GENERIC, 0):
            code = _last_error()
            if code != _ERROR_NOT_FOUND:
                raise ConfigError(t("error.credentials.remove", name=name, code=code))
        return
    data = value.encode()
    blob = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    credential = _Credential(
        Type=_TYPE_GENERIC,
        TargetName=PREFIX + name,
        CredentialBlobSize=len(data),
        CredentialBlob=ctypes.cast(blob, ctypes.POINTER(ctypes.c_ubyte)),
        Persist=_PERSIST_LOCAL_MACHINE,
        UserName=name,
    )
    if not api.CredWriteW(ctypes.byref(credential), 0):
        raise ConfigError(t("error.credentials.save", name=name, code=_last_error()))
    if read(name) != value:
        raise ConfigError(t("error.credentials.save", name=name, code=0))
