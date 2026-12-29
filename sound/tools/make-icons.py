#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Draws the app's own pictures: assets/*.png, the app's icons for the unit.

    python tools/make-icons.py        needs: pip install PySide6-Essentials, as the tests of the screens do

All of them are drawn here from lines; none is taken from an icon set."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPen  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINES = ((24, 50), (42, 32), (60, 44))      # x of each line, and how high its handle stands


def app_icon(size):
    """three lines of an equalizer with their handles, thin and white on nothing; the drawing is 48 of 84 pixels"""
    picture = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    picture.fill(Qt.GlobalColor.transparent)
    p = QPainter(picture)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 84.0, size / 84.0)
    p.setPen(QPen(QColor(255, 255, 255), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for x, y in LINES:
        p.drawLine(QPointF(x, 19), QPointF(x, y - 6))
        p.drawLine(QPointF(x, y + 6), QPointF(x, 65))
        p.drawEllipse(QPointF(x, y), 6, 6)
    p.end()
    return picture.convertToFormat(QImage.Format.Format_ARGB32)


def main():
    assets = os.path.join(HERE, "assets")
    os.makedirs(assets, exist_ok=True)
    for name, size in (("app_pane", 84), ("icon", 84), ("mini", 80), ("tile_icon", 176)):
        if not app_icon(size).save(os.path.join(assets, name + ".png")): raise SystemExit("cannot write " + name)
    print("drew 4 app pictures")


if __name__ == "__main__":
    main()
