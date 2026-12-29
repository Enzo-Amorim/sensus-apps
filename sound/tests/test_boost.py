#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The bass boost of core/sound.c against a car made up here: python3 tests/test_boost.py   (needs `make pc`)

The rule that matters: whatever is lost, refused, late or closed in the middle, "off" brings back the bass and the
subwoofer that the car had without the boost, also after the app was closed and opened again with only its file.
The limit of that promise: not more than four messages of one tap are lost without a word."""
import ctypes as C, os, random, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = C.CDLL(os.environ.get("SOUND_LIB") or os.path.join(HERE, "build", "pc", "libsound.so"))
READ, TRY, SET, TONE, BOOST = range(5)
DONE, PLAYER, BUILD, SILENT, TYPE, CUSTOM, KEEP, SEND, DIFFERENT, WISH, STOPPED = range(1, 12)
MORE = ((0, 0), (2, 3), (4, 6), (6, 9))                  # what each step adds to bass and subwoofer, as the README says
I, P = C.c_int, C.POINTER(C.c_int)


class Seen(C.Structure): _fields_ = [("type", I), ("preset", I), ("level", I * 9), ("tone", I * 2)]
class State(C.Structure):
    _fields_ = [(n, I) for n in ("end", "bands", "preset", "has_first", "moved")] + [("level", I * 9), ("first", I * 9), ("sent", C.c_uint32), ("sure", I), ("shown", I * 9)] + \
               [(n, I) for n in ("boost", "has_tone", "tone_read")] + [("tone", I * 2), ("tone_first", I * 2), ("tone_sure", I), ("deaf", I), ("guard", I * 8)]
class Env(C.Structure):
    _fields_ = [("send", C.CFUNCTYPE(I, C.POINTER(C.c_ubyte), C.c_uint32)), ("look", C.CFUNCTYPE(I, C.POINTER(Seen))), ("pause", C.CFUNCTYPE(None, C.c_uint32)), ("stop", C.CFUNCTYPE(I)),
                ("keep", C.CFUNCTYPE(I, P, I)), ("log", C.CFUNCTYPE(None, C.c_char_p)), ("keep_tone", C.CFUNCTYPE(I, P, I))]


LIB.snd_run.argtypes = [C.POINTER(Env), I, P, C.POINTER(State)]
failed, count = [], 0


def check(what, ok, more=""):
    global count
    count += 1
    if not ok: failed.append(what)
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)[:600]))


def boosted(plain, step): return [max(p, min(p + MORE[step][i], 9)) for i, p in enumerate(plain)]


class Car:
    def __init__(self, tone, late=lambda: 60, lose=lambda n, w: False, refuse=lambda n, w: False, deaf=(), filled=True, keeps=True, stop_at=None, kind=2):
        self.tone, self.plain, self.kind = list(tone), list(tone), kind
        self.late, self.lose, self.refuse, self.deaf, self.keeps, self.stop_at = late, lose, refuse, deaf, keeps, stop_at
        self.now = self.last = self.calls = 0
        self.sent_at = -1000
        self.memory = [kind, 255, [5, 5, 6, 8, 8, 0, 0, 0, 0], list(tone) if filled else [0, 0]]
        self.queue, self.sent, self.file, self.wrong, self.closing = [], [], None, [], False
        self.s = State(moved=1, bands=5)
        f = [t for _, t in Env._fields_]
        self.env = Env(f[0](self.e_send), f[1](self.e_look), f[2](self.e_pause), f[3](self.e_stop), f[4](lambda l, n: self.wrong.append("keeps bands") or 0), f[5](lambda t: None), f[6](self.e_keep))

    def tick(self):
        self.calls += 1
        if self.stop_at is not None and self.calls >= self.stop_at: self.closing = True
        if self.calls > 50000: raise SystemExit("the core does not come to an end")

    def e_send(self, p, n):
        self.tick()
        m, k = bytes(p[:n]), len(self.sent)
        if m[:5] != b"\x2f\x01\x24\0\0" or m[7] != 1 or m[9:12] != b"\0\0\1": self.wrong.append("another head: " + m.hex())
        what = {(12, 0x0C): "sound", (12, 0x23): "bands", (14, 0x06): 0, (14, 0x18): 1}.get((n, m[8]))
        if what is None: self.wrong.append("not a sentence of the boost: " + m.hex()); return 0
        level = None
        if n == 14:
            level = m[13] - 256 * (m[13] > 127)
            if m[12] != 0x80 or not -12 <= level <= 12: self.wrong.append("a tone out of range: " + m.hex())
            if self.file is None or self.file[1] != self.plain: self.wrong.append("moved while the file says %s, without the boost it is %s" % (self.file, self.plain))
            if what in self.deaf and self.s.deaf >> what & 1 and level != self.plain[what]: self.wrong.append("goes on moving what does nothing")
        if self.now - self.sent_at < 100: self.wrong.append("two messages %d ms apart" % (self.now - self.sent_at))
        if self.refuse(k, what): self.sent.append((what, level, 0)); return 0
        self.sent_at = self.now
        lost = self.losses < 4 and self.lose(k, what)
        self.losses += lost
        self.sent.append((what, level, 2 if lost else 1))
        if lost: return 1
        if level is not None:
            if what not in self.deaf: self.tone[what] = level
        else:
            self.last = max(self.last, self.now + self.late())
            self.queue.append((self.last, what, list(self.tone)))
        return 1

    def settle(self):
        for at, what, tone in [q for q in self.queue if q[0] <= self.now]:
            if what == "sound": self.memory[3] = tone
        self.queue = [q for q in self.queue if q[0] > self.now]

    def e_look(self, k):
        self.tick(); self.settle()
        k[0].type, k[0].preset = self.memory[:2]
        for i in range(9): k[0].level[i] = self.memory[2][i]
        for i in range(2): k[0].tone[i] = self.memory[3][i]
        return 1

    def e_pause(self, ms): self.tick(); self.now += ms
    def e_stop(self): self.tick(); return int(self.closing)
    def e_keep(self, t, step):
        self.tick()
        if self.keeps: self.file = (step, [t[0], t[1]])
        return int(self.keeps)

    def run(self, job, step=0):
        began, self.losses = self.now, 0
        end = LIB.snd_run(C.byref(self.env), job, (I * 9)(step), C.byref(self.s))
        if self.now - began > 22000: self.wrong.append("%d ms for one job" % (self.now - began))
        if any(self.s.guard): self.wrong.append("the state is longer than it is here")
        return end

    def by_hand(self, tone):
        """the person moves the sliders of the car's own menu; the Player gets the answer"""
        self.now += 5000; self.settle()
        self.tone, self.plain, self.memory[3] = list(tone), list(tone), list(tone)

    def reopen(self):
        self.now += 5000; self.settle()
        self.closing, self.stop_at = False, None
        self.s = State(moved=1, bands=5)
        if self.file: self.s.has_tone, self.s.boost = 1, self.file[0]; self.s.tone_first[0], self.s.tone_first[1] = self.file[1]

    def perfect(self):
        self.lose = self.refuse = lambda n, w: False
        self.keeps, self.stop_at, self.closing = True, None, False


def one_by_one():
    for plain in ([0, 0], [2, -1], [5, 5], [-12, -12], [12, 12], [8, 7], [10, 0]):
        car = Car(plain)
        for step in (1, 2, 3, 1, 0, 3, 0):
            end = car.run(BOOST, step)
            check("bass %d, subwoofer %d, step %d" % (*plain, step), end == DONE and car.tone == boosted(plain, step) and car.s.boost == step and car.file == (step, plain) and list(car.s.tone) == car.tone,
                  (end, car.tone, car.s.boost, car.file))
        check("bass %d, subwoofer %d: the rules hold" % tuple(plain), not car.wrong, car.wrong[:3])
    car = Car([3, 1]); end = car.run(TONE)
    check("only reading: it reads, moves nothing and keeps nothing", end == DONE and list(car.s.tone) == [3, 1] and car.s.tone_read and car.file is None and not [m for m in car.sent if m[1] is not None], car.sent)
    car = Car([3, 1]); end = car.run(BOOST, 0)
    check("off when it was never on: nothing is said", end == DONE and not car.sent)
    for step in (-1, 4, 99):
        car = Car([3, 1]); check("step %d is refused and nothing is said" % step, car.run(BOOST, step) == WISH and not car.sent)
    car = Car([3, 1], filled=False, late=lambda: 1500)
    check("a Player that has no answer yet: its zeros are not taken for the car's", car.run(BOOST, 2) == DONE and car.file == (2, [3, 1]) and car.tone == [7, 7], (car.file, car.tone))
    car = Car([3, 1], keeps=False)
    check("what cannot be kept is not moved", car.run(BOOST, 2) == KEEP and car.tone == [3, 1] and car.s.boost == 0 and not [m for m in car.sent if m[1] is not None], car.sent)
    for deaf, name in ((1, "subwoofer"), (0, "bass")):
        car = Car([3, 1], deaf=(deaf,)); end = car.run(BOOST, 2)
        want = [3, 1]; want[1 - deaf] = boosted([3, 1], 2)[1 - deaf]
        check("a car whose %s does nothing: the other one stays boosted" % name, end == DONE and car.tone == want and car.s.deaf == 1 << deaf and car.s.boost == 2, (end, car.tone, car.s.deaf))
        n = len(car.sent); car.run(BOOST, 3); more = [m for m in car.sent[n:] if m[1] is not None]
        check("   and the next step leaves the %s alone" % name, [m[0] for m in more] == [1 - deaf], more)
        check("   and off brings it all back", car.run(BOOST, 0) == DONE and car.tone == [3, 1] and not car.wrong, (car.tone, car.wrong[:2]))
    car = Car([3, 1], deaf=(0, 1))
    check("a car that takes neither: it says so, and the boost is not on", car.run(BOOST, 2) == DIFFERENT and car.s.boost == 0 and car.tone == [3, 1] and car.file == (0, [3, 1]), (car.s.boost, car.file))
    for none in (-13, 99, -128, 2147483647, -2147483648):
        car = Car([3, none]); end = car.run(BOOST, 3)
        check("no subwoofer (%d): only the bass moves" % none, end == DONE and car.tone == [9, none] and all(m[0] != 1 for m in car.sent), (end, car.tone, car.sent))
    car = Car([3, 1]); car.run(BOOST, 2); car.run(BOOST, 0); car.by_hand([-2, 4]); car.run(BOOST, 1); car.run(BOOST, 0)
    check("sliders moved by hand while it is off are the new plain values", car.tone == [-2, 4] and car.file == (0, [-2, 4]) and not car.wrong, (car.tone, car.file, car.wrong[:2]))
    car = Car([3, 1]); car.run(BOOST, 2); car.reopen()
    check("opened again: it knows the step", car.s.boost == 2 and car.run(BOOST, 0) == DONE and car.tone == [3, 1] and not car.wrong, (car.tone, car.wrong[:2]))
    car = Car([3, 1]); car.run(BOOST, 2); car.tone, car.memory[3] = [3, 1], [0, 0]; car.reopen()
    check("the car forgot the boost over night: the same step puts it on again", car.run(BOOST, 2) == DONE and car.tone == [7, 7] and car.run(BOOST, 0) == DONE and car.tone == [3, 1], car.tone)

    # each of these was missing once: tests/mutate-core.sh broke the core there and nothing noticed
    car = Car([3, 1], late=lambda: 400); car.run(BOOST, 2); car.run(BOOST, 0); car.tone, car.plain = [-2, 4], [-2, 4]; car.now += 5000
    check("sliders moved by hand, and the Player still holds the old answer: the new values are waited for", car.run(BOOST, 1) == DONE and car.file == (1, [-2, 4]) and not car.wrong, (car.file, car.wrong[:2]))
    for which in (0, 1):
        car = Car([3, 1]); first = []
        car.lose = lambda n, w: w == which and not first and not first.append(1)
        check("one lost message to the %s: it is said again, and nobody calls it deaf" % ("bass", "subwoofer")[which], car.run(BOOST, 2) == DONE and car.tone == [7, 7] and car.s.deaf == 0, (car.tone, car.s.deaf))
    car = Car([9, 2]); asks = []                         # bass is at the top already: only the subwoofer moves
    def lose(n, w):
        if w == "sound": asks.append(n); return len(asks) in (2, 3, 4)
        return w == 1 and len(asks) == 3                 # the first message of the way back
    car.lose = lose; end = car.run(BOOST, 3)
    check("the way back is lost and so is the question after it: the old answer in the Player is not believed", end == DIFFERENT and car.tone == [9, 2] and car.file == (0, [9, 2]), (end, car.tone, car.file))
    half = []
    for n in range(1, 120):
        car = Car([3, 1]); car.run(BOOST, 2); k = len(car.sent); car.stop_at = car.calls + n; end = car.run(BOOST, 0)
        if end == STOPPED and [m for m in car.sent[k:] if m[1] is not None] and car.tone != [3, 1]: half.append((n, car.tone))
        if car.tone != [3, 1] and car.file[0] == 0: half.append((n, "the file says off"))
        if len([m for m in car.sent[k:] if m[1] is not None]) > 4: half.append((n, "too much is said while closing"))
    check("closed at any moment on the way to off: both are back, or none was touched and off stays open", not half, half[:4])


def by_chance(runs):
    bad, ends = [], {}
    for seed in range(runs):
        r = random.Random(seed)
        rate = r.choice([0, 0, 0.05, 0.3])
        hit = lambda n, w, r=r, rate=rate: r.random() < rate
        slow = r.choice([60, 400, 1700])
        plain = [r.randint(-12, 12), r.choice([r.randint(-12, 12)] * 5 + [-13])]
        car = Car(plain, late=lambda r=r, slow=slow: r.randint(1, slow), deaf=r.choice([()] * 6 + [(0,), (1,), (0, 1)]), filled=rate > 0 or r.random() < 0.5, keeps=r.random() < 0.95,
                  stop_at=r.randrange(300) if r.random() < 0.4 else None)
        story = []
        for _ in range(r.randint(1, 6)):
            if r.random() < 0.5: car.lose, car.refuse = hit, (lambda n, w: False)
            else: car.lose, car.refuse = (lambda n, w: False), hit
            step = r.randrange(4); end = car.run(BOOST, step)
            ends[end] = ends.get(end, 0) + 1
            story.append((step, end, list(car.tone), car.file))
            usable = [i for i in range(2) if i not in car.deaf and -12 <= car.plain[i]]
            if end == DONE and [car.tone[i] for i in usable] != [boosted(car.plain, step)[i] for i in usable] and not (car.s.deaf and rate): car.wrong.append("says done at step %d, the car has %s" % (step, car.tone))
            if car.tone != car.plain and (car.file is None or car.file[0] == 0): car.wrong.append("the car is boosted and the file says off")
            if car.closing or r.random() < 0.2: car.reopen()
            if car.s.boost == 0 and car.tone == car.plain and r.random() < 0.3: car.by_hand([r.randint(-12, 12), car.plain[1]])
            if car.wrong: break
        if not car.wrong:                                 # at the end of every life, on a good day: off
            car.perfect(); car.reopen()
            end = car.run(BOOST, 0)
            if end != DONE or car.tone != car.plain: car.wrong.append("off ends with %d and %s, without the boost it was %s" % (end, car.tone, car.plain))
        if car.wrong: bad.append((seed, story, car.wrong[:2]))
    check("%d lives by chance: off always brings back what was there" % runs, not bad, "%d broke a rule, the first: %s" % (len(bad), bad[:1]))
    check("every way to end was met", {DONE, KEEP, SEND, DIFFERENT, STOPPED} <= set(ends), ends)
    print("      ends:", dict(sorted(ends.items())))


one_by_one()
by_chance(int(sys.argv[1]) if len(sys.argv) > 1 else 6000)
print("%d checks, %d failed" % (count, len(failed)))
sys.exit(1 if failed else 0)
