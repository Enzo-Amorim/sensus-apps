#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The talk with the car (core/sound.c, the C code that goes into the car, built with the compiler's checks for
undefined behaviour) against a make-believe car in this file. The car has its own levels, a memory where the Player
program keeps the last answer, and a clock of its own that only a pause moves on, so no test waits.

Held against the rules after every job, in every test:
  - every message is one of three sentences, byte for byte, with a running number: "tell the equalizer", "tell the
    sound settings", "band b to level l"; b from 1 to the number of bands the car last showed, l from -12 to 12;
  - nothing at all is sent to another build, or with no Player there;
  - no band is moved before `keep` said yes, and `keep` got the values the car had then;
  - after every SND_TRY and every SND_SET that did not end well, the car is back at the values it had before the job,
    unless sending itself failed: the unit refused a message, or one on the way back was lost;
  - "done" is only said when the car has what was asked for;
  - SND_SET sends the bands that differ, each once, and no other;
  - a job comes to its end, in bounded time.
Two limits, where nobody could know what the car has: an answer that takes longer than the core waits for it (2 s), and a
first question that is never answered while an older answer stands in the Player's memory. There the rules about
messages, ranges and the first values still hold; "the car is back" is not promised. The runs count such jobs.

    python3 tests/test_core.py                 all of it, the runs by chance side by side
    python3 tests/test_core.py --chance N K    only runs by chance: part K of the parts, N runs"""
import ctypes as C
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = C.CDLL(os.environ.get("SOUND_LIB") or os.path.join(HERE, "build", "pc", "libsound.so"))

READ, TRY, SET = range(3)
OPEN, DONE, NO_PLAYER, BUILD, SILENT, TYPE, CUSTOM, KEEP, SEND, DIFFERENT, WISH, STOPPED = range(12)
ENDS = "OPEN DONE PLAYER BUILD SILENT TYPE CUSTOM KEEP SEND DIFFERENT WISH STOPPED".split()
JOBS = "READ TRY SET".split()
SEEN, NOT_YET, OTHER_BUILD, GONE = 1, 0, -1, -2
BANDS_OF = {1: 9, 2: 5, 3: 5, 4: 9}                      # worked out by hand from the study of the unit's own menu
LONGEST = 16000                                           # ms of the car's clock for one job
PARTS, RUNS = 4, 1500
LOOSE = ("a band above", "level", "moved ", "not one of", "sent to", "sent something", "kept", "the first values", "says the first", "an end", "a pause", "the job took", "reading moved", "the try moved")


class Seen(C.Structure):
    _fields_ = [("type", C.c_int), ("preset", C.c_int), ("level", C.c_int * 9), ("tone", C.c_int * 2)]


class Env(C.Structure):
    _fields_ = [("send", C.CFUNCTYPE(C.c_int, C.POINTER(C.c_ubyte), C.c_uint32)), ("look", C.CFUNCTYPE(C.c_int, C.POINTER(Seen))),
                ("pause", C.CFUNCTYPE(None, C.c_uint32)), ("stop", C.CFUNCTYPE(C.c_int)),
                ("keep", C.CFUNCTYPE(C.c_int, C.POINTER(C.c_int), C.c_int)), ("log", C.CFUNCTYPE(None, C.c_char_p)),
                ("keep_tone", C.CFUNCTYPE(C.c_int, C.POINTER(C.c_int), C.c_int))]      # the boost: tests/test_boost.py


class State(C.Structure):
    _fields_ = [("end", C.c_int), ("bands", C.c_int), ("preset", C.c_int), ("has_first", C.c_int), ("moved", C.c_int),
                ("level", C.c_int * 9), ("first", C.c_int * 9), ("sent", C.c_uint32), ("spare", C.c_int * 40)]     # room for what the core may add


LIB.snd_run.argtypes = [C.POINTER(Env), C.c_int, C.POINTER(C.c_int), C.POINTER(State)]
LIB.snd_run.restype = C.c_int
LIB.snd_bands.argtypes = [C.c_int]
LIB.snd_bands.restype = C.c_int

failed, count = [], 0


def check(what, ok, more=""):
    global count
    count += 1
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)[:700]))
    if not ok: failed.append(what)


class Car:
    """Everything that can go wrong is a function or a set given by the test:
    late(n): ms until the n-th question is answered, None for never.   refuse, lose: numbers of messages (from 0) that
    the unit does not take, or takes and never delivers; or a function of the number and of what the message says.   round(l): what the car makes of a level.
    at_message(car, n): called before the n-th message arrives.   stop_at: the app closes at this call of its."""

    def __init__(self, kind=1, preset=0, level=None, late=None, refuse=(), lose=(), round_=None, build=SEEN, at_message=None,
                 stop_at=None, keep=True, filled=True, bad_look=None, leaves=True):
        self.leaves = leaves
        self.kind, self.preset = kind, preset
        self.level = list(level or [0] * 9)
        self.late, self.refuse, self.lose = late or (lambda n: 40), refuse, lose
        self.round = round_ or (lambda l: l)
        self.build, self.at_message, self.stop_at, self.keeps = build, at_message, stop_at, keep
        self.memory = (kind, preset, list(self.level)) if filled else (0, 0, [0] * 9)       # what the Player holds
        self.bad_look = bad_look or (lambda n: None)
        self.now = self.calls = self.asks = self.looks = self.last = 0
        self.number, self.last_sent = 0, -1000            # the running number that the next message must have, and when the last one went
        self.closed_at = self.closed_sent = None          # the time, and the number of messages, when the app was closed
        self.closing = False
        self.answers, self.sent, self.moves, self.kept, self.wrong, self.lines = [], [], [], [], [], []
        self.shown_bands = 0                              # what the last look told, and the first one of this job
        self.job_bands, self.asked, self.heard = 0, False, None      # heard: this job's first question gets an answer
        self.blind = 0
        self.lost, self.refused = [], []
        self.s = State()
        self.env = Env(Env._fields_[0][1](self.e_send), Env._fields_[1][1](self.e_look), Env._fields_[2][1](self.e_pause),
                       Env._fields_[3][1](self.e_stop), Env._fields_[4][1](self.e_keep), Env._fields_[5][1](self.lines.append), Env._fields_[6][1](lambda t, n: self.wrong.append("keeps bass and subwoofer") or 0))

    # ---- what the core calls
    def step(self, sending=0):
        if self.stop_at is not None and self.calls >= self.stop_at and not self.closing:
            self.closing, self.closed_at, self.closed_sent = True, self.now, len(self.sent) + sending
        self.calls += 1
        if self.calls > 100000: raise SystemExit("the core does not come to an end")

    def deliver(self):
        for a in [a for a in self.answers if a[0] <= self.now]: self.memory = a[1]
        self.answers = [a for a in self.answers if a[0] > self.now]

    def e_send(self, p, n):
        self.step(1)
        m, k = bytes(p[:n]), len(self.sent)
        self.asked = True
        if self.build != SEEN: self.wrong.append("sent to another build or to nobody: " + m.hex())
        run = self.number & 0xFFFF
        head = bytes([0x2F, 0x01, 0x24, 0, 0, run & 255, run >> 8, 1])
        what = {head + bytes([0x0C, 0, 0, 1]): "sound", head + bytes([0x23, 0, 0, 1]): "bands"}.get(m)
        if what is None and len(m) == 14 and m[:12] == head + bytes([0x1D, 0, 0, 1]):
            band, level = m[12], m[13] - 256 if m[13] > 127 else m[13]
            what = (band, level)
            if not 1 <= band <= self.shown_bands: self.wrong.append("a band above the %d that the car last showed: %d" % (self.shown_bands, band))
            if not -12 <= level <= 12: self.wrong.append("level %d" % level)
            if not self.kept_ok(): self.wrong.append("moved before the first values were safe")
        if what is None: self.wrong.append("not one of the three sentences: " + m.hex())
        if self.now - self.last_sent < 100: self.wrong.append("two messages %d ms apart" % (self.now - self.last_sent))
        if self.refuse(k, what) if callable(self.refuse) else k in self.refuse:
            self.sent.append((what, "refused")); self.refused.append(k)
            return 0
        self.number, self.last_sent = self.number + 1, self.now
        if self.at_message: self.at_message(self, k)
        if self.lose(k, what) if callable(self.lose) else k in self.lose:
            self.sent.append((what, "lost")); self.lost.append(k)
            if what == "bands" and self.heard is None: self.heard = False
            return 1
        self.sent.append((what, "taken"))
        if isinstance(what, tuple):
            self.level[what[0] - 1] = self.round(what[1])
            if self.leaves: self.preset = 255              # the first real car: a moved band takes it off Custom
            self.moves.append(what)
        else:
            wait = self.late(self.asks)
            self.asks += 1
            if what == "bands" and self.heard is None: self.heard = wait is not None
            if wait is not None:                          # one line, one after the other: no answer overtakes another
                self.last = max(self.last, self.now + wait)
                self.answers.append((self.last, (self.kind, self.preset, list(self.level))))
        return 1

    def kept_ok(self): return bool(self.s.has_first) or bool(self.kept and self.kept[-1][1])

    def e_look(self, k):
        self.step()
        self.deliver()
        n, self.looks = self.looks, self.looks + 1
        r = self.bad_look(n)
        if r is not None: return r
        if self.build != SEEN: return self.build
        if self.memory is None: return NOT_YET
        k[0].type, k[0].preset = self.memory[0], self.memory[1]
        for i in range(9): k[0].level[i] = self.memory[2][i]
        self.shown_bands = BANDS_OF.get(self.memory[0], self.shown_bands)
        n = BANDS_OF.get(self.memory[0], 0)
        if self.job_bands == 0 and self.asked and all(-12 <= l <= 12 for l in self.memory[2][:n]): self.job_bands = n
        return SEEN

    def e_pause(self, ms):
        self.step()
        if not 1 <= ms <= 500: self.wrong.append("a pause of %d ms" % ms)
        self.now += ms

    def e_stop(self):
        self.step()
        return int(self.closing)

    def e_keep(self, level, n):
        self.step()
        ok = self.keeps
        self.kept.append(([level[i] for i in range(n)], ok))
        if self.s.has_first: self.wrong.append("the first values are written a second time")
        if self.kept[-1][0] != self.level[:n]: self.wrong.append("kept %s, the car had %s" % (self.kept[-1][0], self.level[:n]))
        return int(ok)

    # ---- one job, held against the rules
    def job(self, what, wish=None):
        """runs it and gives the end; what broke a rule is in self.wrong"""
        s, before, began, first_message, was_first = self.s, list(self.level), self.now, len(self.sent), bool(self.s.has_first)
        self.job_bands, self.asked, self.heard = 0, False, None
        self.deliver()
        old = any(m is not None and m[0] in BANDS_OF and m[2] != self.level for m in [self.memory] + [a[1] for a in self.answers])
        rules = len(self.wrong)
        end = LIB.snd_run(C.byref(self.env), what, (C.c_int * 9)(*(list(wish) + [99] * 9)[:9]) if wish is not None else None, C.byref(s))
        n = self.job_bands or 9
        mine = self.sent[first_message:]
        steps = [(m, how) for m, how in mine if isinstance(m, tuple)]
        wrong = self.wrong
        if end != s.end or not DONE <= end <= STOPPED: wrong.append("an end that there is not: %d, %d" % (end, s.end))
        if self.now - began > LONGEST: wrong.append("the job took %d ms" % (self.now - began))
        if what == READ and steps: wrong.append("reading moved a band")
        if end in (BUILD, NO_PLAYER) and self.build != SEEN and mine: wrong.append("sent something")
        if end in (CUSTOM, KEEP, WISH) and steps: wrong.append("moved something, and says nothing was moved")
        # the way out is the first message to each band in rising order; what comes after is the way back
        want = None
        if what == SET and wish is not None: want = list(wish)[:n]
        if what == TRY and steps: want = [before[0] + (1 if before[0] < 12 else -1)] + before[1:n]
        out = 0
        for m, _ in steps:
            if want is None or m[0] > n or m[1] != want[m[0] - 1] or (out and m[0] <= steps[out - 1][0][0]): break
            out += 1
        back = steps[out:]
        if self.closing:
            late = [m for i, (m, _) in enumerate(self.sent) if i >= max(first_message, self.closed_sent) and isinstance(m, tuple)]
            if len(late) > len(back): wrong.append("goes on moving bands after the app is closed: %s" % late)
            most = (3 if any(how == "refused" for _, how in mine) else 1) * (n + 1) * 120 + 240
            if self.now - max(began, self.closed_at) > most: wrong.append("closing took %d ms" % (self.now - self.closed_at))
        if end == STOPPED and steps and mine[-1][0] != "bands": wrong.append("closed, put back, and the car is not asked once more")
        if what == TRY and out > 1: wrong.append("the try moved more than one band")
        if what == SET and want is not None and steps:
            differ = [(i + 1, want[i]) for i in range(n) if want[i] != before[i]]
            went = [m for m, _ in steps[:out]]
            if went != differ[:len(went)] or (end == DONE and (went != differ or back)):
                wrong.append("sent %s for %s, what differs is %s" % ([m for m, _ in steps], want, differ))
        for m, _ in back:
            if m[0] > n or m[1] != before[m[0] - 1] or (want is not None and want[m[0] - 1] == before[m[0] - 1]):
                wrong.append("on the way back: band %d to %d, it had %s" % (m[0], m[1], before))
        self.way_back_lost = any(how != "taken" for _, how in back)
        self.any_refused = any(how == "refused" for _, how in mine)
        ended_well = what == SET and end == DONE
        if end == DONE and what == SET and self.level[:n] != want: wrong.append("says done, asked %s, the car has %s" % (want, self.level[:n]))
        if end == DONE and what == TRY and (len(steps) < 2 or not s.moved): wrong.append("the try says done without a step and a step back")
        if end == DONE and [s.level[i] for i in range(n)] != self.level[:n]: wrong.append("tells other levels than the car has")
        here = min(n, BANDS_OF.get(self.kind, 9))         # bands that went away while the job ran cannot be put back
        if self.preset in (0, 255) and not ended_well and self.level[:here] != before[:here]:
            if not (self.way_back_lost or self.any_refused):
                wrong.append("%s ended with %s, the car is not back: %s, it had %s" % (JOBS[what], ENDS[end], self.level, before))
            elif end == DONE: wrong.append("says done, and the car is not back")
        if not was_first and s.has_first and [s.first[i] for i in range(n)] != before[:n]: wrong.append("the first values are not what the car had")
        if old and not self.heard and end not in (BUILD, NO_PLAYER):
            # An older answer stands in the Player's memory, or is on its way there, and the first question of this job was
            # never answered: nobody can know then what the car has. Only what is wrong whatever the car has counts.
            self.blind += 1
            wrong[rules:] = [w for w in wrong[rules:] if w.startswith(LOOSE)]
        if s.has_first and not was_first and not any(ok for _, ok in self.kept): wrong.append("says the first values are safe, they are not")
        return end


def talk(name, car, job, want, wish=None, moves=None):
    end = car.job(job, wish)
    check("%s: %s ends with %s" % (name, JOBS[job], ENDS[want]), end == want, "%s, sent %s" % (ENDS[end], car.sent))
    check(name + ": the rules hold", not car.wrong, car.wrong)
    if moves is not None: check(name + ": the messages to the bands", car.moves == moves, car.moves)
    return car


FIVE, NINE = [3, -2, 0, 12, -12, 0, 0, 0, 0], [1, 2, 3, 4, 5, 6, 7, 8, 9]


def the_good_way():
    for kind, bands in ((0, 0), (1, 9), (2, 5), (3, 5), (4, 9), (5, 0), (6, 0), (-1, 0), (255, 0)):
        check("type %d has %d bands" % (kind, bands), LIB.snd_bands(kind) == bands, LIB.snd_bands(kind))
    for kind, level in ((2, FIVE), (1, NINE), (3, FIVE), (4, NINE)):
        n, name = BANDS_OF[kind], "type %d" % kind
        car = talk(name, Car(kind, level=level), READ, DONE, moves=[])
        check(name + ": reading asks two questions", [m for m, _ in car.sent] == ["sound", "bands"], car.sent)
        check(name + ": what was read", (car.s.bands, car.s.preset, list(car.s.level)[:n], car.s.has_first, car.s.moved) == (n, 0, level[:n], 0, 0))
        talk(name, car, TRY, DONE, moves=[(1, level[0] + 1), (1, level[0])])
        check(name + ": the first values", list(car.s.first)[:n] == level[:n] and car.kept == [(level[:n], True)] and car.s.moved == 1, (list(car.s.first), car.kept))
        car.moves.clear()
        wish = [level[0], -12, 12] + level[3:n]
        talk(name, car, SET, DONE, wish, moves=[(b, l) for b, l in ((2, -12), (3, 12)) if level[b - 1] != l])
        car.moves.clear()
        talk(name + ", the same again", car, SET, DONE, wish, moves=[])
        talk(name + ", back to the first values", car, SET, DONE, list(car.s.first)[:n])
        check(name + ": the car is as before the app", car.level == level and len(car.kept) == 1, car.level)
    for l, other in ((12, 11), (11, 12), (-12, -11)):
        talk("a try at level %d" % l, Car(1, level=[l] + [0] * 8), TRY, DONE, moves=[(1, other), (1, l)])
    talk("the values come late, but come", Car(1, level=NINE, late=lambda n: 1500, filled=False), READ, DONE)
    talk("a try with late answers", Car(1, level=NINE, late=lambda n: 1500), TRY, DONE)
    car = Car(1, level=NINE)
    car.s.sent = car.number = 0x1FFFE
    talk("the running number wraps", car, TRY, DONE)


def what_goes_wrong():
    for build, end in ((OTHER_BUILD, BUILD), (GONE, NO_PLAYER)):
        for job in (READ, TRY, SET):
            car = talk(ENDS[end], Car(1, build=build), job, end, [0] * 9)
            check(ENDS[end] + ": not one message, nothing kept", not car.sent and not car.kept and not car.s.has_first)
    never = lambda n: None
    talk("no answer, nothing to read", Car(1, late=never, filled=False), READ, TYPE)
    car = Car(1, late=never)
    car.memory = None
    talk("the memory cannot be read", car, READ, SILENT)
    for level in (13, -13, 0x7FFFFFFF, -0x80000000):
        for at in (0, 4, 8):
            l = [0] * 9
            l[at] = level
            talk("a level of %d in band %d is not believed" % (level, at + 1), Car(1, level=l), READ, SILENT, moves=[])
    for kind in (0, 5, 6, 255, -1): talk("type %d: the bands are not known" % kind, Car(kind), TRY, TYPE, moves=[])
    for preset in (1, 2, 3, 4, 254):
        for job in (TRY, SET):
            car = talk("the car is on preset %d" % preset, Car(1, preset=preset, level=NINE), job, CUSTOM, [0] * 9, moves=[])
            check("preset %d: nothing kept, the values are there to show" % preset, not car.kept and car.s.preset == preset and list(car.s.level) == NINE)
        talk("reading on preset %d is allowed" % preset, Car(1, preset=preset, level=NINE), READ, DONE)
    # what happened in the first car on 28 Dec 2026: the try took it off Custom, and version 0.1.0 then refused everything
    mine = [5, 5, 6, 8, 8, 0, 0, 0, 0]
    car = Car(2, level=mine)
    talk("the first car: the try", car, TRY, DONE)
    check("the first car: it is on no preset after the try, and has its levels again", car.preset == 255 and car.level == mine, (car.preset, car.level))
    for n, want in enumerate(([3, 2, -1, 1, 3, 0, 0, 0, 0], [0] * 9, [-2, 0, 3, 2, 0, 0, 0, 0, 0], mine)):
        talk("the first car: sound %d after the other" % n, car, SET, DONE, want)
        check("the first car: sound %d is there" % n, car.level[:5] == want[:5] and car.preset == 255, (car.preset, car.level))
    check("the first car: the kept values are the ones from before the app", list(car.s.first)[:5] == mine[:5] and len(car.kept) == 1, (list(car.s.first), car.kept))
    talk("a car that is on no preset from the start", Car(2, preset=255, level=mine), TRY, DONE)
    talk("a car that stays on Custom", Car(2, level=mine, leaves=False), TRY, DONE)
    # what the first car shows on its own preset Warm (the owner's photo of the page, 28 Dec 2026): five bands
    for kind in (2, 3):
        warm = Car(kind, preset=1, level=[4, 6, -2, -2, -3, 0, 0, 0, 0])
        talk("the car on Warm, type %d" % kind, warm, READ, DONE, moves=[])
        talk("the car on Warm, type %d" % kind, warm, TRY, CUSTOM, moves=[])
        check("the car on Warm, type %d: nothing moved, nothing kept, nothing called tried" % kind,
              warm.level[:5] == [4, 6, -2, -2, -3] and not warm.kept and not warm.s.has_first and not warm.s.moved and list(warm.s.level)[:5] == [4, 6, -2, -2, -3])
    for job in (TRY, SET):
        car = talk("the first values cannot be kept", Car(1, level=NINE, keep=False), job, KEEP, [0] * 9, moves=[])
        check("not kept: says so", not car.s.has_first and len(car.kept) == 1)
    for bad in ([13] + [0] * 8, [0] * 8 + [-13], [0, 0, 0, 0, 99999, 0, 0, 0, 0]):
        talk("a wish of %s" % bad, Car(1, level=NINE), SET, WISH, bad, moves=[])
    talk("no wish at all", Car(1, level=NINE), SET, WISH, None, moves=[])
    car = talk("a wish out of range in a band this car has not", Car(2, level=FIVE), SET, DONE, [0] * 5 + [99] * 4)
    # the car takes the message and makes something else of it, or never hears it
    talk("the car rounds to even levels", Car(1, level=[0] * 9, round_=lambda l: l - (l & 1)), TRY, DIFFERENT, moves=[(1, 1), (1, 0)])
    talk("the car rounds, more bands", Car(1, level=[2] * 9, round_=lambda l: l - (l & 1)), SET, DIFFERENT, [3, 4, 5, 2, 2, 2, 2, 2, 6])
    talk("the car stops at 10", Car(1, level=[0] * 9, round_=lambda l: max(-10, min(10, l))), SET, DIFFERENT, [12] * 9)
    talk("the step is lost", Car(1, level=NINE, lose={1}), TRY, DIFFERENT)
    talk("the question after the step is lost", Car(1, level=NINE, lose={2}), TRY, DIFFERENT)
    talk("the third of nine bands is lost", Car(1, level=NINE, lose={3}), SET, DIFFERENT, [0] * 9)
    talk("the last of nine bands is lost", Car(1, level=NINE, lose={9}), SET, DIFFERENT, [0] * 9)
    talk("the unit refuses the third band", Car(1, level=NINE, refuse={3}), SET, SEND, [0] * 9)
    talk("the unit refuses the first question", Car(1, level=NINE, refuse={0}), READ, SEND)
    for n in (0, 1, 2):
        car = talk("the unit refuses message %d of a try" % n, Car(1, level=NINE, refuse={n}), TRY, SEND)
        check("refused message %d: the car is back" % n, car.level == NINE, car.level)
    # the Player goes away, or is another one, while the job runs
    for r, end in ((GONE, NO_PLAYER), (OTHER_BUILD, BUILD)):
        for at in (1, 2, 3):
            car = Car(1, level=NINE, bad_look=lambda n, at=at, r=r: r if n >= at else None)
            car.job(TRY)
            check("%s from look %d on: the rules hold, the car is back" % (ENDS[end], at), not car.wrong and car.level == NINE, (car.wrong, car.level))
    # the number of bands changes while a job runs
    for old, new in ((1, 2), (2, 1), (4, 3), (1, 0)):
        for at in range(0, 12):
            def change(car, n, at=at, new=new):
                if n == at: car.kind = new
            car = Car(old, level=[0] * 9, at_message=change)
            car.job(READ)
            end = car.job(SET, [5] * BANDS_OF[old])
            check("type %d turns into %d at message %d: the rules hold (%s)" % (old, new, at, ENDS[end]), not car.wrong, car.wrong)


    # ... and shows levels that cannot be read at the same time
    def shrink(car, n):
        if n == 12: car.kind, car.level[8] = 2, 99
    car = Car(1, level=[0] * 9, at_message=shrink)
    car.job(READ)
    end = car.job(SET, [5] * 9)
    check("nine bands turn into five with an unreadable level: no band above the five (%s)" % ENDS[end], not car.wrong, car.wrong)


    # a five-band car: nobody knows what stands in the places of bands 6 to 9, and it must not matter
    for junk in (99, -128, 127, 13):
        car = Car(2, level=[4, 6, -2, -2, -3] + [junk] * 4)
        ends = [car.job(READ), car.job(TRY), car.job(SET, [3, -1, -1, 2, 4])]
        check("five bands, %d in the places of the other four: read, tried and set all the same" % junk,
              ends == [DONE] * 3 and not car.wrong and car.level == [3, -1, -1, 2, 4] + [junk] * 4 and car.kept == [([4, 6, -2, -2, -3], True)], ([ENDS[e] for e in ends], car.wrong))


def closing():
    """the app is closed at every possible point of a try and of a set, for five and nine bands"""
    for kind, level in ((2, FIVE), (1, NINE)):
        n = BANDS_OF[kind]
        for job, wish in ((READ, None), (TRY, None), (SET, [-x for x in level[:n]])):
            whole = Car(kind, level=level)
            whole.job(job, wish)
            bad, ends = [], set()
            for at in range(whole.calls + 1):
                car = Car(kind, level=level, stop_at=at)
                ends.add(ENDS[car.job(job, wish)])
                if car.wrong: bad.append((at, car.wrong))
            check("type %d, %s: closed at each of %d points, the car is back or has all of it" % (kind, JOBS[job], whole.calls + 1),
                  not bad and "STOPPED" in ends and ends <= {"STOPPED", "DONE"}, (bad[:2], ends))
    # and with something wrong on top: a refused or a lost message at every place
    for how in ("refuse", "lose"):
        bad = []
        for k in range(8):
            whole = Car(2, level=FIVE, **{how: {k}})
            whole.job(SET, [1, 1, 1, 1, 1])
            for at in range(0, whole.calls + 1, 3):
                car = Car(2, level=FIVE, stop_at=at, **{how: {k}})
                car.job(SET, [1, 1, 1, 1, 1])
                if car.wrong: bad.append((k, at, car.wrong))
        check("closed at every third point, with message k %sd, k from 0 to 7" % how, not bad, bad[:2])


def the_way_back():
    """one message that is lost on the way back, with everything else in order"""
    for name, car, job, wish in (("a try", Car(1, level=NINE, lose={3}), TRY, None),):
        end = car.job(job, wish)
        check(name + ", the step back is lost: the rules hold", end in (DONE, DIFFERENT) and not car.wrong, (ENDS[end], car.wrong))
        check(name + ", the step back is lost: the car is brought back all the same", car.level == NINE, "it stays at %s, it had %s; sent %s" % (car.level, NINE, car.sent))
    lost = Car(1, level=NINE, lose={3, 11})
    end = lost.job(SET, [0] * 9)
    check("a set, one band lost on the way out and one on the way back: brought back all the same", lost.level == NINE, "%s: %s" % (ENDS[end], lost.level))
    once = Car(1, level=NINE, refuse={4, 5})
    end = once.job(SET, [0] * 9)
    check("a set, the unit refuses two messages in a row and then takes them again: brought back all the same", once.level == NINE, "%s: %s" % (ENDS[end], once.level))


def the_way_back_again():
    """what goes wrong on the way back itself, one thing at a time; the car had 3 -2 0 12 -12"""
    def times(n, what):                                   # true for the first n messages that say this
        left = [n]

        def is_it(k, m):
            if m != what or not left[0]: return False
            left[0] -= 1
            return True
        return is_it
    car = Car(2, level=FIVE, refuse=lambda k, m: m in ((5, 5), (1, 3)))
    car.job(SET, [5] * 5)
    check("band 1 is refused on the way back every time: the other bands are back", car.level[:5] == [5] + FIVE[1:5] and not car.wrong, (car.level, car.wrong))
    for lost in (1, 2):
        car = Car(2, level=FIVE, refuse=times(1, (5, 5)), lose=times(lost, (1, 3)))
        end = car.job(SET, [5] * 5)
        check("the message that puts band 1 back is lost %d times: it is said until the car has it" % lost, end == SEND and car.level[:5] == FIVE[:5] and not car.wrong, (ENDS[end], car.level, car.wrong))
    # the questions after the step are never answered, and the Player shows the old values still: they prove nothing
    quiet = lambda n: None if n in (3, 4, 5) else 40
    car = Car(2, level=FIVE, late=quiet, refuse=times(1, (1, 3)))
    car.job(READ)
    end = car.job(SET, [4] + FIVE[1:5])
    check("refused on the way back while the Player shows the old values: said again", car.level[:5] == FIVE[:5] and end == DIFFERENT and not car.wrong, (ENDS[end], car.level, car.wrong))


def looks():
    # right once, and then nothing that can be read until the end of the wait
    for r, what in ((NOT_YET, "nothing"), (GONE, "nobody"), (OTHER_BUILD, "another build")):
        car = Car(2, level=FIVE, bad_look=lambda n, r=r: r if n > 2 else None)
        end = car.job(READ)
        want = {NOT_YET: DIFFERENT, GONE: NO_PLAYER, OTHER_BUILD: BUILD}[r]
        check("two good looks, then %s: it does not say that it has read (%s)" % (what, ENDS[end]), end == want and not car.wrong, car.wrong)
    # once the car has shown something new, that is proof enough: no waiting to the end
    car = Car(2, level=FIVE)
    car.job(TRY)
    for wish in ([1, 2, 3, 4, 5], [0] * 5):
        began = car.now
        end = car.job(SET, wish)
        check("a set in a quick car takes %d ms" % (car.now - began), end == DONE and car.now - began < 7 * 120 + 2 * 300 and not car.wrong, car.wrong)


def slow_answers():
    """answers that take longer than the core looks for them: the next job meets the old answer in the Player's memory"""
    for ms in (300, 900, 1500, 1900, 2100, 2200):
        car = Car(1, level=NINE, late=lambda n: ms)
        ends = [ENDS[car.job(TRY)]]
        for _ in range(2):
            ends.append(ENDS[car.job(SET, [0] * 9)])
            ends.append(ENDS[car.job(SET, NINE)])
        check("answers after %d ms, one job after the other: the rules hold" % ms, not car.wrong, (ends, car.wrong))
    # slower than the core waits: it cannot know an old answer from a new one, so "the car is back" is not promised.
    # What still holds: only allowed messages, and the first values are the right ones.
    for ms in (2600, 3000, 4000, 6000):
        car = Car(1, level=NINE, late=lambda n: ms)
        for job, wish in ((TRY, None), (SET, [0] * 9), (SET, NINE), (SET, [0] * 9), (TRY, None)): car.job(job, wish)
        loose = [w for w in car.wrong if w.startswith(LOOSE)]
        check("answers after %d ms, longer than the core waits: only allowed messages, the first values are right" % ms, not loose and list(car.s.first) == NINE, loose)


def by_chance(runs, part):
    """whole lives of the app: five jobs in a row in a car that chance has made"""
    ends, bad, worst, blind = {}, [], 0, 0
    for k in range(runs):
        seed = part * 1000003 + k
        rnd = random.Random(seed)
        kind = rnd.choice([1, 1, 2, 2, 3, 4, 4, 0, 5])
        grid = rnd.choice([1, 1, 1, 1, 2, 3])
        far = rnd.choice([12, 12, 12, 10]) // grid * grid
        fit = lambda l, g=grid, f=far: max(-f, min(f, int(round(l / g)) * g))
        level = [fit(rnd.randint(-12, 12)) for _ in range(9)]
        pace = rnd.choice(["even", "even", "slow", "wild", "deaf"])
        base = rnd.randint(1, 1900)

        def late(n, rnd=rnd, pace=pace, base=base):
            if pace == "even": return base % 200 + 1
            if pace == "slow": return base
            if pace == "deaf": return None if rnd.random() < 0.5 else 50
            return rnd.randint(1, 1900)
        some = lambda p: {i for i in range(80) if rnd.random() < p}
        kinds = {}
        if rnd.random() < 0.1: kinds[rnd.randrange(60)] = rnd.choice([0, 1, 2, 3, 4, 5])
        if rnd.random() < 0.15: kinds[rnd.randrange(60)] = "preset"

        def event(car, n, kinds=kinds):
            e = kinds.get(n)
            if e == "preset": car.preset = 0 if car.preset else 2
            elif e is not None: car.kind = e
        if kind in (2, 3) and rnd.random() < 0.5: level[5:] = [rnd.choice([99, -128, 127, 13, -13]) for _ in range(4)]
        car = Car(kind, preset=rnd.choice([0] * 9 + [1]), level=level, late=late, refuse=some(rnd.choice([0, 0, 0, 0.05, 0.3])),
                  lose=some(rnd.choice([0, 0, 0, 0.05, 0.3])), round_=fit, at_message=event, keep=rnd.random() < 0.93,
                  build=rnd.choice([SEEN] * 14 + [OTHER_BUILD, GONE]), filled=rnd.random() < 0.8,
                  stop_at=rnd.randrange(400) if rnd.random() < 0.3 else None)
        if rnd.random() < 0.1: car.memory = None
        story = []
        for _ in range(5):
            job = rnd.choice([READ, TRY, TRY, SET, SET, SET])
            wish = [rnd.randint(-12, 12) for _ in range(9)]
            if rnd.random() < 0.3: wish = [fit(x) for x in wish]
            if rnd.random() < 0.3: wish = [w if rnd.random() < 0.3 else l for w, l in zip(wish, car.level)]
            if rnd.random() < 0.05: wish[rnd.randrange(9)] = rnd.choice([13, -13, 200, -300])
            began = car.now
            end = car.job(job, wish if rnd.random() > 0.01 else None)
            worst = max(worst, car.now - began)
            story.append(JOBS[job] + " " + ENDS[end])
            ends[ENDS[end]] = ends.get(ENDS[end], 0) + 1
            if car.wrong: break
            if end == STOPPED:                                   # the app was closed; it is opened again and has its file
                old, car.s, car.closing, car.stop_at = car.s, State(), False, None
                car.number = 0
                for name in ("has_first", "moved", "first", "bands"): setattr(car.s, name, getattr(old, name))
            if rnd.random() < 0.5: car.now += rnd.randint(0, 5000)      # the person does something else for a while
        blind += car.blind
        if car.wrong: bad.append((seed, story, car.wrong[:2]))
    check("part %d: %d lives by chance, every rule holds" % (part, runs), not bad, "%d broke one, the first: %s" % (len(bad), bad[:1]))
    missing = [e for e in ENDS[1:] if e not in ends]
    check("part %d: every end was met" % part, not missing or runs < 500, missing)
    print("      part %d: %s; the longest job took %d ms of the car's clock; %d jobs could not know what the car had"
          % (part, ", ".join("%s %d" % e for e in sorted(ends.items())), worst, blind))


def main():
    if sys.argv[1:2] == ["--chance"]:
        by_chance(int(sys.argv[2]), int(sys.argv[3]))
    else:
        jobs = [subprocess.Popen([sys.executable, os.path.abspath(__file__), "--chance", str(RUNS), str(k)], stdout=subprocess.PIPE, text=True) for k in range(PARTS)]
        for part in (the_good_way, what_goes_wrong, closing, the_way_back, the_way_back_again, looks, slow_answers): part()
        global count
        for k, j in enumerate(jobs):
            out = j.communicate()[0]
            print(out, end="")
            lines = [x for x in out.split("\n") if x[:6] in ("ok    ", "FAIL  ")]
            count += len(lines)
            failed.extend(x[6:].split("   <- ")[0] for x in lines if x.startswith("FAIL"))
            if len(lines) != 2 or j.returncode not in (0, 1): check("part %d of the runs by chance came to its end" % k, False, (j.returncode, out[-300:]))
    print("%d checks, %d failed" % (count, len(failed)))
    for f in failed: print("  FAIL  " + f)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
