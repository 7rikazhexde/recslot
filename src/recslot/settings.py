"""Editing ``config.toml`` from the GUI.

The settings screen works on the raw TOML data so that values it does not show (the Discord
webhook URL above all) are kept exactly as they are. Every change is checked with
``parse_config`` before anything is written, and the previous file is kept as ``.bak``.
"""

import json
import os
import sys
import tomllib
from collections.abc import Iterable, Mapping, MutableMapping
from dataclasses import dataclass, field
from pathlib import Path

from recslot import credentials, keychain
from recslot.config import Config, ConfigError, parse_config
from recslot.discord_bot import ENV_BOT_TOKEN, check_bot_token, check_user_id
from recslot.i18n import t
from recslot.notify import (
    DEFAULT_EVENTS,
    ENV_WEBHOOK_URL,
    EVENT_KINDS,
    mask_webhook_url,
    validate_webhook_url,
)

HEADER = "# recslot settings (written by the recslot GUI; comments are not kept)\n"


@dataclass
class SettingsForm:
    """What the settings screen shows. Empty text means "not set" (the default applies)."""

    hotkey: str = ""
    stop_hotkey: str = ""
    watch_dir: str = ""
    lead: str = ""
    margin: str = ""
    discord_username: str = ""
    discord_events: set[str] = field(default_factory=lambda: set(DEFAULT_EVENTS))
    discord_mention: str = ""
    resize_width: str = ""
    # (name, "W:H:X:Y") pairs in the order shown; rows with both fields empty are ignored.
    crop_presets: list[tuple[str, str]] = field(default_factory=list)
    # "ja", "en", or "" for the Windows display language.
    language: str = ""
    bot_user_id: str = ""


def read_raw(path: Path) -> dict[str, object]:
    """The file's data, or an empty dict if it does not exist. Raises ConfigError."""
    if not path.is_file():
        return {}
    try:
        with path.open("rb") as file:
            return tomllib.load(file)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(t("error.config.unreadable", path=path, error=exc)) from exc


def _discord_table(raw: Mapping[str, object]) -> dict[str, object]:
    notify = raw.get("notify")
    table = notify.get("discord") if isinstance(notify, dict) else None
    return table if isinstance(table, dict) else {}


def _bot_table(raw: Mapping[str, object]) -> dict[str, object]:
    bot = raw.get("discord_bot")
    return bot if isinstance(bot, dict) else {}


def _crop_table(raw: Mapping[str, object]) -> dict[str, object]:
    crop = raw.get("crop")
    return crop if isinstance(crop, dict) else {}


def _resize_table(raw: Mapping[str, object]) -> dict[str, object]:
    resize = raw.get("resize")
    return resize if isinstance(resize, dict) else {}


def _apply_resize(raw: Mapping[str, object], form: SettingsForm) -> dict[str, object]:
    """The new ``[resize]`` table (empty if nothing is set). Raises ConfigError."""
    resize = dict(_resize_table(raw))
    width = form.resize_width.strip()
    if width:
        try:
            resize["width"] = int(width)
        except ValueError:
            raise ConfigError(t("settings.error.resize_width")) from None
    else:
        resize.pop("width", None)
    return resize


def _apply_crop(raw: Mapping[str, object], form: SettingsForm) -> dict[str, object]:
    """The new ``[crop]`` table (empty if nothing is set). Raises ConfigError."""
    crop = dict(_crop_table(raw))
    crop.pop("width", None)  # moved to [resize]
    presets: dict[str, str] = {}
    for name, rect in form.crop_presets:
        name, rect = name.strip(), rect.strip()
        if not name and not rect:
            continue
        if not name or not rect:
            raise ConfigError(t("settings.error.preset_incomplete"))
        if name in presets:
            raise ConfigError(t("settings.error.preset_duplicate", name=name))
        presets[name] = rect
    if presets:
        crop["presets"] = presets
    else:
        crop.pop("presets", None)
    return crop


def save_crop_preset(path: Path, name: str, rect: str) -> Config:
    """Add or replace one crop preset in ``path``, keeping everything else."""
    raw = read_raw(path)
    crop = dict(_crop_table(raw))
    presets = crop.get("presets")
    presets = dict(presets) if isinstance(presets, dict) else {}
    presets[name] = rect
    crop["presets"] = presets
    return save(path, {**raw, "crop": crop})


def form_from_raw(raw: Mapping[str, object]) -> SettingsForm:
    def text(value: object) -> str:
        return "" if value is None else str(value)

    discord = _discord_table(raw)
    events = discord.get("events")
    crop = _crop_table(raw)
    presets = crop.get("presets")
    width = _resize_table(raw).get("width", crop.get("width"))
    return SettingsForm(
        resize_width=text(width),
        crop_presets=[(str(k), text(v)) for k, v in presets.items()]
        if isinstance(presets, dict)
        else [],
        hotkey=text(raw.get("hotkey")),
        stop_hotkey=text(raw.get("stop_hotkey")),
        watch_dir=text(raw.get("watch_dir")),
        lead=text(raw.get("lead")),
        margin=text(raw.get("margin")),
        discord_username=text(discord.get("username")),
        discord_events=set(events) if isinstance(events, list) else set(DEFAULT_EVENTS),
        discord_mention=text(discord.get("mention")),
        language=text(raw.get("language")),
        bot_user_id=text(_bot_table(raw).get("user_id")),
    )


def apply_form(raw: Mapping[str, object], form: SettingsForm) -> dict[str, object]:
    """Return new data: ``raw`` with the form's values; empty fields remove their key."""
    data = {key: value for key, value in raw.items() if key != "notify"}

    def put(key: str, value: object) -> None:
        if value in ("", None):
            data.pop(key, None)
        else:
            data[key] = value

    put("hotkey", form.hotkey.strip())
    put("stop_hotkey", form.stop_hotkey.strip())
    put("watch_dir", form.watch_dir.strip())
    lead = form.lead.strip()
    if lead:
        try:
            put("lead", int(lead))
        except ValueError:
            raise ConfigError(t("settings.error.lead")) from None
    else:
        put("lead", None)
    put("margin", form.margin.strip())
    put("language", form.language.strip())

    discord = dict(_discord_table(raw))  # keeps webhook_url and anything else as it was
    for key, value in (
        ("username", form.discord_username.strip()),
        ("mention", form.discord_mention.strip()),
    ):
        if value:
            discord[key] = value
        else:
            discord.pop(key, None)
    events = [kind for kind in EVENT_KINDS if kind in form.discord_events]
    if discord or set(events) != DEFAULT_EVENTS:
        discord["events"] = events
    raw_notify = raw.get("notify")
    notify: dict[str, object] = dict(raw_notify) if isinstance(raw_notify, dict) else {}
    notify.pop("discord", None)
    if discord:
        notify["discord"] = discord
    if notify:
        data["notify"] = notify
    bot = dict(_bot_table(raw))  # keeps a token written there by hand
    bot.pop("user_id", None)
    if form.bot_user_id.strip():
        bot["user_id"] = form.bot_user_id.strip()
    for key, table in (
        ("crop", _apply_crop(raw, form)),
        ("resize", _apply_resize(raw, form)),
        ("discord_bot", bot),
    ):
        data.pop(key, None)
        if table:
            data[key] = table
    return data


def dump_toml(data: dict[str, object]) -> str:
    """Write the small subset of TOML that config.toml uses."""
    lines = [HEADER.rstrip("\n")]
    tables: list[tuple[str, dict[str, object]]] = []

    def walk(prefix: str, table: dict[str, object], out: list[str]) -> None:
        for key, value in table.items():
            if isinstance(value, dict):
                tables.append((f"{prefix}{key}", value))
            else:
                out.append(f"{key} = {_value(value)}")

    walk("", data, lines)
    while tables:
        name, table = tables.pop(0)
        body: list[str] = []
        before = len(tables)
        walk(f"{name}.", table, body)
        if body or len(tables) == before:
            lines += ["", f"[{name}]", *body]
    return "\n".join(lines) + "\n"


def _value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)  # a valid TOML basic string
    if isinstance(value, list):
        return "[" + ", ".join(_value(item) for item in value) + "]"
    raise ConfigError(f"cannot write {type(value).__name__} to config.toml")


def save(path: Path, data: dict[str, object]) -> Config:
    """Check ``data``, then write it to ``path`` (keeping the old file as .bak)."""
    source = t("gui.settings.title")
    config = parse_config(data, source=source)
    text = dump_toml(data)
    parse_config(tomllib.loads(text), source=source)  # what we wrote must read back the same
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        backup = path.with_name(path.name + ".bak")
        backup.write_bytes(path.read_bytes())
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)
    return config


# --------------------------- secrets: Credential Manager (Windows), keychain (macOS)


@dataclass
class UserEnvironment:
    """Where the secrets of the user are kept, by the name of their environment variable.

    Windows: the Credential Manager. Before 0.11 it was the user's environment variables
    (HKCU\\Environment), which every program gets; a value left there is still used, and
    ``left_over`` finds it. On a Mac: the keychain. Linux has no such place that recslot could
    change: there the variables of this process are read, and saving is refused with a message.
    """

    def read(self, name: str) -> str | None:
        if sys.platform == "darwin":
            return keychain.read(name)
        if sys.platform != "win32":
            return os.environ.get(name) or None
        return self.left_over(name) or credentials.read(name)

    def write(self, name: str, value: str | None) -> None:
        if sys.platform == "darwin":
            keychain.write(name, value)
            return
        if sys.platform != "win32":
            if value is None:
                return
            raise ConfigError(t("error.config.env_windows_only", name=name))
        credentials.write(name, value)  # raises unless it can be read back
        self.forget_left_over(name)

    def left_over(self, name: str) -> str | None:
        """The value of ``name`` in the user's environment variables of Windows, if any."""
        if sys.platform != "win32":
            return None
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                value, _ = winreg.QueryValueEx(key, name)
        except OSError:
            return None
        return str(value) if value else None

    def forget_left_over(self, name: str) -> None:
        """Remove ``name`` from the user's environment variables of Windows, if it is there."""
        if sys.platform != "win32":
            return
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            return
        _broadcast_environment_change()


def with_saved(names: Iterable[str], store: UserEnvironment | None = None) -> dict[str, str]:
    """The environment, with the ones of ``names`` it lacks as they are saved for the user.

    A variable that is set wins, also an empty one: it turns the saved value off.
    """
    environ = dict(os.environ)
    store = store or UserEnvironment()
    for name in names:
        if name not in environ:
            saved = store.read(name)
            if saved:
                environ[name] = saved
    return environ


def _broadcast_environment_change() -> None:
    """Tell Explorer (and so programs started later) that the environment changed."""
    import ctypes

    hwnd_broadcast, wm_settingchange, smto_abortifhung = 0xFFFF, 0x001A, 0x0002
    result = ctypes.c_size_t()
    ctypes.windll.user32.SendMessageTimeoutW(
        hwnd_broadcast,
        wm_settingchange,
        0,
        "Environment",
        smto_abortifhung,
        2000,
        ctypes.byref(result),
    )


def update_webhook_env(
    new_url: str,
    remove: bool,
    store: UserEnvironment,
    environ: MutableMapping[str, str] | None = None,
) -> str | None:
    """Save or remove the webhook URL. Returns a message for the log, or None.

    ``new_url`` empty and ``remove`` false means "leave it as it is". The URL is checked
    first, and never appears in messages or errors. It is taken out of the environment of this
    process rather than put there: the programs recslot starts would get it.
    """
    env: MutableMapping[str, str] = os.environ if environ is None else environ
    url = new_url.strip()
    if url:
        try:
            validate_webhook_url(url)
        except ValueError as exc:
            raise ConfigError(f"Webhook URL: {exc}") from None
        store.write(ENV_WEBHOOK_URL, url)
        env.pop(ENV_WEBHOOK_URL, None)
        return t("settings.env_set", name=ENV_WEBHOOK_URL, url=mask_webhook_url(url))
    if remove:
        store.write(ENV_WEBHOOK_URL, None)
        env.pop(ENV_WEBHOOK_URL, None)
        return t("settings.env_removed", name=ENV_WEBHOOK_URL)
    return None


def update_bot_token_env(
    new_token: str,
    remove: bool,
    store: UserEnvironment,
    environ: MutableMapping[str, str] | None = None,
) -> str | None:
    """Save or remove the bot token, like the webhook URL; the message never shows it.

    Raises ConfigError for something that cannot be a token.
    """
    env: MutableMapping[str, str] = os.environ if environ is None else environ
    token = new_token.strip()
    if token:
        check_new_bot_token(token)
        store.write(ENV_BOT_TOKEN, token)
        env.pop(ENV_BOT_TOKEN, None)
        return t("settings.env_set", name=ENV_BOT_TOKEN, url="****")
    if remove:
        store.write(ENV_BOT_TOKEN, None)
        env.pop(ENV_BOT_TOKEN, None)
        return t("settings.env_removed", name=ENV_BOT_TOKEN)
    return None


SECRETS = (ENV_WEBHOOK_URL, ENV_BOT_TOKEN)


def secrets_left_over(store: UserEnvironment) -> list[str]:
    """The names of the secrets still in the user's environment variables of Windows."""
    return [name for name in SECRETS if store.left_over(name)]


def settle_left_over(
    move: bool, store: UserEnvironment, environ: MutableMapping[str, str] | None = None
) -> list[str]:
    """Move the secrets left in the environment variables, or only delete them there.

    Returns messages for the log, without the secrets.
    """
    env: MutableMapping[str, str] = os.environ if environ is None else environ
    messages = []
    for name in SECRETS:
        value = store.left_over(name)
        if not value:
            continue
        if move:
            store.write(name, value)
        else:
            store.forget_left_over(name)
        env.pop(name, None)
        messages.append(t("settings.left_moved" if move else "settings.left_deleted", name=name))
    return messages


def check_new_bot_user_id(new_user_id: str) -> None:
    """Raise ConfigError unless ``new_user_id`` is empty or looks like a Discord user ID."""
    if new_user_id.strip():
        try:
            check_user_id(new_user_id.strip())
        except ValueError as exc:
            raise ConfigError(str(exc)) from None


def check_new_bot_token(new_token: str) -> None:
    """Raise ConfigError unless ``new_token`` is empty or looks like a bot token."""
    if new_token.strip():
        try:
            check_bot_token(new_token.strip())
        except ValueError as exc:
            raise ConfigError(str(exc)) from None
