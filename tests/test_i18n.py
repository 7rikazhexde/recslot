import re
import string
from pathlib import Path

import pytest

from recslot import i18n
from recslot.cli import main
from recslot.config import ConfigError, parse_config
from recslot.crop import CropPlan, CropRect, preset_label
from recslot.i18n import (
    LANGUAGES,
    LanguageError,
    catalog,
    check_language,
    choose_language,
    peek_language,
    set_language,
    t,
)
from recslot.settings import SettingsForm, apply_form, form_from_raw

SRC = Path(__file__).resolve().parents[1] / "src" / "recslot"
# t("key") and t(f"prefix.{name}") in the sources.
_KEY = re.compile(r'\bt\(\s*(f?)"([a-z0-9_.{}]+)"')


def _fields(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_catalogs_have_the_same_keys() -> None:
    assert set(catalog("ja")) == set(catalog("en"))


@pytest.mark.parametrize("key", sorted(catalog("en")))
def test_catalogs_have_the_same_placeholders(key: str) -> None:
    assert _fields(catalog("ja")[key]) == _fields(catalog("en")[key])


def test_every_key_in_the_sources_exists() -> None:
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
    set_language("ja")
    assert t("notify.crop.done", action="クロップ") == "クロップが完了しました"
    set_language("en")
    assert t("notify.crop.done", action="Crop") == "Crop completed"


def test_unknown_key_is_shown_as_it_is() -> None:
    assert t("no.such.key") == "no.such.key"


def test_missing_translation_falls_back_to_english(monkeypatch: pytest.MonkeyPatch) -> None:
    ja = dict(catalog("ja"))
    del ja["gui.button.save"]
    monkeypatch.setattr(i18n, "catalog", lambda lang: ja if lang == "ja" else catalog("en"))
    set_language("ja")
    assert t("gui.button.save") == "Save"


def test_language_priority() -> None:
    env = {"RECSLOT_LANG": "ja"}
    assert choose_language("en", env, "ja", system="ja") == "en"
    assert choose_language(None, env, "en", system="en") == "ja"
    assert choose_language(None, {}, "en", system="ja") == "en"
    assert choose_language(None, {"RECSLOT_LANG": " "}, None, system="ja") == "ja"


def test_bad_language_is_reported() -> None:
    with pytest.raises(LanguageError, match="RECSLOT_LANG must be one of ja, en"):
        choose_language(None, {"RECSLOT_LANG": "fr"}, None, system="en")
    assert check_language(" JA ") == "ja"
    assert set(LANGUAGES) == {"ja", "en"}


def test_peek_language() -> None:
    assert peek_language(["--lang", "en", "status"]) == "en"
    assert peek_language(["--lang=ja", "status"]) == "ja"
    assert peek_language(["status"]) is None


def test_config_language() -> None:
    assert parse_config({"language": "en"}).language == "en"
    assert parse_config({}).language is None
    with pytest.raises(ConfigError, match="language must be one of ja, en"):
        parse_config({"language": "fr"})


def test_settings_form_keeps_the_language() -> None:
    raw: dict[str, object] = {"language": "en"}
    form = form_from_raw(raw)
    assert form.language == "en"
    assert apply_form(raw, SettingsForm(language="ja"))["language"] == "ja"
    assert "language" not in apply_form(raw, SettingsForm(language=""))


def test_crop_words_follow_the_language() -> None:
    plan = CropPlan("ip", CropRect(912, 509, 44, 314), 640)
    set_language("en")
    assert (plan.action, preset_label("auto")) == ("Crop and resize", "Auto detect")
    set_language("ja")
    assert (plan.action, preset_label("auto")) == ("クロップとリサイズ", "自動解析")


@pytest.mark.lang("en")
def test_cli_lang_option_wins(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = tmp_path / "config.toml"
    config.write_text('language = "en"\n', encoding="utf-8")
    # resize without a width fails before touching anything.
    assert main(["--config", str(config), "--lang", "ja", "resize", str(tmp_path)]) == 1
    assert "エラー: 幅を -w で指定してください" in capsys.readouterr().err


@pytest.mark.lang("en")
def test_cli_bad_environment_language(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RECSLOT_LANG", "fr")
    config = tmp_path / "config.toml"
    config.write_text("", encoding="utf-8")
    assert main(["--config", str(config), "resize", str(tmp_path)]) == 1
    assert "RECSLOT_LANG must be one of ja, en" in capsys.readouterr().err


def test_value_check_errors_follow_the_language() -> None:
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
    from recslot.schedule import ScheduleError, parse_duration

    with pytest.raises(ScheduleError, match="expected forms like 90m"):
        parse_duration("soon")
