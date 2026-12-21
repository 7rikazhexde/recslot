"""The check for a newer recslot release on GitHub, shown in the GUI."""

import http.client

import pytest

from recslot.gui.update import RELEASES_URL, newer_version, release_url


@pytest.mark.parametrize(
    ("latest", "newer"),
    [
        ("0.3.1", "0.3.1"),
        ("0.10.0", "0.10.0"),  # compared as numbers, not as text
        ("1.0.0", "1.0.0"),
        ("0.3.0", None),
        ("0.2.9", None),
    ],
)
def test_only_a_newer_release_counts(latest: str, newer: str | None) -> None:
    """Checks: newer_version against version 0.3.0, with the latest release page at 0.3.1, 0.10.0,
        1.0.0, 0.3.0 and 0.2.9.
    Expected: only a higher version is returned; the rest give None.
    Notes: versions are compared as numbers (0.10.0 is newer than 0.3.0), not as text.
    """
    assert newer_version(lambda: release_url(latest), "0.3.0") == newer


@pytest.mark.parametrize(
    "url",
    [
        RELEASES_URL,  # no release yet
        f"{RELEASES_URL}/tag/nightly",
        f"{RELEASES_URL}/tag/v9.0.0/../../elsewhere",
        "https://example.com/releases/tag/v9.0.0",
    ],
)
def test_other_pages_are_ignored(url: str) -> None:
    """Checks: newer_version when the latest page is the release list, a non-version tag, a path
        that leaves the releases, or another site.
    Expected: None: no update is offered.
    """
    assert newer_version(lambda: url, "0.3.0") is None


@pytest.mark.parametrize(
    "error", [OSError("offline"), TimeoutError(), http.client.BadStatusLine("")]
)
def test_no_connection_is_not_an_error(error: Exception) -> None:
    """Checks: newer_version when reading the page raises OSError, TimeoutError or BadStatusLine.
    Expected: None, without an exception.
    """

    def fail() -> str:
        raise error

    assert newer_version(fail, "0.3.0") is None
