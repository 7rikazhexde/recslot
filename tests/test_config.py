"""Reading config.toml, and which hotkeys apply when the command line and the file both give one."""

from datetime import timedelta
from pathlib import Path

import pytest

from recslot.cli import resolve_hotkeys
from recslot.config import Config, ConfigError, load_config, parse_config
from recslot.detect import NVIDIA_RECORDER


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_missing_default_file_gives_defaults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks: load_config with no path when %APPDATA% has no config.toml.
    Expected: the default Config.
    """
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert load_config(None) == Config()


@pytest.mark.lang("en")  # the message is checked in English
def test_missing_explicit_file_is_an_error(tmp_path: Path) -> None:
    """Checks: load_config with a path that does not exist.
    Expected: ConfigError "config file not found".
    Notes: checked in English.
    """
    with pytest.raises(ConfigError, match="config file not found"):
        load_config(tmp_path / "none.toml")


def test_all_keys(tmp_path: Path) -> None:
    """Checks: a file with every top-level key.
    Expected: each value is read with its type (path, integer, timedelta).
    """
    path = write(
        tmp_path,
        'hotkey = "ctrl+f9"\nstop_hotkey = "ctrl+f10"\n'
        'watch_dir = "C:\\\\Users\\\\me\\\\Videos"\nlead = 5\nmargin = "1s"\n',
    )
    assert load_config(path) == Config(
        hotkey="ctrl+f9",
        stop_hotkey="ctrl+f10",
        watch_dir=Path("C:\\Users\\me\\Videos"),
        lead=5,
        margin=timedelta(seconds=1),
    )


@pytest.mark.parametrize(
    "text",
    [
        "hotkey = 1",
        'lead = "10"',
        "lead = -1",
        "lead = true",
        'unknown = "x"',
        "not toml =",
        'margin = "abc"',
        "margin = -1",
        "margin = true",
    ],
)
def test_invalid(tmp_path: Path, text: str) -> None:
    """Checks: wrong types, a negative lead, a boolean, an unknown key, broken TOML and bad margins.
    Expected: ConfigError for each.
    """
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, text))


class TestHotkeyPrecedence:
    def test_defaults(self) -> None:
        """Checks: no hotkey anywhere.
        Expected: alt+f9 for start and stop.
        """
        start, stop = resolve_hotkeys(None, None, Config())
        assert (start.text, stop.text) == ("alt+f9", "alt+f9")

    def test_config(self) -> None:
        """Checks: hotkey in the file only.
        Expected: it is used for start and stop.
        """
        start, stop = resolve_hotkeys(None, None, Config(hotkey="ctrl+f9"))
        assert (start.text, stop.text) == ("ctrl+f9", "ctrl+f9")

    def test_config_stop_hotkey(self) -> None:
        """Checks: hotkey and stop_hotkey in the file.
        Expected: each is used for its own action.
        """
        config = Config(hotkey="ctrl+f9", stop_hotkey="ctrl+f10")
        start, stop = resolve_hotkeys(None, None, config)
        assert (start.text, stop.text) == ("ctrl+f9", "ctrl+f10")

    def test_cli_overrides_config(self) -> None:
        """Checks: --hotkey on the command line with both keys in the file.
        Expected: the command line key is used for start and stop.
        Notes: a stop_hotkey from the file does not mix with a hotkey from the command line.
        """
        config = Config(hotkey="ctrl+f9", stop_hotkey="ctrl+f10")
        start, stop = resolve_hotkeys("shift+f1", None, config)
        assert (start.text, stop.text) == ("shift+f1", "shift+f1")

    def test_cli_stop_hotkey(self) -> None:
        """Checks: --stop-hotkey on the command line with hotkey in the file.
        Expected: the file's key starts; the command line key stops.
        """
        start, stop = resolve_hotkeys(None, "alt+f10", Config(hotkey="ctrl+f9"))
        assert (start.text, stop.text) == ("ctrl+f9", "alt+f10")


def test_margin_as_seconds(tmp_path: Path) -> None:
    """Checks: margin given as a number and as a number in a string.
    Expected: both are read as seconds.
    """
    assert load_config(write(tmp_path, "margin = 1.5")).margin == timedelta(seconds=1.5)
    assert load_config(write(tmp_path, 'margin = "2"')).margin == timedelta(seconds=2)


def test_detect_defaults_to_nvidia_app() -> None:
    """Checks: a config with no [detect] table.
    Expected: the NVIDIA App recorder.
    """
    recorder = parse_config({}).detect.recorder()
    assert recorder == NVIDIA_RECORDER


def test_detect_can_be_set_for_another_recorder() -> None:
    """Checks: [detect] with an empty name pattern and OBS's process.
    Expected: no name pattern, and the process name in lower case.
    """
    config = parse_config({"detect": {"name_pattern": "", "processes": ["OBS64.exe"]}})
    recorder = config.detect.recorder()
    assert recorder.name_pattern is None
    assert recorder.processes == frozenset({"obs64.exe"})


def test_detect_empty_processes_turns_the_lookup_off() -> None:
    """Checks: [detect] processes = [].
    Expected: no process is looked for; the name pattern stays.
    """
    recorder = parse_config({"detect": {"processes": []}}).detect.recorder()
    assert recorder.processes == frozenset()
    assert recorder.name_pattern is not None


@pytest.mark.parametrize(
    "table",
    [
        {"name_pattern": "("},
        {"name_pattern": 3},
        {"processes": "nvcontainer.exe"},
        {"processes": [""]},
        {"process": ["x.exe"]},
    ],
)
def test_detect_rejects_bad_values(table: dict[str, object]) -> None:
    """Checks: a broken regular expression, a number, a string for the list, an empty name and a
        misspelled key in [detect].
    Expected: ConfigError that names [detect].
    """
    with pytest.raises(ConfigError, match=r"\[detect\]"):
        parse_config({"detect": table})
