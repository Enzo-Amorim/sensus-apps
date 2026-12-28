#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The conversation with the car (core/ask.c, the C code that goes into the car, built by `make pc` with the checks of
the compiler for undefined behaviour) against a make-believe module in this file, with a clock of its own: a recv that
has nothing to give moves the clock on by the time asked, so no test waits.

Every byte that is sent, in every test, is held against the one rule: routing activation, the answer to an alive
check, or "read one of six values" from 0E80 to 1630; by datagram, the two standard questions "who are you" and "how
many lines are open". Nothing else, never a second question while one is out, never a datagram while connected.

    python3 tests/test_core.py        needs: make pc"""
import ctypes as C
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = C.CDLL(os.path.join(HERE, "build", "pc", "libask.so"))

NOT, DOOR, LET_IN, FIRST, ALL, PACE, DONE = range(7)
OPEN, ANSWERED, NO_DOOR, SILENT, NOT_LET_IN, NOT_PASSED, REFUSED, CLOSED, GARBLED, MOVES, STOPPED, BUSY, NOT_WANTED = range(13)
IDS = (0xF40D, 0xF40C, 0xF405, 0xF40B, 0xF45B, 0xF442)
SPEED, RPM, COOLANT, PRESSURE, BATTERY, SUPPLY = IDS
# raw bytes chosen by hand, and the tenths worked out by hand
RAW = {SPEED: b"\x00",           # 0 km/h
       RPM: b"\x0c\x80",         # 3200 / 4 = 800.0 rpm
       COOLANT: b"\x5a",         # 90 - 40 = 50.0 C
       PRESSURE: b"\x64",        # 100.0 kPa
       BATTERY: b"\x80",         # 128 * 100 / 255 = 50.19 -> 50.1 %
       SUPPLY: b"\x38\x40"}      # 14400 mV = 14.4 V
TENTHS = [0, 8000, 500, 1000, 501, 144]
MOST = 26000                     # ms of the module's own clock, from its first look at it to the end, one connection
TWICE = 72000                    # ... with a second connection


class Env(C.Structure):
    _fields_ = [("open", C.CFUNCTYPE(C.c_int)), ("send", C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint32)),
                ("recv", C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint32, C.c_uint32)), ("close", C.CFUNCTYPE(None)),
                ("ticks", C.CFUNCTYPE(C.c_uint32)), ("log", C.CFUNCTYPE(None, C.c_char_p)), ("stop", C.CFUNCTYPE(C.c_int)), ("why", C.CFUNCTYPE(C.c_int)),
                ("udp_send", C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint32)),
                ("udp_recv", C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint32, C.c_uint32)),
                ("udp_close", C.CFUNCTYPE(None)), ("pause", C.CFUNCTYPE(None, C.c_uint32))]


class Value(C.Structure):
    _fields_ = [("has", C.c_int), ("tenths", C.c_int)]


class State(C.Structure):
    _fields_ = [("step", C.c_int), ("end", C.c_int), ("code", C.c_int), ("value", Value * 6),
                ("answers", C.c_uint32), ("pace_ms", C.c_uint32), ("longest_ms", C.c_uint32), ("wait", C.c_int)]


LIB.ask_run.argtypes = [C.POINTER(Env), C.POINTER(State)]
LIB.ask_run.restype = None
LIB.ask_name.restype = LIB.ask_unit.restype = C.c_char_p

failed, count, slowest_run = [], 0, [0, ""]


def check(what, ok, more=""):
    global count
    count += 1
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)[:600]))
    if not ok:
        failed.append(what)


# ---- the envelope ----
def msg(kind, body=b"", ver=0x02, inv=None, length=None):
    inv = ver ^ 0xFF if inv is None else inv
    length = len(body) if length is None else length
    return bytes([ver, inv]) + kind.to_bytes(2, "big") + length.to_bytes(4, "big") + body


def diag(data, sa=0x1630, ta=0x0E80): return msg(0x8001, sa.to_bytes(2, "big") + ta.to_bytes(2, "big") + data)
def value(i, raw=None, **k): return diag(b"\x62" + i.to_bytes(2, "big") + (RAW[i] if raw is None else raw), **k)
def refusal(why, **k): return diag(bytes([0x7F, 0x22, why]), **k)
def routed(code=0x10, tester=0x0E80): return msg(0x0006, tester.to_bytes(2, "big") + b"\x16\x01" + bytes([code]) + b"\0\0\0\0")


ROUTING = msg(0x0005, b"\x0e\x80\0\0\0\0\0")
ALIVE_ANSWER = msg(0x0008, b"\x0e\x80")
QUESTIONS = {msg(0x8001, b"\x0e\x80\x16\x30\x22" + i.to_bytes(2, "big")): i for i in IDS}
CLOSE = None                                        # in place of bytes: the other side closes


# ---- the gateway's answers by datagram. They carry a made-up chassis number and ids, which must go nowhere ----
WHO = bytes.fromhex("ff00000100000000")
LINES = bytes.fromhex("02fd400100000000")
CHASSIS, EID, GID = b"YV1TESTCHASSIS001", b"\xe1\xe2\xe3\xe4\xe5\xe6", b"\x91\x92\x93\x94\x95\x96"


def who(further, extra=b"\x00"): return msg(0x0004, CHASSIS + b"\x10\x01" + EID + GID + bytes([further]) + extra)
def lines_(open_, allowed, extra=b""): return msg(0x4002, bytes([0, allowed, open_]) + extra)
def gate(further=0x00, open_=0, allowed=1): return [(5, who(further)), (6, lines_(open_, allowed))]


FREE_GATE, BUSY_GATE, SILENT_GATE = gate(), gate(0x12, 1, 1), []


class Module:
    """The other side. A reply is (delay_ms, bytes or CLOSE); route(m) and answer(m, id, nth) give lists of them.
    The last reply to a question is its answer: until it has arrived, no other question may be sent. A reply with a
    third part, False, is only talk after the answer."""

    def __init__(self, route=None, answer=None, start=1000, open_error=0, open_ms=0, close_ms=0,
                 chop=False, joined=False, send_fails_at=0, silent_close=False, look=None, reason=0, udp_dead=False):
        self.route = route or (lambda m: [(5, routed())])
        self.answer = answer or (lambda m, i, nth: [(20, value(i))])
        self.now = self.start = start
        self.open_error, self.open_ms, self.close_ms = open_error, open_ms, close_ms
        self.chop, self.joined, self.send_fails_at = chop, joined, send_fails_at
        self.queue, self.order = [], 0              # [due, order, bytes, final]
        self.sent, self.asked, self.times, self.lines, self.wrong = [], [], [], [], []
        self.opens = self.closes = self.calls = self.alive_answers = 0
        self.out = False                            # a question without its whole answer
        self.stopped = False
        self.on_send = self.on_recv = None
        self.look = look or (lambda m, n: FREE_GATE)      # the n-th look (from 1): (delay_ms, datagram or CLOSE)
        self.reason, self.udp_dead = reason, udp_dead
        self.live = self.looking = False
        self.opened = self.looks = self.udp_closes = 0
        self.grams, self.udp_sent, self.opened_at, self.closed_at, self.buffer = [], [], [], [], 0

    def later(self, replies, final=False):
        last = max((k for k, r in enumerate(replies) if len(r) == 2), default=-1)
        for k, (delay, data, *_) in enumerate(replies):
            self.order += 1
            self.queue.append([self.now - self.start + delay, self.order, data, final and k == last])
        self.queue.sort(key=lambda r: (r[0], r[1]))

    def runaway(self):
        self.calls += 1
        if self.calls > 40000:
            if "the module never ends" not in self.wrong:
                self.wrong.append("the module never ends")
            self.now += 1000
            return True
        return False

    def elapsed(self): return self.now - self.start

    def _open(self):
        self.opens += 1
        if self.live: self.wrong.append("opened while open")
        if self.looking: self.wrong.append("connected with the datagrams still open")
        self.now += self.open_ms
        e = self.open_error[self.opens - 1] if isinstance(self.open_error, list) else self.open_error
        if not e:
            self.live, self.out, self.queue = True, False, []
            self.opened += 1
            self.opened_at.append(self.elapsed())
        return e

    def _why(self): return self.reason

    def _udp_send(self, p, n):
        data = C.string_at(p, n)
        if self.live: self.wrong.append("a datagram while connected")
        self.udp_sent.append(data)
        if data not in (WHO, LINES):
            self.wrong.append("NOT ALLOWED AS A DATAGRAM: " + data.hex())
        if not self.looking:
            self.looking = True
            self.looks += 1
            self.grams = [] if self.udp_dead else sorted(((self.elapsed() + d, k, g) for k, (d, g) in enumerate(self.look(self, self.looks))))
        return 0 if self.udp_dead else 1

    def _udp_recv(self, p, room, ms):
        if self.runaway(): return -1
        if not self.looking: self.wrong.append("a datagram heard without a question")
        self.buffer = p
        t = self.elapsed()
        if not self.grams or self.grams[0][0] > t + ms:
            self.now += ms
            return 0
        due, _, data = self.grams.pop(0)
        self.now = self.start + max(t, due)
        if data is CLOSE or len(data) > room: return -1
        C.memmove(p, data, len(data))
        return len(data)

    def _udp_close(self):
        self.udp_closes += 1
        self.looking = False

    def _pause(self, ms):
        if ms > 100: self.wrong.append("a pause longer than a tenth of a second: %d" % ms)
        self.runaway()
        self.now += ms

    def _send(self, p, n):
        data = C.string_at(p, n)
        if not self.live:
            self.wrong.append("sent without an open connection: " + data.hex())
        self.sent.append(data)
        if self.send_fails_at == len(self.sent):
            return 0
        if data == ROUTING:
            self.later(self.route(self))
        elif data == ALIVE_ANSWER:
            self.alive_answers += 1
        elif data in QUESTIONS:
            i = QUESTIONS[data]
            if self.out:
                self.wrong.append("a second question while one is out: %04X" % i)
            self.out = True
            nth = self.asked.count(i)
            self.asked.append(i)
            self.times.append(self.elapsed())
            self.later(self.answer(self, i, nth), True)
        else:
            self.wrong.append("NOT ALLOWED TO BE SENT: " + data.hex())
        if self.on_send:
            self.on_send(self)
        return 1

    def _recv(self, p, room, ms):
        if self.runaway():
            return -1
        if not self.live:
            self.wrong.append("listened without an open connection")
        t = self.elapsed()
        if not self.queue or self.queue[0][0] > t + ms:
            self.now += ms
            return 0
        self.now = self.start + max(t, self.queue[0][0])
        head = self.queue[0]
        if head[2] is CLOSE:
            return -1
        data, used = b"", []
        while self.queue and self.queue[0][2] is not CLOSE and self.queue[0][0] <= self.elapsed():
            r = self.queue[0]
            take = 1 if self.chop else room - len(data)
            data += r[2][:take]
            r[2] = r[2][take:]
            if r[2]:
                break
            used.append(self.queue.pop(0))
            if not self.joined or self.chop:
                break
        if any(r[3] for r in used):
            self.out = False
        C.memmove(p, data, len(data))
        if self.on_recv:
            self.on_recv(self)
        return len(data)

    def _close(self):
        if not self.live: self.wrong.append("closed what was not open")
        self.live = False
        self.closes += 1
        self.closed_at.append(self.elapsed())
        self.now += self.close_ms

    def _ticks(self):
        self.runaway()
        return self.now & 0xFFFFFFFF

    def _log(self, line): self.lines.append(line.decode("latin-1"))
    def _stop(self): return int(self.stopped)

    def run(self):
        env = Env(*[f[1](getattr(self, "_" + f[0])) for f in Env._fields_])
        self.s = State()
        LIB.ask_run(C.byref(env), C.byref(self.s))
        return self


NAMES = "Speed|Engine speed|Coolant|Manifold pressure|Hybrid battery|12 V supply"
LINE = re.compile(r"\A(connected|(no connection: |the module's answer to this tester: |this value is refused, reason |"
                  r"over\. how far it came: |how it ended: |reason: |answers in the last part: |in ms: |the slowest, ms: )-?\d+|"
                  r"(%s): -?\d+ tenths, raw 0x[0-9A-F]{4}|"
                  r"gateway (before|while waiting|right after it was closed|10 s later): (no answer|"
                  r"(free \(0x00\)|busy \(0x12\)|says \(0x[0-9A-F]{2}\)|no word on busy)(, lines open \d+ of \d+|, no word on its lines))|"
                  r"closed before an answer, after ms: \d+(, reset, error -?\d+|, closed by the other side)|"
                  r"waited for the line, ms: \d+)\Z" % NAMES)


def talk(what, end, step=None, code=None, **k):
    """one conversation, with everything that must hold after every one of them"""
    before = k.pop("before", None)
    most = k.pop("most", None)
    m = Module(**k)
    if before:
        before(m)
    m.run()
    s = m.s
    got = (s.end, s.step, s.code)
    check(what + ": how it ends", s.end == end and step in (None, s.step) and code in (None, s.code),
          "end, step, code = %s, wanted %s" % (got, (end, step, code)))
    check(what + ": only what may be sent, one question at a time", not m.wrong, m.wrong)
    most = most or (TWICE if m.opens > 1 else MOST)
    check(what + ": closed once for each open, two at the most, every look closed",
          m.closes == m.opened and m.opens <= 2 and not m.live and m.udp_closes == m.looks and s.wait == 0, (m.opens, m.closes, m.looks, m.udp_closes, s.wait))
    check(what + ": over within %d s" % (most // 1000), m.elapsed() <= most, m.elapsed())
    check(what + ": the log says only what it may", all(LINE.match(x) and len(x) < 110 for x in m.lines),
          [x for x in m.lines if not LINE.match(x)])
    if m.elapsed() > slowest_run[0]:
        slowest_run[:] = [m.elapsed(), what]
    return m


def values(m): return [m.s.value[i].tenths if m.s.value[i].has else None for i in range(6)]


def only(i, replies, nth=None, rest=20):
    """answer as usual, but for this id (and this time of asking) with these replies"""
    return lambda m, j, n: replies if j == i and nth in (None, n) else [(rest, value(j))]


def question(k, replies):
    """the k-th question of the conversation (from 1) gets these replies"""
    return lambda m, j, n: replies if len(m.asked) == k else [(20, value(j))]


def the_good_way():
    m = talk("the good way", ANSWERED, DONE, 0)
    check("the good way: all six values, by hand", values(m) == TENTHS, values(m))
    check("the good way: the order of the questions", tuple(m.asked[:6]) == IDS, m.asked[:8])
    check("the good way: then speed and engine speed in turn", all(i == (SPEED, RPM)[k % 2] for k, i in enumerate(m.asked[6:])) and len(m.asked) > 20)
    check("the good way: the routing activation is the first thing sent", m.sent[0] == ROUTING)
    check("the good way: the names", [LIB.ask_name(i).decode() for i in range(6)] == NAMES.split("|") and LIB.ask_name(6) == b"" == LIB.ask_name(-1))
    check("the good way: the units", [LIB.ask_unit(i) for i in range(6)] == [b"km/h", b"rpm", b"\xc2\xb0C", b"kPa", b"%", b"V"] and LIB.ask_unit(6) == b"")
    m = talk("cold engine", ANSWERED, DONE, answer=only(COOLANT, [(20, value(COOLANT, b"\x00"))]))
    check("cold engine: below zero", values(m)[2] == -400, values(m))
    m = talk("the largest raw values", ANSWERED, DONE, answer=lambda m, i, n: [(20, value(i, b"\xff" * len(RAW[i]) if i != SPEED else None))])
    check("the largest raw values: by hand", values(m) == [0, 163837, 2150, 2550, 1000, 655], values(m))


def failures():
    m = talk("no connection", NO_DOOR, DOOR, 10061, open_error=10061)
    check("no connection: one try", m.opens == 1, m.opens)
    check("no connection: nothing sent", not m.sent)
    m = talk("silence after the connection", SILENT, LET_IN, 0, route=lambda m: [])
    check("silence after the connection: two seconds", 2000 <= m.elapsed() <= 2200 and len(m.sent) == 1, m.elapsed())
    m = talk("silence after routing activation", SILENT, FIRST, 0, answer=lambda m, i, n: [])
    check("silence after routing activation: one question, then two seconds", len(m.asked) == 1 and 2000 <= m.elapsed() <= 2300, m.elapsed())
    for k, step in ((2, ALL), (6, ALL), (7, PACE), (10, PACE)):
        m = talk("silence after question %d" % k, SILENT, step, 0, answer=question(k, []))
        check("silence after question %d: no further one" % k, len(m.asked) == k, len(m.asked))

    for code in (0x00, 0x01, 0x03, 0x04, 0x06, 0x11):
        m = talk("routing code %02X" % code, NOT_LET_IN, LET_IN, code, route=lambda m: [(5, routed(code))])
        check("routing code %02X: nothing is asked" % code, not m.asked)
    talk("short routing answer", GARBLED, LET_IN, 8, route=lambda m: [(5, msg(0x0006, b"\x0e\x80\x16\x01\x10\0\0\0"))])
    m = talk("generic NACK to the routing", NOT_LET_IN, LET_IN, 0, route=lambda m: [(5, msg(0x0000, b"\0"))])
    check("generic NACK to the routing: nothing is asked", not m.asked)
    talk("generic NACK to the routing with a code", NOT_LET_IN, LET_IN, 4, route=lambda m: [(5, msg(0x0000, b"\x04"))])
    talk("generic NACK 0000 to a question", NOT_PASSED, FIRST, 0, answer=lambda m, i, n: [(5, msg(0x0000, b"\0"))])
    talk("generic NACK to a question with a code", NOT_PASSED, ALL, 2, answer=question(3, [(5, msg(0x0000, b"\x02"))]))
    nack = msg(0x8003, b"\x16\x30\x0e\x80\x03")
    m = talk("diagnostic NACK", NOT_PASSED, FIRST, 3, answer=lambda m, i, n: [(5, nack)])
    check("diagnostic NACK: nothing more", len(m.asked) == 1)
    talk("diagnostic NACK in the pace part", NOT_PASSED, PACE, 3, answer=question(9, [(5, nack)]))

    for i, at in ((COOLANT, 2), (BATTERY, 4), (SUPPLY, 5)):
        m = talk("%04X refused" % i, ANSWERED, DONE, 0, answer=only(i, [(20, refusal(0x31))]))
        check("%04X refused: no value for it, the others are there" % i, values(m) == TENTHS[:at] + [None] + TENTHS[at + 1:], values(m))
    m = talk("engine speed refused (a value the car does not have ends nothing)", ANSWERED, DONE, 0, answer=only(RPM, [(20, refusal(0x31))]))
    check("engine speed refused: the others are there", values(m) == [0, None] + TENTHS[2:], values(m))
    m = talk("all refused", REFUSED, FIRST, 0x31, answer=lambda m, i, n: [(20, refusal(0x31))])
    check("all refused: one question, no value", len(m.asked) == 1 and values(m) == [None] * 6, values(m))
    m = talk("all but speed and engine speed refused", ANSWERED, DONE, 0, answer=lambda m, i, n: [(20, value(i) if i in (SPEED, RPM) else refusal(0x31))])
    check("all but speed and engine speed refused: two values", values(m) == [0, 8000] + [None] * 4, values(m))

    pending = refusal(0x78)
    m = talk("wait, then the answer 3 s later", ANSWERED, DONE, 0, answer=only(RPM, [(20, pending), (3020, value(RPM))], 0))
    check("wait, then the answer: the values", values(m) == TENTHS, values(m))
    talk("wait in the pace part counts as the slowest", ANSWERED, DONE, answer=question(8, [(20, pending), (3020, value(RPM))]))
    for name, at, step in (("first value", 1, FIRST), ("third value", 3, ALL), ("pace part", 9, PACE)):
        m = talk("wait for ever, " + name, SILENT, step, 0, answer=question(at, [(20 + 4000 * k, pending) for k in range(40)]))
        check("wait for ever, %s: ends at the 20 s limit" % name, 19900 <= m.elapsed() <= 20200 and len(m.asked) == at, m.elapsed())
    m = talk("wait, and nothing after it", SILENT, FIRST, answer=lambda m, i, n: [(20, pending)])
    check("wait, and nothing after it: five more seconds", 5000 <= m.elapsed() <= 5300, m.elapsed())


def closing():
    m = talk("closed right after the connection", NOT_WANTED, LET_IN, 0, route=lambda m: [(5, CLOSE)])
    talk("closed after routing activation", CLOSED, FIRST, route=lambda m: [(5, routed()), (5, CLOSE)])
    for k, step in ((1, FIRST), (2, ALL), (3, ALL), (4, ALL), (5, ALL), (6, ALL), (7, PACE), (8, PACE), (20, PACE)):
        m = talk("closed after question %d" % k, CLOSED, step, answer=question(k, [(5, CLOSE)]))
        check("closed after question %d: no further one" % k, len(m.asked) == k, len(m.asked))
    talk("closed in the pause between two questions", CLOSED, PACE, answer=question(9, [(20, value(SPEED)), (30, CLOSE)]))
    talk("closed in the middle of a message", CLOSED, FIRST, answer=lambda m, i, n: [(20, value(i)[:11]), (21, CLOSE)])
    m = talk("the first send fails: closed before an answer, so asked once more", ANSWERED, DONE, send_fails_at=1)
    check("the first send fails: two connections", m.opens == 2, m.opens)
    for k, step in ((2, FIRST), (5, ALL), (10, PACE)):
        m = talk("send %d fails" % k, CLOSED, step, send_fails_at=k)
        check("send %d fails: nothing after it" % k, len(m.sent) == k, len(m.sent))


def strange_answers():
    for name, wrong in (("another id", value(RPM, b"\x11\x11")), ("another address", value(SPEED, b"\x63", sa=0x1631)),
                        ("another tester", value(SPEED, b"\x63", ta=0x0E81))):
        m = talk("only an answer " + name.replace("another", "for another" if "address" not in name else "from another"), SILENT, FIRST,
                 answer=lambda m, i, n: [(20, wrong)])
        check("only an answer, %s: no value taken" % name, values(m) == [None] * 6, values(m))
        m = talk("first an answer with %s, then the right one" % name, ANSWERED, DONE, joined=True,
                 answer=only(SPEED, [(20, wrong), (20, value(SPEED))], 0))
        check("first an answer with %s: the right value is taken" % name, values(m) == TENTHS, values(m))
    m = talk("a refusal from another address", ANSWERED, DONE, answer=only(COOLANT, [(10, refusal(0x31, sa=0x1601)), (20, value(COOLANT))]))
    check("a refusal from another address: not believed", values(m) == TENTHS, values(m))
    m = talk("a routing answer for another tester", SILENT, LET_IN, route=lambda m: [(5, routed(0x10, tester=0x0E81))])
    check("a routing answer for another tester: nothing is asked", not m.asked, m.asked[:3])
    m = talk("every answer twice", ANSWERED, DONE, answer=lambda m, i, n: [(20, value(i)), (21, value(i), False)])
    check("every answer twice: the values", values(m) == TENTHS, values(m))
    m = talk("the acknowledgement before each answer", ANSWERED, DONE, answer=lambda m, i, n: [(5, msg(0x8002, b"\x16\x30\x0e\x80\0")), (20, value(i))])
    check("the acknowledgement before each answer: the values", values(m) == TENTHS, values(m))

    for name, i, raw in (("too short", RPM, b"\x0c"), ("too long", RPM, b"\x0c\x80\x00"), ("too long", COOLANT, b"\x5a\x00"), ("empty", COOLANT, b"")):
        m = talk("%04X answered %s" % (i, name), GARBLED, ALL, 7 + len(raw), answer=only(i, [(20, value(i, raw))]))
        check("%04X answered %s: no value" % (i, name), not m.s.value[IDS.index(i)].has)
    whole = value(SPEED)
    for name, bad, code in (("wrong inverse version", msg(0x8001, whole[8:], inv=0x00), 0),
                            ("length 0xFFFFFFFF", msg(0x8001, whole[8:], length=0xFFFFFFFF), 0),
                            ("length with its highest byte set", msg(0x8001, whole[8:], length=0x01000008), 0),
                            ("length with its second byte set", msg(0x8001, whole[8:], length=0x00010008), 0),
                            ("length 300", msg(0x8001, whole[8:] + bytes(292)), 300),
                            ("length 249", msg(0x8001, whole[8:] + bytes(241)), 249)):
        talk("header with " + name, GARBLED, FIRST, code, answer=lambda m, i, n: [(20, bad)])
        talk("routing answer with " + name, GARBLED, LET_IN, code, route=lambda m: [(5, bad)])
    m = talk("a message of 248 bytes that is nothing to us", ANSWERED, DONE, answer=only(SPEED, [(5, msg(0x4004, bytes(248))), (20, value(SPEED))]))
    check("248 bytes: the values", values(m) == TENTHS, values(m))


def pieces_and_alive():
    m = talk("cut into single bytes", ANSWERED, DONE, chop=True)
    check("cut into single bytes: the values", values(m) == TENTHS, values(m))
    m = talk("two messages in one piece", ANSWERED, DONE, joined=True,
             answer=lambda m, i, n: [(20, msg(0x8002, b"\x16\x30\x0e\x80\0")), (20, value(i))])
    check("two messages in one piece: the values", values(m) == TENTHS, values(m))
    alive = msg(0x0007)
    m = talk("alive check in the middle of a question", ANSWERED, DONE, answer=only(COOLANT, [(10, alive), (200, value(COOLANT))]))
    check("alive check: answered once, and the question goes on", m.alive_answers == 1 and values(m) == TENTHS and m.asked[:6] == list(IDS), m.alive_answers)
    m = talk("alive check during routing activation", ANSWERED, DONE, route=lambda m: [(5, alive), (50, routed())])
    check("alive check during routing activation: answered", m.alive_answers == 1 and m.sent[1] == ALIVE_ANSWER, m.alive_answers)
    m = talk("alive check in the pause between two questions", ANSWERED, DONE, answer=question(9, [(20, value(SPEED)), (30, alive, False)]))
    check("alive check in the pause: answered", m.alive_answers == 1, m.alive_answers)
    talk("the answer to the alive check cannot be sent", CLOSED, FIRST, send_fails_at=3, answer=lambda m, i, n: [(10, alive), (200, value(i))])


def moving_and_stopping():
    moving = b"\x01"
    m = talk("speed not 0 at the first read", MOVES, FIRST, 0, answer=only(SPEED, [(20, value(SPEED, moving))]))
    check("moving at first: nothing more is sent", len(m.sent) == 2, len(m.sent))
    for nth in (1, 5):
        m = talk("speed not 0 in the pace part, read %d" % nth, MOVES, PACE, 0, answer=only(SPEED, [(20, value(SPEED, moving))], nth))
        check("moving in the pace part, read %d: nothing more is sent" % nth, m.asked[-1] == SPEED and m.asked.count(SPEED) == nth + 1 and m.sent[-1] == msg(0x8001, b"\x0e\x80\x16\x30\x22\xf4\x0d"), m.asked[-3:])

    m = talk("asked to stop before anything came", STOPPED, DOOR, before=lambda m: setattr(m, "stopped", True))
    check("asked to stop before anything: no connection", not m.opens and not m.sent)
    for k, step in ((1, LET_IN), (2, FIRST), (3, ALL), (6, ALL), (7, ALL), (8, PACE), (15, PACE)):
        def arm(m, k=k):
            if len(m.sent) == k:
                m.stopped = True
        m = talk("stop after message %d is sent" % k, STOPPED, step, before=lambda m: setattr(m, "on_send", arm))
        check("stop after message %d: nothing more is sent" % k, len(m.sent) == k, len(m.sent))
    seen = {}

    def arm(m):
        if len(m.asked) == 3 and not m.stopped:
            m.stopped = True
            seen["sent"] = len(m.sent)
    m = talk("stop as an answer arrives", STOPPED, ALL, before=lambda m: setattr(m, "on_recv", arm))
    check("stop as an answer arrives: no question more", len(m.sent) == seen["sent"], len(m.sent) - seen["sent"])


def clocks():
    wrap = (1 << 32) - 300
    m = talk("the clock wraps around", ANSWERED, DONE, 0, start=wrap)
    check("the clock wraps around: the values and the pace", values(m) == TENTHS and 4900 <= m.s.pace_ms <= 5100 and m.s.longest_ms == 20,
          (values(m), m.s.pace_ms, m.s.longest_ms))
    m = talk("the clock wraps in a silence", SILENT, LET_IN, start=(1 << 32) - 1000, route=lambda m: [])
    check("the clock wraps in a silence: two seconds", 2000 <= m.elapsed() <= 2200, m.elapsed())
    m = talk("the clock wraps while it waits for ever", SILENT, FIRST, start=(1 << 32) - 7000,
             answer=lambda m, i, n: [(20 + 4000 * k, refusal(0x78)) for k in range(40)])
    check("the clock wraps while it waits for ever: 20 s", 19900 <= m.elapsed() <= 20200, m.elapsed())
    # the slowest there is: a long way to the connection, every value late, a goodbye of half a second
    m = talk("everything slow", SILENT, None, open_ms=9000, close_ms=500, route=lambda m: [(1900, routed())],
             answer=lambda m, i, n: [(1900, value(i))])
    check("everything slow: the values that came are kept", values(m)[:4] == TENTHS[:4], values(m))
    talk("a connection that takes longer than the limit", SILENT, LET_IN, open_ms=21000, close_ms=500)


def most_in_a_second(times): return max((sum(1 for u in times if t <= u < t + 1000) for t in times), default=0)


def pace():
    m = talk("the pace at 20 ms an answer", ANSWERED, DONE, 0)
    s = m.s
    check("pace: the count is plausible (5000 / 70)", 66 <= s.answers <= 73 and s.answers == len(m.asked) - 6, (s.answers, len(m.asked)))
    check("pace: five seconds, the slowest 20 ms", 4900 <= s.pace_ms <= 5100 and s.longest_ms == 20, (s.pace_ms, s.longest_ms))
    check("pace: at most 25 questions a second", most_in_a_second(m.times[6:]) <= 25, most_in_a_second(m.times[6:]))
    m = talk("the pace at once", ANSWERED, DONE, answer=lambda m, i, n: [(0, value(i))])
    check("answers at once: at most 25 questions a second", most_in_a_second(m.times[6:]) <= 25, most_in_a_second(m.times[6:]))
    # a module that says one more thing after each answer: the pause must still be a pause
    for name, more in (("the answer again", lambda i: value(i)), ("an acknowledgement after it", lambda i: msg(0x8002, b"\x16\x30\x0e\x80\0"))):
        m = talk("after each answer " + name, ANSWERED, DONE, answer=lambda m, i, n: [(2, value(i)), (3, more(i), False)])
        check("after each answer %s: at most 25 questions a second" % name, most_in_a_second(m.times[6:]) <= 25,
              "%d in one second" % most_in_a_second(m.times[6:]))


def said(m, start): return [x for x in m.lines if x.startswith(start)]


def the_gateway():
    m = talk("free", ANSWERED, DONE)
    check("free: one look, both questions as they are written", m.looks == 1 and m.udp_sent == [WHO, LINES], (m.looks, m.udp_sent))
    check("free: the log", said(m, "gateway") == ["gateway before: free (0x00), lines open 0 of 1"], said(m, "gateway"))
    check("free: the connection at once", m.opened_at[0] <= 100, m.opened_at)
    for name, k, line in (("no answer to either", {"look": lambda m, n: []}, "gateway before: no answer"),
                          ("only who-are-you answered", {"look": lambda m, n: [(5, who(0))]}, "gateway before: free (0x00), no word on its lines"),
                          ("only the lines answered", {"look": lambda m, n: [(5, lines_(2, 4))]}, "gateway before: no word on busy, lines open 2 of 4"),
                          ("lines with a size field", {"look": lambda m, n: [(5, lines_(1, 4, b"\0\0\x10\0"))]}, "gateway before: no word on busy, lines open 1 of 4"),
                          ("another further action", {"look": lambda m, n: gate(0x10)}, "gateway before: says (0x10), lines open 0 of 1"),
                          ("free with all lines taken", {"look": lambda m, n: gate(0, 1, 1)}, "gateway before: free (0x00), lines open 1 of 1"),
                          ("the datagrams do not go", {"udp_dead": True}, "gateway before: no answer"),
                          ("an error at once", {"look": lambda m, n: [(5, CLOSE)]}, "gateway before: no answer")):
        m = talk(name, ANSWERED, DONE, **k)
        check(name + ": the log", said(m, "gateway") == [line], said(m, "gateway"))
        check(name + ": at most three seconds, then the connection", len(m.opened_at) == 1 and m.opened_at[0] <= 3100, m.opened_at)

    waits = []
    def look(m, n):
        waits.append(m.s.wait)
        return BUSY_GATE if n < 4 else FREE_GATE
    m = talk("busy, then free", ANSWERED, DONE, look=look, most=40000)
    check("busy, then free: free twice in a row, then one connection", m.looks == 5 and m.opens == 1, (m.looks, m.opens))
    check("busy, then free: every 2 s", 8000 <= m.opened_at[0] <= 8500, m.opened_at)
    check("busy, then free: the screen is told it waits", waits == [0, 1, 1, 1, 1], waits)
    check("busy, then free: the log", said(m, "gateway") == ["gateway before: busy (0x12), lines open 1 of 1", "gateway while waiting: free (0x00), lines open 0 of 1"]
          and len(said(m, "waited for the line")) == 1, said(m, "gateway"))
    m = talk("busy for ever", BUSY, DOOR, 0, look=lambda m, n: BUSY_GATE, most=10000)
    check("busy for ever: no connection at all, ten seconds at the most", not m.opens and not m.sent and 7900 <= m.elapsed() <= 10000 and m.looks == 5,
          (m.opens, m.elapsed(), m.looks))
    check("busy for ever: the log is short", said(m, "gateway") == ["gateway before: busy (0x12), lines open 1 of 1"], said(m, "gateway"))
    check("busy for ever: the chassis number and the ids are gone from the buffer",
          all(x not in C.string_at(m.buffer, 256) for x in (CHASSIS, EID, GID)), C.string_at(m.buffer, 64))
    check("busy for ever: nor in the log or the state", all(x.decode("latin-1") not in "".join(m.lines) and x not in bytes(m.s) for x in (CHASSIS, EID, GID)))
    m = talk("busy, then silence", BUSY, DOOR, look=lambda m, n: BUSY_GATE if n == 1 else [], most=13100)
    check("busy, then silence: silence is not free", not m.opens, m.opens)
    m = talk("busy, a silent look, then free", ANSWERED, DONE, look=lambda m, n: [BUSY_GATE, [], FREE_GATE, FREE_GATE][min(n, 4) - 1], most=40000)
    check("busy, a silent look, then free twice: connects", m.looks == 4 and m.opens == 1, m.looks)
    for name, gates in (("one free look between busy ones", [BUSY_GATE, FREE_GATE, BUSY_GATE, BUSY_GATE, BUSY_GATE]),
                        ("free, silence, free", [BUSY_GATE, FREE_GATE, [], FREE_GATE])):
        m = talk(name + " (the line is not snatched as it is reopened)", BUSY, DOOR, look=lambda m, n: gates[min(n, len(gates)) - 1], most=13100)
        check(name + ": no connection", not m.opens, (m.opens, m.looks))
    def stop_in_wait(m, n):
        if n == 3: m.stopped = True
        return BUSY_GATE
    m = talk("stop while it waits for the line", STOPPED, DOOR, look=stop_in_wait)
    check("stop while it waits: at once, no connection", not m.opens and m.looks == 3 and m.elapsed() < 4200, (m.looks, m.elapsed()))


def closed_at_once():
    shut = lambda m: [(500, CLOSE)]
    m = talk("closed twice, the line free", NOT_WANTED, LET_IN, 0, route=shut)
    check("closed twice: two connections, no third", m.opens == 2 and len(m.sent) == 2, (m.opens, len(m.sent)))
    check("closed twice: ten seconds in between", 10000 <= m.opened_at[1] - m.closed_at[0] <= 10500, (m.closed_at, m.opened_at))
    check("closed twice: the log", [x.split(":")[0] for x in said(m, "gateway")] ==
          ["gateway before", "gateway right after it was closed", "gateway 10 s later", "gateway right after it was closed"], said(m, "gateway"))
    check("closed twice: after how many ms, and how", said(m, "closed before") == ["closed before an answer, after ms: 500, closed by the other side"] * 2, said(m, "closed"))
    m = talk("reset twice", NOT_WANTED, LET_IN, route=lambda m: [(7, CLOSE)], reason=10054)
    check("reset: the number is in the log", said(m, "closed before")[0] == "closed before an answer, after ms: 7, reset, error 10054", said(m, "closed"))
    seen = []
    def look(m, n):
        seen.append(m.s.wait)
        return FREE_GATE
    talk("what the screen is told between the two", NOT_WANTED, LET_IN, route=shut, look=look)
    check("between the two: it waits to ask again", seen == [0, 0, 2, 0], seen)
    m = talk("closed once, then it answers", ANSWERED, DONE, 0, route=lambda m: [(5, CLOSE)] if m.opens == 1 else [(5, routed())])
    check("closed once, then answers: two connections, all values", m.opens == 2 and values(m) == TENTHS, (m.opens, values(m)))
    talk("closed once, then not let in", NOT_LET_IN, LET_IN, 6, route=lambda m: [(5, CLOSE)] if m.opens == 1 else [(5, routed(6))])
    talk("closed once, then no connection", NO_DOOR, DOOR, 10061, route=shut, open_error=[0, 10061])
    talk("closed once, then silence", SILENT, LET_IN, 0, route=lambda m: shut(m) if m.opens == 1 else [])
    for name, at, gates, end in (("busy right after", 2, BUSY_GATE, BUSY), ("busy 10 s later", 3, BUSY_GATE, BUSY), ("busy at the end", 4, BUSY_GATE, BUSY),
                                 ("all lines taken 10 s later", 3, gate(0, 1, 1), BUSY), ("all lines taken right after (ours may count)", 2, gate(0, 1, 1), NOT_WANTED),
                                 ("all lines taken only before", 1, gate(0, 1, 1), NOT_WANTED)):
        talk("closed twice, " + name, end, LET_IN, route=shut, look=lambda m, n: gates if n == at else FREE_GATE)
    m = talk("closed twice, the gateway never answers", CLOSED, LET_IN, route=shut, look=lambda m, n: [])
    check("never answers: two connections, four looks", m.opens == 2 and m.looks == 4, (m.opens, m.looks))
    talk("closed twice, free only before", CLOSED, LET_IN, route=shut, look=lambda m, n: FREE_GATE if n == 1 else [])
    talk("closed twice, free only 10 s later", NOT_WANTED, LET_IN, route=shut, look=lambda m, n: FREE_GATE if n == 3 else [])
    m = talk("busy first, free, then closed twice with a free line", NOT_WANTED, LET_IN, route=shut, look=lambda m, n: BUSY_GATE if n == 1 else FREE_GATE)
    for name, when in (("before the pause", 2), ("in the pause", 3)):
        def arm(m, n, when=when):
            if n == when: m.stopped = True
            return FREE_GATE
        m = talk("stop " + name, STOPPED, LET_IN, route=shut, look=arm)
        check("stop %s: one connection only" % name, m.opens == 1, m.opens)
    m = talk("the second connection has its own 20 s", ANSWERED, DONE, route=lambda m: [(1900, CLOSE)] if m.opens == 1 else [(1900, routed())],
             answer=lambda m, i, n: [(1400, value(i))] if len(m.asked) <= 6 else [(20, value(i))])


def hostile_datagrams():
    busy = who(0x12)
    bad = [("empty", b""), ("one byte", b"\x02"), ("a header cut short", busy[:7]), ("a header alone", busy[:8]), ("cut before the last byte", busy[:-2]),
           ("a wrong inverse version", msg(0x0004, busy[8:], inv=0x00)), ("a length that says more", msg(0x0004, busy[8:], length=64)),
           ("a length that says less", msg(0x0004, busy[8:], length=32)), ("length 0xFFFFFFFF", msg(0x0004, busy[8:], length=0xFFFFFFFF)),
           ("a high length byte", msg(0x0004, busy[8:], length=0x01000021)), ("an announcement of 31", msg(0x0004, busy[8:39])),
           ("an announcement of 34", msg(0x0004, busy[8:] + b"\x12")), ("another kind", msg(0x0006, busy[8:])), ("a refusal", msg(0x0000, b"\x01")),
           ("lines of 2", msg(0x4002, b"\x00\x01")), ("lines of 4", msg(0x4002, b"\x00\x01\x01\x00")), ("our own question back", WHO), ("too long to take", bytes(600))]
    for name, data in bad:
        m = talk("datagram with " + name, ANSWERED, DONE, look=lambda m, n: [(5, data)])
        check("datagram with %s: not believed" % name, m.looks == 1 and said(m, "gateway") == ["gateway before: no answer"], said(m, "gateway"))
    m = talk("junk before the right answer", BUSY, DOOR, look=lambda m, n: [(1, b"\x55" * 40), (2, busy[:20]), (3, busy[20:]), (5, busy)], most=13100)
    m = talk("a flood of junk", ANSWERED, DONE, look=lambda m, n: [(0, b"\x55" * 9)] * 100000 if n == 1 else [])
    check("a flood of junk: the look ends", m.looks == 1 and m.opened_at[0] <= 3100, (m.looks, m.opened_at))
    rnd = random.Random(20261228)
    for k in range(150):
        def look(m, n):
            out = []
            for d in range(rnd.randrange(5)):
                base = rnd.choice([who(rnd.choice([0, 0x12, rnd.randrange(256)])), lines_(rnd.randrange(4), rnd.randrange(4)), bytes(rnd.randrange(60))])
                base = bytearray(base)
                for _ in range(rnd.choice([0, 0, 1, 3])):
                    if base: base[rnd.randrange(len(base))] = rnd.randrange(256)
                if rnd.random() < 0.2: base = base[:rnd.randrange(len(base) + 1)]
                if rnd.random() < 0.1: base += bytes(rnd.randrange(300))
                out.append((rnd.randrange(4000), bytes(base)))
            return out
        close = rnd.random() < 0.5
        m = Module(look=look, route=(lambda m: [(5, CLOSE)]) if close else None).run()
        ok = not m.wrong and m.closes == m.opened and m.opens <= 2 and m.udp_closes == m.looks and m.s.end != OPEN and m.elapsed() <= 140000 \
            and all(LINE.match(x) for x in m.lines) and CHASSIS.decode() not in "".join(m.lines)
        if not ok:
            check("datagrams by chance, round %d" % k, False, (m.wrong, m.s.end, m.elapsed(), [x for x in m.lines if not LINE.match(x)]))
            break
    else:
        check("150 rounds of datagrams by chance: nothing that must not happen", True)


for part in (the_gateway, closed_at_once, hostile_datagrams, the_good_way, failures, closing, strange_answers, pieces_and_alive, moving_and_stopping, clocks, pace):
    part()
print()
print("the longest tap took %d ms of its own clock (%s). A connection has 20000 ms from before it is opened, looked at only" % tuple(slowest_run))
print("while it waits; before the first there is up to 10 s of waiting for a busy line, between the two 10 s.")
print("%d checks, %d failed" % (count, len(failed)))
for f in failed:
    print("  FAIL  " + f)
sys.exit(1 if failed else 0)
