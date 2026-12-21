"""The TLS settings recslot uses for Discord and the release check."""

import os
import ssl
import subprocess
import sys

from recslot.tls import tls_context


def test_certificates_and_host_names_are_checked() -> None:
    """Checks: the SSL context from tls_context().
    Expected: certificates are required and host names are checked.
    """
    context = tls_context()
    assert context.verify_mode is ssl.CERT_REQUIRED
    assert context.check_hostname


def test_a_key_log_device_does_not_end_the_process() -> None:
    """Checks: tls_context() in a new Python process whose SSLKEYLOGFILE names a device that cannot
        be opened.
    Expected: the process ends with exit code 0.
    Notes: runs in a process of its own, as the failure it prevents ("no OPENSSL_Applink") ends
        Python itself.
    """
    result = subprocess.run(
        [sys.executable, "-c", "from recslot.tls import tls_context; tls_context()"],
        env={**os.environ, "SSLKEYLOGFILE": r"\\.\missing-device\key"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
