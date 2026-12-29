#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Works out the presets of the app and writes them down as fixed tables: qml/Presets.js.

    python3 tools/make-presets.py            writes qml/Presets.js
    python3 tools/make-presets.py --check    says whether the file is what this tool would write

A preset is a wish over frequency, in steps of the car's equalizer. Each band takes the value at its own frequency, on
a logarithmic scale, rounded to a whole step. It is done here and not on the unit, because the unit's JavaScript gets
Math.log wrong. The five frequencies are the ones on the equalizer page of a 2020 S60 with Harman Kardon (a photo, 28 Dec
2026). THE NINE ARE ASSUMED: nobody has seen them. To change one, change BANDS, run this, and nothing else."""
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(HERE, "qml", "Presets.js")
BANDS = {5: (100, 300, 1000, 3000, 10000),
         9: (63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)}
CURVES = (("Flat", ((20, 0), (20000, 0))),
          ("Rock", ((50, 4), (120, 3), (400, -2), (1000, -1), (3000, 2), (8000, 4), (14000, 3))),
          ("Electronic", ((45, 6), (100, 4), (350, -2), (1000, 0), (3000, 1), (10000, 4))),
          ("Hip-hop", ((45, 6), (90, 5), (250, 1), (800, -1), (3000, 2), (10000, 2))),
          ("Acoustic", ((60, 2), (150, 2), (500, 0), (2000, 1), (5000, 3), (12000, 2))),
          ("Voice", ((60, -3), (150, -1), (400, 0), (1500, 3), (3000, 4), (8000, 1), (14000, -1))),
          ("Podcast", ((60, -6), (120, -3), (300, 0), (1500, 3), (4000, 4), (10000, -2))),
          ("Night", ((50, -5), (120, -3), (500, 0), (2000, 2), (6000, 0), (12000, -3))),
          ("Highway", ((60, 5), (150, 3), (500, 1), (2000, 2), (6000, 2), (12000, 3))))


def at(curve, hz):
    """the curve at this frequency: straight between its points on a logarithmic scale, flat outside them"""
    if hz <= curve[0][0]: return curve[0][1]
    for (a, b), (c, d) in zip(curve, curve[1:]):
        if hz <= c: return b + (d - b) * math.log(hz / a) / math.log(c / a)
    return curve[-1][1]


def level(curve, hz): return max(-12, min(12, math.floor(at(curve, hz) + 0.5)))


def text():
    out = ["// SPDX-License-Identifier: MIT",
           "// Presets.js - made by tools/make-presets.py, which holds the curves and the frequencies: change them there.",
           "// For each preset the level of every band, from the lowest to the highest, for a car with 5 bands (100, 300, 1k, 3k, 10k Hz: read",
           "// off a car's own page) and one with 9 (frequencies ASSUMED).",
           ".pragma library", "", "var LIST = ["]
    for name, curve in CURVES:
        five, nine = ([level(curve, hz) for hz in BANDS[n]] for n in (5, 9))
        out.append('    { name: "%s", five: [%s], nine: [%s] }%s' % (name, ", ".join(map(str, five)), ", ".join(map(str, nine)), "" if name == CURVES[-1][0] else ","))
    return "\n".join(out + ["]", ""])


def main():
    if "--check" in sys.argv[1:]:
        with open(FILE, encoding="utf-8") as f: same = f.read() == text()
        print("qml/Presets.js is what the curves say" if same else "qml/Presets.js is not what the curves say: run tools/make-presets.py")
        return 0 if same else 1
    with open(FILE, "w", encoding="utf-8") as f: f.write(text())
    print("wrote qml/Presets.js: %d presets for %s bands" % (len(CURVES), " and ".join(map(str, sorted(BANDS)))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
