#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The host of the app on a PC.

On the unit host/host.cpp runs the app's logic (core/, plain C) and shows qml/main.qml. This file does the same on a
PC with the SAME logic, built as build/pc/liblogs.so (`make pc`), over a make-believe unit (tools/fakeunit.py): it
beats the logic twice a second, lets it work in steps in between, and hands its JSON to the screens. So the
walk-through in tests/shots.py and the preview exercise the C code that goes into the car, not a copy of it.

    PcHost(options()).attach(root)      # root: the root object of qml/main.qml in a QQuickView
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import fakeunit  # noqa: E402


class PcHost:
    def __init__(self, o=None, unit=None):
        o = o or options([])
        if not os.path.isfile(fakeunit.LIB):
            raise SystemExit("build the logic for the PC first: make pc")
        if unit is None:
            unit = fakeunit.Unit() if o.no_logs else fakeunit.sample()
            if o.no_logs and not o.no_stick: unit.folder("\\UH10")
            if o.no_stick: del unit.nodes["\\uh10"]; unit.order.remove("\\uh10")
            if o.full: unit.write_room = 300000
            if o.many:
                for i in range(60):
                    unit.file("\\HDD3\\homebrew\\logs\\App%02d\\view.log" % i, b"line\r\n" * (50 * i + 3))
        self.unit = unit
        self.logic = fakeunit.Logic(unit)
        self.steps = o.steps                    # of the logic in one tick; the unit works for a hundredth of a second
        self.shown = True
        self.root, self.said = None, None

    def attach(self, root):
        self.root = root
        root.command.connect(self.on_command)
        self.beat()

    def reset(self, unit):
        """another unit, and the logic as after a start"""
        self.unit = unit
        self.logic = fakeunit.Logic(unit)
        self.said = None
        self.beat()

    def on_command(self, what, value):
        self.logic.command(what, value)
        self.push()

    def push(self):
        s = self.logic.text()
        if s != self.said:
            self.said = s
            self.root.setProperty("stateJson", s)

    def beat(self):                             # twice a second
        self.logic.beat(self.shown)
        self.push()

    def tick(self):                             # every 20 ms
        for _ in range(self.steps):
            if not self.logic.busy(): break
            self.logic.step()


def options(argv=None):
    p = argparse.ArgumentParser(description="The host of the app on a PC.")
    p.add_argument("--no-stick", action="store_true", help="no USB stick is in")
    p.add_argument("--no-logs", action="store_true", help="the unit has no logs at all")
    p.add_argument("--full", action="store_true", help="the stick takes 300 KB and no more")
    p.add_argument("--many", action="store_true", help="sixty more apps with logs")
    p.add_argument("--steps", type=int, default=1, help="steps of the logic in one tick of 20 ms; 1 shows the copying slowly")
    return p.parse_args(argv)
