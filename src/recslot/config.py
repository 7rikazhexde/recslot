"""Loading of the optional ``config.toml`` file."""

import os
import re
import sys
import tomllib
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from recslot.crop import CropError, CropRect, check_preset_name, parse_crop
from recslot.detect import NVIDIA_NAME_PATTERN, NVIDIA_PROCESSES, Recorder
from recslot.discord_bot import BotConfig, check_bot_token, check_user_id
from recslot.home import expand
from recslot.i18n import LanguageError, check_language, t
from recslot.notify import DEFAULT_USERNAME, EVENT_KINDS, DiscordConfig, validate_webhook_url
from recslot.schedule import ScheduleError, parse_margin

DEFAULT_HOTKEY = "alt+f9"
DEFAULT_LEAD = 10
NVIDIA = "nvidia"
FFMPEG = "ffmpeg"
SCREENCAPTUREKIT = "screencapturekit"


def on_mac() -> bool:
    return sys.platform == "darwin"


def on_linux() -> bool:
    return sys.platform.startswith("linux")


def recorders() -> tuple[str, ...]:
    """The recorders that work on this system; the first one is the default."""
    if on_mac():
        return (SCREENCAPTUREKIT,)
    return (FFMPEG,) if on_linux() else (NVIDIA, FFMPEG)


def with_hotkey() -> bool:
    """Whether this system has a recorder that recslot starts with a hotkey."""
    return NVIDIA in recorders()


def default_recorder() -> str:
    return recorders()[0]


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
class RecorderConfig:
    """The ``[recorder]`` table: which recorder, and what recording without NVIDIA App does."""

    name: str = field(default_factory=default_recorder)
    folder: Path | None = None  # where recslot saves what it records itself
    sound: bool = True
    mute: bool = False  # the speakers of a Mac while it records

    @property
    def save_folder(self) -> Path:
        return self.folder or videos_folder() / "recslot"


def videos_folder() -> Path:
    """The folder for videos of the user. On Linux it has a name in the user's language."""
    if on_linux():
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        try:
            text = (base / "user-dirs.dirs").read_text("utf-8")
        except (OSError, UnicodeError):
            text = ""
        named = re.search(r'^XDG_VIDEOS_DIR="(\$HOME)?(/[^"]*)"', text, re.MULTILINE)
        if named:
            folder = Path(f"{Path.home()}{named[2]}" if named[1] else named[2])
            if folder != Path.home():  # the home folder means that there is none
                return folder
    return Path.home() / ("Movies" if on_mac() else "Videos")


@dataclass(frozen=True)
class DetectConfig:
    """The ``[detect]`` table: which growing videos the recording check counts.

    None means "not set", which gives the NVIDIA App defaults; an empty pattern or
    an empty list turns that part of the check off (for other recorders).
    """

    name_pattern: str | None = None
    processes: tuple[str, ...] | None = None

    def recorder(self) -> Recorder:
        pattern = NVIDIA_NAME_PATTERN if self.name_pattern is None else self.name_pattern
        processes = NVIDIA_PROCESSES if self.processes is None else self.processes
        return Recorder(
            re.compile(pattern) if pattern else None,
            frozenset(name.lower() for name in processes),
        )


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
    detect: DetectConfig = field(default_factory=DetectConfig)
    recorder: RecorderConfig = field(default_factory=RecorderConfig)
    language: str | None = None
    bot: BotConfig = field(default_factory=BotConfig)


def default_config_path() -> Path:
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home() / ".config"
    return base / "recslot" / "config.toml"


def load_config(path: Path | None = None) -> Config:
    if path is not None and not path.is_file():
        # A file named on purpose must exist; silently using defaults hides mistakes.
        raise ConfigError(t("error.config.not_found", path=path))
    path = path or default_config_path()
    if not path.is_file():
        return Config()
    try:
        with path.open("rb") as file:
            data = tomllib.load(file)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(t("error.config.unreadable", path=path, error=exc)) from exc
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
        "detect",
        "recorder",
        "language",
        "discord_bot",
    }
    unknown = sorted(set(data) - known)
    if unknown:
        raise ConfigError(t("error.config.unknown_keys", source=source, keys=", ".join(unknown)))

    def string_value(key: str) -> str | None:
        value = data.get(key)
        if value is not None and not isinstance(value, str):
            raise ConfigError(t("error.config.not_string", source=source, key=key))
        return value

    lead = data.get("lead")
    # bool is a subclass of int, so it must be excluded explicitly.
    if lead is not None and (not isinstance(lead, int) or isinstance(lead, bool) or lead < 0):
        raise ConfigError(t("error.config.lead", source=source))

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
        watch_dir=Path(expand(watch_dir)) if watch_dir else None,
        lead=lead,
        margin=_parse_margin(data.get("margin"), source),
        discord=_parse_notify(data.get("notify"), source),
        crop=_parse_crop(data.get("crop"), source),
        resize=_parse_resize(data.get("resize"), data.get("crop"), source),
        detect=_parse_detect(data.get("detect"), source),
        recorder=_parse_recorder(data.get("recorder"), source),
        language=language,
        bot=_parse_bot(data.get("discord_bot"), source),
    )


def _parse_crop(value: object, source: str) -> CropConfig:
    if value is None:
        return CropConfig()
    if not isinstance(value, dict):
        raise ConfigError(t("error.config.not_table", source=source, table="[crop]"))
    # "width" was the resize width before [resize] existed; _parse_resize reads it.
    unknown = sorted(set(value) - {"width", "presets"})
    if unknown:
        raise ConfigError(
            t(
                "error.config.unknown_keys_in",
                source=source,
                table="[crop]",
                keys=", ".join(unknown),
            )
        )
    table = value.get("presets", {})
    if not isinstance(table, dict):
        raise ConfigError(t("error.config.not_table", source=source, table="[crop.presets]"))
    presets: dict[str, CropRect] = {}
    for name, text in table.items():
        try:
            check_preset_name(name)
        except CropError as exc:
            raise ConfigError(f"{source}: [crop.presets] {exc}") from None
        if not isinstance(text, str):
            raise ConfigError(t("error.config.preset_not_string", source=source, name=name))
        try:
            presets[name] = parse_crop(text)
        except CropError as exc:
            raise ConfigError(f"{source}: [crop.presets] {name}: {exc}") from None
    return CropConfig(presets=presets)


def _parse_detect(value: object, source: str) -> DetectConfig:
    if value is None:
        return DetectConfig()
    if not isinstance(value, dict):
        raise ConfigError(t("error.config.not_table", source=source, table="[detect]"))
    unknown = sorted(set(value) - {"name_pattern", "processes"})
    if unknown:
        raise ConfigError(
            t(
                "error.config.unknown_keys_in",
                source=source,
                table="[detect]",
                keys=", ".join(unknown),
            )
        )
    pattern = value.get("name_pattern")
    if pattern is not None:
        if not isinstance(pattern, str):
            raise ConfigError(
                t("error.config.not_string", source=source, key="[detect] name_pattern")
            )
        try:
            re.compile(pattern)
        except re.error as exc:
            raise ConfigError(t("error.config.detect_pattern", source=source, error=exc)) from None
    processes = value.get("processes")
    if processes is not None and (
        not isinstance(processes, list)
        or not all(isinstance(name, str) and name.strip() for name in processes)
    ):
        raise ConfigError(t("error.config.detect_processes", source=source))
    return DetectConfig(
        name_pattern=pattern,
        processes=None if processes is None else tuple(name.strip() for name in processes),
    )


def _parse_recorder(value: object, source: str) -> RecorderConfig:
    if value is None:
        return RecorderConfig()
    table = "[recorder]"
    if not isinstance(value, dict):
        raise ConfigError(t("error.config.not_table", source=source, table=table))
    unknown = sorted(set(value) - {"name", "folder", "sound", "mute"})
    if unknown:
        raise ConfigError(
            t("error.config.unknown_keys_in", source=source, table=table, keys=", ".join(unknown))
        )
    name = value.get("name", default_recorder())
    if name not in recorders():
        choices = ", ".join(recorders())
        raise ConfigError(t("error.config.recorder_name", source=source, choices=choices))
    folder = value.get("folder")
    if folder is not None and not isinstance(folder, str):
        raise ConfigError(t("error.config.not_string", source=source, key=f"{table} folder"))
    sound = value.get("sound", True)
    if not isinstance(sound, bool):
        raise ConfigError(t("error.config.recorder_sound", source=source))
    mute = value.get("mute", False)
    if not isinstance(mute, bool):
        raise ConfigError(t("error.config.recorder_mute", source=source))
    return RecorderConfig(name, Path(expand(folder)) if folder else None, sound, mute)


def _parse_resize(value: object, crop: object, source: str) -> ResizeConfig:
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ConfigError(t("error.config.not_table", source=source, table="[resize]"))
    unknown = sorted(set(value) - {"width"})
    if unknown:
        raise ConfigError(
            t(
                "error.config.unknown_keys_in",
                source=source,
                table="[resize]",
                keys=", ".join(unknown),
            )
        )
    table = "[resize]"
    width = value.get("width")
    if width is None and isinstance(crop, dict) and "width" in crop:
        table, width = "[crop]", crop["width"]  # the old place, still read
    if width is not None and (not isinstance(width, int) or isinstance(width, bool) or width < 2):
        raise ConfigError(t("error.config.resize_width", source=source, table=table))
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
    raise ConfigError(t("error.config.margin", source=source))


def _parse_bot(value: object, source: str) -> BotConfig:
    if value is None:
        return BotConfig()
    table = "[discord_bot]"
    if not isinstance(value, dict):
        raise ConfigError(t("error.config.not_table", source=source, table=table))
    where = f"{source}: {table}"
    unknown = sorted(set(value) - {"token", "user_id"})
    if unknown:
        raise ConfigError(t("error.config.unknown_keys", source=where, keys=", ".join(unknown)))
    texts: dict[str, str | None] = {}
    for key, check in (("token", check_bot_token), ("user_id", check_user_id)):
        item = value.get(key)
        if key == "user_id" and isinstance(item, int) and not isinstance(item, bool):
            item = str(item)  # an ID written without quotation marks
        if item is not None and not isinstance(item, str):
            raise ConfigError(t("error.config.not_string", source=where, key=key))
        texts[key] = item.strip() or None if item else None
        if text := texts[key]:
            try:
                check(text)
            except ValueError as exc:
                raise ConfigError(f"{where}: {key}: {exc}") from None
    return BotConfig(texts["token"], texts["user_id"])


def _parse_notify(value: object, source: str) -> DiscordConfig | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ConfigError(t("error.config.not_table", source=source, table="[notify]"))
    unknown = sorted(set(value) - {"discord"})
    if unknown:
        raise ConfigError(
            t(
                "error.config.unknown_keys_in",
                source=source,
                table="[notify]",
                keys=", ".join(unknown),
            )
        )
    table = value.get("discord")
    if table is None:
        return None
    if not isinstance(table, dict):
        raise ConfigError(t("error.config.not_table", source=source, table="[notify.discord]"))
    where = f"{source}: [notify.discord]"
    unknown = sorted(set(table) - {"webhook_url", "username", "events", "mention"})
    if unknown:
        raise ConfigError(t("error.config.unknown_keys", source=where, keys=", ".join(unknown)))

    def text(key: str, default: str) -> str:
        item = table.get(key, default)
        if not isinstance(item, str):
            raise ConfigError(t("error.config.not_string", source=where, key=key))
        return item.strip()

    url = text("webhook_url", "") or None
    if url is not None:
        try:
            validate_webhook_url(url)
        except ValueError as exc:
            raise ConfigError(f"{where}: webhook_url: {exc}") from None
    events = table.get("events", ["start", "complete"])
    if not isinstance(events, list) or not all(isinstance(e, str) for e in events):
        raise ConfigError(t("error.config.events_not_list", source=where))
    bad = sorted(set(events) - set(EVENT_KINDS))
    if bad:
        raise ConfigError(
            t(
                "error.config.unknown_events",
                source=where,
                events=", ".join(bad),
                choices=", ".join(EVENT_KINDS),
            )
        )
    return DiscordConfig(
        webhook_url=url,
        username=text("username", DEFAULT_USERNAME) or DEFAULT_USERNAME,
        events=frozenset(events),
        mention=text("mention", ""),
    )
