#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Tests of the app's logic (core/, C) through its PC library: no screen, no network, exact times.

    python tests/test_core.py        needs: make pc"""
import ctypes
import json
import math
import random
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import pchost  # noqa: E402
from pchost import CMD_LANG, CMD_ONLINE, CMD_RADIUS, CMD_REFRESH, CMD_SWAP, framed  # noqa: E402

failed = []
HOME = (-22.8959, -43.1240)
BODY = open(os.path.join(HERE, "tests", "sample", "nearby-pt.json"), "rb").read()
NOW = 1798345000.0


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)[:300]))
    if not ok:
        failed.append(what)


class Unit:
    """a core with a clock and a car that the test moves by hand"""

    def __init__(self, folder=None):
        self.folder = folder or tempfile.mkdtemp(prefix="nearby-core-")
        self.core = pchost.Core(os.path.join(self.folder, "settings.txt"))
        self.ticks, self.gps, self.pos = 1000, "fix", list(HOME)
        self.beat()

    def beat(self, ms=500):
        self.ticks = (self.ticks + ms) & 0xFFFFFFFF
        self.core.beat(NOW + self.ticks / 1000, self.ticks, self.gps, self.pos[0], self.pos[1], NOW)

    def state(self):
        return json.loads(self.core.state())

    def nearby(self):
        return json.loads(self.core.nearby()[0])

    def wait_request(self, most_ms):
        """beats until a request is due; how long it took, or None"""
        for t in range(0, most_ms + 1, 500):
            r = self.core.request()
            if r:
                return t, r
            self.beat()
        return None

    def online_with_list(self):
        self.core.command(CMD_ONLINE, 1)
        self.beat()
        r = self.core.request()
        self.core.fetched("", framed(BODY, 0))
        self.beat()
        return r


def main():
    # ---- the first day
    u = Unit()
    s = u.state()
    check("first day: offline, English, 10 km, no position asked", s["online"] is False and s["lang"] == "en" and s["radius"] == 10000 and s["pos"]["state"] == "off", s)
    check("offline: nothing is asked of Wikipedia", u.core.request() is None and u.wait_request(30000) is None)
    check("offline: the car is not to be asked for its position", u.core.c.nb_wants_position() == 0)
    check("the state names the version", s["version"] == "0.2.0-beta", s.get("version"))
    check("no list yet", u.nearby()["data"] is None)

    # ---- settings
    u.core.command(CMD_LANG, 0); u.core.command(CMD_RADIUS, 5000); u.core.command(CMD_SWAP, 1); u.core.command(CMD_ONLINE, 1)
    u.core.command(CMD_LANG, 7); u.core.command(CMD_LANG, -1); u.core.command(CMD_RADIUS, 1234); u.core.command(99, 1)
    u.beat()
    s = u.state()
    check("settings are taken, nonsense is not", (s["lang"], s["radius"], s["swap"], s["online"]) == ("pt", 5000, True, True), s)
    again = Unit(u.folder)
    s2 = again.state()
    check("settings survive a restart", (s2["lang"], s2["radius"], s2["swap"], s2["online"]) == ("pt", 5000, True, True), s2)
    check("with latitude and longitude exchanged the state says them so", abs(s2["pos"]["lat"] - HOME[1]) < 1e-6 and abs(s2["pos"]["lon"] - HOME[0]) < 1e-6, s2["pos"])
    open(os.path.join(u.folder, "settings.txt"), "w").write("online=9\nlang=banana\nradius=77\n\x00\xff garbage")
    s3 = Unit(u.folder).state()
    check("a damaged settings file gives the first-day settings", (s3["lang"], s3["radius"], s3["online"]) == ("en", 10000, False), s3)

    # ---- the request
    u = Unit()
    u.core.command(CMD_LANG, 0)
    u.core.command(CMD_ONLINE, 1)
    check("online: now the car may be asked", u.core.c.nb_wants_position() == 1)
    u.gps = "asked"; u.beat()
    check("no position, no request", u.state()["pos"]["state"] == "asked" and u.core.request() is None)
    u.gps = "missing"; u.beat()
    check("a unit without a position: no request", u.state()["pos"]["state"] == "missing" and u.core.request() is None)
    u.gps = "fix"; u.beat()
    r = u.core.request()
    check("with a position the first request goes at once", r is not None, r)
    host, path = r
    check("to the Wikipedia of the chosen language", host == "pt.wikipedia.org", host)
    check("with the position rounded to three decimals", "ggscoord=-22.896%7C-43.124&" in path, path)
    check("the whole request", path == "/w/api.php?action=query&format=json&formatversion=2&generator=geosearch&ggscoord=-22.896%7C-43.124&ggsradius=10000&ggslimit=20"
          "&prop=coordinates%7Cdescription%7Cextracts&colimit=20&exintro=1&explaintext=1&exsentences=4&exlimit=20", path)
    check("while it is out the state says so, and no second one goes", u.state()["busy"] == "nearby" and u.core.request() is None)
    u.core.fetched("", framed(BODY, 0))
    u.beat()
    n, s = u.nearby(), u.state()
    check("the answer is kept as it came", n["data"] == json.loads(BODY) and n["lang"] == "pt" and n["radius"] == 10000 and abs(n["lat"] + 22.896) < 1e-9, {k: n[k] for k in n if k != "data"})
    check("and the state is clean", s["busy"] == "" and s["error"] == "" and s["tries"] == 1 and s["stamp"] == n["stamp"], s)

    # ---- when it asks again
    check("parked: no new request in two minutes", u.wait_request(120000) is None)
    u.pos = [HOME[0] + 0.005, HOME[1]]          # 550 m north; a tenth of 10 km is the limit
    u.beat()
    check("550 m further: not yet", u.wait_request(60000) is None)
    u.pos = [HOME[0] + 0.011, HOME[1]]          # 1.2 km
    u.beat()
    got = u.wait_request(60000)
    check("1.2 km further: a new request, at once after so long", got is not None and got[0] <= 500 and "ggscoord=-22.885%7C" in got[1][1], got)
    u.core.fetched("", framed(BODY, 1))
    u.beat()
    check("an answer in chunks is read the same", u.nearby()["data"] == json.loads(BODY))
    u.core.command(CMD_LANG, 1)
    u.beat()
    got = u.wait_request(60000)
    check("another language: asked again after 5 s", got is not None and 4000 <= got[0] <= 5500 and got[1][0] == "en.wikipedia.org", got)
    u.core.fetched("no connection (10013)", b"")
    u.beat()
    s = u.state()
    check("a failure: the reason is kept, the list stays", s["error"] == "no connection (10013)" and u.nearby()["data"] is not None and s["tries"] == 3, s)
    got = u.wait_request(60000)
    check("after a failure it waits 20 s", got is not None and 19000 <= got[0] <= 20500, got)
    u.core.fetched("", framed(BODY, 2))
    u.beat()
    check("an answer that ends with the line is read, and the error is gone", u.state()["error"] == "" and u.nearby()["lang"] == "en")
    u.core.command(CMD_REFRESH, 0)
    got = u.wait_request(60000)
    check("refresh: after 3 s", got is not None and 2500 <= got[0] <= 3500, got)
    u.core.command(CMD_ONLINE, 0)
    u.core.fetched("", framed(BODY, 0))
    u.beat()
    check("going offline while a request is out: nothing of it is kept", u.nearby()["data"] is None and u.state()["pos"]["state"] == "off" and u.state()["busy"] == "")
    u.core.fetched("", framed(BODY, 0))
    check("an answer nobody asked for changes nothing while offline", u.nearby()["data"] is None)
    v = Unit()
    v.core.command(CMD_LANG, 0)
    v.online_with_list()
    before = (v.state()["stamp"], v.state()["tries"], v.nearby())
    v.core.fetched("", framed(b'{"query":{"pages":[]}}', 0))
    v.core.fetched("no connection (1)", b"")
    v.beat()
    check("online and with a list, an answer nobody asked for changes nothing either",
          (v.state()["stamp"], v.state()["tries"], v.nearby()) == before and v.state()["error"] == "", v.state())

    # ---- failures in a row: ever longer waits, so that a car without a network is not asked for its firewall all the time
    v = Unit()
    v.core.command(CMD_ONLINE, 1)
    v.beat()
    waits = []
    for _ in range(7):
        got = v.wait_request(400000)
        waits.append(None if got is None else got[0])
        v.core.fetched("no connection (11001)", b"")
        v.beat()
    check("after failures it waits 20 s, 40, 80, 160, then 5 minutes each time",
          waits[0] == 0 and all(w is not None and abs(w - want) <= 1000 for w, want in zip(waits[1:], (20000, 40000, 80000, 160000, 300000, 300000))), waits)
    v.core.command(CMD_REFRESH, 0)
    got = v.wait_request(60000)
    check("the refresh button asks within 3 s even then", got is not None and got[0] <= 3500, got)
    v.core.fetched("no connection (11001)", b"")
    v.beat()
    got = v.wait_request(60000)
    check("and after it the waits begin again at 20 s", got is not None and 19000 <= got[0] <= 20500, got)
    v.core.fetched("", b"HTTP/1.1 429 Too Many Requests\r\n\r\n")
    v.beat()
    got = v.wait_request(60000)
    check("Wikipedia's 'wait' counts as a failure: 40 s", got is not None and 39000 <= got[0] <= 40500, got)
    v.core.fetched("no connection (11001)", b"")
    v.beat()
    v.core.command(CMD_LANG, 2)
    v.beat()
    got = v.wait_request(60000)
    check("another language is asked for after 5 s, whatever failed before", got is not None and 4000 <= got[0] <= 5500 and got[1][0] == "es.wikipedia.org", got)
    v.core.fetched("", framed(BODY, 0))
    v.beat()
    check("a success ends it", v.state()["error"] == "" and v.wait_request(120000) is None)

    # ---- the unit's tick counter begins again at 0 after 49.7 days
    v = Unit()
    v.ticks = 0xFFFFFFFF - 15000
    v.core.command(CMD_ONLINE, 1)
    v.beat()
    v.core.request()
    v.core.fetched("no connection (1)", b"")
    v.beat()
    got = None
    for t in range(0, 60001, 500):
        if v.core.request():
            got = t
            break
        v.ticks = (v.ticks + 500) & 0xFFFFFFFF
        v.core.beat(NOW + t / 1000, v.ticks, v.gps, v.pos[0], v.pos[1], NOW)
    check("a wait that crosses the end of the tick counter is as long as any other", got is not None and 19000 <= got <= 20500 and v.ticks < 100000, (got, v.ticks))

    # ---- answers that are not good
    def answer(raw, why=""):
        v = Unit()
        v.core.command(CMD_LANG, 0)
        v.online_with_list()
        stamp = v.state()["stamp"]
        v.core.command(CMD_REFRESH, 0)
        v.wait_request(10000)
        v.core.fetched(why, raw)
        v.beat()
        s = v.state()
        return s["error"], s["stamp"] != stamp, v

    for name, raw, want in (
        ("status 500", b"HTTP/1.1 500 Internal Server Error\r\nContent-Length: 0\r\n\r\n", "answer: Wikipedia has a problem"),
        ("status 429", b"HTTP/1.1 429 Too Many Requests\r\n\r\n", "answer: Wikipedia asks to wait"),
        ("status 403", b"HTTP/1.1 403 Forbidden\r\n\r\nno", "answer: Wikipedia refused the request"),
        ("status 301", b"HTTP/1.1 301 Moved\r\nLocation: /x\r\n\r\n", "answer: not what was asked for"),
        ("not a web server", b"\x16\x03\x01garbage that is no answer", "the answer is not from a web server"),
        ("a head without end", b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n", "the answer was cut off in its head"),
        ("shorter than its length", framed(BODY, 0)[:-10], "the answer was cut off"),
        ("chunks without the last", framed(BODY, 1)[:-5], "the answer was cut off"),
        ("chunks cut in the middle", framed(BODY, 1)[:900], "the answer was cut off"),
        ("a chunk without its line end", b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n{}xx0\r\n\r\n", "the answer was cut off"),
        ("a chunk size that is no number", b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\n{}\r\n0\r\n\r\n", "the answer was cut off"),
        ("closed early, no length", framed(BODY, 2)[:-3], "answer: not what was asked for"),
        ("a page of text", framed(b"<html>Please log in to the hotspot</html>", 0), "answer: not what was asked for"),
        ("Wikipedia's own error", framed(b'{"error":{"code":"badvalue","info":"x"}}', 1), "answer: Wikipedia refused the request"),
        ("a list, not an object", framed(b"[1,2,3]", 0), "answer: not what was asked for"),
        ("two objects", framed(b"{}{}", 0), "answer: not what was asked for"),
        ("JSON with a word that is none", framed(b'{"query":nulll}', 0), "answer: not what was asked for"),
        ("JSON with numbers that are none", framed(b'{"a":01,"b":--1,"c":1e}', 0), "answer: not what was asked for"),
        ("JSON with an escape that is none", framed(b'{"a":"\\x"}', 0), "answer: not what was asked for"),
        ("JSON with half an escape", framed(b'{"a":"\\u12"}', 0), "answer: not what was asked for"),
        ("JSON with a zero byte after a backslash", framed(b'{"a":"\\\x00"}', 0), "answer: not what was asked for"),
        ("too long", b"HTTP/1.1 200 OK\r\n\r\n{" + b" " * (400 * 1024) + b"}", "answer: too long"),
        ("nothing", b"", "no answer"),
    ):
        err, changed, v = answer(raw)
        check("bad answer, %s: refused with a reason, the old list stays" % name, err == want and not changed and v.nearby()["data"] is not None, (err, changed))
    err, changed, v = answer(framed(b'{"batchcomplete":true}', 0))
    check("an answer without places is an answer (an empty list)", err == "" and changed and v.nearby()["data"] == {"batchcomplete": True}, err)
    err, changed, v = answer(framed(b'{"query":{"pages":[{"title":"error","error":1}]}}', 0))
    check("the word error deeper inside is not Wikipedia's no", err == "" and changed, err)

    # every beginning of a good answer: never a crash, never taken for a whole one
    for how in (0, 1):
        raw, taken = framed(BODY, how), 0
        v = Unit()
        v.core.command(CMD_ONLINE, 1); v.beat()
        # in chunks the body is whole once the closing "0" line is there; the empty line after it adds nothing
        whole = len(raw) if how == 0 else len(raw) - 2
        taken = []
        for cut in list(range(0, 400)) + list(range(400, len(raw) - 120, 97)) + list(range(len(raw) - 120, len(raw))):
            v.core.command(CMD_REFRESH, 0)
            for _ in range(12):
                if v.core.request():
                    break
                v.beat()
            v.core.fetched("", raw[:cut])
            v.beat()
            if v.state()["error"] == "":
                taken.append(cut)
        check("every cut-off beginning of an answer (%s) is refused" % ("with a length", "in chunks")[how], all(c >= whole for c in taken), (taken, len(raw)))
        check("and memory is given back each time", v.core.allocations() == (1 if taken else 0), v.core.allocations())

    # ---- is it JSON: the same verdict as Python's reader
    cases = ['{}', ' { } ', '{"a":1}', '{"a":[1,2,{"b":null}],"c":"d\\"e","f":-1.5e+3,"g":true}', '{"a":"\\u00e9\\n"}', '{"é":"ß"}',
             '', '{', '}', '{"a"}', '{"a":}', '{"a":1,}', '{,}', '{"a":1 "b":2}', '{"a":[1,2}', '{"a":"b}', '{"a":1}x', 'null', '"s"', '[{}]',
             '{"a":{"b":{"c":{"d":{}}}}}', '{"a":"line\nbreak"}', '{"a":\t1}', '{' + '"a":[' * 60 + ']' * 60 + '}']
    c = u.core.c
    c.nb_json_object.argtypes = [ctypes.c_char_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_int)]
    wrong = []
    for t in cases:
        try:
            ours_should = isinstance(json.loads(t), dict)
        except (ValueError, RecursionError):
            ours_should = False
        if t.startswith('{"a":[[') or t.count("[") > 48:
            ours_should = False                 # deeper than 48 levels is refused on purpose: the unit's stack is small
        b = t.encode("utf-8")
        e = ctypes.c_int()
        if bool(c.nb_json_object(b, len(b), ctypes.byref(e))) != ours_should:
            wrong.append(t[:40])
    check("the JSON check agrees with Python on %d texts" % len(cases), not wrong, wrong)

    # the same on damaged texts: what the logic lets through, the screens' JSON.parse must be able to read
    def strict(b):
        def no(_):
            raise ValueError
        try:
            return isinstance(json.loads(b.decode("utf-8", "surrogateescape"), parse_constant=no), dict)
        except (ValueError, RecursionError):
            return False

    def ours(b):
        e = ctypes.c_int()
        return bool(c.nb_json_object(b, len(b), ctypes.byref(e)))

    seeds = [BODY[:3000], b'{"a":[1,-2.5e+3,0.1,1E9,true,false,null,"x\\u00e9\\n\\"\\/"],"b":{"c":{}},"d":[]}', b' {"k" : "v" , "n" : -0 } ']
    alphabet = b'{}[]",:\\0123456789-+.eEtrufalsn \n\t\x00\x1fxu/bA'
    rng, differ, yes = random.Random(20261227), [], 0
    for r in range(60000):
        b = bytearray(seeds[r % len(seeds)])
        for _ in range(rng.randint(1, 3)):
            at, kind = rng.randrange(len(b)), rng.randrange(4)
            if kind == 0:
                b[at] = rng.choice(alphabet)
            elif kind == 1:
                b.insert(at, rng.choice(alphabet))
            elif kind == 2:
                del b[at]
            else:
                b[at:at + rng.randint(1, 8)] = b""
            if not b:
                b = bytearray(b"{")
        b = bytes(b)
        want = strict(b)
        yes += want
        if ours(b) != want:
            differ.append(b[:60])
    check("on 60 000 damaged texts the JSON check says what a strict reader says (%d of them are still good)" % yes, not differ and yes > 500, differ[:4])
    for t in (b'{"query":nulll}', b'{"a":01}', b'{"a":--1}', b'{"a":1e}', b'{"a":1.}', b'{"a":.5}', b'{"a":+1}', b'{"a":"\\x"}', b'{"a":"\\u12"}', b'{"a":"\\u12G4"}',
              b'{"a":"\\\x00"}', b'{"a":"\\', b'{"a":tru}', b'{"a":NaN}', b'{"a":Infinity}', b'{"a":True}', b"{'a':1}", b'{"a":"\t"}', b'{"a":1}\x00'):
        if ours(t):
            differ.append(t)
    check("nor does it take these for JSON", not differ, differ)

    # ---- has the car moved: against the great-circle distance
    c.nb_further.argtypes = [ctypes.c_int32] * 4 + [ctypes.c_uint32]
    bad = []
    for lat in (-60.0, -22.9, 0.0, 38.7, 59.3, 69.6):
        for bearing in range(0, 360, 30):
            for d in (250, 290, 310, 400, 950, 1050, 3000):
                lat2 = lat + d * math.cos(math.radians(bearing)) / 111320.0
                lon2 = 10 + d * math.sin(math.radians(bearing)) / (111320.0 * math.cos(math.radians(lat)))
                true = pchost.metres((lat, 10), (lat2, lon2))
                for limit in (300, 1000):
                    if abs(true - limit) < limit * 0.02:
                        continue                # within 2 % of the limit either answer is fine
                    got = c.nb_further(int(round(lat * 1e6)), 10000000, int(round(lat2 * 1e6)), int(round(lon2 * 1e6)), limit)
                    if bool(got) != (true > limit):
                        bad.append((lat, bearing, d, limit, round(true)))
    check("the distance check agrees with the great circle from 60 S to 70 N", not bad, bad[:5])
    check("across the date line too, from the east", c.nb_further(0, 179999000, 0, -179999000, 300) == 0 and c.nb_further(0, 179990000, 0, -179990000, 300) == 1)
    check("and from the west", c.nb_further(0, -179999000, 0, 179999000, 300) == 0 and c.nb_further(0, -179990000, 0, 179990000, 300) == 1)

    print("\n%d failed" % len(failed) if failed else "\nall of it holds")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
