#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Tests of the arithmetic the screens do themselves (qml/Wiki.js) and of the questions they put to their engine
(qml/Probe.js with core/probe.c), in a JavaScript engine of this PC's Qt and against Python's own mathematics.

In a car, version 0.2.0 showed most places at "10 m N": it worked distances out with the engine's Math functions.
Since 0.2.1 Wiki.js uses + - * / only. This file checks that arithmetic against Python on many pairs of positions,
checks that it gives the same with every Math function of the engine put out of order, and checks that no file of
qml/ but Probe.js calls them.

    python3 tests/test_maths.py        needs: make pc, and PySide6 or PySide2

tests/sample/niteroi-19.json holds the 19 titles and coordinates that Wikipedia gave around Niterói on 2026-12-27
(facts; the page numbers are made up and the texts are left empty). The distances are taken from the middle of
Niterói, not from where any car stood."""
import json
import math
import os
import random
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import lint51  # noqa: E402
import pchost  # noqa: E402

try:
    from PySide6.QtCore import QCoreApplication, qVersion
    from PySide6.QtQml import QJSEngine
except ImportError:
    from PySide2.QtCore import QCoreApplication, qVersion
    from PySide2.QtQml import QJSEngine

failed = []
FORBIDDEN = ["sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sqrt", "pow", "exp", "log", "PI"]
MIDDLE = (-22.8959, -43.1240)


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)[:300]))
    if not ok:
        failed.append(what)


def source(name):
    with open(os.path.join(HERE, "qml", name), encoding="utf-8") as f:
        return f.read().replace(".pragma library", "")


class Engine:
    """Wiki.js and Probe.js in one engine each way: W.* and P.*"""

    def __init__(self, before=""):
        self.js = QJSEngine()
        for name, text in (("W", source("Wiki.js")), ("P", source("Probe.js"))):
            names = sorted(set(re.findall(r"^(?:function|var) ([A-Za-z_]\w*)", text, re.M)))
            body = "var %s = (function () {\n%s\n%s\nreturn { %s } })()" % (name, before, text, ", ".join("%s: %s" % (n, n) for n in names))
            r = self.js.evaluate(body, name)
            if r.isError():
                raise SystemExit("%s.js does not run here: %s" % (name, r.toString()))

    def many(self, call, rows):
        """call(row...) for every row, in one go; None for what is not a finite number"""
        self.js.globalObject().setProperty("ROWS", self.js.evaluate("(" + json.dumps(rows) + ")"))
        r = self.js.evaluate("JSON.stringify(ROWS.map(function (r) { var v = (%s).apply(null, r); return typeof v === 'number' && isFinite(v) ? v : null }))" % call)
        if r.isError():
            raise SystemExit("%s: %s" % (call, r.toString()))
        return json.loads(r.toString())

    def one(self, code):
        r = self.js.evaluate(code)
        if r.isError():
            raise SystemExit("%s: %s" % (code, r.toString()))
        return r.toVariant()


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371000 * math.asin(min(1, math.sqrt(h)))


def compass(lat1, lon1, lat2, lon2):
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    return math.degrees(math.atan2(math.sin(dl) * math.cos(p2), math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl))) % 360


def apart(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def step(lat, lon, metres, heading):
    """a second position that far away, roughly; exact enough to choose pairs with"""
    dy, dx = metres * math.cos(math.radians(heading)), metres * math.sin(math.radians(heading))
    lon2 = lon + dx / (111195 * max(0.02, math.cos(math.radians(lat))))
    return min(89.9, max(-89.9, lat + dy / 111195)), (lon2 + 180) % 360 - 180


def pairs_near(rng, n):
    out = []
    for _ in range(n):
        lat, lon = rng.uniform(-85, 85), rng.uniform(-180, 180)
        metres = 10 ** rng.uniform(-1, math.log10(50000))            # 10 cm to 50 km, every size as often
        out.append([lat, lon, *step(lat, lon, metres, rng.uniform(0, 360))])
    return out


def judge(what, rows, dist, bear, far_only=False):
    worst_rel = worst_m = worst_deg = 0.0
    bad = []
    for row, d, b in zip(rows, dist, bear):
        want, turn = haversine(*row), compass(*row)
        if d is None or b is None:
            bad.append((row, d, b))
            continue
        if want < 400 and not far_only:
            worst_m = max(worst_m, abs(d - want))
            if abs(d - want) > 2:
                bad.append((row, d, want))
        if want >= 400 or far_only:
            worst_rel = max(worst_rel, abs(d - want) / want)
            if abs(d - want) > 0.005 * want:
                bad.append((row, d, want))
        if want > 1:                        # under a metre a direction means nothing
            worst_deg = max(worst_deg, apart(b, turn))
            if apart(b, turn) > 1:
                bad.append((row, b, turn))
        if not 0 <= b < 360:
            bad.append((row, "direction", b))
    check("%s: %d pairs, distance within 0.5 %% (worst %.6f %%)%s, direction within 1 degree (worst %.6f)" % (
        what, len(rows), worst_rel * 100, "" if far_only else " and within 2 m under 400 m (worst %.6f m)" % worst_m, worst_deg), not bad, bad[:3])


def main():
    QCoreApplication.instance() or QCoreApplication(sys.argv)
    rng = random.Random(20261228)
    e = Engine()
    print("the JavaScript engine of Qt %s" % qVersion())

    # ---- the pieces
    xs = [[10 ** rng.uniform(-20, 20)] for _ in range(4000)] + [[0], [1], [4], [0.25], [2], [1e-300], [1e300]]
    got = e.many("W.root", xs)
    check("root: %d numbers from 1e-20 to 1e20 within 1 part in 1e12 of Python's square root" % len(xs),
          all(g is not None and abs(g - math.sqrt(x[0])) <= 1e-12 * math.sqrt(x[0]) for x, g in zip(xs, got)))
    check("root of nought, of a negative number and of what is no number is 0", e.one("[W.root(0), W.root(-4), W.root(0 / 0), W.root(1 / 0)].join()") == "0,0,0,0")
    xs = [[rng.uniform(-700, 700)] for _ in range(4000)] + [[0], [math.pi], [-math.pi], [math.pi / 2], [-math.pi / 2], [1e-9], [-1e-9]]
    got, cot = e.many("W.sine", xs), e.many("W.cosine", xs)
    check("sine and cosine: %d angles from -700 to 700 radians within 1e-9" % len(xs),
          all(abs(g - math.sin(x[0])) <= 1e-9 and abs(c - math.cos(x[0])) <= 1e-9 for x, g, c in zip(xs, got, cot)))
    check("a small sine keeps its digits: sine(1e-7) to 14 places of its own size", abs(e.one("W.sine(1e-7)") - math.sin(1e-7)) < 1e-21)
    xs = [[rng.uniform(0, 1)] for _ in range(4000)] + [[0], [1], [0.5], [0.5000001], [1e-9], [0.999999999]]
    got = e.many("W.arcsine", xs)
    check("arcsine: %d numbers from 0 to 1 within 1e-6" % len(xs), all(abs(g - math.asin(x[0])) <= 1e-6 for x, g in zip(xs, got)),
          max(abs(g - math.asin(x[0])) for x, g in zip(xs, got)))
    xs = [[rng.uniform(-5, 5), rng.uniform(-5, 5)] for _ in range(4000)] + [[0, 1], [1, 0], [0, -1], [-1, 0], [1, 1], [-1, -1], [1e-9, 1], [1, 1e-9], [-0.0, -1]]
    got = e.many("W.angle", xs)
    check("angle: %d points within 1e-7 of Python's atan2" % len(xs), all(min(abs(g - math.atan2(*x)), 2 * math.pi - abs(g - math.atan2(*x))) <= 1e-7 for x, g in zip(xs, got)))
    check("whole() rounds as the old Math.round did for what is shown", e.one("[W.whole(0.4), W.whole(0.5), W.whole(1.5), W.whole(2.49), W.whole(-0.6), W.whole(8.5)].join()") == "0,1,2,2,-1,9")

    # ---- distance and direction against Python
    rows = pairs_near(rng, 20000)
    judge("near pairs, 10 cm to 50 km, latitudes to 85", rows, e.many("W.distance", rows), e.many("W.bearing", rows))
    rows = []
    while len(rows) < 4000:
        r = [rng.uniform(-89, 89), rng.uniform(-180, 180), rng.uniform(-89, 89), rng.uniform(-180, 180)]
        if 1000 < haversine(*r) < 19000000:       # not the other side of the world, where every direction is right
            rows.append(r)
    judge("pairs anywhere on the globe", rows, e.many("W.distance", rows), e.many("W.bearing", rows), far_only=True)
    rows = [[0, 179.99, 0, -179.99], [0, -179.99, 0, 179.99], [60, 179.999, 60.001, -179.999], [-22.9, 179.9995, -22.9, -179.9995]]
    judge("pairs across the date line", rows, e.many("W.distance", rows), e.many("W.bearing", rows))
    rows = [[10, 20, 10, 20], [-22.9, -43.1, -22.9, -43.1], [0, 0, 0, 0], [89.9, 10, 89.9, 10]]
    check("the same position twice: 0 m and direction 0, never not-a-number", e.many("W.distance", rows) == [0] * 4 and e.many("W.bearing", rows) == [0] * 4,
          (e.many("W.distance", rows), e.many("W.bearing", rows)))
    odd = e.one("JSON.stringify([W.distance(0 / 0, 1, 2, 3), W.bearing(1, 0 / 0, 2, 3), W.distance(1, 2, 3, 1 / 0), W.far(W.distance(1, 2, 0 / 0, 3), 'en', false)])")
    check("positions that are no numbers give 0, and a line that can be shown", json.loads(odd) == [0, 0, 0, "10 m"], odd)
    north = e.many("W.bearing", [[10, 20, 10.01, 20], [10, 20, 10, 20.01], [10, 20, 9.99, 20], [10, 20, 10, 19.99]])
    check("north, east, south, west come out as 0, 90, 180, 270", all(apart(a, b) < 0.01 for a, b in zip(north, (0, 90, 180, 270))), north)

    # ---- the dial: a place at its direction, on a root scale, and the distances at the rings where no place is
    rows = [[rng.uniform(0, 12000), rng.uniform(0, 360), 10000, 150] for _ in range(2000)]
    got = json.loads(e.one("JSON.stringify(%s.map(function (r) { return W.spot.apply(null, r) }))" % json.dumps(rows)))
    check("a place stands on the dial at its true direction, on a root scale, and never outside it",
          all(abs(g["x"] - min(1, math.sqrt(d / m)) * s * math.sin(math.radians(a))) < 1e-4 and abs(g["y"] + min(1, math.sqrt(d / m)) * s * math.cos(math.radians(a))) < 1e-4
              for (d, a, m, s), g in zip(rows, got)))
    check("a place with no distance stands on the car", e.one("JSON.stringify(W.spot(0 / 0, 90, 10000, 150))") == '{"r":0,"x":0,"y":0}', e.one("JSON.stringify(W.spot(0 / 0, 90, 10000, 150))"))
    few = [dict(dist=5000, bearing=135), dict(dist=1000, bearing=121), dict(dist=9900, bearing=149)]
    at = e.one("W.clear(%s, 10000, 150, [0.1, 0.5, 1])" % json.dumps(few))
    check("the distances at the rings keep clear of the places", at == 60 and e.one("W.clear([], 10000, 150, [0.1, 0.5, 1])") == 135, at)
    full = [dict(dist=d, bearing=b) for d in (1000, 5000, 10000) for b in range(0, 360, 10)]
    check("and stand somewhere on a dial full of places", 0 < e.one("W.clear(%s, 10000, 150, [0.1, 0.5, 1])" % json.dumps(full)) < 360)
    check("every direction has its name, up to the last degree", e.one("[0, 22, 23, 90, 180, 270, 337, 338, 359.99].map(function (d) { return W.cardinal(d, 'en') }).join()") == "N,N,NE,E,S,W,NW,N,N")

    # ---- the 19 places Wikipedia gave around Niterói, from the middle of the town
    with open(os.path.join(HERE, "tests", "sample", "niteroi-19.json"), encoding="utf-8") as f:
        answer = json.load(f)
    e.js.globalObject().setProperty("ANSWER", e.js.evaluate("(" + json.dumps(answer) + ")"))
    built = json.loads(e.one("JSON.stringify(W.build(ANSWER, %r, %r))" % MIDDLE))
    pages = {p["title"]: p["coordinates"][0] for p in answer["query"]["pages"]}
    wrong = [(it["title"], it["dist"], haversine(*MIDDLE, pages[it["title"]]["lat"], pages[it["title"]]["lon"])) for it in built
             if abs(it["dist"] - haversine(*MIDDLE, pages[it["title"]]["lat"], pages[it["title"]]["lon"])) > 2
             or apart(it["bearing"], compass(*MIDDLE, pages[it["title"]]["lat"], pages[it["title"]]["lon"])) > 1]
    check("the 19 places of Niterói: every distance within 2 m and every direction within 1 degree of Python's", len(built) == 19 and not wrong, wrong[:3])
    check("they are listed nearest first, and no two at the same distance", all(a["dist"] < b["dist"] for a, b in zip(built, built[1:])), [round(b["dist"]) for b in built])
    shown = json.loads(e.one("JSON.stringify(W.build(ANSWER, %r, %r).map(function (p) { return W.far(p.dist, 'pt', false) + ' ' + W.cardinal(p.bearing, 'pt') }))" % MIDDLE))
    check("what the list would show for them: 19 lines, not one \"10 m\"", len(shown) == 19 and not any(s.startswith("10 m") for s in shown), shown[:6])
    print("      " + " | ".join(shown[:7]))

    # ---- the same with the engine's own functions out of order: nothing that is shown may depend on them
    broken = Engine(before="var Math = { PI: 0, E: 0 }; " + " ".join("Math.%s = function () { return 0 };" % n for n in
                    ("sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sqrt", "pow", "exp", "log", "round", "floor", "ceil", "abs", "max", "min")))
    rows = pairs_near(rng, 2000)
    check("with every Math function answering 0, 2000 pairs give the very same distances and directions",
          broken.many("W.distance", rows) == e.many("W.distance", rows) and broken.many("W.bearing", rows) == e.many("W.bearing", rows))
    check("and the same lines for the 19 places",
          json.loads(broken.one("JSON.stringify(W.build(%s, %r, %r).map(function (p) { return W.far(p.dist, 'pt', false) + ' ' + W.cardinal(p.bearing, 'pt') }))" % (json.dumps(answer), *MIDDLE))) == shown)
    check("and the same ages and miles", broken.one("[W.age('en', 200), W.age('en', 7300), W.far(12345, 'en', true), W.far(123456, 'en', true), W.far(333, 'en', false)].join('|')")
          == e.one("[W.age('en', 200), W.age('en', 7300), W.far(12345, 'en', true), W.far(123456, 'en', true), W.far(333, 'en', false)].join('|')"))

    # ---- no file of qml/ but Probe.js calls them
    names = "|".join(FORBIDDEN)
    used = {}
    for name in sorted(os.listdir(os.path.join(HERE, "qml"))):
        if name.endswith((".qml", ".js")):
            code = lint51.Bare(open(os.path.join(HERE, "qml", name), encoding="utf-8").read()).code
            hits = sorted(set(re.findall(r"\bMath\s*\.\s*(%s)\b" % names, code)))
            if hits:
                used[name] = hits
    check("only Probe.js calls the engine's sin, cos, tan, asin, acos, atan, atan2, sqrt, pow, exp, log or PI", list(used) == ["Probe.js"], used)
    check("the lint finds nothing in qml/", lint51.lint() == [], lint51.lint()[:3])
    with tempfile.TemporaryDirectory() as d:
        for name in os.listdir(os.path.join(HERE, "qml")):
            if name.endswith((".qml", ".js")):
                with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                    f.write(open(os.path.join(HERE, "qml", name), encoding="utf-8").read() + ("\nfunction slip(a) { return Math.atan2(a, 1) * Math.PI }\n" if name == "Wiki.js" else ""))
        found = lint51.lint(d)
        check("the lint refuses such a call in any other file", len(found) == 2 and all("Wiki.js" in f and "Math." in f for f in found), found)

    # ---- the questions to the engine, and what the logic writes about the answers
    count = int(e.one("P.QUESTIONS.length"))
    with tempfile.TemporaryDirectory() as d:
        log = os.path.join(d, "log.txt")
        core = pchost.Core(os.path.join(d, "settings.txt"), log)
        before = core.state()
        for i in range(count):
            core.command(100 + i, int(e.one("P.ask(%d)" % i)))
        lines = [ln for ln in open(log, encoding="utf-8").read().splitlines() if ln.startswith("[maths]")]
        check("the logic knows as many questions as the screens ask (%d)" % count, core.c.nb_probe_count() == count, core.c.nb_probe_count())
        check("on this PC's engine every answer is the expected one: %d lines ending in ok" % count,
              len(lines) == count + 1 and all(ln.endswith(" ok") for ln in lines[:-1]), [ln for ln in lines if not ln.endswith(" ok")][:3])
        check("and the last line sums it up", lines[-1] == "[maths] %d of %d questions answered, 0 wrong: this engine's own arithmetic does what it should" % (count, count), lines[-1:])
        check("a line reads as the example: number, question, answer, expected, ok", "[maths] 08 Math.cos(-0.4) = 0.921060994 expected 0.921060994 ok" in lines, lines[8:9])
        check("the questions change nothing of the state", core.state() == before)

        # an engine as the car's may be: its answers are told apart
        open(log, "w").close()
        broken_answers = [int(broken.one("P.ask(%d)" % i)) for i in range(count)]
        for i, v in enumerate(broken_answers):
            core.command(100 + i, v)
        lines = [ln for ln in open(log, encoding="utf-8").read().splitlines() if ln.startswith("[maths]")]
        wrong_lines = [ln for ln in lines[:-1] if ln.endswith(" WRONG")]
        check("with the Math functions answering 0 the log says WRONG for them and ok for plain arithmetic",
              len(wrong_lines) >= 20 and "[maths] 19 1 / 3 = 0.333333333 expected 0.333333333 ok" in lines and "[maths] 10 Math.sqrt(2) = 0.000000000 expected 1.414213562 WRONG" in lines,
              (len(wrong_lines), lines[10:11]))
        check("and the sum counts them", lines[-1] == "[maths] %d of %d questions answered, %d WRONG: this engine's own arithmetic cannot be relied on" % (count, count, len(wrong_lines)), lines[-1:])
        open(log, "w").close()
        for i, v in enumerate((-2147483648, -2147483647, -2147483646, 2147483647)):
            core.command(100 + i, v)
        lines = open(log, encoding="utf-8").read().splitlines()
        check("answers that are no numbers are named: not a number, no number, an error, too large",
              [ln.split(" = ")[1].split(" expected")[0] for ln in lines] == ["not a number", "no number at all", "an error was thrown", "more than 2.147 either way"]
              and all(ln.endswith("WRONG") for ln in lines), lines)

        # the first places of a list by the old formulas
        open(log, "w").close()
        e.js.globalObject().setProperty("ITEMS", e.js.evaluate("W.build(ANSWER, %r, %r)" % MIDDLE))
        parts = json.loads(e.one("JSON.stringify(P.compare(ITEMS, %r, %r))" % MIDDLE))
        check("on this PC the old formulas agree with the shown list: 100 %% and 0 degrees for five places",
              len(parts) == 5 and all(p // 1000000 == 100 and p // 1000 % 1000 == 0 for p in parts), parts)
        parts_broken = json.loads(broken.one("JSON.stringify(P.compare(W.build(%s, %r, %r), %r, %r))" % (json.dumps(answer), *MIDDLE, *MIDDLE)))
        for i, p in enumerate(parts + parts_broken):
            core.command(200 + i % 5, p)
        lines = open(log, encoding="utf-8").read().splitlines()
        check("a line for each: band, percentage, degrees", len(lines) == 10 and lines[0].startswith("[maths] place 1 of a list, ") and
              lines[0].endswith(": the 0.2.0 distance is 100 % of the shown one, its direction 0 degrees off"), lines[:1])
        check("and an engine that answers 0 shows as 0 %", all(": the 0.2.0 distance is 0 % of the shown one" in ln for ln in lines[5:]), lines[5:6])
        text = "\n".join(lines)
        check("no line of them holds a place's name or a coordinate", not any(t in text for t in pages) and not re.search(r"-?\d{1,3}\.\d{3,}", text), text[:200])
        open(log, "w").close()
        for i, v in enumerate((998000002, 997181001, 999181000, 250090001)):
            core.command(200 + i, v)
        said = [ln.split(" away: ")[1] for ln in open(log, encoding="utf-8").read().splitlines()]
        check("old distances that are no number, far too large or an error are named so, and a direction that is none",
              said == ["the 0.2.0 distance is not a number, its direction 0 degrees off", "the 0.2.0 distance is more than 9 times the shown one, its direction not a number",
                       "the 0.2.0 distance is an error, its direction not a number", "the 0.2.0 distance is 250 % of the shown one, its direction 90 degrees off"], said)
        check("what the screens send for an answer that is no number, no number at all, too large, and for plain ones",
              e.one("[P.scaled(0 / 0), P.scaled('1'), P.scaled(3), P.scaled(-3), P.scaled(0.5), P.scaled(-0.25), P.scaled(1e-10), P.ask(999)].join()")
              == "-2147483648,-2147483647,2147483647,2147483647,500000000,-250000000,0,-2147483646")
        nan_items = "[{ lat: 1, lon: 1, dist: 0 / 0, bearing: 0 / 0 }, { lat: 0 / 0, lon: 1, dist: 100, bearing: 10 }, { lat: 1, lon: 1.01, dist: 0, bearing: 0 }]"
        check("the comparison names places it cannot work with, and never fails", json.loads(e.one("JSON.stringify(P.compare(%s, 1, 1))" % nan_items))
              == [100181002, 998181000, 997090000], e.one("JSON.stringify(P.compare(%s, 1, 1))" % nan_items))
        open(log, "w").close()
        for what in (99, 139, 199, 205, 100 + count):
            core.command(what, 5)
        check("commands beside the two ranges write nothing", open(log, encoding="utf-8").read() == "")

    print("all of it holds on Qt %s" % qVersion() if not failed else "%d FAILED: %s" % (len(failed), "; ".join(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
