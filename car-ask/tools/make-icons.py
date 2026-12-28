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
    """an engine's gauge with a question mark in it, the app's mark, in thin lines"""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surface)
    c.scale(size / 84.0, size / 84.0)
    c.set_source_rgba(1, 1, 1, 1)
    c.set_line_width(2)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.arc(42, 44, 24, math.radians(140), math.radians(400))                                     # the gauge
    for d in range(140, 401, 52):                                                               # its marks
        x, y = math.cos(math.radians(d)), math.sin(math.radians(d))
        c.move_to(42 + 24 * x, 44 + 24 * y); c.line_to(42 + 19 * x, 44 + 19 * y)
    c.new_sub_path()
    c.arc(42, 39, 6, math.radians(190), math.radians(400))                                      # the question mark
    c.curve_to(44, 45, 42, 46, 42, 50)
    c.move_to(42, 56); c.line_to(42, 56.1)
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
