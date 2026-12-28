#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Draws the app's own pictures: assets/*.png, the app's icons for the unit.

    python tools/make-icons.py        needs: pip install cairocffi

All of them are drawn here from lines; none is taken from an icon set."""
import math
import os

import cairocffi as cairo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def app_icon(size, plate):
    """a sheet with lines of text and an arrow that goes out of it to the right, the app's mark; with a rounded plate
    for the list of apps"""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surface)
    c.scale(size / 96.0, size / 96.0)
    if plate:
        r = 20
        c.new_sub_path()
        for cx, cy, a in ((96 - r, r, -90), (96 - r, 96 - r, 0), (r, 96 - r, 90), (r, r, 180)):
            c.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
        c.close_path()
        c.set_source_rgba(0.16, 0.46, 0.36, 1); c.fill()
    c.set_source_rgba(1, 1, 1, 1)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_width(6)
    c.move_to(52, 18); c.line_to(20, 18); c.line_to(20, 78); c.line_to(52, 78); c.stroke()       # the sheet, open to the right
    c.set_line_width(5)
    for y, x2 in ((32, 44), (44, 38), (56, 44)):
        c.move_to(30, y); c.line_to(x2, y); c.stroke()
    c.set_line_width(7)
    c.move_to(48, 66); c.line_to(80, 66); c.stroke()                                             # the arrow
    c.move_to(68, 54); c.line_to(80, 66); c.line_to(68, 78); c.stroke()
    return surface


def main():
    assets = os.path.join(HERE, "assets")
    os.makedirs(assets, exist_ok=True)
    for name, size, plate in (("app_pane", 84, True), ("icon", 84, True), ("mini", 80, True), ("tile_icon", 176, False)):
        app_icon(size, plate).write_to_png(os.path.join(assets, name + ".png"))
    print("drew 4 app pictures")


if __name__ == "__main__":
    main()
