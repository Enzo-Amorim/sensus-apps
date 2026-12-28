#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Puts the pictures on one sheet, docs/screens.png: the control panel as tests/shots.py left it in build/shots, and
six pictures for the driver display as the painter draws them on a PC (tools/dash.py). Pictures from a PC: none
of them is a photo of a car.

    make pc && python3 tests/shots.py && python3 tools/sheet.py [also-to.png]        needs: pip install pillow"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import dash as D  # noqa: E402

SHOTS = os.path.join(HERE, "build", "shots")
PAD, CAP = 20, 30
PANEL = [("1-rest", "Control panel: before Start"), ("3-drawing", "while a test draws"), ("4-done", "after a clean test"), ("6-locked", "after a run that did not end")]
TILES = [("10-tile-rest", "On the home screen"), ("11-tile-drawing", "while a test draws")]


def pages():
    d = D.Dash()
    d.beat()
    course = d.drive(20, 16, 300, frames=10)
    course = d.drive(12, 16, course, turn=2.3, frames=10)
    d.command(D.CMD_PAGE, D.PAGE_FRAME)
    frame = D.picture(d)
    d.command(D.CMD_PAGE, D.PAGE_COMPASS)
    compass = D.picture(d)
    d.drive(120, 22, course, turn=0.1, climb=0.2)
    d.command(D.CMD_PAGE, D.PAGE_TRIP)
    return [("Driver display, 640 x 480: the calibration frame (the first test)", frame), ("compass", compass), ("trip", D.picture(d)),
            ("sport, made-up drive: grip", sport(D.PAGE_SPORT, 17400)), ("range or battery", sport(D.PAGE_RANGE, 24000)),
            ("status", sport(D.PAGE_STATUS, 20000))]


def sport(page, ms):
    """one of the sport pages, so long after it came up, on demo.c's made-up drive"""
    d = D.Dash()
    d.beat()
    d.command(D.CMD_DEMO, 1)
    d.command(D.CMD_PAGE, page)
    begun = d.ticks
    d.frame()
    while d.ticks - begun < ms:
        d.ticks += 125
        d.frame()
    return D.picture(d)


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
    draw.text((PAD + 2 * (w + PAD), y + CAP + 20), "Dash 0.2.0-beta: a parked test of the driver display.\nPictures from a PC. Never run in a car.", fill="#e3b341", font=font, spacing=8)
    y += CAP + t + PAD
    for i, (words, im) in enumerate(drawn):
        put(im, (pw, ph), PAD + i % 3 * (pw + PAD), y + i // 3 * (CAP + ph + PAD), words)
    draw.text((PAD, y + 2 * (CAP + ph) + PAD + 10), "What the driver display really shows of these pictures, and whether it shows them at all, is what the test is for.", fill="#aab6c2", font=font)
    outs = [os.path.join(HERE, "docs", "screens.png")] + sys.argv[1:]
    for out in outs:
        sheet.save(out)
        print("wrote %s, %d x %d" % (out, sheet.width, sheet.height))


if __name__ == "__main__":
    main()
