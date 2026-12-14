"""Loading of the optional ``config.toml`` file."""

import os
import tomllib
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from recslot.crop import CropError, CropRect, check_preset_name, parse_crop
from recslot.i18n import LanguageError, check_language
from recslot.notify import DEFAULT_USERNAME, EVENT_KINDS, DiscordConfig, validate_webhook_url
from recslot.schedule import ScheduleError, parse_margin

DEFAULT_HOTKEY = "alt+f9"
DEFAULT_LEAD = 10


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class CropConfig:
    """The ``[crop]`` table: named crop rectangles."""

    presets: dict[str, CropRect] = field(default_factory=dict)


@dataclass(frozen=True)
class ResizeConfig:
    """The ``[resize]`` table: the width ``recslot resize`` and the GUI start from."""

    width: int | None = None


@dataclass(frozen=True)
class Config:
    """Values from the config file; ``None`` means "not set" so that defaults can be applied."""

    hotkey: str | None = None
    stop_hotkey: str | None = None
    watch_dir: Path | None = None
    lead: int | None = None
    margin: timedelta | None = None
    discord: DiscordConfig | None = None
    crop: CropConfig = field(default_factory=CropConfig)
    resize: ResizeConfig = field(default_factory=ResizeConfig)
    language: str | None = None


def default_config_path() -> Path:
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home() / ".config"
    return base / "recslot" / "config.toml"


def load_config(path: Path | None = None) -> Config:
    if path is not None and not path.is_file():
        # A file named on purpose must exist; silently using defaults hides mistakes.
        raise ConfigError(f"config file not found: {path}")
    path = path or default_config_path()
    if not path.is_file():
        return Config()
    try:
        with path.open("rb") as file:
            data = tomllib.load(file)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"cannot read config file {path}: {exc}") from exc
    return parse_config(data, source=str(path))


def parse_config(data: dict[str, object], source: str = "config") -> Config:
    known = {
        "hotkey",
        "stop_hotkey",
        "watch_dir",
        "lead",
        "margin",
        "notify",
        "crop",
        "resize",
        "language",
    }
    unknown = sorted(set(data) - known)
    if unknown:
        raise ConfigError(f"{source}: unknown key(s): {', '.join(unknown)}")

    def string_value(key: str) -> str | None:
        value = data.get(key)
        if value is not None and not isinstance(value, str):
            raise ConfigError(f"{source}: {key} must be a string")
        return value

    lead = data.get("lead")
    # bool is a subclass of int, so it must be excluded explicitly.
    if lead is not None and (not isinstance(lead, int) or isinstance(lead, bool) or lead < 0):
        raise ConfigError(f"{source}: lead must be a non-negative integer")

    watch_dir = string_value("watch_dir")
    language = string_value("language")
    if language is not None:
        try:
            language = check_language(language, f"{source}: language")
        except LanguageError as exc:
            raise ConfigError(str(exc)) from None
    return Config(
        hotkey=string_value("hotkey"),
        stop_hotkey=string_value("stop_hotkey"),
        # %USERPROFILE%\Videos keeps the user name out of a shared config file.
        watch_dir=Path(os.path.expandvars(watch_dir)) if watch_dir else None,
        lead=lead,
        margin=_parse_margin(data.get("margin"), source),
        discord=_parse_notify(data.get("notify"), source),
        crop=_parse_crop(data.get("crop"), source),
        resize=_parse_resize(data.get("resize"), data.get("crop"), source),
        language=language,
    )


def _parse_crop(value: object, source: str) -> CropConfig:
    if value is None:
        return CropConfig()
    if not isinstance(value, dict):
        raise ConfigError(f"{source}: [crop] must be a table")
    # "width" was the resize width before [resize] existed; _parse_resize reads it.
    unknown = sorted(set(value) - {"width", "presets"})
    if unknown:
        raise ConfigError(f"{source}: unknown key(s) in [crop]: {', '.join(unknown)}")
    table = value.get("presets", {})
    if not isinstance(table, dict):
        raise ConfigError(f"{source}: [crop.presets] must be a table")
    presets: dict[str, CropRect] = {}
    for name, text in table.items():
        try:
            check_preset_name(name)
        except CropError as exc:
            raise ConfigError(f"{source}: [crop.presets] {exc}") from None
        if not isinstance(text, str):
            raise ConfigError(f'{source}: [crop.presets] {name} must be a string like "W:H:X:Y"')
        try:
            presets[name] = parse_crop(text)
        except CropError as exc:
            raise ConfigError(f"{source}: [crop.presets] {name}: {exc}") from None
    return CropConfig(presets=presets)


def _parse_resize(value: object, crop: object, source: str) -> ResizeConfig:
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ConfigError(f"{source}: [resize] must be a table")
    unknown = sorted(set(value) - {"width"})
    if unknown:
        raise ConfigError(f"{source}: unknown key(s) in [resize]: {', '.join(unknown)}")
    table = "[resize]"
    width = value.get("width")
    if width is None and isinstance(crop, dict) and "width" in crop:
        table, width = "[crop]", crop["width"]  # the old place, still read
    if width is not None and (not isinstance(width, int) or isinstance(width, bool) or width < 2):
        raise ConfigError(f"{source}: {table} width must be an integer of 2 or more")
    return ResizeConfig(width=width)


def _parse_margin(value: object, source: str) -> timedelta | None:
    """Accept a duration string such as "1s" or a number of seconds."""
    if value is None:
        return None
    if isinstance(value, str):
        try:
            return parse_margin(value)
        except ScheduleError as exc:
            raise ConfigError(f"{source}: margin: {exc}") from exc
    if isinstance(value, int | float) and not isinstance(value, bool) and value >= 0:
        return timedelta(seconds=value)
    raise ConfigError(f'{source}: margin must be a duration such as "1s" or seconds')


def _parse_notify(value: object, source: str) -> DiscordConfig | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ConfigError(f"{source}: [notify] must be a table")
    unknown = sorted(set(value) - {"discord"})
    if unknown:
        raise ConfigError(f"{source}: unknown key(s) in [notify]: {', '.join(unknown)}")
    table = value.get("discord")
    if table is None:
        return None
    if not isinstance(table, dict):
        raise ConfigError(f"{source}: [notify.discord] must be a table")
    where = f"{source}: [notify.discord]"
    unknown = sorted(set(table) - {"webhook_url", "username", "events", "mention"})
    if unknown:
        raise ConfigError(f"{where}: unknown key(s): {', '.join(unknown)}")

    def text(key: str, default: str) -> str:
        item = table.get(key, default)
        if not isinstance(item, str):
            raise ConfigError(f"{where}: {key} must be a string")
        return item.strip()

    url = text("webhook_url", "") or None
    if url is not None:
        try:
            validate_webhook_url(url)
        except ValueError as exc:
            raise ConfigError(f"{where}: webhook_url: {exc}") from None
    events = table.get("events", ["start", "complete"])
    if not isinstance(events, list) or not all(isinstance(e, str) for e in events):
        raise ConfigError(f"{where}: events must be a list of strings")
    bad = sorted(set(events) - set(EVENT_KINDS))
    if bad:
        raise ConfigError(
            f"{where}: unknown event(s): {', '.join(bad)} (choose from {', '.join(EVENT_KINDS)})"
        )
    return DiscordConfig(
        webhook_url=url,
        username=text("username", DEFAULT_USERNAME) or DEFAULT_USERNAME,
        events=frozenset(events),
        mention=text("mention", ""),
    )
