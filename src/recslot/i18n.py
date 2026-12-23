"""Japanese and English messages: ``t("gui.form.margin")`` looks up the current language.

The messages live in ``recslot/locales/<language>.toml``, one file per language,
with nested tables flattened to dotted keys (``[gui.form] margin = ...`` is
``gui.form.margin``). Values may contain ``{name}`` placeholders filled by ``t``.

The language is chosen once at start-up (``choose_language``): the command line,
then ``RECSLOT_LANG``, then ``language`` in config.toml, then the Windows display
language. Log line kinds (``CONFIG``, ``VIDEO``, ...) and the English log texts
are not translated, so logs read the same in both languages.

A message that reads differently on a Mac has a second text under ``mac.`` and its key.
"""

import locale
import sys
import tomllib
from collections.abc import Mapping
from functools import cache
from importlib import resources

LANGUAGES = ("ja", "en")
DEFAULT_LANGUAGE = "en"
FALLBACK_LANGUAGE = "en"
ENV_LANGUAGE = "RECSLOT_LANG"
LANGUAGE_NAMES = {"ja": "日本語", "en": "English"}
# Primary language ID of Japanese in a Windows LANGID.
_LANG_JAPANESE = 0x11

_current = DEFAULT_LANGUAGE


class LanguageError(ValueError):
    pass


def check_language(value: str, source: str = "language") -> str:
    """``value`` as a supported language code; raises LanguageError."""
    code = value.strip().lower()
    if code not in LANGUAGES:
        raise LanguageError(f"{source} must be one of {', '.join(LANGUAGES)}, got {value!r}")
    return code


def _flatten(table: Mapping[str, object], prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, value in table.items():
        name = f"{prefix}{key}"
        if isinstance(value, Mapping):
            flat.update(_flatten(value, f"{name}."))
        else:
            flat[name] = str(value)
    return flat


@cache
def catalog(language: str) -> dict[str, str]:
    """All messages of ``language`` as dotted keys."""
    text = resources.files("recslot.locales").joinpath(f"{language}.toml").read_text("utf-8")
    return _flatten(tomllib.loads(text))


def set_language(language: str) -> None:
    global _current
    _current = check_language(language)


def current_language() -> str:
    return _current


def t(key: str, /, **values: object) -> str:
    """The message ``key`` in the current language, with ``values`` filled in.

    A key missing in the current language falls back to English; a key missing
    everywhere is returned as it is, so a forgotten message never crashes.
    """
    from recslot import config  # it imports this module

    keys = (f"mac.{key}", key) if config.on_mac() else (key,)
    for language in (_current, FALLBACK_LANGUAGE):
        for name in keys:
            text = catalog(language).get(name)
            if text is not None:
                return text.format(**values)
    return key


def system_language() -> str:
    """``ja`` if Windows (or the locale) is set to Japanese, otherwise ``en``."""
    if sys.platform == "win32":
        try:
            import ctypes

            langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return "ja" if langid & 0x3FF == _LANG_JAPANESE else "en"
        except (AttributeError, OSError):
            pass
    name = (locale.getlocale()[0] or "").lower()
    return "ja" if name.startswith(("ja", "japanese")) else "en"


def choose_language(
    command_line: str | None,
    environ: Mapping[str, str],
    config_language: str | None,
    system: str | None = None,
) -> str:
    """The language to use, by priority; raises LanguageError for a bad value."""
    if command_line:
        return check_language(command_line, "--lang")
    if environ.get(ENV_LANGUAGE, "").strip():
        return check_language(environ[ENV_LANGUAGE], ENV_LANGUAGE)
    if config_language:
        return check_language(config_language, "language in config.toml")
    return system or system_language()


def peek_language(argv: list[str]) -> str | None:
    """``--lang`` from the command line before argparse runs (its help is translated)."""
    for index, arg in enumerate(argv):
        if arg == "--lang" and index + 1 < len(argv):
            return argv[index + 1]
        if arg.startswith("--lang="):
            return arg.split("=", 1)[1]
    return None
