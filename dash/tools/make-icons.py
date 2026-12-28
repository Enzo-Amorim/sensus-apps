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
    """a dial: an open arc with ticks and a needle, the app's mark; with a rounded plate for the list of apps"""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surface)
    c.scale(size / 96.0, size / 96.0)
    if plate:
        r = 20
        c.new_sub_path()
        for cx, cy, a in ((96 - r, r, -90), (96 - r, 96 - r, 0), (r, 96 - r, 90), (r, r, 180)):
            c.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
        c.close_path()
        c.set_source_rgba(0.42, 0.30, 0.10, 1); c.fill()
    c.set_source_rgba(1, 1, 1, 1)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_width(6)
    c.arc(48, 54, 30, math.radians(150), math.radians(390)); c.stroke()                          # the dial, open below
    c.set_line_width(4)
    for a in (180, 225, 270, 315, 360):                                                          # its ticks
        x, y = math.cos(math.radians(a)), math.sin(math.radians(a))
        c.move_to(48 + 20 * x, 54 + 20 * y); c.line_to(48 + 23 * x, 54 + 23 * y); c.stroke()
    c.set_line_width(6)
    c.move_to(48, 54); c.line_to(62, 36); c.stroke()                                             # the needle
    c.arc(48, 54, 4, 0, 2 * math.pi); c.fill()
    return surface


def main():
    assets = os.path.join(HERE, "assets")
    os.makedirs(assets, exist_ok=True)
    for name, size, plate in (("app_pane", 84, True), ("icon", 84, True), ("mini", 80, True), ("tile_icon", 176, False)):
        app_icon(size, plate).write_to_png(os.path.join(assets, name + ".png"))
    print("drew 4 app pictures")


if __name__ == "__main__":
    main()
