"""The help fits the terminal, also in Japanese."""

import re

import pytest

from recslot.cli import main
from recslot.helptext import wrap
from recslot.windowchoice import width_of


class TestWrap:
    def test_japanese(self) -> None:
        """Checks: a Japanese text with English words and brackets, at many widths.
        Expected: no line is wider; nothing is lost; no line begins with a closing mark or ends
            with an opening one.
        """
        text = "録画後に、config.toml の設定で処理します（裏で実行。なければしません）。auto も可"
        for width in range(24, 100):
            lines = wrap(text, width)
            assert max(map(width_of, lines)) <= width
            assert "".join(lines).replace(" ", "") == text.replace(" ", "")
            assert not any(line[0] in "、。）" or line[-1] == "（" for line in lines)

    def test_english_as_before(self) -> None:
        """Checks: an English text.
        Expected: broken between words.
        """
        assert wrap("record the  main display", 12) == ["record the", "main display"]


@pytest.mark.parametrize("columns", [80, 175])
@pytest.mark.parametrize("command", ["", "run", "crop", "resize", "detect-crop", "status"])
def test_no_line_is_too_wide(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], columns: int, command: str
) -> None:
    """Checks: the Japanese help in a terminal of 80 and of 175 columns.
    Expected: each line fits; -h is explained in Japanese.
    """
    monkeypatch.setenv("COLUMNS", str(columns))
    monkeypatch.setenv("NO_COLOR", "1")
    with pytest.raises(SystemExit):
        main(["--lang", "ja", *command.split(), "--help"])
    out = capsys.readouterr().out
    assert [line for line in out.splitlines() if width_of(line) > columns] == []
    assert re.search(r"-h, --help +この説明を表示します", out)
