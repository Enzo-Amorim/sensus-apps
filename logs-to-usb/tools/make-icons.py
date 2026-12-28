#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Draws the app's own pictures: assets/*.png, the app's icons for the unit.

    python tools/make-icons.py        needs: pip install cairocffi

All of them are drawn here from lines; none is taken from an icon set."""
import math
import os

import cairocffi as cairo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def app_icon(size):
    """a sheet with lines of text and a stick beside it, the app's mark, in thin lines"""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surface)
    c.scale(size / 84.0, size / 84.0)
    c.set_source_rgba(1, 1, 1, 1)
    c.set_line_width(2)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(20, 20); c.line_to(40, 20); c.line_to(48, 28); c.line_to(48, 38)                  # the sheet
    c.move_to(20, 20); c.line_to(20, 64); c.line_to(34, 64)
    c.move_to(40, 20); c.line_to(40, 28); c.line_to(48, 28)                                     # its folded corner
    for y, w in ((34, 12), (42, 9), (50, 6)):                                                   # lines of text
        c.move_to(26, y); c.line_to(26 + w, y)
    c.rectangle(42, 47, 16, 14)                                                                 # the stick
    c.move_to(58, 50); c.line_to(65, 50); c.line_to(65, 58); c.line_to(58, 58)
    c.move_to(48, 54); c.line_to(52, 54)
    c.stroke()
    return surface


def main():
    assets = os.path.join(HERE, "assets")
    os.makedirs(assets, exist_ok=True)
    for name, size in (("app_pane", 84), ("icon", 84), ("mini", 80), ("tile_icon", 176)):
        app_icon(size).write_to_png(os.path.join(assets, name + ".png"))
    print("drew 4 app pictures")


if __name__ == "__main__":
    main()
