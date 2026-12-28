#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The conversation with the car (core/ask.c, the C code that goes into the car, built by `make pc` with the checks of
the compiler for undefined behaviour) against a make-believe module in this file, with a clock of its own: a recv that
has nothing to give moves the clock on by the time asked, so no test waits.

Every byte that is sent, in every test, is held against the one rule: routing activation, the answer to an alive
check, or "read one of six values" from 0E80 to 1630. Nothing else, and never a second question while one is out.

    python3 tests/test_core.py        needs: make pc"""
import ctypes as C
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = C.CDLL(os.path.join(HERE, "build", "pc", "libask.so"))

NOT, DOOR, LET_IN, FIRST, ALL, PACE, DONE = range(7)
OPEN, ANSWERED, NO_DOOR, SILENT, NOT_LET_IN, NOT_PASSED, REFUSED, CLOSED, GARBLED, MOVES, STOPPED = range(11)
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
MOST = 26000                     # ms of the module's own clock, from its first look at it to the end


class Env(C.Structure):
    _fields_ = [("open", C.CFUNCTYPE(C.c_int)), ("send", C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint32)),
                ("recv", C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint32, C.c_uint32)), ("close", C.CFUNCTYPE(None)),
                ("ticks", C.CFUNCTYPE(C.c_uint32)), ("log", C.CFUNCTYPE(None, C.c_char_p)), ("stop", C.CFUNCTYPE(C.c_int))]


class Value(C.Structure):
    _fields_ = [("has", C.c_int), ("tenths", C.c_int)]


class State(C.Structure):
    _fields_ = [("step", C.c_int), ("end", C.c_int), ("code", C.c_int), ("value", Value * 6),
                ("answers", C.c_uint32), ("pace_ms", C.c_uint32), ("longest_ms", C.c_uint32)]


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


class Module:
    """The other side. A reply is (delay_ms, bytes or CLOSE); route(m) and answer(m, id, nth) give lists of them.
    The last reply to a question is its answer: until it has arrived, no other question may be sent. A reply with a
    third part, False, is only talk after the answer."""

    def __init__(self, route=None, answer=None, start=1000, open_error=0, open_ms=0, close_ms=0,
                 chop=False, joined=False, send_fails_at=0, silent_close=False):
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
        self.now += self.open_ms
        return self.open_error

    def _send(self, p, n):
        data = C.string_at(p, n)
        if self.opens != 1 or self.open_error or self.closes:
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
        if self.closes or not self.opens:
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
        self.closes += 1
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
                  r"closed\. how far it came: |how it ended: |reason: |answers in the last part: |in ms: |the slowest, ms: )-?\d+|"
                  r"(%s): -?\d+ tenths, raw 0x[0-9A-F]{4})\Z" % NAMES)


def talk(what, end, step=None, code=None, **k):
    """one conversation, with everything that must hold after every one of them"""
    before = k.pop("before", None)
    m = Module(**k)
    if before:
        before(m)
    m.run()
    s = m.s
    got = (s.end, s.step, s.code)
    check(what + ": how it ends", s.end == end and step in (None, s.step) and code in (None, s.code),
          "end, step, code = %s, wanted %s" % (got, (end, step, code)))
    check(what + ": only what may be sent, one question at a time", not m.wrong, m.wrong)
    check(what + ": closed once if it was opened", m.closes == (0 if m.open_error else 1) and m.opens == 1, (m.opens, m.closes))
    check(what + ": over within %d s" % (MOST // 1000), m.elapsed() <= MOST, m.elapsed())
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
    m = talk("closed right after the connection", CLOSED, LET_IN, route=lambda m: [(5, CLOSE)])
    talk("closed after routing activation", CLOSED, FIRST, route=lambda m: [(5, routed()), (5, CLOSE)])
    for k, step in ((1, FIRST), (2, ALL), (3, ALL), (4, ALL), (5, ALL), (6, ALL), (7, PACE), (8, PACE), (20, PACE)):
        m = talk("closed after question %d" % k, CLOSED, step, answer=question(k, [(5, CLOSE)]))
        check("closed after question %d: no further one" % k, len(m.asked) == k, len(m.asked))
    talk("closed in the pause between two questions", CLOSED, PACE, answer=question(9, [(20, value(SPEED)), (30, CLOSE)]))
    talk("closed in the middle of a message", CLOSED, FIRST, answer=lambda m, i, n: [(20, value(i)[:11]), (21, CLOSE)])
    for k, step in ((1, LET_IN), (2, FIRST), (5, ALL), (10, PACE)):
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

    m = talk("asked to stop before anything came", STOPPED, LET_IN, before=lambda m: setattr(m, "stopped", True))
    check("asked to stop before anything: no question", not m.asked)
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
    check("stop as an answer arrives: at most one question more", len(m.sent) - seen["sent"] <= 1, len(m.sent) - seen["sent"])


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


for part in (the_good_way, failures, closing, strange_answers, pieces_and_alive, moving_and_stopping, clocks, pace):
    part()
print()
print("the longest conversation took %d ms of its own clock (%s). The limit of the module is 20000 ms from before the" % tuple(slowest_run))
print("connection is opened, looked at only while it waits: the true maximum is that plus one wait of 100 ms and the goodbye.")
print("%d checks, %d failed" % (count, len(failed)))
for f in failed:
    print("  FAIL  " + f)
sys.exit(1 if failed else 0)
