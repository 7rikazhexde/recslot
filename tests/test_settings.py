"""The settings dialog's form: reading config.toml into it, writing it back, and the webhook URL
kept in the user environment. Webhook URLs here are made up.
"""

import sys
import tomllib
from datetime import timedelta
from pathlib import Path

import pytest

from recslot.config import ConfigError, load_config
from recslot.notify import ENV_WEBHOOK_URL, DiscordConfig
from recslot.settings import (
    SettingsForm,
    UserEnvironment,
    apply_form,
    dump_toml,
    form_from_raw,
    read_raw,
    save,
    secrets_left_over,
    settle_left_over,
    update_webhook_env,
)

# Made-up webhooks: not real.
URL = "https://discord.com/api/webhooks/123456789012345678/AbCdEfGhIjKlMnOpQrStUvWxYz"
OTHER = "https://discord.com/api/webhooks/987654321098765432/ZyXwVuTsRqPoNmLkJiHg"


# Taken before the fixtures replace them, so that no test reads or changes the real ones.
REAL_READ, REAL_WRITE = UserEnvironment.read, UserEnvironment.write
REAL_LEFT_OVER, REAL_FORGET = UserEnvironment.left_over, UserEnvironment.forget_left_over


class FakeEnvironment:
    def __init__(self, **values: str) -> None:
        self.values = dict(values)
        self.left: dict[str, str] = {}

    def read(self, name: str) -> str | None:
        return self.values.get(name)

    def write(self, name: str, value: str | None) -> None:
        if value is None:
            self.values.pop(name, None)
        else:
            self.values[name] = value
        self.left.pop(name, None)

    def left_over(self, name: str) -> str | None:
        return self.left.get(name)

    def forget_left_over(self, name: str) -> None:
        self.left.pop(name, None)


class TestForm:
    def test_missing_file_shows_defaults(self, tmp_path: Path) -> None:
        """Checks: the form for a config.toml that does not exist.
        Expected: an empty form with the defaults.
        """
        assert form_from_raw(read_raw(tmp_path / "none.toml")) == SettingsForm()

    def test_existing_values_are_shown(self) -> None:
        """Checks: the form for a file with hotkey, lead, margin and Discord options.
        Expected: each value appears as text in its field.
        """
        raw = {
            "hotkey": "alt+f9",
            "lead": 5,
            "margin": "2s",
            "notify": {"discord": {"events": ["warn"], "mention": "<@1>"}},
        }
        form = form_from_raw(raw)
        assert (form.hotkey, form.lead, form.margin) == ("alt+f9", "5", "2s")
        assert form.discord_events == {"warn"} and form.discord_mention == "<@1>"

    def test_empty_fields_remove_keys(self) -> None:
        """Checks: applying an empty form to a file with values.
        Expected: the keys are removed, so the defaults apply.
        """
        data = apply_form({"hotkey": "alt+f9", "lead": 5}, SettingsForm())
        assert data == {}

    def test_values_are_written_with_types(self) -> None:
        """Checks: applying a form with spaces around the hotkey, a lead, a margin and a folder.
        Expected: the hotkey trimmed, the lead as an integer, the margin and the folder as text.
        """
        form = SettingsForm(hotkey=" ctrl+f9 ", lead="3", margin="1.5", watch_dir=r"D:\rec")
        assert apply_form({}, form) == {
            "hotkey": "ctrl+f9",
            "watch_dir": r"D:\rec",
            "lead": 3,
            "margin": "1.5",
        }

    def test_bad_lead(self) -> None:
        """Checks: a lead that is not a number.
        Expected: ConfigError asking for an integer (in Japanese).
        """
        with pytest.raises(ConfigError, match="整数"):
            apply_form({}, SettingsForm(lead="ten"))

    def test_webhook_url_in_the_file_is_kept(self) -> None:
        """Checks: applying the form to a file that holds a webhook URL and a username.
        Expected: the URL stays, the username is removed, and the events are written.
        Notes: the form never shows the URL, so it must not be lost when saving.
        """
        raw = {"notify": {"discord": {"webhook_url": URL, "username": "old"}}}
        data = apply_form(raw, SettingsForm(discord_events={"start", "error"}))
        assert data == {"notify": {"discord": {"webhook_url": URL, "events": ["start", "error"]}}}

    def test_default_discord_options_add_no_table(self) -> None:
        """Checks: applying a form with the default Discord options.
        Expected: no [notify.discord] table is added.
        """
        assert apply_form({}, SettingsForm()) == {}

    def test_changed_events_add_the_table(self) -> None:
        """Checks: applying a form with all four events chosen.
        Expected: the table is written with the events in their fixed order.
        """
        data = apply_form({}, SettingsForm(discord_events={"start", "complete", "warn", "error"}))
        assert data == {"notify": {"discord": {"events": ["start", "complete", "warn", "error"]}}}


class TestSave:
    def test_round_trip(self, tmp_path: Path) -> None:
        """Checks: saving a form with a Windows path and a quoted username, then reading it back.
        Expected: load_config gives the same values, and the form read again equals the one saved.
        """
        path = tmp_path / "recslot" / "config.toml"
        form = SettingsForm(
            hotkey="alt+f9",
            watch_dir=r"C:\Users\me\Videos",
            lead="5",
            margin="2",
            discord_username='bot "quoted"',
            discord_events={"start", "warn"},
        )
        save(path, apply_form({}, form))
        config = load_config(path)
        assert config.watch_dir == Path(r"C:\Users\me\Videos")
        assert config.lead == 5 and config.margin == timedelta(seconds=2)
        assert config.discord == DiscordConfig(
            username='bot "quoted"', events=frozenset({"start", "warn"})
        )
        assert form_from_raw(read_raw(path)) == form

    def test_invalid_values_write_nothing(self, tmp_path: Path) -> None:
        """Checks: saving a form with a margin that cannot be read.
        Expected: ConfigError, and the file is unchanged.
        """
        path = tmp_path / "config.toml"
        path.write_text('hotkey = "alt+f9"\n', encoding="utf-8")
        with pytest.raises(ConfigError):
            save(path, apply_form({}, SettingsForm(margin="soon")))
        assert path.read_text(encoding="utf-8") == 'hotkey = "alt+f9"\n'

    def test_old_file_is_kept_as_backup(self, tmp_path: Path) -> None:
        """Checks: saving over a file with a comment.
        Expected: the old text is kept in config.toml.bak and the new value is in config.toml.
        """
        path = tmp_path / "config.toml"
        path.write_text('# mine\nhotkey = "alt+f9"\n', encoding="utf-8")
        save(path, apply_form({}, SettingsForm(hotkey="alt+f10")))
        assert (tmp_path / "config.toml.bak").read_text(encoding="utf-8").startswith("# mine")
        assert load_config(path).hotkey == "alt+f10"

    def test_dump_is_valid_toml(self) -> None:
        """Checks: dump_toml with a backslash, a number and a nested table.
        Expected: tomllib reads back the same data.
        """
        data = {"a": "x\\y", "n": 1, "notify": {"discord": {"events": ["start"]}}}
        assert tomllib.loads(dump_toml(data)) == data


class TestWebhookEnvironment:
    def test_leave_unchanged(self) -> None:
        """Checks: an empty URL field with "remove" off.
        Expected: nothing changes and no message is returned.
        """
        env = FakeEnvironment(**{ENV_WEBHOOK_URL: URL})
        assert update_webhook_env("", False, env, {}) is None  # type: ignore[arg-type]
        assert env.values[ENV_WEBHOOK_URL] == URL

    def test_set_and_keep_out_of_this_process(self) -> None:
        """Checks: a new URL with spaces around it.
        Expected: it is saved for the user, and the old one is taken out of the environment of this
            process, which the programs it starts get; the message shows the URL masked, without the
            ID or the URL.
        """
        env, process = FakeEnvironment(), {ENV_WEBHOOK_URL: URL}
        message = update_webhook_env(f" {OTHER} ", False, env, process)  # type: ignore[arg-type]
        assert env.values[ENV_WEBHOOK_URL] == OTHER and process == {}
        assert message is not None and "****/****" in message
        assert "9876" not in message and OTHER not in message

    def test_remove(self) -> None:
        """Checks: "remove" on.
        Expected: the variable is removed from the user environment and from this process.
        """
        env, process = FakeEnvironment(**{ENV_WEBHOOK_URL: URL}), {ENV_WEBHOOK_URL: URL}
        update_webhook_env("", True, env, process)  # type: ignore[arg-type]
        assert ENV_WEBHOOK_URL not in env.values and ENV_WEBHOOK_URL not in process

    def test_invalid_url_is_not_saved_or_shown(self) -> None:
        """Checks: a URL that is not a Discord webhook.
        Expected: ConfigError; nothing is saved and the error does not hold the URL's secret part.
        """
        env = FakeEnvironment()
        with pytest.raises(ConfigError) as info:
            update_webhook_env("https://example.com/hook/SECRET", False, env, {})  # type: ignore[arg-type]
        assert env.values == {} and "SECRET" not in str(info.value)


class TestLeftOver:
    @pytest.mark.parametrize("move", [True, False])
    def test_settle(self, move: bool) -> None:
        """Checks: the webhook URL still in the environment variables, moved or only deleted.
        Expected: it is gone from there and from this process, and saved for the user only when it
            is moved; one message, without the URL.
        """
        env, process = FakeEnvironment(), {ENV_WEBHOOK_URL: URL}
        env.left[ENV_WEBHOOK_URL] = URL
        assert secrets_left_over(env) == [ENV_WEBHOOK_URL]  # type: ignore[arg-type]
        messages = settle_left_over(move, env, process)  # type: ignore[arg-type]
        assert env.left == process == {} and len(messages) == 1 and URL not in messages[0]
        assert env.values == ({ENV_WEBHOOK_URL: URL} if move else {})

    def test_kept_when_it_cannot_be_moved(self) -> None:
        """Checks: moving a URL when saving fails.
        Expected: the error is raised, and the URL stays where it was.
        """
        env, process = FakeEnvironment(), {ENV_WEBHOOK_URL: URL}
        env.left[ENV_WEBHOOK_URL] = URL

        def fail(name: str, value: str | None) -> None:
            raise ConfigError("no")

        env.write = fail  # type: ignore[method-assign]
        with pytest.raises(ConfigError):
            settle_left_over(True, env, process)  # type: ignore[arg-type]
        assert env.left == process == {ENV_WEBHOOK_URL: URL}


def test_no_user_environment_on_other_systems(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: UserEnvironment on Linux: reading, removing and saving the webhook URL.
    Expected: the variable of this process is found, if there is one, and removing does nothing;
        saving raises a ConfigError that names the variable and Windows, without the URL.
    Notes: without this the GUI did not open there, as it needed the Windows registry.
    """
    monkeypatch.setattr(sys, "platform", "linux")
    environment = UserEnvironment()
    monkeypatch.delenv(ENV_WEBHOOK_URL, raising=False)
    assert REAL_READ(environment, ENV_WEBHOOK_URL) is None
    monkeypatch.setenv(ENV_WEBHOOK_URL, URL)
    assert REAL_READ(environment, ENV_WEBHOOK_URL) == URL
    REAL_WRITE(environment, ENV_WEBHOOK_URL, None)
    with pytest.raises(ConfigError) as info:
        REAL_WRITE(environment, ENV_WEBHOOK_URL, URL)
    assert ENV_WEBHOOK_URL in str(info.value) and "Windows" in str(info.value)
    assert URL not in str(info.value)
