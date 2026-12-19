import os
import ssl
import subprocess
import sys

from recslot.tls import tls_context


def test_certificates_and_host_names_are_checked() -> None:
    context = tls_context()
    assert context.verify_mode is ssl.CERT_REQUIRED
    assert context.check_hostname


def test_a_key_log_device_does_not_end_the_process() -> None:
    """In a process of its own: the failure this prevents ends Python itself."""
    result = subprocess.run(
        [sys.executable, "-c", "from recslot.tls import tls_context; tls_context()"],
        env={**os.environ, "SSLKEYLOGFILE": r"\\.\missing-device\key"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
