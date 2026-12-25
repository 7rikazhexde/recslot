"""Japanese and English messages: the catalogs, how the language is chosen, and messages that follow
it.
"""

import re
import string
from pathlib import Path

import pytest

from recslot import i18n
from recslot.cli import main
from recslot.config import ConfigError, parse_config
from recslot.crop import CropPlan, CropRect, preset_label
from recslot.gui import main as gui_main
from recslot.i18n import (
    LANGUAGES,
    LanguageError,
    catalog,
    check_language,
    choose_language,
    peek_language,
    set_language,
    system_language,
    t,
)
from recslot.settings import SettingsForm, apply_form, form_from_raw

SRC = Path(__file__).resolve().parents[1] / "src" / "recslot"
# t("key") and t(f"prefix.{name}") in the sources.
_KEY = re.compile(r'\bt\(\s*(f?)"([a-z0-9_.{}]+)"')


def _fields(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_catalogs_have_the_same_keys() -> None:
    """Checks: the keys of the Japanese and English catalogs.
    Expected: they are the same.
    """
    assert set(catalog("ja")) == set(catalog("en"))


@pytest.mark.parametrize("key", sorted(catalog("en")))
def test_catalogs_have_the_same_placeholders(key: str) -> None:
    """Checks: each message key in both languages.
    Expected: the same {placeholders} in both.
    """
    assert _fields(catalog("ja")[key]) == _fields(catalog("en")[key])


@pytest.mark.parametrize("system", ["mac.", "linux."])
def test_words_for_a_system_replace_a_message(system: str) -> None:
    """Checks: every key under "mac." and "linux.".
    Expected: the message it replaces exists, with the same {placeholders}.
    """
    texts = catalog("en")
    for key in (key for key in texts if key.startswith(system)):
        assert _fields(texts[key]) == _fields(texts[key.removeprefix(system)])


def test_a_mac_uses_its_own_words(mac: None) -> None:
    """Checks: on a Mac, a message with words of its own, in both languages, and one without.
    Expected: its own words; the common message.
    """
    set_language("en")
    assert t("recorder.sound.display") == "sound of the Mac"
    assert t("recorder.sound.none") == "no sound"
    set_language("ja")
    assert t("recorder.sound.display") == "Mac 全体の音"


def test_every_key_in_the_sources_exists() -> None:
    """Checks: every t("key") and t(f"prefix...") in src/recslot.
    Expected: each key, or each f-string prefix, is in the catalog.
    """
    keys = catalog("en")
    missing = []
    for path in SRC.rglob("*.py"):
        for is_f, key in _KEY.findall(path.read_text(encoding="utf-8")):
            if is_f:
                prefix = key.split("{", 1)[0]
                if not any(name.startswith(prefix) for name in keys):
                    missing.append(f"{path.name}: {key}")
            elif key not in keys:
                missing.append(f"{path.name}: {key}")
    assert missing == []


def test_lookup_fills_values() -> None:
    """Checks: t() with a value, in Japanese and in English.
    Expected: the message with the value filled in, in each language.
    """
    set_language("ja")
    assert t("notify.crop.done", action="クロップ") == "クロップが完了しました"
    set_language("en")
    assert t("notify.crop.done", action="Crop") == "Crop completed"


def test_unknown_key_is_shown_as_it_is() -> None:
    """Checks: t() with a key that is not in the catalog.
    Expected: the key itself.
    """
    assert t("no.such.key") == "no.such.key"


def test_missing_translation_falls_back_to_english(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: a Japanese catalog that lacks one key.
    Expected: the English message for it.
    """
    ja = dict(catalog("ja"))
    del ja["gui.button.save"]
    monkeypatch.setattr(i18n, "catalog", lambda lang: ja if lang == "ja" else catalog("en"))
    set_language("ja")
    assert t("gui.button.save") == "Save"


def test_language_priority() -> None:
    """Checks: choose_language with the option, RECSLOT_LANG, config.toml and the system language in
        different combinations.
    Expected: the option first, then RECSLOT_LANG, then config.toml, then the system; a blank
        variable is skipped.
    """
    env = {"RECSLOT_LANG": "ja"}
    assert choose_language("en", env, "ja", system="ja") == "en"
    assert choose_language(None, env, "en", system="en") == "ja"
    assert choose_language(None, {}, "en", system="ja") == "en"
    assert choose_language(None, {"RECSLOT_LANG": " "}, None, system="ja") == "ja"


def test_bad_language_is_reported() -> None:
    """Checks: RECSLOT_LANG=fr, and check_language with spaces and capitals.
    Expected: LanguageError naming ja and en; " JA " is read as "ja".
    """
    with pytest.raises(LanguageError, match="RECSLOT_LANG must be one of ja, en"):
        choose_language(None, {"RECSLOT_LANG": "fr"}, None, system="en")
    assert check_language(" JA ") == "ja"
    assert set(LANGUAGES) == {"ja", "en"}


def test_peek_language() -> None:
    """Checks: --lang with a space, --lang= and no option on the command line.
    Expected: the language, or None.
    Notes: the language is needed before the command line is parsed, for argparse's own messages.
    """
    assert peek_language(["--lang", "en", "status"]) == "en"
    assert peek_language(["--lang=ja", "status"]) == "ja"
    assert peek_language(["status"]) is None


@pytest.mark.parametrize(
    ("languages", "expected"),
    [
        (["ja-JP", "en-JP"], "ja"),
        (["en-JP", "ja-JP"], "en"),
        (["fr-FR", "ja-JP", "en-GB"], "ja"),
        (["fr-FR"], "en"),
        ([], "ja"),
    ],
)
def test_language_of_a_mac(
    languages: list[str], expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks: preferred languages of macOS, with a Japanese locale.
    Expected: the first one that recslot has, or English; the locale only if macOS names none.
    """
    monkeypatch.setattr("recslot.i18n.sys.platform", "darwin")
    monkeypatch.setattr("recslot.i18n._mac_languages", lambda: languages)
    monkeypatch.setattr("recslot.i18n.locale.getlocale", lambda: ("ja_JP", "UTF-8"))
    assert system_language() == expected


@pytest.mark.parametrize(
    ("argv", "given", "expected"),
    [(["--lang", "en"], None, "en"), ([], None, None), (["--lang", "en"], "ja", "ja")],
)
def test_the_gui_command_takes_a_language(
    argv: list[str], given: str | None, expected: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks: recslot-gui with --lang, without it, and called with a language by recslot gui.
    Expected: the window gets the language of the command line; the one given wins.
    """
    pytest.importorskip("flet")
    opened: list[str | None] = []
    monkeypatch.setattr("recslot.gui.app.main", lambda path, language: opened.append(language))
    monkeypatch.setattr("sys.argv", ["recslot-gui", *argv])
    assert gui_main(None, given) == 0
    assert opened == [expected]


def test_config_language() -> None:
    """Checks: language in config.toml: "en", missing and "fr".
    Expected: "en", None, and ConfigError naming ja and en.
    """
    assert parse_config({"language": "en"}).language == "en"
    assert parse_config({}).language is None
    with pytest.raises(ConfigError, match="language must be one of ja, en"):
        parse_config({"language": "fr"})


def test_settings_form_keeps_the_language() -> None:
    """Checks: the settings form with a language, a changed language and an empty one.
    Expected: the language is shown, changed, and removed when empty.
    """
    raw: dict[str, object] = {"language": "en"}
    form = form_from_raw(raw)
    assert form.language == "en"
    assert apply_form(raw, SettingsForm(language="ja"))["language"] == "ja"
    assert "language" not in apply_form(raw, SettingsForm(language=""))


def test_crop_words_follow_the_language() -> None:
    """Checks: a crop plan's action and a preset label, in English and in Japanese.
    Expected: the words of each language.
    """
    plan = CropPlan("ip", CropRect(912, 509, 44, 314), 640)
    set_language("en")
    assert (plan.action, preset_label("auto")) == ("Crop and resize", "Auto detect")
    set_language("ja")
    assert (plan.action, preset_label("auto")) == ("クロップとリサイズ", "自動解析")


@pytest.mark.lang("en")
def test_cli_lang_option_wins(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Checks: --lang ja on the command line with language = "en" in config.toml.
    Expected: the error is printed in Japanese.
    """
    config = tmp_path / "config.toml"
    config.write_text('language = "en"\n', encoding="utf-8")
    # resize without a width fails before touching anything.
    assert main(["--config", str(config), "--lang", "ja", "resize", str(tmp_path)]) == 1
    assert "エラー: 幅を -w で指定してください" in capsys.readouterr().err


@pytest.mark.lang("en")
def test_cli_bad_environment_language(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks: RECSLOT_LANG=fr with the CLI.
    Expected: exit code 1 and an error naming ja and en.
    """
    monkeypatch.setenv("RECSLOT_LANG", "fr")
    config = tmp_path / "config.toml"
    config.write_text("", encoding="utf-8")
    assert main(["--config", str(config), "resize", str(tmp_path)]) == 1
    assert "RECSLOT_LANG must be one of ja, en" in capsys.readouterr().err


def test_value_check_errors_follow_the_language() -> None:
    """Checks: errors for config.toml, crop values, hotkeys and durations in Japanese.
    Expected: each error is in Japanese.
    Notes: issue 12.
    """
    # Issue #12: the errors of config.toml, times, hotkeys and crop values.
    from recslot.config import ConfigError, parse_config
    from recslot.crop import CropError, parse_crop
    from recslot.hotkey import HotkeyError, parse_hotkey
    from recslot.schedule import ScheduleError, parse_duration

    with pytest.raises(ConfigError, match="不明なキーがあります: colour"):
        parse_config({"colour": "red"}, "config.toml")
    with pytest.raises(CropError, match=r"W:H:X:Y で指定してください（指定: '1:2'）"):
        parse_crop("1:2")
    with pytest.raises(HotkeyError, match="修飾キーは ctrl"):
        parse_hotkey("alt+")
    with pytest.raises(ScheduleError, match="90m、1h30m"):
        parse_duration("soon")


@pytest.mark.lang("en")
def test_value_check_errors_in_english() -> None:
    """Checks: a duration error in English.
    Expected: the English message with the forms that are accepted.
    """
    from recslot.schedule import ScheduleError, parse_duration

    with pytest.raises(ScheduleError, match="expected forms like 90m"):
        parse_duration("soon")
