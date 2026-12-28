#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bakes the letters the dashboard draws into core/font_data.c: for each size a table of glyphs and their coverage, one
byte a point. The typeface is Inter (SIL Open Font License 1.1, see THIRD-PARTY.md): the pictures of its letters go
into the program, the font file does not.

    python3 tools/make-font.py [folder with Inter's .otf files]        needs: pip install pillow
    python3 tools/make-font.py sport <folder>      core/font_sport.c, from Noto Serif Display, Noto Serif JP and Barlow
                                                   Condensed (all three OFL 1.1, from github.com/google/fonts)"""
import os
import sys

from PIL import Image, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPORT = sys.argv[1:2] == ["sport"]
FOLDER = sys.argv[-1] if len(sys.argv) > 1 else "/usr/share/fonts/opentype/inter"
ASCII = [chr(c) for c in range(32, 127)]
LATIN1 = [chr(c) for c in range(160, 256)]
LATIN_A = [chr(c) for c in range(256, 384)]
MARKS = list("–—‘’“”…•→←↑↓")
# name, file, size in points of the screen, letters
FONTS = (
    ("FONT_S", "Inter-Medium.otf", 17, ASCII + LATIN1 + LATIN_A + MARKS),
    ("FONT_M", "Inter-SemiBold.otf", 24, ASCII + LATIN1 + LATIN_A + MARKS),
    ("FONT_L", "Inter-SemiBold.otf", 38, ASCII + LATIN1 + MARKS),
    ("FONT_XL", "InterDisplay-SemiBold.otf", 68, list("0123456789 .,:-–°%")),
)
CAPS = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 :-./?")
SERIF, KANJI, SANS = "notoserifdisplay/NotoSerifDisplay.ttf", "notoserifjp/NotoSerifJP.ttf", "barlowcondensed/BarlowCondensed-SemiBold.ttf"
# the same, then the axes of a typeface that has some (weight, width; in the order of the file), and how wide the letters are made
SPORT_FONTS = (
    ("SPORT_SANS", SANS, 23, ASCII + ["°"], None, 1),
    ("SPORT_SANS_M", SANS, 31, CAPS + ["°"], None, 1),
    ("SPORT_SERIF", SERIF, 38, CAPS, {"Weight": 900, "Width": 62.5}, .96),
    ("SPORT_SERIF_M", SERIF, 52, list("0123456789:"), {"Weight": 900, "Width": 62.5}, 1),
    ("SPORT_GEAR", SERIF, 176, list("12345678PRND-"), {"Weight": 900, "Width": 75}, 1),
    ("SPORT_KANJI", KANJI, 32, list("変速警告航続可能距離活動時間"), {"Weight": 900}, .86),
    ("SPORT_KANJI_M", KANJI, 46, list("正常警告不明"), {"Weight": 900}, .9),
    ("SPORT_KANJI_L", KANJI, 92, list("起動"), {"Weight": 900}, .86),
)
if SPORT:
    FONTS = SPORT_FONTS


def main():
    out = ["/* SPDX-License-Identifier: MIT",
           " * Written by tools/make-font.py: do not change it by hand. The letters are %s (SIL Open Font License 1.1). */"
           % ("Noto Serif Display's, Noto Serif JP's and Barlow Condensed's" if SPORT else "Inter's"),
           '#include "canvas.h"', ""]
    for name, file, size, letters, *more in FONTS:
        font = ImageFont.truetype(os.path.join(FOLDER, file), size)
        axes, wide = more or (None, 1)
        if axes:
            names = [a["name"].decode() if isinstance(a["name"], bytes) else a["name"] for a in font.get_variation_axes()]
            font.set_variation_by_axes([axes[n] for n in names])
        ascent, descent = font.getmetrics()
        bits, glyphs = bytearray(), []
        for ch in sorted(set(letters)):
            left, top, right, bottom = font.getbbox(ch, anchor="ls")
            advance = int(round(font.getlength(ch)))
            w, h = max(0, right - left), max(0, bottom - top)
            at = len(bits)
            if w and h:
                mask = font.getmask(ch, mode="L")
                mw, mh = mask.size
                if (mw, mh) != (w, h):
                    w, h = mw, mh
                if wide != 1:
                    im = Image.frombytes("L", (w, h), bytes(mask)).resize((max(1, round(w * wide)), h), Image.LANCZOS)
                    mask, w, left, advance = im.tobytes(), im.width, round(left * wide), round(advance * wide)
                bits += bytes(mask)
            if not (w < 256 and h < 256 and -128 <= left < 128 and -128 <= top < 128 and advance < 256):
                sys.exit("%s %r does not fit the table" % (name, ch))
            glyphs.append((ord(ch), w, h, left, top, advance, at))
        digit = max([g[5] for g in glyphs if 48 <= g[0] <= 57] or [0])
        out.append("static const u8 %s_BITS[%d] = {" % (name, max(1, len(bits))))
        for i in range(0, len(bits), 32):
            out.append("  " + ",".join(str(b) for b in bits[i:i + 32]) + ",")
        out.append("};")
        out.append("static const cv_glyph %s_GLYPHS[%d] = {" % (name, len(glyphs)))
        for g in glyphs:
            out.append("  {%d,%d,%d,%d,%d,%d,%d}," % g)
        out.append("};")
        out.append("const cv_font %s = { %s_GLYPHS, %d, %s_BITS, %d, %d, %d, %d };" % (name, name, len(glyphs), name, size, ascent, descent, digit))
        out.append("")
        print("%s: %s at %d, %d glyphs, %d bytes" % (name, file, size, len(glyphs), len(bits)))
    with open(os.path.join(HERE, "core", "font_sport.c" if SPORT else "font_data.c"), "w") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    main()
