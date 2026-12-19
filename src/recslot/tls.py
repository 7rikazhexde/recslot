"""The TLS context for recslot's HTTPS requests."""

import ssl


def tls_context() -> ssl.SSLContext:
    """Like ``ssl.create_default_context()``, but without its ``SSLKEYLOGFILE`` support.

    Some antivirus software (Norton) sets that variable to a device. The Python that uv
    installs cannot open it and ends the whole process ("no OPENSSL_Applink"), which no
    ``except`` can catch. Certificates and host names are checked as usual.
    """
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN | ssl.VERIFY_X509_STRICT
    context.load_default_certs()
    return context
