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
    c.set_line_width(8)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    return surface, c


def back(c):
    c.move_to(58, 20); c.line_to(30, 48); c.line_to(58, 76); c.stroke()


def next_(c):
    c.move_to(38, 22); c.line_to(64, 48); c.line_to(38, 74); c.stroke()


def refresh(c):
    a0, a1 = math.radians(30), math.radians(325)            # an open ring with an arrowhead where it ends
    c.arc(48, 48, 28, a0, a1); c.stroke()
    px, py = 48 + 28 * math.cos(a1), 48 + 28 * math.sin(a1)
    tx, ty, nx, ny = -math.sin(a1), math.cos(a1), math.cos(a1), math.sin(a1)
    c.move_to(px + 16 * tx, py + 16 * ty)
    c.line_to(px - 2 * tx + 14 * nx, py - 2 * ty + 14 * ny)
    c.line_to(px - 2 * tx - 14 * nx, py - 2 * ty - 14 * ny)
    c.close_path(); c.fill()


def tune(c):
    for y, x in ((26, 60), (48, 34), (70, 56)):
        c.move_to(14, y); c.line_to(82, y); c.stroke()
        c.arc(x, y, 9, 0, 2 * math.pi); c.fill()


def full(c):
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        x, y = 48 + sx * 30, 48 + sy * 30
        c.move_to(x - sx * 20, y); c.line_to(x, y); c.line_to(x, y - sy * 20); c.stroke()


def north(c):
    c.move_to(48, 4); c.line_to(82, 88); c.line_to(48, 72); c.line_to(14, 88); c.close_path(); c.fill()


def warn(c):
    c.move_to(48, 12); c.line_to(86, 80); c.line_to(10, 80); c.close_path(); c.stroke()
    c.move_to(48, 38); c.line_to(48, 56); c.stroke()
    c.arc(48, 68, 4.5, 0, 2 * math.pi); c.fill()


def pin(c, hole=True):
    c.arc(48, 38, 26, math.radians(150), math.radians(30))
    c.line_to(48, 90); c.close_path()
    if hole:
        c.new_sub_path(); c.arc_negative(48, 38, 10, 2 * math.pi, 0)
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.fill()


ICONS = {"back": back, "next": next_, "refresh": refresh, "tune": tune, "full": full, "north": north, "warn": warn, "pin": pin}


def app_icon(size, plate):
    """a pin over three lines of text, the app's mark; with a rounded plate for the list of apps"""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surface)
    c.scale(size / 96.0, size / 96.0)
    if plate:
        r = 20
        c.new_sub_path()
        for cx, cy, a in ((96 - r, r, -90), (96 - r, 96 - r, 0), (r, 96 - r, 90), (r, r, 180)):
            c.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
        c.close_path()
        c.set_source_rgba(0.12, 0.42, 0.78, 1); c.fill()
    c.set_source_rgba(1, 1, 1, 1)
    c.save(); c.translate(15, 11); c.scale(0.5, 0.5); pin(c); c.restore()
    c.set_line_width(5); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for y, x2 in ((66, 78), (77, 70), (88, 56)):
        c.move_to(18, y - 4); c.line_to(x2, y - 4); c.stroke()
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
    for name, size, plate in (("app_pane", 84, True), ("icon", 84, True), ("mini", 80, True), ("tile_icon", 176, False)):
        app_icon(size, plate).write_to_png(os.path.join(assets, name + ".png"))
    print("drew %d icons and 4 app pictures" % len(ICONS))


if __name__ == "__main__":
    main()
