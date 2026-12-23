"""Draw the recslot icon (a clock face with a record dot) and save it as .ico, .png and .icns.

Run: uv run --with pillow python scripts/make_icon.py
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw  # pyright: ignore[reportMissingImports]

ASSETS = Path(__file__).resolve().parents[1] / "src" / "recslot" / "gui" / "assets"
SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]
SUPERSAMPLE = 4
MAC_SIZE = 1024
MAC_BODY = 824  # icons on a Mac have a clear margin around them

BACKGROUND = (63, 81, 181)  # indigo, the GUI's theme seed color
FACE = (255, 255, 255)
HAND = (40, 53, 147)
RECORD = (229, 57, 53)


def draw(size: int) -> Image.Image:
    s = size * SUPERSAMPLE
    image = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=s * 0.22, fill=BACKGROUND)

    # Clock face, shifted up-left to leave room for the record badge.
    cx, cy = s * 0.45, s * 0.45
    radius = s * 0.31
    d.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=FACE)

    # Hands at 10:10, with a pivot dot.
    width = max(SUPERSAMPLE, round(s * (0.06 if size < 32 else 0.045)))
    for angle, length in ((-60, 0.15), (60, 0.21)):  # degrees from 12 o'clock
        rad = math.radians(angle)
        end = (cx + math.sin(rad) * s * length, cy - math.cos(rad) * s * length)
        d.line((cx, cy, *end), fill=HAND, width=width)
    pivot = width * 0.8
    d.ellipse((cx - pivot, cy - pivot, cx + pivot, cy + pivot), fill=HAND)

    # Record badge at the bottom right, outlined in the background color.
    bx, by = s * 0.74, s * 0.74
    badge = s * 0.17
    ring = badge + s * 0.05
    d.ellipse((bx - ring, by - ring, bx + ring, by + ring), fill=BACKGROUND)
    d.ellipse((bx - badge, by - badge, bx + badge, by + badge), fill=RECORD)
    return image.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    images = [draw(size) for size in SIZES]
    largest = images[-1]
    largest.save(
        ASSETS / "recslot.ico",
        sizes=[(size, size) for size in SIZES],
        append_images=images[:-1],
    )
    largest.save(ASSETS / "recslot.png")
    mac = Image.new("RGBA", (MAC_SIZE, MAC_SIZE), (0, 0, 0, 0))
    margin = (MAC_SIZE - MAC_BODY) // 2
    mac.paste(draw(MAC_BODY), (margin, margin))
    mac.save(ASSETS / "recslot.icns")
    print(f"wrote recslot.ico, recslot.png and recslot.icns to {ASSETS}")


if __name__ == "__main__":
    main()
