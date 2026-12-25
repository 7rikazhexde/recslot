"""The versions shown in "About recslot" > "Versions", to copy into a bug report."""

import platform
import shutil
import subprocess
import sys
from collections.abc import Callable
from importlib import metadata

from recslot import __version__
from recslot.crop import BACKGROUND_FLAGS

FFMPEG_TIMEOUT = 5.0


def ffmpeg_version(which: Callable[[str], str | None] = shutil.which) -> str | None:
    """The version of the ffmpeg on PATH, or None if there is none or it does not answer."""
    ffmpeg = which("ffmpeg")
    if ffmpeg is None:
        return None
    try:
        result = subprocess.run(
            [ffmpeg, "-version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=FFMPEG_TIMEOUT,
            creationflags=BACKGROUND_FLAGS,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_ffmpeg_version(result.stdout)


def parse_ffmpeg_version(output: str) -> str | None:
    """``ffmpeg version 7.0.2-full_build Copyright ...`` -> ``7.0.2-full_build``."""
    words = output.split(maxsplit=3)
    return words[2] if len(words) > 2 and words[:2] == ["ffmpeg", "version"] else None


def tool_versions(ffmpeg: str | None) -> list[tuple[str, str | None]]:
    """Names and versions. Nothing else: no paths, settings or names of the user."""
    return [
        ("recslot", __version__),
        ("Python", platform.python_version()),
        ("Flet", metadata.version("flet")),
        ("ffmpeg", ffmpeg),
        system_version(),
    ]


def system_version() -> tuple[str, str]:
    """The name and version of the system recslot runs on.

    ``platform.release()`` is the version of Windows, but that of the kernel elsewhere: on a
    Mac it is asked for the version of macOS, with the processor, and on Linux for the name of
    the distribution, such as "Ubuntu 26.04 LTS".
    """
    if sys.platform == "darwin":
        return "macOS", f"{platform.mac_ver()[0]} ({platform.machine()})"
    if sys.platform.startswith("linux"):
        try:
            return "Linux", platform.freedesktop_os_release()["PRETTY_NAME"]
        except (OSError, KeyError):
            return "Linux", platform.release()
    return platform.system(), f"{platform.release()} ({platform.version()})"


def as_text(versions: list[tuple[str, str | None]], missing: str) -> str:
    """One ``name: version`` per line, with CRLF so every paste target keeps the breaks."""
    return "\r\n".join(f"{name}: {version or missing}" for name, version in versions)
