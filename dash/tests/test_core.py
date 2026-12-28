#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Dash on a PC: the painter's pictures, one run on a played driver display, and the rules around a run.

    python3 tests/test_core.py            after `make pc`; the exit code is 1 if a check fails
    python3 tests/test_core.py run rules  only these parts: pictures, sport, motion, run, layer, every_call, rules

The driver display here is `Unit`, a stand-in written for these tests: it counts what was taken and given back, lets
any one call fail, and plays the layer's two buffers as the DIM Test of sensus-slint read them in the unit's code. A
pass says that the program does what we mean it to do. It cannot say that a real unit answers as the stand-in does."""
import ctypes as C
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import dash as D                                            # noqa: E402

LIB = C.CDLL(os.path.join(HERE, "build", "pc", "libdash.so"))
W, H = 640, 480
STEPS = ["idle", "library", "surface", "watch", "display", "config", "context", "window", "current", "program", "texture", "show", "draw",
         "wipe", "release", "watch-after"]
S = {n: i for i, n in enumerate(STEPS)}
NONE, RUNNING, DONE, STOPPED, FAILED = range(5)
u32, vp, ci = C.c_uint32, C.c_void_p, C.c_int


class Info(C.Structure):
    _fields_ = [("w", ci), ("h", ci), ("zero", ci), ("shown", u32), ("back", u32), ("more", u32)]


class Ctl(C.Structure):
    _fields_ = [(n, ci) for n in ("stop", "busy", "step", "result", "released", "plain", "frames", "seen", "drawn_s", "others", "w", "h")] + \
               [("error", u32), ("failed_step", ci), ("before", ci), ("after", ci), ("slowest_swap", u32), ("slowest_paint", u32), ("unwiped", ci), ("restored", ci)]


SIGS = [("ticks", u32, []), ("sleep", None, [u32]), ("log", None, [C.c_char_p]), ("paint", vp, [u32, C.POINTER(u32)]),
        ("library", ci, []), ("info", None, [C.POINTER(Info)]), ("show", None, []), ("read", ci, [u32, vp, u32]),
        ("display", vp, []), ("config", vp, [vp]), ("context", vp, [vp, vp]), ("window", vp, [vp, vp, C.POINTER(Info)]),
        ("current", ci, [vp, vp, vp]), ("interval", ci, [vp]), ("swap", ci, [vp, vp]), ("drop_window", ci, [vp, vp]), ("drop_context", ci, [vp, vp]),
        ("egl_error", u32, []),
        ("gl_error", u32, []), ("viewport", None, [ci, ci]), ("plain", None, []), ("shader", u32, [ci, C.c_char_p]), ("program", u32, [u32, u32]),
        ("use", None, [u32]), ("texture", u32, [ci, ci]), ("upload", None, [ci, ci, vp]), ("corners", None, [C.POINTER(C.c_float)]), ("draw", None, []),
        ("box", None, [ci, ci, ci, ci, u32]), ("clear", None, []), ("finish", None, []), ("drop_texture", None, [u32]), ("drop_program", None, [u32]),
        ("drop_shader", None, [u32])]
TYPES = [(n, C.CFUNCTYPE(r, vp, *a)) for n, r, a in SIGS]


class Gfx(C.Structure):
    _fields_ = TYPES


LIB.out_run.argtypes = [C.POINTER(Gfx), vp, C.POINTER(Ctl), u32]
LIB.out_run.restype = ci
LIB.out_step_name.restype = C.c_char_p
LIB.dash_frame.restype = vp
LIB.dash_frame.argtypes = [u32, C.POINTER(u32)]
# calls that ask something of OpenGL: allowed only while our context is current
GL = {"gl_error", "viewport", "plain", "shader", "program", "use", "texture", "upload", "corners", "draw", "box", "clear", "finish", "drop_texture",
      "drop_program", "drop_shader"}
# calls that can fail, in the way each of them can; the others only tell
CAN_FAIL = ["library", "read", "display", "config", "context", "window", "current", "interval", "swap", "drop_window", "drop_context", "viewport", "plain", "shader",
            "program", "use", "texture", "upload", "corners", "draw", "box", "clear", "finish", "paint"]


MAP = b"".join(bytes(((x * 3 + y) & 255, (x ^ y) & 255, (y * 5) & 255, 255)) for y in range(H) for x in range(W))


class Unit:
    """a head unit's driver display, as far as one run can tell"""

    def __init__(self, fail_at=0, fail=None, stop_at=None, info=None, flips=True, painter=True, swap_ms=4, fail_from=None, order=(2, 1, 0, 3), up=False, others=()):
        self.fail_from = dict(fail_from or {})
        self.clock, self.trace, self.lines = 1000, [], []
        self.fail_at, self.fail, self.count, self.per = fail_at, dict(fail or {}), 0, {}
        self.stop_at, self.flips, self.swap_ms, self.painter = stop_at, flips, swap_ms, painter
        self.buffers = info if info is not None else (W, H, 0x30000000, 0x3012C000)
        self.display = self.context = self.surface = False
        self.is_current, self.shown_on, self.layer_asked = False, False, False
        self.shaders, self.programs, self.textures, self.next_id = set(), set(), set(), 1
        self.gl_pending, self.egl_pending, self.problems = 0, 0x3000, []
        self.swaps, self.uploads, self.draws, self.clears, self.boxes, self.used, self.cornered = 0, 0, 0, 0, 0, False, False
        self.failed_call, self.serial, self.last_picture, self.back = None, 0, None, bytes(W * H * 4)
        # the memory of the two buffers, in the order of bytes and rows this unit keeps; before the run a map is on both
        self.order, self.up, self.others = order, up, list(others)          # others: the moments at which the navigation draws
        self.map = MAP
        self.memory = {a: self.stored(self.map) for a in self.buffers[2:]}
        self.ctl = Ctl()
        self.table = Gfx(*[t(getattr(self, "f_" + n)) for n, t in TYPES])

    def stored(self, rgba):
        out = bytearray(len(rgba))
        for k in range(4): out[self.order[k]::4] = rgba[k::4]
        return b"".join(bytes(out[y * W * 4:(y + 1) * W * 4]) for y in reversed(range(H))) if self.up else bytes(out)

    def on_display(self):
        """what the driver sees: the buffer on display, as red green blue alpha from the top left"""
        m = self.memory[self.buffers[2]]
        if self.up: m = b"".join(m[y * W * 4:(y + 1) * W * 4] for y in reversed(range(H)))
        out = bytearray(len(m))
        for k in range(4): out[k::4] = m[self.order[k]::4]
        return bytes(out)

    # ---- what a call that can fail asks first
    def fails(self, name):
        self.count += 1
        self.per[name] = self.per.get(name, 0) + 1
        if self.count == self.fail_at or self.fail.get(name) == self.per[name] or self.fail_from.get(name, 1 << 30) <= self.per[name]:
            self.failed_call = name
            return True
        return False

    def note(self, name):
        self.trace.append(name)
        if name in GL and not self.is_current: self.problems.append("%s without a current context" % name)
        if self.stop_at is not None and self.clock >= self.stop_at: self.ctl.stop = 1

    def void_gl(self, name):
        self.note(name)
        if self.fails(name): self.gl_pending = 0x0502

    def f_ticks(self, u):
        self.clock += 1                                     # time passes while a program works
        if self.stop_at is not None and self.clock >= self.stop_at: self.ctl.stop = 1
        return self.clock & 0xFFFFFFFF

    def f_sleep(self, u, ms): self.clock += ms
    def f_log(self, u, line): self.lines.append(line.decode())

    def f_paint(self, u, ticks, serial):
        self.note("paint")
        if self.fails("paint") or not self.painter: return None
        return LIB.dash_frame(ticks, serial)

    def f_library(self, u): self.note("library"); return 0 if self.fails("library") else 1

    def f_info(self, u, i):
        while self.others and self.clock >= self.others[0]:          # the navigation draws its map into the buffer at the back, and shows it
            self.others.pop(0)
            w, h, a, b = self.buffers
            self.buffers = (w, h, b, a); self.memory[b] = self.stored(self.map)
        w, h, a, b = self.buffers
        i[0].w, i[0].h, i[0].zero, i[0].shown, i[0].back, i[0].more = w, h, 0, a, b, 0

    def f_show(self, u):
        self.note("show")
        if not self.is_current: self.problems.append("NGFX_Show before the surface is ours")
        self.layer_asked = True

    def f_read(self, u, address, to, n):
        self.note("read")
        if self.fails("read") or address not in self.memory or n != W * H * 4: return 0
        C.memmove(to, self.memory[address], n)
        return 1

    def f_display(self, u):
        self.note("display")
        if self.fails("display"): self.egl_pending = 0x3001; return None
        self.display = True
        return 0xD15

    def f_config(self, u, d):
        self.note("config")
        if self.fails("config"): self.egl_pending = 0x3005; return None
        return 0xC0F

    def f_context(self, u, d, cfg):
        self.note("context")
        if self.fails("context"): self.egl_pending = 0x3003; return None
        self.context = True
        return 0xC0

    def f_window(self, u, d, cfg, i):
        self.note("window")
        if (i[0].w, i[0].h) != (W, H): self.problems.append("a window of another size")
        if self.fails("window"): self.egl_pending = 0x3003; return None
        self.surface = True
        self.memory = {a: bytes(W * H * 4) for a in self.memory}          # as the unit does: both are cleared
        return 0x5F

    def f_current(self, u, d, s, c):
        self.note("current" if s else "current-none")
        if self.fails("current"): self.egl_pending = 0x3002; return 0
        if s and not (self.surface and self.context): self.problems.append("made current what is not there")
        self.is_current = bool(s)
        return 1

    def f_interval(self, u, d): self.note("interval"); return 0 if self.fails("interval") else 1

    def f_swap(self, u, d, s):
        self.note("swap")
        if not self.is_current: self.problems.append("a swap without a current context")
        if self.fails("swap"): self.egl_pending = 0x300D; return 0
        self.swaps += 1
        self.clock += self.swap_ms
        if self.flips:
            w, h, a, b = self.buffers
            self.buffers = (w, h, b, a); self.memory[b] = self.stored(self.back)
            if self.layer_asked: self.shown_on = True
        return 1

    def f_drop_window(self, u, d, s):
        self.note("drop_window")
        if self.is_current: self.problems.append("the surface destroyed while current")
        if self.fails("drop_window"): self.egl_pending = 0x300D; return 0
        self.surface = False
        return 1

    def f_drop_context(self, u, d, c):
        self.note("drop_context")
        if self.fails("drop_context"): self.egl_pending = 0x3006; return 0
        self.context = False
        return 1

    def f_egl_error(self, u): e, self.egl_pending = self.egl_pending, 0x3000; return e
    def f_gl_error(self, u): self.note("gl_error"); e, self.gl_pending = self.gl_pending, 0; return e
    def f_viewport(self, u, w, h): self.void_gl("viewport")
    def f_plain(self, u): self.void_gl("plain")

    def f_shader(self, u, fragment, text):
        self.note("shader")
        if self.fails("shader") or b"gl_" not in text: return 0
        self.next_id += 1; self.shaders.add(self.next_id)
        return self.next_id

    def f_program(self, u, v, f):
        self.note("program")
        if v not in self.shaders or f not in self.shaders: self.problems.append("a program of shaders that are not there")
        if self.fails("program"): return 0
        self.next_id += 1; self.programs.add(self.next_id)
        return self.next_id

    def f_use(self, u, p):
        self.void_gl("use")
        self.used = p in self.programs

    def f_texture(self, u, w, h):
        self.note("texture")
        if self.fails("texture"): return 0
        self.next_id += 1; self.textures.add(self.next_id)
        return self.next_id

    def f_upload(self, u, w, h, px):
        self.void_gl("upload")
        if not self.textures: self.problems.append("a picture loaded without a texture")
        self.uploads += 1
        self.last_picture = C.string_at(px, w * h * 4) if px else None

    def f_corners(self, u, xyuv):
        self.void_gl("corners")
        self.cornered = [xyuv[k] for k in range(16)]

    def f_draw(self, u):
        self.void_gl("draw")
        if not (self.used and self.cornered and self.textures): self.problems.append("drawn without program, corners or texture")
        self.draws += 1
        self.back = self.last_picture or self.back

    def f_box(self, u, x, y, w, h, rgb): self.void_gl("box"); self.boxes += 1; self.back = b"\x20\x20\x20\xff" * (W * H)
    def f_clear(self, u): self.void_gl("clear"); self.clears += 1; self.back = bytes(W * H * 4)
    def f_finish(self, u): self.void_gl("finish")
    def f_drop_texture(self, u, t): self.note("drop_texture"); self.textures.discard(t)
    def f_drop_program(self, u, p): self.note("drop_program"); self.programs.discard(p)
    def f_drop_shader(self, u, s): self.note("drop_shader"); self.shaders.discard(s)

    def run(self, limit=1000):
        self.result = LIB.out_run(C.byref(self.table), None, C.byref(self.ctl), limit)
        return self.result

    def left_behind(self):
        """what the run still holds, and what it did that it must not: empty if all is well"""
        bad = list(self.problems)
        if self.is_current: bad.append("our context is still current")
        if self.surface: bad.append("the surface is still there")
        if self.context: bad.append("the context is still there")
        for what, there in (("shader", self.shaders), ("program", self.programs), ("texture", self.textures)):
            if there: bad.append("%d %s(s) still there" % (len(there), what))
        if self.ctl.busy: bad.append("still busy")
        return bad

    def log_has(self, text): return any(text in ln for ln in self.lines)


GOOD = BAD = 0


def check(what, ok, more=""):
    global GOOD, BAD
    if ok: GOOD += 1
    else: BAD += 1
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok else "   " + str(more)[:600]))


def fresh_painter(page=D.PAGE_FRAME):
    d = D.Dash()
    d.command(D.CMD_PAGE, page)
    d.beat()
    return d


def is_solid(data): return data[3::4] == b"\xff" * (W * H)
def px(data, x, y): return tuple(data[(y * W + x) * 4:(y * W + x) * 4 + 4])


# ---------------------------------------------------------------- the calibration frame and the compass
def pictures():
    print("-- the pictures")
    d = fresh_painter(D.PAGE_FRAME)
    a, s1 = d.frame()
    b, s2 = d.frame()
    check("the calibration page is drawn, and the same twice", len(a) == W * H * 4 and a == b and s1 == s2)
    check("every point of it is solid: nothing of the map shines through", is_solid(a))
    check("its outermost line is white, all round", all(px(a, x, 0) == (255, 255, 255, 255) and px(a, x, H - 1) == (255, 255, 255, 255) for x in range(0, W, 7))
          and all(px(a, 0, y) == (255, 255, 255, 255) and px(a, W - 1, y) == (255, 255, 255, 255) for y in range(0, H, 7)))
    check("its four corners have their colours: red, green, blue, yellow", [px(a, x, y)[:3] for x, y in ((10, 10), (W - 11, 10), (10, H - 11), (W - 11, H - 11))] ==
          [(0xff, 0x6b, 0x57), (0x4a, 0xde, 0x80), (0x5a, 0xa2, 0xff), (0xff, 0xe1, 0x4a)], [px(a, 10, 10), px(a, W - 11, 10), px(a, 10, H - 11), px(a, W - 11, H - 11)])
    lines = [k * 20 for k in range(1, 8)]
    check("a frame every 20 points, seven of them, at each of the four sides",
          all(px(a, k, 240)[:3] != (5, 7, 10) and px(a, W - 1 - k, 240)[:3] != (5, 7, 10) and px(a, 200, k)[:3] != (5, 7, 10) and px(a, 200, H - 1 - k)[:3] != (5, 7, 10) for k in lines))
    check("between the frames it is the dark ground", all(px(a, k + 10, 300)[:3] == (5, 7, 10) for k in (20, 40, 60)) and px(a, 150, 150)[:3] == (5, 7, 10))
    check("the cross in the middle is gold", px(a, 320, 200)[:3] == (0xe3, 0xb3, 0x41) and px(a, 310, 210)[:3] == (0xe3, 0xb3, 0x41), (px(a, 320, 200), px(a, 310, 210)))
    white = sum(1 for i in range(0, len(a), 4) if a[i] > 200 and a[i + 1] > 200 and a[i + 2] > 200)
    check("numbers and words are written on it", 9000 < white < 40000, white)

    d = fresh_painter(D.PAGE_COMPASS)
    w, _ = d.frame()
    d.drive(20, 12, 90, frames=4)
    c, _ = d.frame()
    orange = count(c, (0xff, 0x8a, 0x1f))
    check("the compass page is another picture, solid, with orange on it", c != a and c != w and is_solid(c) and orange > 200, orange)
    e, _ = d.frame()
    check("and stands still when the car does not turn", c == e)
    d.drive(6, 12, 90, turn=15, frames=4)
    f, _ = d.frame()
    check("it turns with the car", f != c)
    st = d.state()
    check("the painter names its version, the one that app.conf gives", st.get("version") == "0.2.1-beta" and "VersionName     = 0.2.1-beta" in open(os.path.join(HERE, "app.conf"), encoding="utf-8").read(), st)


# ---------------------------------------------------------------- the sport pages
GREEN, INK, RED = (0x97, 0xff, 0x4a), (0xf6, 0xf1, 0xe4), (0xff, 0x2d, 0x2d)
SPORT = (("grip", D.PAGE_SPORT), ("range", D.PAGE_RANGE), ("trip", D.PAGE_TRIP))
ALL_KNOWN = dict(side=0, ahead=0, speed=3, rpm=2000, gear=2, range_km=300, use=5, doors=0, tyres=0, trip_km=3, average=30, top=50, moving_s=600, heading=10)


def edge(y):
    """the first point of a line that was seen in a car: y 60 to 415, less where the round dials stand before it"""
    return max(80.0, -156 + (278.0 ** 2 - (y - 255) ** 2) ** 0.5)


def hidden(data, rgb):
    """how many points of this colour lie where the driver cannot see them, and the first of them"""
    want, out = bytes(rgb) + b"\xff", []
    for y in range(H):
        a = 0 if y < 60 or y > 415 else edge(y) - 3
        row, at = data[y * W * 4:(y + 1) * W * 4], -4
        while (at := row.find(want, at + 4)) >= 0:
            if at % 4 == 0 and (a == 0 or not a <= at // 4 < W - a or (y < 79 and 200 < at // 4 < 440)): out.append((at // 4, y))
    return out


def count(data, rgb, box=(0, 0, W, H)):
    want, n = bytes(rgb) + b"\xff", 0
    for y in range(box[1], box[3]):
        row, at = data[(y * W + box[0]) * 4:(y * W + box[2]) * 4], -1
        while (at := row.find(want, at + 1)) >= 0: n += at % 4 == 0
    return n


def sport_at(page, ms, demo=1, **said):
    d = D.Dash()
    d.beat()
    if said: d.news(**said)
    d.command(D.CMD_DEMO, demo)
    d.command(D.CMD_PAGE, page)
    begun = d.ticks
    d.frame()
    while d.ticks - begun < ms: d.ticks += 125; d.frame()
    return d


def launch(rate, step=125):
    """from standing still, faster by so many metres a second each second; the time to 100 km/h that the app gives"""
    d = sport_at(D.PAGE_SPORT, 3000, 0, speed=0)
    v = 0.0
    while v < 30:
        d.ticks += step; v += rate * step / 1000
        d.news(speed=v); d.frame()
    return d.c.sport_sprint_ms()


def sport():
    print("-- the sport pages")
    tag = (290, 40, 350, 385)
    for name, page in SPORT:
        a, _ = sport_at(page, 17000).frame()
        b, _ = sport_at(page, 17000).frame()
        check(name + ": the same moment gives the same picture, and all of it is solid", a == b and is_solid(a))
        n, _ = sport_at(page, 17000, 0).frame()
        check(name + ": with nothing known there is no green, no red and no warning: no number is made up", count(n, GREEN) == 0 and count(n, RED) == 0, (count(n, GREEN), count(n, RED)))
        # the made-up drive is marked; the same page with the car's own numbers is not
        real, _ = sport_at(page, 6000, 0, **ALL_KNOWN).frame()
        edges = lambda data, y: all(px(data, x, y)[:3] == INK for x in (293, 294, 295, 345, 346, 347))
        solid = lambda data: any(all(edges(data, y + k) for k in range(20)) and count(data, (0, 0, 0), (298, y, 342, y + 20)) > 150 for y in range(tag[1], tag[3]))       # a light tag with dark letters in it
        check(name + ": the made-up drive says DEMO, the car's own numbers do not", solid(a) and not solid(real) and count(real, GREEN) > 0)
        out = [hidden(real, colour) for colour in (GREEN, INK, RED)]
        check(name + ": every number and light lies where the driver can see it", not any(out), [o[:3] for o in out])
        check(name + ": nothing under line 404, where the car writes its own text", not any(any(a[405 * W * 4 + k::4]) for k in range(3)))
    compass = fresh_painter(D.PAGE_COMPASS); compass.drive(20, 12, 300, frames=4)
    check("compass: its letters and numbers too", not hidden(compass.frame()[0], INK) and not hidden(compass.frame()[0], GREEN), hidden(compass.frame()[0], INK)[:3])
    left, _ = sport_at(D.PAGE_SPORT, 4000, 0, side=0.6, ahead=0).frame()
    right, _ = sport_at(D.PAGE_SPORT, 4000, 0, side=-0.6, ahead=0).frame()
    half = lambda data: (count(data, INK, (190, 180, 316, 250)), count(data, INK, (324, 180, 450, 250)))
    check("in a corner to the right the dot is pushed to the left, and the other way round", half(left)[0] > 100 > half(left)[1] - 60 and half(right)[1] > 100 and half(left) != half(right), (half(left), half(right)))
    calm, _ = sport_at(D.PAGE_SPORT, 4000, 0, rpm=5800, gear=3).frame()
    shift, _ = sport_at(D.PAGE_SPORT, 4000, 0, rpm=6000, gear=3).frame()
    strip = (108, 62, 532, 92)
    check("the shift strip comes over 5,900 a minute, and only then", count(calm, RED, strip) == 0 and count(shift, RED, strip) > 2000, (count(calm, RED, strip), count(shift, RED, strip)))
    shut, _ = sport_at(D.PAGE_RANGE, 4000, 0, range_km=300, doors=0).frame()
    door, _ = sport_at(D.PAGE_RANGE, 4000, 0, range_km=300, doors=2).frame()
    check("an open door is told on every page", count(shut, RED, (92, 372, 548, 406)) == 0 and count(door, RED, (92, 372, 548, 406)) > 1500)
    for name, page in SPORT:
        d = sport_at(page, 4000, 0, **ALL_KNOWN)
        first = d.frame()[1]
        for _ in range(8): d.ticks += 125; d.beat(); d.news(**ALL_KNOWN); d.frame()
        same = d.frame()[1]
        d.news(**dict(ALL_KNOWN, side=0.4, range_km=250)); d.ticks += 125
        check(name + ": what would look the same is not painted again, and what would not, is", same == first and d.frame()[1] > first, (first, same, d.frame()[1]))
    low, _ = sport_at(D.PAGE_RANGE, 4000, 0, range_km=45).frame()
    check("a short range is red", count(low, RED, (116, 100, 524, 240)) > 2000 and count(low, GREEN, (116, 100, 524, 240)) == 0)
    for rate in (4.0, 6.5, 9.0):
        ms, true = launch(rate), 27.7778 / rate * 1000
        check("0 to 100 km/h in %.2f s is told as %.2f" % (true / 1000, ms / 1000), abs(ms - true) <= 130, (ms, true))
    d = sport_at(D.PAGE_SPORT, 3000, 0, speed=0)
    for v in (5, 10, 15): d.ticks += 1000; d.news(speed=v); d.frame()
    d.ticks += 5000; d.news(speed=30); d.frame()
    check("after a gap in the pictures no time is told", d.c.sport_sprint_ms() == 0, d.c.sport_sprint_ms())
    show = sport_at(D.PAGE_SHOW, 24000, 0)
    check("the show has a made-up drive and says so, though nobody asked for one, and goes to the next page by itself", show.frame()[0] == sport_at(D.PAGE_RANGE, 24000).frame()[0])
    d = sport_at(D.PAGE_SPORT, 0)
    d.ticks = 0xFFFFFFFF - 5000
    for _ in range(100): d.ticks += 125; d.frame()
    check("the unit's clock may run over", d.frame()[0] != bytes(W * H * 4))


# ---------------------------------------------------------------- what is worked out from speed, direction and position
def told(d, seconds, speed, course, every=500, step=100, whole=True, each=None):
    """the car tells speed and direction every half second (speed in whole km/h, direction in tenths, as it does); pictures in between"""
    begun = d.ticks
    for n in range(int(seconds * 1000 / step)):
        d.ticks += step
        t = (d.ticks - begun) / 1000
        if (d.ticks - begun) % every == 0:
            v, c = speed(t), course(t) % 360
            d.c.dash_motion(d.ticks & 0xFFFFFFFF, round(v * 3.6) / 3.6 if whole else v, round(c * 10) / 10 % 360)
        d.frame()
        if each: each(t, now_g())


def now_g():
    car = D.Car()
    LIB.dash_shown.argtypes = [C.POINTER(D.Car)]
    LIB.dash_shown(C.byref(car))
    return car


def motion():
    print("-- the numbers worked out from speed and direction")
    G, RAD = 9.81, 57.29578
    d = fresh_painter(D.PAGE_SPORT)
    told(d, 6, lambda t: 20.0, lambda t: 90.0)
    car = now_g()
    check("straight on at a steady speed: no G", car.has & D.HAS["side"] and abs(car.side) < 0.02 and abs(car.ahead) < 0.02, (car.side, car.ahead))
    for what, sign in (("right", 1), ("left", -1)):
        d = fresh_painter(D.PAGE_SPORT)
        sides = []
        told(d, 8, lambda t: 20.0, lambda t: 360 + sign * 0.5 * G / 20 * RAD * (t - 5), each=lambda t, car: sides.append(car.side) if t > 4 else None)      # north, where the direction jumps by 360, comes after 5 s
        car = now_g()
        check("and nothing jumps while north goes by (%s)" % what, all(abs(a - sign * 0.5) < 0.08 for a in sides), (min(sides), max(sides)))
        check("a steady bend to the %s at half a g is told as that, through north too" % what, abs(car.side - sign * 0.5) < 0.05 and abs(car.ahead) < 0.03, (car.side, car.ahead))
    for what, a in (("pulling away", 0.4), ("braking", -0.6)):
        d = fresh_painter(D.PAGE_SPORT)
        told(d, 4, lambda t: 30 + a * G * t if a < 0 else a * G * t, lambda t: 90.0)
        car = now_g()
        check("%s at %.1f g is told as that" % (what, abs(a)), abs(car.ahead - a) < 0.06 and abs(car.side) < 0.02, (car.side, car.ahead))
    d = fresh_painter(D.PAGE_SPORT)
    told(d, 6, lambda t: 0.0, lambda t: 40 * t)
    car = now_g()
    check("standing still, a direction that wanders is no corner", abs(car.side) < 0.01 and abs(car.ahead) < 0.01, (car.side, car.ahead))
    d, sides = fresh_painter(D.PAGE_SPORT), []
    told(d, 5, lambda t: 15.0, lambda t: 90.0); told(d, 4, lambda t: 0.0, lambda t: 90 + 97 * t)
    told(d, 8, lambda t: 3.0 * t, lambda t: 90.0, each=lambda t, car: sides.append(abs(car.side)))
    check("and pulling away from there straight on is no corner either", max(sides) < 0.03, max(sides))
    # the car's stamp can lie a little after the picture's: another thread sets it
    d, lost = fresh_painter(D.PAGE_SPORT), []
    told(d, 6, lambda t: 20.0, lambda t: 25 * t)
    for n in range(20):
        d.c.dash_motion(d.ticks + 530, 20.0, (25 * (6 + (n + 1) * .5)) % 360)
        for _ in range(5): d.ticks += 100; d.frame(); lost.append(not now_g().has & D.HAS["side"] or now_g().side < 0.4)
    check("a speed that is stamped after the picture it comes with takes nothing off the screen", not any(lost), sum(lost))
    d = fresh_painter(D.PAGE_SPORT)
    for _ in range(40): d.ticks += 100; d.frame()
    before = d.frame()[0]; d.ticks -= 40; after = d.frame()[0]
    check("a clock that goes back a moment does not begin the opening again", before == after)
    d = fresh_painter(D.PAGE_SPORT)
    told(d, 6, lambda t: 20.0, lambda t: 30 * t)
    for _ in range(60): d.ticks += 100; d.beat(); d.frame()
    car = now_g()
    check("when the car tells nothing more, the G goes, and the speed too: nothing old stays on the screen", not car.has & D.HAS["side"] and not car.has & D.HAS["speed"], car.has)
    for bad in ((float("nan"), 10.0), (10.0, float("nan")), (-1.0, 10.0), (500.0, 10.0), (10.0, 400.0)):
        d = fresh_painter(D.PAGE_SPORT); d.ticks += 500; d.c.dash_motion(d.ticks, *bad); d.frame()
        if now_g().has & D.HAS["speed"]: check("a number that is none is not taken", False, bad); break
    else: check("a number that is none is not taken", True)
    for a in (3.0, 4.5, 6.0):
        for late in (0, 170, 340):
            d = fresh_painter(D.PAGE_SPORT)
            told(d, 5, lambda t: 0.0, lambda t: 90.0)
            told(d, 14, lambda t: max(0.0, min(40.0, a * (t - late / 1000))), lambda t: 90.0)
            ms, true = d.c.sport_sprint_ms(), 27.7778 / a * 1000
            if abs(ms - true) > 350: check("a sprint of %.1f s is told within a third of a second, though the speed comes twice a second" % (true / 1000), False, (ms, true, late)); break
        else: check("a sprint of %.1f s is told within a third of a second, though the speed comes twice a second" % (27.7778 / a), True)
    d = fresh_painter(D.PAGE_SPORT)
    told(d, 5, lambda t: 0.0, lambda t: 90.0); told(d, 30, lambda t: min(30.0, t * 1.2), lambda t: 90.0)
    check("an ordinary start is no sprint: no time is told", d.c.sport_sprint_ms() == 0, d.c.sport_sprint_ms())
    d = fresh_painter(D.PAGE_SPORT); d.command(D.CMD_MILES, 1)
    told(d, 5, lambda t: 0.0, lambda t: 90.0); told(d, 12, lambda t: min(40.0, 5.0 * t), lambda t: 90.0)
    check("where the car counts in miles it is 0 to 60 mph", abs(d.c.sport_sprint_ms() - 26.8224 / 5 * 1000) < 90, d.c.sport_sprint_ms())
    # no word from the car: worked out from the positions, once a second
    d = fresh_painter(D.PAGE_SPORT)
    c = 90.0
    for _ in range(12):
        c = d.drive(1, 20, c, turn=0.4 * G / 20 * RAD, frames=10)
    car = now_g()
    check("if the car does not tell its speed, a bend is worked out from the positions", abs(car.speed - 20) < 1 and 0.3 < car.side < 0.5, (car.speed, car.side))
    told(d, 4, lambda t: 10.0, lambda t: 200.0)
    check("and as soon as it tells it, that goes first", abs(now_g().speed - 10) < 0.2 and abs(now_g().side) < 0.05, (now_g().speed, now_g().side))
    d = fresh_painter(D.PAGE_TRIP)
    d.news(range_km=250)
    d.drive(120, 25, 45, frames=2)
    car = now_g()
    check("the trip: distance, average, top speed and time", abs(car.trip_km - 3.0) < 0.1 and abs(car.average - 90) < 3 and abs(car.top - 90) < 4 and 110 <= car.moving_s <= 121 and car.range_km == 250,
          (car.trip_km, car.average, car.top, car.moving_s))
    check("no part of it is made up: rpm, gear, battery, doors and tyres are not there", not car.has & (D.HAS["rpm"] | D.HAS["gear"] | D.HAS["left_s"] | D.HAS["doors"] | D.HAS["tyres"]) and not car.demo, car.has)


# ---------------------------------------------------------------- one run on the played driver display
ORDER_END = ["finish", "drop_texture", "drop_program", "drop_shader", "drop_shader", "gl_error", "current-none", "drop_window", "drop_context"]


def run():
    print("-- one run")
    fresh_painter()
    u = Unit()
    r = u.run(1000)
    t = [n for n in u.trace if n not in ("gl_error", "paint")]
    check("a run of one second ends by itself, done", r == DONE and u.ctl.result == DONE and not u.ctl.busy and not u.ctl.stop, (r, u.lines[-3:]))
    check("all that was taken is given back", u.left_behind() == [] and u.ctl.released == 1, u.left_behind())
    check("about twelve frames a second", 11 <= u.ctl.frames <= 14 and u.draws == u.ctl.frames + 6, (u.ctl.frames, u.draws))
    check("every frame but the last was found on display", u.ctl.seen == u.ctl.frames - 1, (u.ctl.seen, u.ctl.frames))
    check("a picture that does not change is loaded once", u.uploads == 3 and len(u.last_picture) == W * H * 4, u.uploads)         # and the two pictures at the end
    check("the picture's top left is the display's top left", [round(v) for v in u.cornered] == [-1, -1, 0, 1, 1, -1, 1, 1, -1, 1, 0, 0, 1, 1, 1, 0], u.cornered)
    check("the layer is looked at before anything is taken", t.index("library") < t.index("display") and u.log_has("surface 1: 640 x 480, buffers 30000000 and 3012c000"), u.lines[:4])
    check("the layer is asked for only once the surface is ours, and before the first frame", t.index("current") < t.index("show") < t.index("draw"))
    check("at the end the map that was there before us is on both buffers again, point for point", u.ctl.restored == 1 and u.clears == 0 and u.on_display() == u.map
          and len(set(u.memory.values())) == 1 and u.log_has("what was there before is put back"), (u.ctl.restored, u.clears, u.lines[-6:]))
    check("then all is given back, in this order", [n for n in u.trace if n != "paint"][-len(ORDER_END):] == ORDER_END, u.trace[-12:])
    check("the layer's size and the steps are in the log", u.log_has("step 12 draw") and u.log_has("first frame given") and u.log_has("all that was taken is given back")
          and u.lines[-1] == "done", u.lines)
    w = Unit(fail={"window": 1}); fresh_painter(); w.run(1000)
    check("a failure is named by the step where it happened, not by the steps of giving back", w.ctl.result == FAILED and w.ctl.failed_step == S["window"]
          and w.log_has("failed at step 7 window") and w.ctl.released == 1 and not w.left_behind(), (w.ctl.failed_step, w.lines[-3:]))
    w = Unit(fail={"swap": 3}); fresh_painter(); w.run(1000)
    check("so too a swap that fails while drawing", w.ctl.result == FAILED and w.ctl.failed_step == S["draw"] and w.log_has("failed at step 12 draw"), (w.ctl.failed_step, w.lines[-3:]))
    w = Unit(fail_from={"swap": 3}); fresh_painter(); w.run(1000)
    check("and one that fails from then on: the step is draw, though wiping fails after it", w.ctl.result == FAILED and w.ctl.failed_step == S["draw"] and w.log_has("eglSwapBuffers while wiping")
          and w.ctl.released == 1 and not w.left_behind(), (w.ctl.failed_step, w.lines[-6:]))
    check("then it says that the picture could not be wiped", w.ctl.unwiped == 1 and w.log_has("could NOT be wiped") and u.ctl.unwiped == 0, w.ctl.unwiped)
    v = Unit(); fresh_painter(); v.run(3000)
    check("each of the first seconds has its line in the log", v.log_has("second 1: ") and v.log_has("second 2: 1") and not v.log_has("second 4"), v.lines)
    check("it watched the layer before and after", u.log_has("before: the picture changed 0 times") and u.log_has("after: the picture changed 0 times"))
    check("no position and no place is in the log", not any(w in " ".join(u.lines).lower() for w in ("lat", "lon", "position")), u.lines)

    u = Unit(stop_at=1000 + 200000)
    r = u.run(0)
    lines = sum(1 for ln in u.lines if ln.startswith("second "))
    check("without a limit it goes on until it is asked to stop: 200 seconds, 12 frames each", r == STOPPED and 195 <= u.ctl.drawn_s <= 200 and 11.5 < u.ctl.frames / u.ctl.drawn_s < 13
          and u.log_has("start, until it is asked to stop") and u.ctl.restored == 1 and not u.left_behind(), (r, u.ctl.drawn_s, u.ctl.frames))
    check("a line a second at first, then one a minute: a long drive does not fill the log", lines == 13, lines)

    u = Unit(stop_at=1000 + 400)
    r = u.run(20000)
    check("asked to stop while it watches: nothing is taken at all", r == STOPPED and "display" not in u.trace and u.left_behind() == [] and u.lines[-1] == "stopped", u.trace)
    u = Unit(stop_at=1000 + 3000)
    r = u.run(20000)
    check("asked to stop while it draws: the map put back, all given back, stopped", r == STOPPED and u.ctl.restored == 1 and u.left_behind() == [] and u.ctl.released == 1
          and 15 <= u.ctl.frames <= 30 and not u.log_has("after:"), (r, u.ctl.frames))

    u = Unit(flips=False)
    u.run(1000)
    check("a layer that never shows our frames: the run says so and still ends well", u.result == DONE and u.ctl.seen == 0 and u.log_has(" 0 of them seen on display") and u.clears == 3, (u.ctl.seen, u.lines[-6:]))

    for name, info in (("another size", (800, 480, 0x30000000, 0x3012C000)), ("one buffer twice", (W, H, 0x30000000, 0x30000000)), ("no buffer", (W, H, 0, 0x3012C000)),
                       ("a buffer that is no address", (W, H, 0xffffffff, 0x3012C000)), ("an odd address", (W, H, 0x30000004, 0x3012C000))):
        u = Unit(info=info)
        r = u.run(1000)
        check("a layer with %s: hands off, nothing is touched" % name, r == FAILED and u.ctl.failed_step == S["surface"] and "display" not in u.trace and "show" not in u.trace
              and u.left_behind() == [] and u.log_has("not the layer this app is for"), (r, u.trace))

    u = Unit(fail={"shader": 1})
    r = u.run(1000)
    check("no shader: the run goes on with plain boxes, and ends well", r == DONE and u.ctl.plain == 1 and u.boxes > 50 and u.draws == 0 and u.left_behind() == []
          and u.ctl.failed_step == 0 and u.log_has("plain boxes"), (r, u.ctl.plain, u.boxes))
    u = Unit(fail={"texture": 1})
    r = u.run(1000)
    check("no texture: plain boxes too", r == DONE and u.ctl.plain == 1 and u.boxes > 50 and u.left_behind() == [], (r, u.boxes))

    u = Unit(fail={"swap": 4})
    r = u.run(1000)
    check("a swap fails at the fourth frame: failed at draw, with the unit's number, and all given back", r == FAILED and u.ctl.failed_step == S["draw"] and u.ctl.error == 0x300D
          and u.left_behind() == [] and u.ctl.released == 1 and u.log_has("eglSwapBuffers: error 300d") and u.lines[-1] == "failed at step 12 draw", (r, u.lines[-4:]))
    u = Unit(fail={"drop_window": 1})
    r = u.run(1000)
    check("the surface cannot be given back: the run says so, and that not all is given back", r == FAILED and u.ctl.released == 0 and u.ctl.failed_step == S["release"]
          and u.log_has("NOT all that was taken could be given back"), (r, u.ctl.released))
    u = Unit(painter=False)
    r = u.run(1000)
    check("no picture from the painter: failed, given back", r == FAILED and u.left_behind() == [] and u.ctl.frames == 0)


def layer():
    print("-- the layer's memory, and the navigation that draws there too")
    for order in ((0, 1, 2, 3), (2, 1, 0, 3), (1, 2, 3, 0), (3, 2, 1, 0)):
        for up in (False, True):
            u = Unit(order=order, up=up); fresh_painter(); u.run(1000)
            check("the map is put back whatever the unit's order of bytes %s and rows %s" % (order, "up" if up else "down"), u.ctl.restored == 1 and u.on_display() == u.map and u.result == DONE, u.lines[-5:])
    u = Unit(order=(0, 2, 1, 3)); fresh_painter(); u.run(1000)
    check("an order that nobody knows: no picture in wrong colours, it is wiped instead", u.ctl.restored == 0 and u.clears == 3 and not any(u.on_display()) and u.result == DONE and u.ctl.unwiped == 0
          and u.log_has("not found in the layer's memory"), (u.ctl.restored, u.clears))
    for name, bad in (("cannot be copied before", {"read": 1}), ("cannot be read at the end", None)):
        u = Unit(fail=bad) if bad else Unit(fail_from={"read": 2}); fresh_painter(); u.run(1000)
        check("a layer that %s: wiped, as before 0.2.1, and the run ends well" % name, u.ctl.restored == 0 and u.clears == 3 and not any(u.on_display()) and u.result == DONE and u.left_behind() == [], u.lines[-6:])
    # The unit carries a swap out a moment later, so what is on display 20 ms after ours counts as ours. A map that
    # comes in that moment is not counted, but it is gone with the next frame all the same.
    longest, late, counted, painted = 0, 0, 0, set()
    for k in range(20):                                     # one frame, from swap to swap, in steps of 4 ms
        u = Unit(others=[3003 + k * 4]); fresh_painter()
        seen, keep = [], u.f_info
        def look(p, i):
            keep(p, i)
            if 2900 < u.clock < 3400 and u.on_display() == u.map: seen.append(u.clock)
        u.table.info = dict(TYPES)["info"](look)
        u.run(2500)
        seen = [at for at in seen if at >= 3000]
        longest, counted = max(longest, max(seen) - min(seen) if seen else 0), counted + u.ctl.others
        painted.add(u.uploads)
        if 28 <= k * 4 <= 60 and seen: late = max(late, max(seen) - (3003 + k * 4))         # drawn between the first look and the last
    check("the navigation draws its map while Dash is shown, at any moment of a frame: gone within 60 ms, sooner than the next frame is due, and counted two times out of three", longest <= 60 and 12 <= counted <= 20, (longest, counted))
    check("drawn between two looks it is gone at the next one, without waiting for the next frame", late <= 25, late)
    check("and nothing is painted anew for it: the same picture is given again", painted == {3}, painted)
    u = Unit(); fresh_painter(); u.run(5000)
    check("our own frames are never taken for somebody else's", u.ctl.others == 0, u.ctl.others)
    u = Unit(swap_ms=30); fresh_painter(); u.run(5000)
    check("not with a slow swap either", u.ctl.others == 0, u.ctl.others)


def every_call():
    print("-- each call fails once")
    fresh_painter()
    whole = Unit()
    whole.run(1000)
    n = whole.count
    check("a good run asks the unit %d times for something that can fail" % n, n >= 40, n)
    wrong, plain, harmless, kept = [], 0, 0, 0
    for k in range(1, n + 1):
        fresh_painter()
        u = Unit(fail_at=k)
        r = u.run(1000)
        name = u.failed_call
        bad = u.left_behind()
        giving_back = name in ("drop_window", "drop_context") or (name == "current" and u.per.get("current") == 2)
        if giving_back:                                     # then it cannot be all given back: but it has to say so
            kept += 1
            if not (r == FAILED and u.ctl.released == 0): wrong.append((k, name, "did not say that not all was given back"))
            continue
        if bad: wrong.append((k, name, bad)); continue
        if u.ctl.released != 1: wrong.append((k, name, "released is not 1")); continue
        if name in ("interval", "finish", "read") or (r == DONE and u.ctl.restored == 0 and u.clears == 3 and not u.ctl.plain): harmless += 1; ok = r == DONE and u.ctl.unwiped == 0
        elif name in ("shader", "program", "texture", "use", "corners") and u.ctl.plain: plain += 1; ok = r == DONE and u.boxes > 0
        else: ok = r == FAILED and u.ctl.failed_step > 0 and u.lines[-1].startswith("failed at step")
        if not ok: wrong.append((k, name, "result %d, plain %d, failed step %d" % (r, u.ctl.plain, u.ctl.failed_step)))
    check("whichever of them fails, nothing is left behind and the run says what happened", not wrong, wrong[:6])
    check("of these: %d go on with plain boxes, %d are harmless, %d cannot give back and say so" % (plain, harmless, kept), plain >= 5 and harmless >= 5 and kept == 3, (plain, harmless, kept))


# ---------------------------------------------------------------- the rules around a run
class Env(C.Structure):
    _fields_ = [("log", C.CFUNCTYPE(None, C.c_char_p)), ("mark_there", C.CFUNCTYPE(ci)), ("mark_set", C.CFUNCTYPE(ci, ci)), ("mark_clear", C.CFUNCTYPE(ci)),
                ("out_start", C.CFUNCTYPE(ci, u32)), ("out_stop", C.CFUNCTYPE(None)), ("out_status", C.CFUNCTYPE(None, C.POINTER(Ctl))), ("page", C.CFUNCTYPE(None, ci))]


LIB.run_state_json.restype = C.c_char_p
LIB.run_command.argtypes = [ci, ci, u32]
LIB.run_beat.argtypes = [u32]
START, STOP, PAGE, UNLOCK = 1, 2, 3, 4
P_SPORT, P_RANGE, P_TRIP, P_COMPASS, P_FRAME = range(5)
NO_MARK, BEGUN, WELL = range(3)


class Rules:
    """the rules with a made-up unit: a mark that can be there, and a run whose state the test sets"""

    def __init__(self, mark=NO_MARK, can_mark=True, can_clear=True, can_start=True, real=None):
        self.mark, self.can_mark, self.can_clear, self.can_start, self.real = mark, can_mark, can_clear, can_start, real
        self.calls, self.lines, self.pages, self.limit, self.ticks = [], [], [], None, 5000
        self.st = Ctl()
        F = dict(Env._fields_)
        self.env = Env(F["log"](lambda line: self.lines.append(line.decode())), F["mark_there"](lambda: int(self.mark)), F["mark_set"](self.set),
                       F["mark_clear"](self.clear), F["out_start"](self.start), F["out_stop"](self.stop), F["out_status"](self.status),
                       F["page"](lambda page: self.pages.append(page)))
        LIB.run_init(C.byref(self.env))

    def set(self, mark):
        self.calls.append("mark" if mark == BEGUN else "well")
        if self.can_mark: self.mark = mark
        return int(self.can_mark)

    def clear(self):
        self.calls.append("unmark")
        if self.can_clear: self.mark = NO_MARK
        return int(self.can_clear)

    def start(self, limit):
        self.calls.append("start")
        self.limit, self.drawn = limit, 0
        if not self.can_start: return 0
        if self.real is not None:                           # the run itself, on the played display, all at once
            self.real.run(limit)
            C.memmove(C.byref(self.st), C.byref(self.real.ctl), C.sizeof(Ctl))
        else:
            self.st = Ctl(busy=1, step=S["draw"], result=RUNNING, w=W, h=H)
        return 1

    def stop(self): self.calls.append("stop"); self.st.stop = 1
    def status(self, to): C.memmove(to, C.byref(self.st), C.sizeof(Ctl))
    def cmd(self, what, value=0): LIB.run_command(what, value, self.ticks)

    def beat(self, ms=500, frames=6):
        self.ticks += ms
        if self.st.busy: self.st.frames += frames; self.drawn += ms if frames else 0; self.st.drawn_s = self.drawn // 1000
        LIB.run_beat(self.ticks)

    def ends(self, result=DONE, released=1):
        self.st.busy, self.st.result, self.st.released, self.st.step = 0, result, released, S["watch-after"]
        self.beat()

    def state(self): return json.loads(LIB.run_state_json())


def rules():
    print("-- the rules")
    r = Rules()
    r.cmd(UNLOCK)
    check("the lock button does nothing when nothing is locked", "unmark" not in r.calls and r.state()["locked"] == 0, r.calls)
    r = Rules()
    s = r.state()
    check("at the start: idle, not locked, the sport page, nothing asked of the unit", s["phase"] == "idle" and s["locked"] == 0 and s["page"] == P_SPORT and r.pages == [P_SPORT]
          and r.calls == [] and s["version"] == "0.2.1-beta", (s, r.calls))
    check("and the car's data is not wanted while nothing is drawn", LIB.run_wants_data() == 0)
    r.beat(); r.beat()
    check("time alone starts nothing", r.calls == [] and r.state()["phase"] == "idle")
    r.cmd(START)
    check("Start: the mark first, then the run, without a limit", r.calls == ["mark", "start"] and r.limit == 0 and r.mark == BEGUN and r.state()["phase"] == "running", r.calls)
    check("now the car's data is wanted", LIB.run_wants_data() == 1)
    r.cmd(START); r.cmd(UNLOCK)
    check("a second Start while it runs is nothing", r.calls == ["mark", "start"])
    r.beat(); r.beat(); r.st.others = 2; r.beat()
    s = r.state()
    check("while it runs the screen is told the step, the frames, the size, the seconds and how often others drew", s["stepName"] == "draw" and s["frames"] == 18
          and (s["w"], s["h"]) == (640, 480) and s["secs"] == 1 and s["others"] == 2, s)
    for k in (P_RANGE, P_TRIP, P_COMPASS): r.cmd(PAGE, k)
    check("the page can be changed while it draws", r.pages == [P_SPORT, P_RANGE, P_TRIP, P_COMPASS] and r.state()["phase"] == "running" and r.calls == ["mark", "start"], r.pages)
    for _ in range(2 * 3600 * 3): r.beat()
    check("three hours later it still draws, and nobody asked it to end", r.state()["phase"] == "running" and "stop" not in r.calls and r.state()["secs"] > 10700, r.state())
    check("after a minute the mark said that it goes well, once", r.calls == ["mark", "start", "well"] and r.mark == WELL, r.calls)
    r.cmd(STOP)
    check("Stop asks the run to end, and the screen says ending", r.calls[-1] == "stop" and r.state()["phase"] == "ending")
    r.cmd(STOP)
    check("Stop twice asks once", r.calls.count("stop") == 1)
    r.st.restored = 1
    r.ends(STOPPED)
    s = r.state()
    check("stopped, the mark gone, the screen is told that the map is back", s["phase"] == "stopped" and not r.mark and s["markKept"] == 0 and s["restored"] == 1 and LIB.run_wants_data() == 0, s)

    r = Rules()
    r.cmd(START)
    for _ in range(119): r.beat()
    check("in its first minute the mark still says begun", r.mark == BEGUN and r.calls == ["mark", "start"], r.calls)
    r.beat(); r.beat()
    check("and not after it", r.mark == WELL)

    r = Rules()
    r.cmd(START); r.beat(); r.beat()
    for _ in range(8): r.beat(frames=0)
    check("no frame for three seconds: it is asked to end, and the log says at which step", r.calls[-1] == "stop" and any("no frame for three seconds at step draw" in ln for ln in r.lines), r.lines)
    for _ in range(12): r.beat(frames=0)
    s = r.state()
    check("it still does not end after five more: stuck, the mark stays", s["phase"] == "stuck" and r.mark == BEGUN and s["markKept"] == 1 and "unmark" not in r.calls, s)
    r.cmd(START); r.cmd(UNLOCK)
    check("nothing can be started and the mark cannot be cleared while it is stuck", r.calls.count("start") == 1 and r.mark)
    r.ends(STOPPED, released=1)
    check("if it ends later after all and gave everything back, the mark goes", not r.mark and r.state()["phase"] == "stopped" and r.state()["markKept"] == 0, r.state())
    r.st = Ctl(); r.cmd(START)
    s = r.state()
    check("a new start tells nothing of the run before it", s["secs"] == 0 and s["frames"] == 0 and s["step"] == 0, s)
    check("and it can be started again", r.calls.count("start") == 2 and r.state()["phase"] == "running", r.state())

    r = Rules()
    r.cmd(START)
    for _ in range(130): r.beat()
    for _ in range(20): r.beat(frames=0)
    check("stuck after it had gone well: the mark says begun again, so the next start is locked", r.state()["phase"] == "stuck" and r.mark == BEGUN and r.calls == ["mark", "start", "well", "stop", "mark"], r.calls)

    r = Rules()
    r.cmd(START); r.st.step = S["display"]
    for _ in range(8): r.beat(frames=0)
    check("a call that hangs before the first frame is noticed too", r.calls[-1] == "stop" and any("at step display" in ln for ln in r.lines), r.lines)
    r = Rules()
    r.cmd(START)
    for step in ("library", "watch", "display", "window", "program", "texture"): r.st.step = S[step]; r.beat(1500, frames=0)
    check("but steps that follow each other are no standstill", r.state()["phase"] == "running", r.calls)

    r = Rules()
    r.cmd(START); r.beat()
    r.st.failed_step, r.st.error = S["draw"], 0x300D
    r.ends(FAILED, released=1)
    s = r.state()
    check("a run that failed but gave everything back: failed, with the step and the number, the mark gone", s["phase"] == "failed" and s["failedAt"] == "draw"
          and s["error"] == 0x300D and not r.mark, s)
    r.cmd(START)
    check("after a failure a new start may be tried", r.state()["phase"] == "running")
    r.ends(DONE, released=0)
    s = r.state()
    check("a run that could not give everything back: the mark stays", r.mark and s["markKept"] == 1 and s["released"] == 0, s)

    r = Rules(mark=BEGUN)
    s = r.state()
    check("a start that finds the mark of a run in its first minute is locked, and says so in the log", s["locked"] == 1 and any("did not end as it should" in ln for ln in r.lines), (s, r.lines))
    r.cmd(START)
    check("locked: Start does nothing but say why", r.calls == [] and "Locked" in r.state()["why"])
    r.cmd(UNLOCK)
    check("the lock is cleared by hand: the mark is deleted", r.calls == ["unmark"] and not r.mark and r.state()["locked"] == 0)
    r.cmd(START)
    check("and then it can be started", r.calls[-2:] == ["mark", "start"])
    r.ends(DONE)
    r = Rules(mark=BEGUN, can_clear=False)
    r.cmd(UNLOCK)
    check("a mark that cannot be deleted keeps the lock", r.state()["locked"] == 1 and "could not be cleared" in r.state()["why"])
    r = Rules(mark=WELL)
    s = r.state()
    check("a start that finds the mark of a run that went well for a minute is not locked: it is told, and the mark goes", s["locked"] == 0 and "cut off" in s["why"] and not r.mark and r.calls == ["unmark"]
          and any("Not locked" in ln for ln in r.lines), (s, r.lines))
    r.cmd(START)
    check("and it can be started at once", r.state()["phase"] == "running" and r.state()["why"] == "", r.state())

    r = Rules(can_mark=False)
    r.cmd(START)
    check("the mark cannot be written: no run at all", r.calls == ["mark"] and r.state()["phase"] == "idle" and "nothing was begun" in r.state()["why"], r.calls)
    r = Rules(can_start=False)
    r.cmd(START)
    s = r.state()
    check("then nothing is told as not given back", s["released"] == 1 and s["markKept"] == 0 and s["frames"] == 0, s)
    check("the run cannot be begun: the mark is taken away again", r.calls == ["mark", "start", "unmark"] and not r.mark and r.state()["phase"] == "failed")

    r = Rules()
    r.cmd(PAGE, 2); r.cmd(PAGE, 9); r.cmd(PAGE, -1)
    check("a page that is none changes nothing", r.pages == [P_SPORT, P_TRIP] and r.state()["page"] == P_TRIP)
    r.cmd(PAGE, P_FRAME)
    r.cmd(START)
    check("the calibration frame needs nothing from the car", LIB.run_wants_data() == 0 and r.state()["phase"] == "running")
    LIB.run_end()
    check("the app is closed while it runs: the run is asked to end", r.calls[-1] == "stop" and r.state()["phase"] == "ending")
    r.ends(STOPPED)
    check("and when it has, the mark is gone", not r.mark)
    r = Rules()
    r.cmd(START)
    r.st = Ctl(busy=1, step=S["watch-after"], result=RUNNING, w=W, h=H, frames=2000000000, seen=2000000000, others=2000000000, error=0xffffffff, failed_step=S["watch-after"], before=99999, after=99999,
               slowest_swap=99999, slowest_paint=99999)
    r.drawn = 2000000000
    r.beat()
    text = LIB.run_state_json().decode()
    check("what the screen is told is JSON of plain letters with room to spare, whatever the numbers", json.loads(text) and len(text) < 560 and all(32 <= ord(ch) < 127 for ch in text), len(text))
    r.ends(DONE)

    print("-- the rules and a run together")
    fresh_painter()
    unit = Unit(stop_at=21000)
    r = Rules(real=unit)
    r.cmd(START)
    r.beat()
    s = r.state()
    check("Start, the whole run on the played display, and the end: stopped, all given back, the map there again, the mark gone", s["phase"] == "stopped" and 200 <= s["frames"] <= 260
          and s["seen"] == s["frames"] - 1 and unit.left_behind() == [] and not r.mark and s["restored"] == 1 and unit.on_display() == unit.map and s["plain"] == 0, s)
    unit = Unit(fail={"swap": 30}, stop_at=21000)
    r = Rules(real=unit)
    r.cmd(START); r.beat()
    s = r.state()
    check("the same with a swap that fails: failed at draw, all given back, the mark gone", s["phase"] == "failed" and s["failedAt"] == "draw"
          and unit.left_behind() == [] and not r.mark, s)
    unit = Unit(fail={"drop_context": 1}, stop_at=5000)
    r = Rules(real=unit)
    r.cmd(START); r.beat()
    check("and with a context that cannot be given back: the mark stays for the next start", r.mark and r.state()["markKept"] == 1)
    r2 = Rules(mark=r.mark)
    check("which is then locked", r2.state()["locked"] == 1)


if __name__ == "__main__":
    for part in [p for p in (pictures, sport, motion, run, layer, every_call, rules) if len(sys.argv) < 2 or p.__name__ in sys.argv[1:]]: part()
    print("\n%d checks hold" % GOOD if not BAD else "\n%d of %d checks FAIL" % (BAD, GOOD + BAD))
    sys.exit(1 if BAD else 0)
