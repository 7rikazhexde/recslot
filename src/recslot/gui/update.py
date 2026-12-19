"""Look for a newer recslot release on GitHub."""

import http.client
import re
import urllib.request
from collections.abc import Callable

from recslot import __version__
from recslot.tls import tls_context

RELEASES_URL = "https://github.com/7rikazhexde/recslot/releases"
CHECK_TIMEOUT = 5.0
_VERSION = re.compile(r"\d+\.\d+\.\d+")


def latest_release_url() -> str:
    """Where GitHub's "latest release" link leads: ``.../releases/tag/vX.Y.Z``.

    The link needs no API, so there is no rate limit, and the request carries nothing
    about the user or the installed version.
    """
    request = urllib.request.Request(
        f"{RELEASES_URL}/latest", method="HEAD", headers={"User-Agent": "recslot"}
    )
    with urllib.request.urlopen(request, timeout=CHECK_TIMEOUT, context=tls_context()) as response:
        return str(response.url)


def newer_version(
    fetch: Callable[[], str] = latest_release_url, current: str = __version__
) -> str | None:
    """The latest released version if it is newer than ``current``, else None.

    Also None when GitHub cannot be reached: recslot works without a connection.
    """
    try:
        url = fetch()
    except (OSError, http.client.HTTPException):
        return None
    latest = url.removeprefix(f"{RELEASES_URL}/tag/v")
    if not _VERSION.fullmatch(latest) or not _VERSION.fullmatch(current):
        return None
    return latest if _numbers(latest) > _numbers(current) else None


def release_url(version: str) -> str:
    return f"{RELEASES_URL}/tag/v{version}"


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))
