#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The host of the app on a PC, for tests/shots.py and tools/preview.py: it shows qml/main.qml and plays what
host/glue.c tells it. The conversation itself is not in here: tests/test_core.py and tests/sim.py have that."""
import argparse
import json

VALUES = [("Speed", "km/h", 0), ("Engine speed", "rpm", 8000), ("Coolant", "\u00b0C", 500), ("Manifold pressure", "kPa", 1000), ("Hybrid battery", "%", 501), ("12 V supply", "V", 144)]


def state(end=0, step=0, code=0, busy=0, asked=1, values=0, answers=0, pace=0, longest=0, way=1, wait=0):
    rows = [{"n": n, "u": u, "has": int(i < values), "t": t if i < values else 0} for i, (n, u, t) in enumerate(VALUES)]
    return dict(v=1, asked=asked, busy=busy, step=step, end=end, code=code, way=way, wait=wait, answers=answers, pace=pace, longest=longest, rows=rows)


REST = state(asked=0)
GOOD = [state(busy=1, step=1), state(busy=1, step=2), state(busy=1, step=3), state(busy=1, step=4, values=3), state(busy=1, step=5, values=6, answers=40, pace=2500, longest=41),
        state(end=1, step=6, values=6, answers=71, pace=5010, longest=48)]
ENDS = {"no-module": state(end=2, step=1, code=10060), "shut": state(end=2, step=1, code=10061), "firewall": state(end=2, step=1, code=10013), "mute": state(end=3, step=2), "silent": state(end=3, step=3),
        "stranger": state(end=4, step=2), "no-way": state(end=5, step=3, code=3), "refuses": state(end=6, step=5, code=0x31), "closed": state(end=7, step=4, values=2), "garbled": state(end=8, step=3),
        "drives": state(end=9, step=3, values=1), "stopped": state(end=10, step=4, values=2),
        "busy": state(end=11, step=1), "not-wanted": state(end=12, step=2)}
WAITS = {"busy": state(busy=1, step=1, wait=1), "again": state(busy=1, step=2, wait=2)}


def options(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--end", choices=sorted(ENDS), help="how the conversation ends (default: values come)")
    return p.parse_args(argv)


class PcHost:
    def __init__(self, o=None):
        o = o or options([])
        self.story = [*GOOD[:3], ENDS[o.end]] if o.end else GOOD
        self.left, self.root, self.now, self.asks, self.shown, self.said = [], None, REST, 0, True, None

    def attach(self, root):
        self.root = root
        root.command.connect(self.on_command)
        self.tell()

    def on_command(self, what, value):
        if what == 1 and not self.now["busy"]:
            self.asks += 1
            self.left = list(self.story)
            self.beat()

    def show(self, now):
        self.left, self.now = [], now
        self.tell()

    def beat(self):
        if self.left: self.now = self.left.pop(0)
        self.tell()

    def tick(self): pass

    def tell(self):
        s = json.dumps(self.now)
        if self.root is not None and s != self.said:
            self.said = s
            self.root.setProperty("stateJson", s)
