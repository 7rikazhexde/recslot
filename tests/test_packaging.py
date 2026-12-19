from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize("language", ["en", "ja"])
def test_the_license_page_ends_with_the_license_itself(language: str) -> None:
    page = (ROOT / "packaging" / "windows" / f"LICENSE.{language}.txt").read_bytes()
    assert page.startswith(b"\xef\xbb\xbf")  # without the BOM, Inno Setup shows garbled text
    original = (ROOT / "LICENSE").read_text(encoding="utf-8").strip()
    assert page.decode("utf-8-sig").replace("\r\n", "\n").strip().endswith(original)
