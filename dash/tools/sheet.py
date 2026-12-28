#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Puts the pictures on one sheet, docs/screens.png: the control panel as tests/shots.py left it in build/shots, and
six pictures for the driver display as the painter draws them on a PC (tools/dash.py). Pictures from a PC: none
of them is a photo of a car.

    make pc && python3 tests/shots.py && python3 tools/sheet.py [also-to.png]        needs: pip install pillow"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import dash as D  # noqa: E402

SHOTS = os.path.join(HERE, "build", "shots")
PAD, CAP = 20, 30
PANEL = [("1-rest", "Control panel: before Start"), ("3-drawing", "while it is shown"), ("4-done", "after Stop"), ("6-locked", "after a run that did not end")]
TILES = [("10-tile-rest", "On the home screen"), ("11-tile-drawing", "while it is shown")]


def drive(page, seconds, speed, course, news=None):
    """a page on a drive: speed and direction twice a second, as the car tells them, and the position once a second"""
    d = D.Dash()
    d.beat()
    d.command(D.CMD_PAGE, page)
    if news: d.news(**news)
    c = 300.0
    for k in range(2 * seconds):
        v, bend = speed(k // 2), course(k // 2)
        a = math.radians(c)
        d.pos[0] += v / 2 * math.cos(a) / 111195.0
        d.pos[1] += v / 2 * math.sin(a) / (111195.0 * math.cos(math.radians(d.pos[0])))
        d.clock += .5
        d.fix = d.clock
        d.beat()
        d.c.dash_motion(d.ticks, round(v * 3.6) / 3.6, round(c % 360, 1) % 360)
        for _ in range(5): d.ticks += 100; d.frame()
        c += bend / 2
    return D.picture(d)


def pages():
    """what 0.2.1 shows with what a car tells it; no number here comes from a car"""
    steady = lambda k: 14 + 9 * ((k // 40) % 3)
    known = dict(range_km=412)
    return [("Sport: a bend to the right", drive(D.PAGE_SPORT, 26, lambda k: 21, lambda k: 11 if k > 18 else 0)),
            ("Sport: pulling away, the clock runs", drive(D.PAGE_SPORT, 12, lambda k: max(0, k - 5) * 3.6, lambda k: 0)),
            ("Sport: braking", drive(D.PAGE_SPORT, 20, lambda k: 30 if k < 16 else max(0, 30 - (k - 16) * 5), lambda k: 0)),
            ("Range, and how fast it went", drive(D.PAGE_RANGE, 420, steady, lambda k: 0, known)),
            ("Trip", drive(D.PAGE_TRIP, 420, steady, lambda k: .2, known)), ("Compass", drive(D.PAGE_COMPASS, 30, lambda k: 16, lambda k: 2))]


def main():
    w, h, t = 374, 428, 199
    width = PAD + 4 * (w + PAD)
    drawn = pages()
    pw = (width - 4 * PAD) // 3
    ph = pw * 480 // 640
    sheet = Image.new("RGB", (width, PAD + CAP + h + PAD + CAP + t + PAD + 2 * (CAP + ph + PAD) + 34), "#1c2128")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    except OSError:
        font = ImageFont.load_default()

    def put(im, size, x, y, words):
        sheet.paste(im.convert("RGB").resize(size, Image.LANCZOS), (x, y + CAP))
        draw.text((x, y + 6), words, fill="#c9d1d9", font=font)

    for i, (name, words) in enumerate(PANEL):
        put(Image.open(os.path.join(SHOTS, name + ".png")), (w, h), PAD + i * (w + PAD), PAD, words)
    y = PAD + CAP + h + PAD
    for i, (name, words) in enumerate(TILES):
        put(Image.open(os.path.join(SHOTS, name + ".png")), (w, t), PAD + i * (w + PAD), y, words)
    draw.text((PAD + 2 * (w + PAD), y + CAP + 20), "Dash 0.2.1-beta. Pictures from a PC with a made-up drive.\nThis version has not run in a car yet.", fill="#e3b341", font=font, spacing=8)
    y += CAP + t + PAD
    for i, (words, im) in enumerate(drawn):
        put(im, (pw, ph), PAD + i % 3 * (pw + PAD), y + i // 3 * (CAP + ph + PAD), words)
    draw.text((PAD, y + 2 * (CAP + ph) + PAD + 10), "The round dials of the car hide the left and the right edge of these pictures. The pages keep clear of what was hidden in one car.", fill="#aab6c2", font=font)
    outs = [os.path.join(HERE, "docs", "screens.png")] + sys.argv[1:]
    for out in outs:
        sheet.save(out)
        print("wrote %s, %d x %d" % (out, sheet.width, sheet.height))


if __name__ == "__main__":
    main()
