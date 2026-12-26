"""Small files that show a video in its folder, selected, when a link in the terminal opens them.

A link can only open a file or a folder, not select a file. So it leads to one of these: a shortcut
on Windows, an app on a Mac. Neither opens the video. The newest ``KEEP`` of them stay, so that the
links further up in the terminal still work.
"""

import contextlib
import hashlib
import os
import plistlib
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from recslot import reveal
from recslot.state import default_state_dir

KEEP = 50
TOOL_TIMEOUT = 10.0
# Windows cuts longer arguments of a shortcut off.
MAX_ARGUMENTS = 1000


def launcher_for(video: Path, folder: Path | None = None) -> Path | None:
    """The file that shows ``video``, made in ``folder`` if it is not there yet.

    None if that is not possible: a link must not end a recording.
    """
    try:
        if sys.platform == "win32":
            return _shortcut(video.absolute(), folder or default_state_dir() / "links")
        if sys.platform == "darwin":
            cache = Path.home() / "Library" / "Caches" / "recslot" / "links"
            return _app(video.absolute(), folder or cache)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        pass
    return None


def _name(*parts: str) -> str:
    """Other contents give another name, so what is there never has to be compared."""
    return hashlib.sha256("\0".join(parts).encode("utf-8", "surrogatepass")).hexdigest()[:16]


def _python() -> Path | None:
    """The Python without a console window that recslot runs on, outside of its environment."""
    python = Path(sys.base_prefix) / "pythonw.exe"
    # The one of the Microsoft Store writes into a folder that only it sees.
    if "WindowsApps" in python.parts or not python.is_file():
        return None
    return python


def _shortcut(video: Path, folder: Path) -> Path | None:
    python = _python()
    if python is None:
        return None
    # Names on Windows cannot contain '"'. -I and -S: only the standard library, which is faster.
    arguments = f'-I -S "{Path(reveal.__file__).absolute()}" "{video}"'
    if len(arguments) > MAX_ARGUMENTS:
        return None
    shortcut = folder / f"{_name(str(python), arguments)}.lnk"
    if shortcut.is_file():
        os.utime(shortcut)
        return shortcut
    folder.mkdir(parents=True, exist_ok=True)
    _save_shortcut(shortcut, python, arguments)
    _remove_old(folder)
    return shortcut


def _save_shortcut(shortcut: Path, program: Path, arguments: str) -> None:
    """Raises OSError if Windows refuses."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    from recslot.loopback import _call, _guid

    shell_link = _guid("00021401-0000-0000-C000-000000000046")
    i_shell_link = _guid("000214F9-0000-0000-C000-000000000046")
    i_persist_file = _guid("0000010B-0000-0000-C000-000000000046")
    text, pointer = wintypes.LPCWSTR, ctypes.c_void_p
    ole32 = ctypes.WinDLL("ole32")
    ole32.CoInitializeEx.argtypes = (pointer, wintypes.DWORD)
    ole32.CoInitializeEx.restype = ctypes.c_long
    ole32.CoCreateInstance.argtypes = (pointer, pointer, wintypes.DWORD, pointer, pointer)
    ole32.CoCreateInstance.restype = ctypes.HRESULT  # raises OSError

    def release(target: ctypes.c_void_p) -> None:
        ctypes.WINFUNCTYPE(ctypes.c_ulong, pointer)(_method(target, 2))(target)

    def _method(target: ctypes.c_void_p, index: int) -> int:
        return ctypes.cast(target, ctypes.POINTER(ctypes.POINTER(pointer)))[0][index] or 0

    started = ole32.CoInitializeEx(None, 0x2) >= 0
    try:
        link, file = pointer(), pointer()
        ole32.CoCreateInstance(
            ctypes.byref(shell_link), None, 1, ctypes.byref(i_shell_link), ctypes.byref(link)
        )
        try:
            _call(link, 20, str(program), types=(text,))  # SetPath
            _call(link, 11, arguments, types=(text,))  # SetArguments
            _call(
                link, 0, ctypes.byref(i_persist_file), ctypes.byref(file), types=(pointer, pointer)
            )
            try:
                _call(file, 6, str(shortcut), False, types=(text, wintypes.BOOL))  # Save
            finally:
                release(file)
        finally:
            release(link)
    finally:
        if started:
            ole32.CoUninitialize()


def _app(video: Path, folder: Path) -> Path:
    shown, parent = shlex.quote(str(video)), shlex.quote(str(video.parent))
    # The second command brings the Finder to the front.
    script = (
        "#!/bin/sh\n"
        f"if /usr/bin/open -R {shown}; then /usr/bin/open -a Finder\n"
        f"else /usr/bin/open -a Finder {parent}; fi\n"
    )
    name = _name(script)
    app = folder / f"{name}.app"
    if app.is_dir():
        os.utime(app)
        return app
    folder.mkdir(parents=True, exist_ok=True)
    making = Path(tempfile.mkdtemp(prefix="making-", dir=folder))
    try:
        new = making / app.name
        programs = new / "Contents" / "MacOS"
        programs.mkdir(parents=True)
        program = programs / "show"
        program.write_bytes(os.fsencode(script))
        program.chmod(0o755)
        info = {
            "CFBundleExecutable": "show",
            "CFBundleIdentifier": f"io.github.7rikazhexde.recslot.show-{name}",
            "CFBundleName": "recslot",
            "CFBundlePackageType": "APPL",
            "LSUIElement": True,  # no icon in the Dock
            # Else macOS could ask to install Rosetta for a script.
            "LSArchitecturePriority": ["arm64", "x86_64"],
            "LSRequiresNativeExecution": True,
        }
        (new / "Contents" / "Info.plist").write_bytes(plistlib.dumps(info))
        subprocess.run(
            ["/usr/bin/codesign", "--force", "--sign", "-", str(new)],
            check=True,
            capture_output=True,
            timeout=TOOL_TIMEOUT,
        )
        with contextlib.suppress(OSError):  # another recslot was faster
            new.rename(app)
    finally:
        shutil.rmtree(making, ignore_errors=True)
    if not app.is_dir():
        raise FileNotFoundError(app)
    _remove_old(folder)
    return app


def _remove_old(folder: Path) -> None:
    def changed(path: Path) -> float:
        try:
            return path.stat().st_mtime
        except OSError:
            return 0.0

    ours = [path for path in folder.iterdir() if path.suffix in (".lnk", ".app")]
    for old in sorted(ours, key=changed, reverse=True)[KEEP:]:
        if old.is_dir() and not old.is_symlink():
            shutil.rmtree(old, ignore_errors=True)
        else:
            with contextlib.suppress(OSError):
                old.unlink()
