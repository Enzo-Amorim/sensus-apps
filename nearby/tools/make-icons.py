#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Draws the app's own pictures: qml/icons/*.png (white, 96 x 96) and assets/*.png (the app's icons for the unit).

    python tools/make-icons.py        needs: pip install cairocffi

All of them are drawn here from lines and circles; none is taken from an icon set."""
import math
import os

import cairocffi as cairo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = 96


def canvas(size=S):
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surface)
    c.scale(size / 96.0, size / 96.0)
    c.set_source_rgba(1, 1, 1, 1)
    c.set_line_width(4.5)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    return surface, c


def back(c):
    c.move_to(58, 20); c.line_to(30, 48); c.line_to(58, 76); c.stroke()


def next_(c):
    c.move_to(38, 22); c.line_to(64, 48); c.line_to(38, 74); c.stroke()


def on_44(c, path):
    """draws a path given on a 44 x 44 canvas; the line keeps the width it has on the 96 canvas"""
    c.save(); c.scale(96 / 44.0, 96 / 44.0); path(); c.restore()
    c.stroke()


def refresh(c):
    def path():                                             # an open ring with a corner where it ends
        c.arc(22, 22, 13, 0, 2 * math.pi - math.atan2(9.4, 9))
        c.move_to(35, 8); c.line_to(35, 15); c.line_to(28, 15)
    on_44(c, path)


def tune(c):
    def path():                                             # two sliders
        for x1, x2, y in ((6, 24, 14), (32, 38, 14), (6, 12, 30), (20, 38, 30)):
            c.move_to(x1, y); c.line_to(x2, y)
        for x, y in ((28, 14), (16, 30)):
            c.new_sub_path(); c.arc(x, y, 4, 0, 2 * math.pi)
    on_44(c, path)


def full(c):
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        x, y = 48 + sx * 30, 48 + sy * 30
        c.move_to(x - sx * 20, y); c.line_to(x, y); c.line_to(x, y - sy * 20); c.stroke()


def north(c):
    c.move_to(48, 4); c.line_to(82, 88); c.line_to(48, 72); c.line_to(14, 88); c.close_path(); c.fill()


def warn(c):
    c.move_to(48, 12); c.line_to(86, 80); c.line_to(10, 80); c.close_path(); c.stroke()
    c.move_to(48, 38); c.line_to(48, 56); c.stroke()
    c.arc(48, 68, 3, 0, 2 * math.pi); c.fill()


def mark(c):
    """the outline of the mark's pin, on the mark's 84 x 84 canvas"""
    c.move_to(42, 58)
    c.curve_to(33, 47, 29, 41, 29, 35)
    c.arc(42, 35, 13, math.pi, 2 * math.pi)
    c.curve_to(55, 41, 51, 47, 42, 58)
    c.close_path(); c.stroke()


def pin(c):
    k = 76 / 36.0                                           # the mark's pin, 36 tall there, with its round eye
    c.save(); c.translate(48 - 42 * k, 48 - 40 * k); c.scale(k, k)
    c.set_line_width(4.5 / k)
    mark(c)
    c.new_sub_path(); c.arc(42, 35, 4.5, 0, 2 * math.pi); c.stroke()
    c.restore()


ICONS = {"back": back, "next": next_, "refresh": refresh, "tune": tune, "full": full, "north": north, "warn": warn, "pin": pin}


def app_icon(size):
    """a pin that stands in a ring on the ground, the app's mark, in thin lines"""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surface)
    c.scale(size / 84.0, size / 84.0)
    c.set_source_rgba(1, 1, 1, 1)
    c.set_line_width(2)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    mark(c)
    c.new_sub_path(); c.arc(42, 35, 4.5, 0, 2 * math.pi); c.stroke()
    c.move_to(29, 52); c.curve_to(23, 53.6, 19, 56.2, 19, 59); c.curve_to(19, 64, 29, 67.5, 42, 67.5)   # the ground
    c.curve_to(55, 67.5, 65, 64, 65, 59); c.curve_to(65, 56.2, 61, 53.6, 55, 52); c.stroke()
    return surface


def main():
    out = os.path.join(HERE, "qml", "icons")
    os.makedirs(out, exist_ok=True)
    for name, draw in ICONS.items():
        surface, c = canvas()
        draw(c)
        surface.write_to_png(os.path.join(out, name + ".png"))
    assets = os.path.join(HERE, "assets")
    os.makedirs(assets, exist_ok=True)
    for name, size in (("app_pane", 84), ("icon", 84), ("mini", 80), ("tile_icon", 176)):
        app_icon(size).write_to_png(os.path.join(assets, name + ".png"))
    print("drew %d icons and 4 app pictures" % len(ICONS))


if __name__ == "__main__":
    main()
