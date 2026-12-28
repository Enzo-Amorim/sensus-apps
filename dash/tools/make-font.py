#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bakes the letters the dashboard draws into core/font_data.c: for each size a table of glyphs and their coverage, one
byte a point. The typeface is Inter (SIL Open Font License 1.1, see THIRD-PARTY.md): the pictures of its letters go
into the program, the font file does not.

    python3 tools/make-font.py [folder with Inter's .otf files]        needs: pip install pillow"""
import os
import sys

from PIL import ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/opentype/inter"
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


def main():
    out = ["/* SPDX-License-Identifier: MIT", " * Written by tools/make-font.py: do not change it by hand. The letters are Inter's (SIL Open Font License 1.1). */",
           '#include "canvas.h"', ""]
    for name, file, size, letters in FONTS:
        font = ImageFont.truetype(os.path.join(FOLDER, file), size)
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
                bits += bytes(mask)
            if not (w < 256 and h < 256 and -128 <= left < 128 and -128 <= top < 128 and advance < 256):
                sys.exit("%s %r does not fit the table" % (name, ch))
            glyphs.append((ord(ch), w, h, left, top, advance, at))
        digit = max(g[5] for g in glyphs if 48 <= g[0] <= 57)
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
    with open(os.path.join(HERE, "core", "font_data.c"), "w") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    main()
