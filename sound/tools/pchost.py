#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The host of the app on a PC, for tests/shots.py and tools/preview.py: it shows qml/main.qml and answers its commands
the way docs/interface.md says host/glue.c does, with a make-believe car of its own. The talk with the car is not in
here: tests/test_core.py has that."""
import argparse
import json

READ, TRY, SET, TONE, BOOST = range(5)
MORE = ((0, 0), (2, 3), (4, 6), (6, 9))
DONE, PLAYER, BUILD, SILENT, TYPE, CUSTOM, KEEP, SEND, DIFFERENT, WISH, STOPPED = range(1, 12)
ENDS = {"no-player": PLAYER, "build": BUILD, "silent": SILENT, "type": TYPE, "custom": CUSTOM, "keep": KEEP, "send": SEND, "different": DIFFERENT, "wish": WISH, "stopped": STOPPED}
BEFORE = {5: [2, 1, 0, 0, 1], 9: [2, 1, 1, 0, 0, 0, 0, 1, 1]}         # what the make-believe car had before the app


def options(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bands", type=int, choices=(5, 9), default=5)
    p.add_argument("--end", choices=sorted(ENDS), help="how everything that is asked ends (default: well)")
    p.add_argument("--set", action="store_true", dest="ready", help="begin with the first use behind you")
    return p.parse_args(argv)


class PcHost:
    """commands: every command the screen gave, as (what, value). dropped: those the logic would have dropped.
    fate: how the next jobs end, the first one first; when it is empty they end as `usual`."""

    def __init__(self, o=None):
        o = o or options([])
        self.root, self.said, self.usual, self.beats_per_job = None, None, ENDS[o.end] if o.end else DONE, 4
        self.fate = []
        self.fresh(o.bands)
        if o.ready: self.behind()

    def fresh(self, bands=5, told=0):
        """a car the app has never been in; told: how many bands the app's file says"""
        self.car, self.rest = list(BEFORE[bands]), [0] * 4
        self.n, self.bands = bands, told
        self.ready, self.busy, self.job, self.end, self.preset, self.first, self.moved, self.build = 1, 0, 0, 0, 0, 0, 0, 0
        self.level, self.begin, self.own = [0] * 9, [0] * 9, [[], [], []]
        self.wish = [None] * 9
        self.tone, self.seen_tone, self.plain, self.boost, self.toned, self.toneread, self.deaf, self.step = [2, -1], [0, 0], [0, 0], 0, 0, 0, 0, 0
        self.commands, self.dropped, self.left, self.target, self.off = [], [], 0, None, 0
        self.fate = []

    def behind(self, read=True):
        """the first use is over; read: the values were read since the app started"""
        self.bands, self.first, self.moved, self.begin = self.n, 1, 1, self.nine()
        if read: self.level, self.end, self.wish = self.nine(), DONE, self.nine()

    def nine(self):
        """the state always has nine levels; `rest` is what stands in the places that a five-band car does not use"""
        return (self.car + self.rest)[:9]

    # ---- what glue.c does with a command
    def on_command(self, what, value):
        self.commands.append((what, value))
        if what == 5:
            self.wish[value >> 6] = (value & 63) - 12
            return
        good = not self.busy
        if what in (3, 7): good = good and self.moved
        if what == 4: good = good and self.first
        if what == 9: good = good and self.moved and 0 <= value <= 3
        if what == 7: good = good and len(self.own[value]) == self.n
        if what == 3: good = good and None not in self.wish[:self.bands]
        if not good:
            self.dropped.append((what, value))
            return
        if what == 6:
            self.own[value] = list(self.wish[:self.n])
            return self.tell()
        self.job = {1: READ, 2: TRY, 8: TONE, 9: BOOST}.get(what, SET)
        self.step = value if what == 9 else 0 if what == 4 else None
        if what == 4: self.wish = list(self.begin)
        if what == 7: self.wish[:self.n] = self.own[value]
        self.target = list(self.wish[:self.n])
        self.busy, self.left = 1, self.beats_per_job
        self.tell()

    def finish(self):
        """the job that runs comes to its end"""
        if not self.busy: return
        self.end = self.fate.pop(0) if self.fate else self.usual
        self.busy = 0
        if self.end not in (PLAYER, BUILD, SILENT, TYPE, STOPPED):
            self.bands = self.n
            if self.job in (TRY, SET) and self.end in (DONE, SEND, DIFFERENT) and not self.first: self.first, self.begin = 1, self.nine()
            if self.end == DONE and self.job == SET: self.car = list(self.target)
            if self.end == DONE and self.job in (TONE, BOOST): self.toneread = 1
            if self.end == DONE and self.step is not None and (self.job == BOOST or self.boost):
                if not self.boost: self.plain = list(self.tone)
                self.boost, self.toned = self.step, 1
                self.tone = [p if self.deaf >> i & 1 else max(p, min(p + MORE[self.step][i], 9)) for i, p in enumerate(self.plain)]
            self.seen_tone = list(self.tone)
            if self.end == DONE and self.job == TRY: self.moved = 1
            if self.job in (TRY, SET) and self.end != CUSTOM: self.off = 255       # a moved band takes the car off Custom
            self.level = self.nine()
            self.wish = list(self.level)
        self.preset = 2 if self.end == CUSTOM else self.off
        self.build = int(self.end not in (PLAYER, BUILD))
        self.tell()

    def attach(self, root):
        self.root = root
        root.command.connect(self.on_command)
        self.said = None
        self.tell()

    def beat(self):
        """the clock of the preview, twice a second"""
        if self.busy:
            self.left -= 1
            if self.left <= 0: self.finish()

    def tick(self): pass

    def state(self):
        return dict(v=1, ready=self.ready, busy=self.busy, job=self.job, end=self.end, bands=self.bands, preset=self.preset, first=self.first,
                    moved=self.moved, level=self.level, begin=self.begin, own=self.own, build=self.build,
                    boost=self.boost, toned=self.toned, toneread=self.toneread, deaf=self.deaf, tone=self.seen_tone, plain=self.plain)

    def tell(self):
        s = json.dumps(self.state(), separators=(",", ":"))
        if self.root is not None and s != self.said:
            self.said = s
            self.root.setProperty("stateJson", s)
