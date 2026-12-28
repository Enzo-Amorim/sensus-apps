#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Puts the pictures that tests/shots.py left in build/shots on one sheet: docs/screens.png.

    python3 tests/shots.py && python3 tools/sheet.py        needs: pip install pillow"""
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(HERE, "build", "shots")
SCALE, PAD, CAP, COLS = 0.5, 18, 26, 4
FULL = ["1-list", "2-copying", "3-saved", "8-stick-full", "11-one-unread", "7-no-logs"]
TILES = ["12-tile-rest", "9-tile-stick-full"]


def main():
    w, h, t = int(748 * SCALE), int(856 * SCALE), int(397 * SCALE)
    sheet = Image.new("RGB", (PAD + COLS * (w + PAD), PAD + 2 * (h + CAP + PAD)), "#1c2128")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except OSError:
        font = ImageFont.load_default()

    def put(name, x, y):
        shot = Image.open(os.path.join(SHOTS, name + ".png")).convert("RGB")
        shot = shot.resize((int(shot.width * SCALE), int(shot.height * SCALE)), Image.LANCZOS)
        sheet.paste(shot, (x, y + CAP))
        draw.text((x, y + 4), name, fill="#c9d1d9", font=font)

    for i, name in enumerate(FULL):
        put(name, PAD + (i % 3) * (w + PAD), PAD + (i // 3) * (h + CAP + PAD))
    put(TILES[0], PAD + 3 * (w + PAD), PAD)
    put(TILES[1], PAD + 3 * (w + PAD), PAD + t + CAP + PAD)
    put("5-no-stick", PAD + 3 * (w + PAD), PAD + h + CAP + PAD)
    out = os.path.join(HERE, "docs", "screens.png")
    sheet.save(out)
    print("wrote %s, %d x %d" % (out, sheet.width, sheet.height))


if __name__ == "__main__":
    main()
