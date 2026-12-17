"""Draw the README banner (dark and light) and save it under docs/assets/img/.

The icon on the left is the app icon, drawn at full size by make_icon.py (the
same drawing as src/recslot/gui/assets/recslot.png). As on the documentation
site it stands on its own: no tile behind it, only a soft shadow of its shape.
The text uses fonts that come with Windows.

Run: uv run --with pillow python scripts/make_banner.py
"""

from dataclasses import dataclass
from pathlib import Path

from make_icon import draw as draw_icon  # scripts/ is on sys.path when run as a script
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # pyright: ignore[reportMissingImports]

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "assets" / "img"
FONTS = Path("C:/Windows/Fonts")

WIDTH, HEIGHT = 1280, 640
SUPERSAMPLE = 2

EYEBROW = "WINDOWS CLI & GUI"
TITLE = "recslot"
# Each line is a list of (text, is_code) pieces.
SUBTITLE = [
    [("Start and stop your screen recorder at the times you set,", False)],
    [("then crop and resize each recording on the GPU.", False)],
]


@dataclass(frozen=True)
class Theme:
    name: str
    background_left: tuple[int, int, int]
    background_right: tuple[int, int, int]
    shadow: tuple[int, int, int, int]
    accent: tuple[int, int, int]
    title: tuple[int, int, int]
    text: tuple[int, int, int]
    code_background: tuple[int, int, int]
    code_text: tuple[int, int, int]


DARK = Theme(
    "dark",
    background_left=(13, 15, 24),
    background_right=(24, 28, 56),  # toward the GUI's indigo
    shadow=(0, 0, 0, 150),
    accent=(229, 57, 53),  # the record dot of the icon
    title=(240, 242, 248),
    text=(168, 174, 190),
    code_background=(38, 42, 58),
    code_text=(214, 218, 230),
)
LIGHT = Theme(
    "light",
    background_left=(250, 250, 253),
    background_right=(228, 232, 250),
    shadow=(40, 53, 147, 60),
    accent=(211, 47, 47),
    title=(22, 26, 40),
    text=(84, 90, 110),
    code_background=(232, 235, 245),
    code_text=(40, 53, 147),
)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size * SUPERSAMPLE)


def gradient(theme: Theme, size: tuple[int, int]) -> Image.Image:
    width, height = size
    row = Image.new("RGB", (width, 1))
    left, right = theme.background_left, theme.background_right
    for x in range(width):
        f = x / (width - 1)
        row.putpixel(
            (x, 0), tuple(round(a + (b - a) * f) for a, b in zip(left, right, strict=True))
        )
    return row.resize((width, height))


def draw(theme: Theme) -> Image.Image:
    s = SUPERSAMPLE
    size = (WIDTH * s, HEIGHT * s)
    image = gradient(theme, size).convert("RGBA")

    # The app icon with a soft shadow of its own shape.
    icon_size = 290 * s
    icon = draw_icon(icon_size)
    left, top = 140 * s, 175 * s
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    silhouette = Image.new("RGBA", icon.size, theme.shadow)
    silhouette.putalpha(icon.getchannel("A").point(lambda a: a * theme.shadow[3] // 255))
    shadow.alpha_composite(silhouette, (left, top + 14 * s))
    image = Image.alpha_composite(image, shadow.filter(ImageFilter.GaussianBlur(22 * s)))
    image.alpha_composite(icon, (left, top))

    # Text column.
    d = ImageDraw.Draw(image)
    x = 500 * s
    eyebrow_font = font("consolab.ttf", 17)
    d.ellipse((x, 221 * s, x + 10 * s, 231 * s), fill=theme.accent)
    cursor = x + 22 * s
    for char in EYEBROW:  # drawn one by one for a little letter spacing
        d.text((cursor, 216 * s), char, font=eyebrow_font, fill=theme.accent)
        cursor += d.textlength(char, font=eyebrow_font) + 3 * s

    d.text((x - 4 * s, 244 * s), TITLE, font=font("segoeuib.ttf", 88), fill=theme.title)

    text_font = font("segoeui.ttf", 25)
    code_font = font("consola.ttf", 22)
    y = 372 * s
    for line in SUBTITLE:
        cursor = x
        for piece, is_code in line:
            if is_code:
                box = d.textbbox((0, 0), piece, font=code_font)
                w = box[2] - box[0]
                pad = 9 * s
                d.rounded_rectangle(
                    (cursor, y + 4 * s, cursor + w + 2 * pad, y + 36 * s),
                    radius=7 * s,
                    fill=theme.code_background,
                )
                d.text((cursor + pad, y + 7 * s), piece, font=code_font, fill=theme.code_text)
                cursor += w + 2 * pad
            else:
                d.text((cursor, y), piece, font=text_font, fill=theme.text)
                cursor += d.textlength(piece, font=text_font)
        y += 42 * s

    return image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS).convert("RGB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for theme in (DARK, LIGHT):
        path = OUT / f"banner-{theme.name}.png"
        draw(theme).save(path, optimize=True)
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
