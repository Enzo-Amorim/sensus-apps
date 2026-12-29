#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Walks through the app's screens on a PC, off the screen, as the unit would place them, over the make-believe host of
tools/pchost.py. Checks what must hold and leaves a picture of every screen in build/shots.

    python tests/shots.py            all parts, side by side; needs: pip install PySide6-Essentials (or PySide2)
    python tests/shots.py PART ...   only these: tables first5 first9 use5 use9 ends5 ends9 tile rest chance"""
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "tests"))
import lint51  # noqa: E402
import pchost  # noqa: E402
from eyes import SHOTS, Screen, qVersion  # noqa: E402

PARTS = ("use5", "use9", "ends5", "ends9", "chance", "tile", "rest", "first5", "first9", "tables")
AT_ONCE = 4
failed, count = [], 0
NAMES = ["Flat", "Rock", "Electronic", "Hip-hop", "Acoustic", "Voice", "Podcast", "Night", "Highway"]
OWN = ["My 1", "My 2", "My 3"]
# end -> a piece of its sentence that says what to do next
NEXT = {"no-player": "Play some music, then try again", "build": "Look for a newer version of this app", "silent": "wait a moment, then try again",
        "type": "Try again in a minute", "custom": "choose Custom (Personalizado)", "keep": "Close the app, open it and try again",
        "send": "put your old sound back", "different": "put your old sound back", "wish": "Pick a preset", "stopped": "Read your sound again"}


def check(what, ok, more=""):
    global count
    count += 1
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)[:500]))
    if not ok: failed.append(what)


def tables():
    """the fixed tables, read back from qml/Presets.js as text"""
    with open(os.path.join(HERE, "qml", "Presets.js"), encoding="utf-8") as f: t = f.read()
    out = {}
    for name, five, nine in re.findall(r'\{ name: "([^"]+)", five: \[([^\]]*)\], nine: \[([^\]]*)\] \}', t):
        out[name] = {5: [int(x) for x in five.split(",")], 9: [int(x) for x in nine.split(",")]}
    return out


TABLE = tables()


STEPS = ("Off", "Low", "Medium", "High")


def wishes(levels): return [(5, i * 64 + l + 12) for i, l in enumerate(levels)]


class Walk:
    def __init__(self, n=5):
        self.host = pchost.PcHost()
        self.host.fresh(n)
        self.sc = Screen(self.host)
        self.n = n
        self.wide = 0
        self.sc.plane.wantsFullScreen.connect(self.widen)

    def widen(self): self.wide += 1

    def looks(self, name, picture=True):
        cut, low = self.sc.cut_off(), self.sc.low()
        check(name + ": nothing is cut off, touches or is too small for a finger", not cut and not low, (cut, low))
        if picture: self.sc.picture(name)

    def new(self):
        """the commands since the last time this was asked"""
        out, self.host.commands = self.host.commands, []
        return out

    def finish(self, end=None):
        if end: self.host.fate = [pchost.ENDS[end]]
        self.host.finish()
        self.sc.wait(0.03)

    def shut(self, name):
        """everything that asks for something is deaf"""
        self.new()
        for b in ("go", "back", "compare", "set Rock", "set My 1", "tile 0", "boost High"):
            if self.sc.count(b): self.sc.tap(b)
        if self.sc.count("handle"):
            x, y = self.sc.see(op="spots", name="handle")[1]
            self.sc.press(x, y); self.sc.slide(x, y - 40); self.sc.lift(x, y - 40)
        check(name + ": nothing more can be asked meanwhile", not self.new())

    def heading(self): return self.sc.get("heading", "text")
    def told(self): return self.sc.get("told", "text")
    def ready(self, *names): return [bool(self.sc.get(n, "ready")) for n in names]
    def levels(self): return self.sc.get("curve", "levels")
    def spots(self): return self.sc.see(op="spots", name="handle")

    def drag(self, band, steps, way=()):
        """a finger on the handle, up by so many steps of the picture; what was sent while it moved"""
        x, y = self.spots()[band]
        step = self.sc.get("curve", "step")
        self.sc.press(x, y)
        for s in list(way) + [steps]:
            self.sc.slide(x, round(y - s * step))
        meanwhile = self.new()
        seen = (self.levels(), self.heading())
        self.sc.lift(x, round(y - steps * step))
        self.sc.wait(0.03)
        return meanwhile, seen


def part_tables():
    check("nothing in qml/ that the unit's Qt 5.1 lacks, no maths it gets wrong", not lint51.lint(), lint51.lint())
    r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "make-presets.py"), "--check"], capture_output=True, text=True)
    check("qml/Presets.js is what tools/make-presets.py makes of its curves", r.returncode == 0, r.stdout)
    # the same worked out again, another way: log2, and the place between two points looked up from the top
    spec = {}
    with open(os.path.join(HERE, "tools", "make-presets.py"), encoding="utf-8") as f: source = f.read()
    exec(source[source.index("BANDS = {"):source.index("def at(")], {}, spec)
    check("the nine presets, in this order", [c[0] for c in spec["CURVES"]] == NAMES == list(TABLE), list(TABLE))
    check("the five frequencies are the ones on the car's own page", spec["BANDS"][5] == (100, 300, 1000, 3000, 10000), spec["BANDS"][5])
    for name, points in spec["CURVES"]:
        for n in (5, 9):
            want = []
            for hz in spec["BANDS"][n]:
                k = sum(1 for f, _ in points if f <= hz)
                if k == 0: v = points[0][1]
                elif k == len(points): v = points[-1][1]
                else:
                    (f0, v0), (f1, v1) = points[k - 1], points[k]
                    part = (math.log2(hz) - math.log2(f0)) / (math.log2(f1) - math.log2(f0))
                    v = v0 * (1 - part) + v1 * part
                want.append(int(math.floor(v + 0.5)))
            check("%s, %d bands: the table is the curve at its frequencies" % (name, n), TABLE[name][n] == want and all(-12 <= v <= 12 for v in want), (TABLE[name][n], want))
    # three values worked out by hand: Rock at 100 Hz is 4 - log(100/50)/log(120/50) = 3.2; Night at 10000 Hz is
    # -3 * log(10000/6000)/log(2) = -2.2; Electronic at 500 Hz is -2 + 2 * log(500/350)/log(1000/350) = -1.3
    check("three values worked out by hand", (TABLE["Rock"][5][0], TABLE["Night"][5][4], TABLE["Electronic"][9][3]) == (3, -2, -1))
    for n in (5, 9): check("no two presets are the same with %d bands" % n, len(set(tuple(t[n]) for t in TABLE.values())) == len(NAMES))
    w = Walk()
    check("the screens read the same tables", w.sc.script("return P.LIST.map(function (p) { return [p.name, p.five, p.nine] })") == [[k, v[5], v[9]] for k, v in TABLE.items()])
    rnd = random.Random(7)
    rows = [t[n] for t in TABLE.values() for n in (5, 9)] + [[rnd.randint(-12, 12) for _ in range(n)] for n in (5, 9) for _ in range(60)] + [[12, -12] * 4 + [12], [-12, 12, -12, 12, -12], [12] * 5]
    bad = []
    for levels, line in zip(rows, w.sc.script("return %s.map(function (l) { return S.line(l, 80) })" % json.dumps(rows))):
        each = 80 // (len(levels) - 1)
        for i in range(len(levels) - 1):
            a, b, piece = levels[i], levels[i + 1], line[i * each:(i + 1) * each + 1]
            order = [q - p for p, q in zip(piece, piece[1:])]
            if len(line) != 81 or abs(piece[0] - a) > 1e-9 or abs(piece[-1] - b) > 1e-9 or min(piece) < min(a, b) - 1e-9 or max(piece) > max(a, b) + 1e-9 \
                    or (min(order) < -1e-9 and max(order) > 1e-9): bad.append((levels, i))
    check("the curve: through every handle, never beyond the two it runs between, no waves of its own (%d curves)" % len(rows), not bad, bad[:3])
    pairs = [(dy / 7, 7.0) for dy in range(-500, 501, 13)] + [(0, 1)]
    got = w.sc.script("return %s.map(function (p) { return [S.angle(p[0], p[1]), S.root(p[0] * p[0] + p[1] * p[1])] })" % json.dumps(pairs))
    off = max(max(abs(g[0] - math.atan2(*p)), abs(g[1] - math.hypot(*p)) / math.hypot(*p)) for g, p in zip(got, pairs))
    check("the angle and the length of its pieces are right to a millionth", off < 1e-6, off)
    return w


def part_first(n):
    w = Walk(n)
    sc, host, tag = w.sc, w.host, "first use, %d bands: " % n
    one = "100 Hz band" if n == 5 else "Band 1"
    check(tag + "it says it has read nothing, and that reading changes nothing", w.heading() == "Not read yet" and "changes nothing" in w.told(), sc.texts())
    check(tag + "one button, Read my sound", sc.get("go", "text") == "Read my sound" and w.ready("go") == [True] and not sc.count("back"))
    check(tag + "no handles, the twelve places are there and shut", not w.spots() and not any(w.ready(*["set " + x for x in NAMES + OWN], "compare")) and sc.count("set My 3") == 1)
    w.looks("1-first-%d" % n)
    sc.tap("set Rock"); sc.tap("compare")
    check(tag + "the shut ones ask for nothing", not w.new())
    sc.tap("go")
    check(tag + "the button reads, once", w.new() == [(1, 0)])
    check(tag + "while it reads it says so, and for how long", w.heading() == "Reading your sound" and "About 2 seconds" in w.told(), sc.texts())
    w.shut(tag + "reading")
    w.looks("2-reading-%d" % n)
    sc.see(op="set", prop="waited", value=7)
    check(tag + "when it takes long it says what happens then", "15 seconds at the most" in w.told(), w.told())
    w.looks(tag + "reading for long", False)
    w.finish()
    check(tag + "the car's levels are shown, one handle for each band", len(w.spots()) == n and w.levels() == pchost.BEFORE[n], w.levels())
    labels = ["100", "300", "1k", "3k", "10k"] if n == 5 else ["1", "2", "3", "4", "5", "6", "7", "8", "9", "Bass", "Treble"]
    t = sc.texts()
    check(tag + "what stands under the handles", all(x in t for x in labels) and ("Bass" in t) == (n == 9) and not (n == 9 and any("Hz" in x or re.match(r"\d+k$|\d{3,}$", x) for x in t)), t)
    check(tag + "the next button, and what it does", sc.get("go", "text") == "Try one step" and "%s moves by one step and goes back" % one in w.told().replace("The ", ""), w.told())
    check(tag + "presets, handles and Compare are still shut", not any(w.ready("set Rock", "set My 1", "compare")) and not sc.get("columns", "enabled"))
    meanwhile, _ = w.drag(1, 3)
    sc.tap("set Rock"); sc.tap("set My 1", held=1.0)
    check(tag + "a finger on them does nothing", not meanwhile and not w.new() and w.levels() == pchost.BEFORE[n])
    w.looks("3-read-%d" % n)
    sc.tap("go")
    check(tag + "the button tries one step", w.new() == [(2, 0)] and w.heading() == "Trying one step", w.heading())
    check(tag + "while it tries it says what moves", one in w.told() and "About 5 seconds" in w.told(), w.told())
    w.shut(tag + "trying")
    w.looks("4-trying-%d" % n)
    w.finish()
    check(tag + "it worked: it says so, and what to do", "It works" in w.told(), w.told())
    check(tag + "everything opens", all(w.ready(*["set " + x for x in NAMES + OWN], "back")) and sc.get("columns", "enabled") and not sc.count("go"))
    check(tag + "nothing to compare yet", w.ready("compare") == [False])
    w.looks("5-open-%d" % n)
    check(tag + "the logic had to drop nothing", not host.dropped, host.dropped)
    # the car is on one of its own presets when it is read for the first time
    host.fresh(n)
    host.tell(); sc.wait(0.05)
    return w


def part_use(n):
    w = Walk(n)
    sc, host, tag = w.sc, w.host, "%d bands: " % n
    host.behind()
    host.tell(); sc.wait(0.05)
    before = pchost.BEFORE[n]
    for name in NAMES:
        w.new()
        sc.tap("set " + name)
        check(tag + name + " sends its %d levels and one set" % n, w.new() == wishes(TABLE[name][n]) + [(3, 0)])
        check(tag + name + ": the picture changes at once, and it says so", w.levels() == TABLE[name][n] and w.heading() == "Setting " + name, (w.levels(), w.heading()))
        if name in ("Rock", "Night"): w.shut(tag + "setting " + name)
        w.looks(tag + "setting " + name, False)
        w.finish()
        check(tag + name + " is set: its name, and its place is marked", w.heading() == name and [x for x in NAMES + OWN if sc.get("set " + x, "chosen")] == [name], w.heading())
        w.looks("6-%s-%d" % (name.lower(), n), name in ("Rock", "Podcast"))
    sc.tap("set Rock"); w.finish(); w.new()
    # a handle
    for band in range(n):
        old = w.levels()
        up = -3 if old[band] > 0 else 3
        meanwhile, (seen, says) = w.drag(band, up, way=(1, 2, up + 1))
        want = list(old); want[band] += up
        where = "%s Hz at " % ["100", "300", "1k", "3k", "10k"][band] if n == 5 else "Band %d at " % (band + 1)
        check(tag + "handle %d: nothing is sent while it moves, the picture follows" % (band + 1), not meanwhile and seen == want and says == where + ("+" if want[band] > 0 else "") + str(want[band]), (meanwhile, seen, says))
        check(tag + "handle %d: one set when the finger lifts" % (band + 1), w.new() == wishes(want) + [(3, 0)] and w.heading() == "Setting your change")
        if band == 1: w.shut(tag + "setting a handle")
        w.finish()
        check(tag + "handle %d: the car has it" % (band + 1), w.levels() == want and host.car == want, w.levels())
    check(tag + "it is called Changed, and says how to keep it", w.heading() == "Changed" and "Hold My 1, My 2 or My 3" in w.told(), (w.heading(), w.told()))
    w.looks("7-changed-%d" % n)
    for far, edge in ((30, 12), (-60, -12)):
        meanwhile, (seen, _) = w.drag(0, far)
        check(tag + "a handle stops at %d" % edge, seen[0] == edge and not meanwhile, seen)
        w.looks(tag + "a handle at %d" % edge, False)
        w.finish(); w.new()
    x, y = w.spots()[2]
    sc.press(x, y); sc.wait(0.05)
    check(tag + "a finger on a handle: it says which band, and its level", w.heading() == ("1k Hz at " if n == 5 else "Band 3 at ") + ("+" if w.levels()[2] > 0 else "") + str(w.levels()[2]), w.heading())
    w.looks("8-finger-%d" % n)
    sc.lift(x, y)
    check(tag + "a touch without a move sends nothing", not w.new())
    meanwhile, _ = w.drag(2, 0, way=(2, 4, -3))
    check(tag + "a handle that comes back to where it was sends nothing", not meanwhile and not w.new())
    # places of one's own
    now = w.levels()
    sc.tap("set My 1")
    check(tag + "an empty place says how to fill it and sends nothing", "Hold it" in w.told() and not w.new(), w.told())
    w.looks(tag + "an empty place", False)
    sc.tap("set My 1", held=1.0)
    check(tag + "holding it keeps the present sound", w.new() == wishes(now) + [(6, 0)] and host.own[0] == now, host.own)
    check(tag + "kept: it says so", w.heading() == "My 1" and "Kept as My 1" in w.told() and sc.get("set My 1", "chosen"), (w.heading(), w.told()))
    w.looks("9-kept-%d" % n)
    sc.tap("set My 1", held=1.0)
    check(tag + "keeping the same again is no trouble", "Kept as My 1" in w.told() and not host.busy); w.new()
    sc.tap("set Voice", held=1.2)
    check(tag + "a slow tap on a preset is a tap", w.new() == wishes(TABLE["Voice"][n]) + [(3, 0)])
    w.finish()
    sc.tap("set My 1")
    check(tag + "an own place is used with one command", w.new() == [(7, 0)] and w.heading() == "Setting My 1" and w.levels() == now)
    w.finish()
    check(tag + "the own place plays", w.heading() == "My 1" and host.car == now)
    keep_own = [list(o) for o in host.own]
    # a place that cannot be saved: the host leaves it as it was
    sc.tap("set Night"); w.finish(); w.new()
    save, pchost.PcHost.tell = pchost.PcHost.tell, lambda self: None
    sc.tap("set My 3", held=1.0)
    pchost.PcHost.tell = save
    host.own = keep_own
    host.commands = []
    sc.wait(1.7)
    check(tag + "a place that could not be saved: it says so", "My 3 could not be saved" in w.told() and w.heading() == "Night", w.told())
    # comparing
    sc.tap("compare")
    check(tag + "Compare asks for the values from before", w.new() == [(4, 0)] and w.levels() == before, w.levels())
    w.shut(tag + "going to the old sound")
    w.finish()
    check(tag + "comparing: it says what plays, and how to go back", w.heading() == "Your old sound, to compare" and "go back to Night" in w.told() and sc.get("compare", "chosen") and sc.get("curve", "plain"), (w.heading(), w.told()))
    w.looks("10-compare-%d" % n)
    meanwhile, _ = w.drag(1, 4)
    sc.tap("set My 2", held=1.0)
    check(tag + "comparing: handles are shut and nothing is kept", not meanwhile and not w.new() and "Tap Compare first" in w.told(), w.told())
    sc.tap("compare")
    check(tag + "Compare again goes back to the set", w.new() == wishes(TABLE["Night"][n]) + [(3, 0)])
    w.finish()
    check(tag + "back at the set", w.heading() == "Night" and not sc.get("compare", "chosen") and host.car == TABLE["Night"][n], w.heading())
    sc.tap("compare"); w.finish("different")
    check(tag + "Compare that did not work leaves the set", not sc.get("compare", "chosen") and host.car == TABLE["Night"][n])
    sc.tap("compare"); w.finish(); w.new()
    sc.tap("compare"); w.finish("different")
    check(tag + "the way back from comparing did not work: it can be tried again", sc.get("compare", "chosen") and w.ready("compare") == [True]); w.new()
    sc.tap("compare")
    check(tag + "... and it asks for the same set", w.new() == wishes(TABLE["Night"][n]) + [(3, 0)])
    w.finish()
    sc.tap("compare"); w.finish(); w.new()
    sc.tap("set Rock")
    check(tag + "a preset ends the comparison", w.new() == wishes(TABLE["Rock"][n]) + [(3, 0)])
    w.finish()
    check(tag + "the preset plays, nothing is compared", w.heading() == "Rock" and not sc.get("compare", "chosen"))
    sc.tap("back")
    check(tag + "the old sound goes back with one command", w.new() == [(4, 0)] and w.heading() == "Putting your old sound back")
    w.finish()
    check(tag + "the old sound is back", w.heading() == "Your old sound" and host.car == before and w.ready("compare", "back") == [False, True], w.heading())
    w.looks("11-back-%d" % n)
    check(tag + "the logic had to drop nothing", not host.dropped, host.dropped)
    # the bass boost: the first tap only reads and shows, the second one moves
    sc.tap("set Rock"); w.finish(); w.new()
    check(tag + "boost: off is marked", [bool(sc.get("boost " + x, "chosen")) for x in STEPS] == [True, False, False, False] and all(w.ready(*["boost " + x for x in STEPS])))
    sc.tap("boost Medium")
    check(tag + "boost, first tap: it asks the car and moves nothing", w.new() == [(8, 0)] and w.heading() == "Reading bass and subwoofer" and "Nothing is changed" in w.told(), (w.heading(), w.told()))
    w.shut(tag + "reading bass and subwoofer"); w.finish()
    check(tag + "boost, first tap: it shows what the car says", "bass +2, subwoofer -1" in w.told() and "tap the boost again" in w.told() and sc.get("boost Off", "chosen"), w.told())
    w.looks("13-boost-read-%d" % n)
    sc.tap("boost Medium")
    check(tag + "boost, second tap: it goes there", w.new() == [(9, 2)] and w.heading() == "Bass boost: Medium" and sc.get("boost Medium", "chosen"), w.heading())
    w.shut(tag + "setting the boost"); w.finish()
    check(tag + "boost: it is on, the preset stays, and it says how far", host.tone == [6, 5] and "bass +6, subwoofer +5" in w.told() and w.heading() == "Rock" and
          [bool(sc.get("boost " + x, "chosen")) for x in STEPS] == [False, False, True, False], (host.tone, w.told(), w.heading()))
    w.looks("14-boost-%d" % n)
    sc.tap("set Voice"); w.finish(); w.new()
    check(tag + "another preset leaves the boost on", host.boost == 2 and sc.get("boost Medium", "chosen"))
    sc.tap("compare"); w.finish()
    check(tag + "comparing: the old sound is without the boost", host.boost == 0 and host.tone == [2, -1] and not any(sc.get("boost " + x, "chosen") for x in STEPS), host.tone); w.new()
    sc.tap("boost High")
    check(tag + "comparing: the boost is shut", not w.new() and "Tap Compare first" in w.told(), w.told())
    sc.tap("compare"); w.new(); w.finish(); sc.wait(0.15)
    check(tag + "back from comparing: the boost comes back by itself", w.new() == [(9, 2)] and w.heading() == "Bass boost: Medium", w.heading()); w.finish()
    check(tag + "   and everything is as before", host.boost == 2 and w.heading() == "Voice", w.heading())
    sc.tap("compare"); w.finish(); w.new(); sc.tap("set Rock"); w.finish(); sc.wait(0.15); w.finish()
    check(tag + "a preset that ends the comparison brings the boost back as well", host.boost == 2 and w.heading() == "Rock", (host.boost, w.heading()))
    sc.tap("boost High"); w.finish("different")
    check(tag + "a boost that the car did not take: it says so and marks the one before", "did not take the boost" in w.told() and sc.get("boost Medium", "chosen"), w.told())
    sc.tap("boost Off"); w.finish()
    check(tag + "off: it says what they are again", host.tone == [2, -1] and "The boost is off: bass +2, subwoofer -1" in w.told(), w.told())
    host.deaf = 2; w.new(); sc.tap("boost Low"); w.finish()
    check(tag + "only one of the two reacts: it says which", "Only the bass reacts" in w.told() and host.tone == [4, -1], w.told())
    w.looks("15-boost-bass-only-%d" % n)
    host.deaf = 0; sc.tap("back"); w.finish()
    check(tag + "the old sound: without the boost", host.boost == 0 and host.car == before and w.heading() == "Your old sound", (host.boost, w.heading()))
    check(tag + "the boost made the logic drop nothing", not host.dropped, host.dropped)
    # the app was opened again
    host.behind(read=False)
    host.end, host.level, host.own = 0, [0] * 9, [now, [], []]
    fresh = Walk(n)
    fresh.host.fresh(n); fresh.host.behind(read=False); fresh.host.own = [now, [], []]
    fresh.host.tell(); fresh.sc.wait(0.05)
    sc = fresh.sc
    check(tag + "opened again: presets are open, levels are not shown before they are read", fresh.ready("set Rock", "set My 1", "go", "back", "compare") == [True, True, True, True, False] and not fresh.spots())
    check(tag + "opened again: it says so", fresh.heading() == "Not read since the start" and sc.get("go", "text") == "Read my sound", fresh.heading())
    fresh.looks("12-again-%d" % n)
    sc.tap("set My 2", held=1.0)
    check(tag + "opened again: nothing can be kept that was not read", not fresh.new() and "Read your sound first" in fresh.told(), fresh.told())
    sc.tap("set Rock")
    check(tag + "opened again: a preset works at once", fresh.new() == wishes(TABLE["Rock"][n]) + [(3, 0)])
    fresh.finish()
    check(tag + "opened again: and then everything is known", fresh.heading() == "Rock" and len(fresh.spots()) == n and fresh.ready("compare") == [True])
    check(tag + "opened again: no complaint of the screens", not sc.warnings, sc.warnings[:3])
    return w


def part_rest():
    """a five-band car with junk in the places of bands 6 to 9: nothing of it may show, be sent or be kept"""
    w = Walk(5)
    sc, host = w.sc, w.host
    for rest in ([99, -128, 127, 13], [-1, 12, -12, 7], [2147483647, -2147483648, 255, -13]):
        tag = "junk %s in bands 6 to 9: " % rest
        host.fresh(5); host.rest = rest; host.said = None
        sc.see(op="set", prop="heard", value=False)
        for name, v in (("mine", None), ("hint", "")): sc.see(op="set", prop=name, value=v)
        host.tell()
        bad, all_ = [], []

        def look(what):
            cs = w.new()
            all_.extend(cs)
            t = sc.texts()
            if w.levels() is not None and (len(w.levels()) != 5 or w.levels() != (host.target if host.busy and host.job == pchost.SET else host.car)): bad.append((what, w.levels()))
            if any(str(r) in x for r in rest if abs(r) > 12 for x in t) or any("Hz at" in x for x in t) or len(w.spots()) not in (0, 5): bad.append((what, t))
            if any(c == 5 and (v >> 6 > 4 or (v & 63) > 24 or v < 0) for c, v in cs): bad.append((what, cs))
            if sc.cut_off(): bad.append((what, sc.cut_off()))
        for what in ("go", "go", "set Rock", "set Voice"):
            sc.tap(what); look(what + " asked"); w.finish(); look(what)
        w.drag(4, 3); look("a handle"); w.finish(); look("a handle, set")
        now = w.levels()
        sc.tap("set My 2", held=1.0); look("kept")
        check(tag + "an own place has the five levels and nothing else", host.own[1] == now and len(now) == 5, host.own)
        for what in ("set Flat", "set My 2", "compare", "compare", "back", "compare"):
            if sc.count(what) and sc.get(what, "ready"): sc.tap(what); look(what + " asked"); w.finish(); look(what)
        sc.tap("set My 2"); w.finish(); w.new()
        sc.place(True); look("tile")
        name = sc.get("large", "text")
        sc.tap("tile 1"); look("tile asked"); w.finish(); look("tile set"); sc.place(False)
        check(tag + "nothing of it shows or is sent, in %d commands" % len(all_), not bad and len(all_) > 30 and name == "My 2", (bad[:2], name))
        check(tag + "the logic had to drop nothing", not host.dropped, host.dropped)
        w.looks("22-junk-above-5", rest[0] == 99)
    return w


def part_ends(n):
    w = Walk(n)
    sc, host = w.sc, w.host
    for end, words in NEXT.items():
        for job in ("read", "try", "set", "back"):
            tag = "%d bands, %s ends with %s: " % (n, job, end)
            host.fresh(n)
            if job in ("set", "back"): host.behind()
            elif job == "try": host.bands, host.level, host.end = n, host.nine(), 1
            sc.see(op="set", prop="heard", value=False)
            host.said = None
            host.tell(); sc.wait(0.03)
            sc.tap({"read": "go", "try": "go", "set": "set Rock", "back": "back"}[job])
            sent = w.new()
            if not host.busy: check(tag + "it was asked", False, (sent, sc.texts())); continue
            w.finish(end)
            told = w.told()
            want = "Try again" if job == "read" and end in ("send", "different") else words
            check(tag + "it names the way back only where there is one", "old sound back" not in told or w.ready("back") == [True], told)
            check(tag + "what to do next", want in told and told.count(".") <= 3, told)
            check(tag + "it is no longer called busy, and the car's levels show", "ing" not in w.heading().split(" ")[0] and (w.levels() is None or w.levels() == host.car), (w.heading(), w.levels()))
            check(tag + "one clear button, and it works", w.ready("go") == [True], sc.texts())
            check(tag + "the old sound can be put back once something was changed", bool(sc.count("back")) == bool(host.first) and (not host.first or w.ready("back") == [True]))
            check(tag + "the presets are %s" % ("open" if host.moved else "shut"), w.ready("set Rock") == [bool(host.moved)])
            w.looks("20-%s-%s-%d" % (end, job, n), job in ("read", "try") and n == 5)
            if host.first:
                w.new(); sc.tap("back")
                check(tag + "Put my old sound back works", w.new() == [(4, 0)] and host.busy)
                w.finish()
                check(tag + "and says that it is back", w.heading() in ("Your old sound", "Your sound now"), w.heading())
            else:
                w.new(); sc.tap("go")
                check(tag + "it can be asked again", w.new() in ([(1, 0)], [(2, 0)]))
                w.finish()
    # the first question of the first try goes wrong: nothing was changed, and there is nothing to put back
    for end in ("send", "different"):
        host.fresh(n); host.bands, host.level, host.job, host.end = n, host.nine(), pchost.TRY, pchost.ENDS[end]
        sc.see(op="set", prop="heard", value=False)
        host.said = None; host.tell(); sc.wait(0.05)
        check("%d bands: the first try ends with %s before anything moved: it says so, and to try again" % (n, end),
              not sc.count("back") and "Nothing was changed. Try again." in w.told(), (w.told(), sc.texts()))
    # read, and the car is on a preset of its own: the word comes before the try
    host.fresh(n)
    sc.see(op="set", prop="heard", value=False)
    host.said = None; host.tell()
    sc.tap("go"); host.finish()
    host.preset, host.level = 1, ([4, 6, -2, -2, -3] + [0] * 9)[:9]
    host.tell(); sc.wait(0.05)
    check("%d bands: on the car's own preset it asks for Custom before anything is tried" % n, "Custom (Personalizado)" in w.told() and w.heading() == "One of the car's own presets", (w.heading(), w.told()))
    w.looks("21-own-preset-%d" % n)
    host.moved = host.first = 1; host.level = (TABLE["Rock"][n] + [0] * 9)[:9]; host.tell(); sc.wait(0.03)
    check("%d bands: on the car's own preset none of ours is marked" % n, not any(sc.get("set " + x, "chosen") for x in NAMES))
    # a command that nothing comes back for
    host.fresh(n); host.behind(); host.said = None; host.tell(); w.new()
    deaf, host.busy = host.said, 1
    sc.tap("set Rock")
    check("%d bands: a command without an answer: it waits" % n, w.heading() == "Setting Rock")
    sc.wait(1.7)
    host.busy = 0
    check("%d bands: a command without an answer: it says so and opens again" % n, "did not start" in w.told() and w.ready("set Rock") == [True] and w.heading() == "Your old sound", (w.told(), w.heading()))
    host.dropped.clear()
    return w


def part_tile():
    w = Walk(5)
    sc, host = w.sc, w.host
    for height in (397, 576):
        tag = "tile of %d: " % height
        sc.place(True, height)
        host.fresh(5); host.said = None
        sc.see(op="set", prop="heard", value=False)
        host.tell(); sc.wait(0.05)
        t = sc.texts()
        check(tag + "before the try it only says to open the app", t == ["Sound", "Open the app to set it up."], t)
        w.looks("30-tile-first-%d" % height)
        asked = w.wide
        sc.tap("wider")
        check(tag + "a tap asks for the full screen, and nothing of the car", w.wide == asked + 1 and not w.new())
        host.behind(); host.tell(); sc.wait(0.05)
        check(tag + "the first four, and the present name", [sc.get("tile %d" % i, "text") for i in range(4)] == NAMES[:4] and sc.get("large", "text") == "Your old sound", sc.texts())
        w.looks("31-tile-%d" % height)
        for i in range(4):
            sc.tap("tile %d" % i)
            check(tag + NAMES[i] + " sends its levels and one set", w.new() == wishes(TABLE[NAMES[i]][5]) + [(3, 0)])
            check(tag + NAMES[i] + ": it says what goes on", sc.get("large", "text") == NAMES[i] and sc.get("brief", "text") == "Setting " + NAMES[i], sc.texts())
            w.shut(tag + "setting " + NAMES[i])
            w.looks("32-tile-setting-%d" % height, i == 1)
            w.finish()
            check(tag + NAMES[i] + " is set and marked", [bool(sc.get("tile %d" % k, "chosen")) for k in range(4)] == [k == i for k in range(4)])
            w.looks("33-tile-%s-%d" % (NAMES[i].lower(), height), i == 1)
        for end in NEXT:
            sc.tap("tile 2"); w.finish(end); w.new()
            check(tag + end + ": it says what to do", (NEXT[end] if end in ("custom", "build") else "Open the app to see what to do") in sc.get("brief", "text"), sc.get("brief", "text"))
            check(tag + end + ": the sets stay open", w.ready("tile 0") == [True])
            w.looks("34-tile-%s-%d" % (end, height), end in ("different", "custom"))
            sc.tap("tile 0"); w.finish()
        host.ready = 0; host.tell(); sc.wait(0.03)
        w.looks(tag + "not started", False)
        host.ready = 1; host.tell()
    # the four that were used last
    sc.place(False)
    for name in ("Rock", "Voice"): sc.tap("set " + name); w.finish()
    sc.place(True)
    four = [sc.get("tile %d" % i, "text") for i in range(4)]
    check("tile: a preset that was used comes in, for the one used longest ago, the others keep their places", "Voice" in four and "Rock" in four and len(set(four)) == 4 and sum(a == b for a, b in zip(four, NAMES[:4])) == 3, four)
    sc.place(False)
    sc.tap("set My 1", held=1.0); sc.tap("set Flat"); w.finish(); sc.tap("set My 1"); w.finish()
    for name in ("Night", "Highway", "Podcast"): sc.tap("set " + name); w.finish()
    sc.place(True)
    four = [sc.get("tile %d" % i, "text") for i in range(4)]
    check("tile: the four that were used last, own places too", set(four) == {"My 1", "Night", "Highway", "Podcast"}, four)
    w.new()
    i = four.index("My 1")
    sc.tap("tile %d" % i)
    check("tile: an own place is used with one command", w.new() == [(7, 0)], host.commands)
    w.finish()
    w.looks("35-tile-used", True)
    sc.place(False); sc.tap("compare"); w.finish(); sc.place(True)
    check("tile: while comparing it says the old sound plays", sc.get("large", "text") == "Your old sound" and not any(sc.get("tile %d" % k, "chosen") for k in range(4)), sc.texts())
    w.looks("36-tile-comparing", False)
    host.fresh(5); host.bands, host.level, host.end = 5, [0] * 9, 1; host.said = None; host.tell()
    check("the logic had to drop nothing", not host.dropped, host.dropped)
    # not ready, for long
    sc.place(False)
    host.ready = 0; host.tell(); sc.wait(0.05)
    check("before the file is read it says Starting and is shut", w.heading() == "Starting" and w.ready("go", "set Rock", "compare") == [False] * 3, w.heading())
    w.looks("37-starting", False)
    sc.see(op="set", prop="waited", value=7)
    check("a file that cannot be read: it says so", "cannot be read" in w.told(), w.told())
    w.looks("38-no-file", False)
    for junk in ("", "{", "null", "[]", "5", '{"ready":1,"bands":5}', '{"ready":1,"bands":7,"level":[1],"own":5,"begin":null,"moved":1}',
                 '{"ready":1,"bands":9,"level":[1,2],"own":[1,2,3],"begin":[],"moved":1,"first":1,"end":99}', '{"ready":"yes","bands":"5","level":["a","b","c","d","e"]}',
                 '{"ready":1,"bands":5,"level":["a",1,2,3,4],"own":[[],[],[]],"begin":[1,1,1,1,1,1,1,1,1],"moved":1,"first":1,"end":1}'):
        for tile in (False, True):
            sc.place(tile)
            sc.plane.setProperty("stateJson", junk)
            sc.wait(0.02)
    check("junk in the place of the state is no trouble", not sc.warnings, sc.warnings[:3])
    return w


def part_chance():
    """a person without a plan: 400 touches on each kind of car, and every job ends as chance wants"""
    w = Walk(5)
    sc, host = w.sc, w.host
    rnd = random.Random(20261228)
    for n in (5, 9):
        host.fresh(n); host.said = None
        host.rest = [99, -128, 127, 13]
        sc.see(op="set", prop="heard", value=False)
        for name, v in (("goal", None), ("mine", None), ("draft", None), ("hint", "")): sc.see(op="set", prop=name, value=v)
        sc.place(False); host.tell()
        bad, sets, tile = [], 0, False
        for k in range(400):
            what = rnd.random()
            if what < 0.05: tile = not tile; sc.place(tile)
            elif what < 0.25 and not tile and w.spots():
                x, y = rnd.choice(w.spots())
                sc.press(x, y)
                for _ in range(rnd.randint(0, 3)): sc.slide(x + rnd.randint(-60, 60), y + rnd.randint(-250, 250))
                if rnd.random() < 0.2: host.finish()
                sc.lift(x, y)
            else:
                names = ["go", "back", "compare"] + ["set " + x for x in NAMES + OWN] if not tile else ["tile %d" % i for i in range(4)] + ["wider"]
                b = rnd.choice([x for x in names if sc.count(x)])
                sc.tap(b, held=0.9 if b[4:] in OWN and rnd.random() < 0.3 else 0)
            for c, v in w.new():
                if c == 5 and not (0 <= v >> 6 < n and 0 <= (v & 63) <= 24): bad.append(("a wish out of range", c, v))
                if c in (3, 7, 4): sets += 1
            if host.dropped: bad.append((k, "the logic dropped", host.dropped)); host.dropped = []
            if rnd.random() < 0.7:
                host.fate = [rnd.choice([1] * 8 + list(range(2, 12)))]
                host.finish()
            if k % 5 == 0:
                cut = sc.cut_off()
                if cut: bad.append((k, cut, sc.texts()))
            if not host.busy and not tile and w.levels() is not None and w.levels() != host.car: bad.append((k, "shows", w.levels(), "the car has", host.car))
            if bad: break
        host.finish()
        check("%d bands: 400 touches by chance, %d sets: nothing dropped, nothing out of range, nothing cut off, the picture is what the car has" % (n, sets), not bad and sets > 30, bad[:2])
    return w


def run(part):
    if part == "tables": w = part_tables()
    elif part == "tile": w = part_tile()
    elif part == "chance": w = part_chance()
    elif part == "rest": w = part_rest()
    else: w = {"first": part_first, "use": part_use, "ends": part_ends}[part[:-1]](int(part[-1]))
    check(part + ": no complaint of the screens", not w.sc.warnings, w.sc.warnings[:3])
    check(part + ": every tap found its button", not w.sc.missed, w.sc.missed[:2])
    print("part %s, Qt %s: %d checks, %d failed%s" % (part, qVersion(), count, len(failed), "; no pictures (Qt 5 off the screen)" if w.sc.blind else ""))
    sys.stdout.flush()
    os._exit(1 if failed else 0)


def main():
    parts = [a for a in sys.argv[1:] if a in PARTS]
    if len(parts) == 1: run(parts[0])
    if not parts: shutil.rmtree(SHOTS, ignore_errors=True)
    os.makedirs(SHOTS, exist_ok=True)
    waiting, busy, total, bad = list(parts or PARTS), [], 0, []
    while waiting or busy:
        while waiting and len(busy) < AT_ONCE:
            p = waiting.pop(0)
            busy.append((p, subprocess.Popen([sys.executable, os.path.abspath(__file__), p], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
        p, job = busy.pop(0)
        out = job.communicate()[0]
        print(out, end="")
        end = re.search(r"^part %s, Qt \S+: (\d+) checks, (\d+) failed" % p, out, re.M)
        total += int(end.group(1)) if end else 0
        bad += [x for x in out.split("\n") if x.startswith("FAIL")] if end else ["part %s did not come to its end" % p]
    print("Qt %s: %d checks, %d failed" % (qVersion(), total, len(bad)))
    for b in bad: print("  " + b[:300])
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
