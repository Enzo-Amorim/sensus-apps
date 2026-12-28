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
    """a dial: an open arc with ticks and a needle, the app's mark, in thin lines"""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surface)
    c.scale(size / 84.0, size / 84.0)
    c.set_source_rgba(1, 1, 1, 1)
    c.set_line_width(2)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    cy = 59 - math.sqrt(24 ** 2 - 20 ** 2)                                                      # the dial, open below
    a = math.asin((59 - cy) / 24)
    c.arc(42, cy, 24, math.pi - a, 2 * math.pi + a); c.stroke()
    c.move_to(43.5, 44); c.line_to(52, 33); c.stroke()                                          # the needle, from its hub
    c.new_sub_path(); c.arc(42, 46, 2.5, 0, 2 * math.pi); c.stroke()
    for x, y, dx, dy in ((42, 27, 0, 4), (23, 46, 4, 0), (57, 46, 4, 0), (28.5, 32.5, 2.8, 2.8)):  # ticks
        c.move_to(x, y); c.line_to(x + dx, y + dy); c.stroke()
    return surface


def main():
    assets = os.path.join(HERE, "assets")
    os.makedirs(assets, exist_ok=True)
    for name, size in (("app_pane", 84), ("icon", 84), ("mini", 80), ("tile_icon", 176)):
        app_icon(size).write_to_png(os.path.join(assets, name + ".png"))
    print("drew 4 app pictures")


if __name__ == "__main__":
    main()
