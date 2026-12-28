#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The host of the control panel on a PC.

On the unit host/host.cpp shows qml/main.qml, and host/glue.c puts the rules (core/run.c) between the panel and the
run on the driver display. This file does the same on a PC with the SAME rules, built as build/pc/libdash.so
(`make pc`). The run itself is played here: a start goes through the steps, counts a frame every 80 ms and goes on
until it is asked to stop, or as the options say. So the panel is shown what the C code that goes into the car tells it; what a real driver
display answers is not in here at all.

    PcHost(options()).attach(root)      # root: the root object of qml/main.qml in a QQuickView
    host.pass_time(20)                  # the played unit's clock, in beats of half a second
"""
import argparse
import ctypes as C
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tests"))
import test_core as T  # noqa: E402     the same structures and the same library as the tests of the rules

BEFORE_MS = 1500                        # watching the layer and taking it, before the first frame
AFTER_MS = 1500                         # wiping, giving back and watching again
FRAME_MS = 80                           # a picture about twelve times a second


class PcHost:
    def __init__(self, o=None):
        o = o or options([])
        self.o = o
        self.mark = 2 if o.cut else 1 if o.locked else 0      # 0 none, 1 begun, 2 went well
        self.st = T.Ctl()
        self.ticks, self.shown, self.auto = 5000, True, not o.still
        self.begun, self.limit, self.asked, self.ending = None, 0, False, None
        self.root, self.said, self.lines, self.pages, self.sent = None, None, [], [], []
        F = dict(T.Env._fields_)
        self.env = T.Env(F["log"](lambda line: self.lines.append(line.decode())), F["mark_there"](lambda: self.mark),
                         F["mark_set"](self.mark_set), F["mark_clear"](self.mark_clear), F["out_start"](self.start),
                         F["out_stop"](self.stop), F["out_status"](lambda to: C.memmove(to, C.byref(self.st), C.sizeof(T.Ctl)) and None),
                         F["page"](lambda page: self.pages.append(page)))
        T.LIB.run_init(C.byref(self.env))

    # ---- the played unit
    def mark_set(self, mark): self.mark = mark; return 1
    def mark_clear(self): self.mark = 0; return 1

    def start(self, limit):
        if self.o.no_start: return 0
        self.st = T.Ctl(busy=1, step=T.S["library"], result=T.RUNNING)
        self.begun, self.limit, self.asked, self.ending = self.ticks, limit, False, None
        return 1

    def stop(self): self.asked = True

    def play(self):
        """where the played run is at this moment of the played clock"""
        st, o = self.st, self.o
        if not st.busy or o.hangs: return
        t = self.ticks - self.begun
        if self.ending is not None:
            if self.ticks - self.ending[0] >= AFTER_MS:
                st.busy, st.result, st.step = 0, self.ending[1], T.S["watch-after"]
                st.released = 0 if o.keeps else 1
                st.unwiped = 1 if o.unwiped else 0
                st.restored = 1 if st.frames and st.result != T.FAILED and not o.unrestored else 0
            return
        if t < BEFORE_MS:
            st.step = T.S["watch"] if t < 1000 else T.S["window"]
            if self.asked: st.busy, st.result, st.released, st.step = 0, T.STOPPED, 1, T.S["watch"]
            return
        if o.fails:
            st.step, st.failed_step, st.error = T.S["release"], T.S[o.fails], 0x3003
            self.ending = (self.ticks - AFTER_MS, T.FAILED)
            return self.play()
        drawn = t - BEFORE_MS
        st.step, st.w, st.h, st.plain = T.S["draw"], T.W, T.H, 1 if o.plain else 0
        st.frames = drawn // FRAME_MS
        st.seen = max(0, st.frames - 1)
        st.drawn_s = drawn // 1000
        st.slowest_swap, st.slowest_paint, st.others = 17, 6, 3 if o.shared else 0
        if self.asked:
            st.step = T.S["wipe"]
            self.ending = (self.ticks, T.STOPPED)

    # ---- the host
    def attach(self, root):
        self.root = root
        root.command.connect(self.on_command)
        self.push()

    def on_command(self, what, value):
        self.sent.append((what, value))
        T.LIB.run_command(what, value, self.ticks)
        self.push()

    def state(self): return T.json.loads(T.LIB.run_state_json())

    def push(self):
        s = T.LIB.run_state_json().decode()
        if s != self.said and self.root is not None:
            self.said = s
            self.root.setProperty("stateJson", s)

    def pass_time(self, seconds=0.5):
        for _ in range(int(round(seconds * 2))):
            self.ticks += 500
            self.play()
            T.LIB.run_beat(self.ticks)
        self.push()

    def beat(self):                         # the window's own clock, twice a second; the tests keep it still
        if self.auto: self.pass_time(0.5)

    def tick(self): pass


def options(argv=None):
    p = argparse.ArgumentParser(description="The host of the control panel on a PC.")
    p.add_argument("--locked", action="store_true", help="the mark of a run that did not end is on the unit")
    p.add_argument("--cut", action="store_true", help="the mark of a run that had gone well is on the unit: it was cut off")
    p.add_argument("--fails", default="", help="the run fails at this step: context, window, current, show, draw ...")
    p.add_argument("--keeps", action="store_true", help="the run cannot give back what it took")
    p.add_argument("--unwiped", action="store_true", help="the picture cannot be wiped at the end")
    p.add_argument("--shared", action="store_true", help="the car's own map draws over ours")
    p.add_argument("--unrestored", action="store_true", help="the car's map cannot be put back at the end")
    p.add_argument("--hangs", action="store_true", help="the run stops answering")
    p.add_argument("--plain", action="store_true", help="the picture cannot be loaded: plain frames")
    p.add_argument("--no-start", action="store_true", help="the run cannot be begun")
    p.add_argument("--still", action="store_true", help="time passes only when pass_time is called")
    return p.parse_args(argv)
