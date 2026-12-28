#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Dash on a PC: the painter's pictures, one run on a played driver display, and the rules around a run.

    python3 tests/test_core.py            after `make pc`; the exit code is 1 if a check fails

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
    _fields_ = [(n, ci) for n in ("stop", "busy", "step", "result", "released", "plain", "frames", "seen", "left_s", "w", "h")] + \
               [("error", u32), ("failed_step", ci), ("before", ci), ("after", ci), ("slowest_swap", u32), ("slowest_paint", u32), ("unwiped", ci)]


SIGS = [("ticks", u32, []), ("sleep", None, [u32]), ("log", None, [C.c_char_p]), ("paint", vp, [u32, C.POINTER(u32)]),
        ("library", ci, []), ("info", None, [C.POINTER(Info)]), ("show", None, []),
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
CAN_FAIL = ["library", "display", "config", "context", "window", "current", "interval", "swap", "drop_window", "drop_context", "viewport", "plain", "shader",
            "program", "use", "texture", "upload", "corners", "draw", "box", "clear", "finish", "paint"]


class Unit:
    """a head unit's driver display, as far as one run can tell"""

    def __init__(self, fail_at=0, fail=None, stop_at=None, info=None, flips=True, painter=True, swap_ms=4, fail_from=None):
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
        self.failed_call, self.serial, self.last_picture = None, 0, None
        self.ctl = Ctl()
        self.table = Gfx(*[t(getattr(self, "f_" + n)) for n, t in TYPES])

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
        w, h, a, b = self.buffers
        i[0].w, i[0].h, i[0].zero, i[0].shown, i[0].back, i[0].more = w, h, 0, a, b, 0

    def f_show(self, u):
        self.note("show")
        if not self.is_current: self.problems.append("NGFX_Show before the surface is ours")
        self.layer_asked = True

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
            self.buffers = (w, h, b, a)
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

    def f_box(self, u, x, y, w, h, rgb): self.void_gl("box"); self.boxes += 1
    def f_clear(self, u): self.void_gl("clear"); self.clears += 1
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


def px(data, x, y): return tuple(data[(y * W + x) * 4:(y * W + x) * 4 + 4])


# ---------------------------------------------------------------- the painter's three pages
def pictures():
    print("-- the pictures")
    d = fresh_painter(D.PAGE_FRAME)
    a, s1 = d.frame()
    b, s2 = d.frame()
    check("the calibration page is drawn, and the same twice", len(a) == W * H * 4 and a == b and s1 == s2)
    check("every point of it is solid: nothing of the map shines through", all(a[i] == 255 for i in range(3, len(a), 4)))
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
    d.drive(20, 12, 90, frames=4)
    c, _ = d.frame()
    gold = sum(1 for i in range(0, len(c), 4) if (c[i], c[i + 1], c[i + 2]) == (0xe3, 0xb3, 0x41))
    check("the compass page is another picture, solid, with gold on it", c != a and all(c[i] == 255 for i in range(3, len(c), 4)) and gold > 200, gold)
    e, _ = d.frame()
    check("and stands still when the car does not turn", c == e)
    d.drive(6, 12, 90, turn=15, frames=4)
    f, _ = d.frame()
    check("it turns with the car", f != c)

    d = fresh_painter(D.PAGE_TRIP)
    t0, _ = d.frame()
    d.drive(60, 20, 10, frames=1)
    t1, _ = d.frame()
    check("the trip page is a third picture, solid, and changes with the drive", t0 != a and t0 != c and t1 != t0 and all(t1[i] == 255 for i in range(3, len(t1), 4)))
    st = d.state()
    check("the painter names its version", st.get("version") == "0.2.0-beta", st)


# ---------------------------------------------------------------- the sport pages
GREEN, INK, RED = (0x97, 0xff, 0x4a), (0xf6, 0xf1, 0xe4), (0xff, 0x2d, 0x2d)
SPORT = (("grip", D.PAGE_SPORT), ("range", D.PAGE_RANGE), ("status", D.PAGE_STATUS))


def count(data, rgb, box=(0, 0, W, H)):
    want = bytes(rgb) + b"\xff"
    return sum(1 for y in range(box[1], box[3]) for x in range(box[0], box[2]) if data[(y * W + x) * 4:(y * W + x) * 4 + 4] == want)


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
    tag = (290, 40, 350, 325)
    for name, page in SPORT:
        a, _ = sport_at(page, 17000).frame()
        b, _ = sport_at(page, 17000).frame()
        check(name + ": the same moment gives the same picture, and all of it is solid", a == b and all(a[i] == 255 for i in range(3, len(a), 4)))
        n, _ = sport_at(page, 17000, 0).frame()
        check(name + ": with nothing known there is no green, no red and no warning: no number is made up", count(n, GREEN) == 0 and count(n, RED) == 0, (count(n, GREEN), count(n, RED)))
        # the made-up drive is marked; the same page with the car's own numbers is not
        real, _ = sport_at(page, 6000, 0, side=0, ahead=0, speed=3, rpm=2000, gear=2, range_km=300, use=5, doors=0, tyres=0, trip_km=3, average=30, heading=10).frame()
        edges = lambda data, y: all(px(data, x, y)[:3] == INK for x in (293, 294, 295, 345, 346, 347))
        solid = lambda data: any(all(edges(data, y + k) for k in range(20)) and count(data, (0, 0, 0), (298, y, 342, y + 20)) > 150 for y in range(tag[1], tag[3]))       # a light tag with dark letters in it
        check(name + ": the made-up drive says DEMO, the car's own numbers do not", solid(a) and not solid(real) and count(real, GREEN) > 0)
        if name != "status": check(name + ": nothing under line 404, where the car writes its own text", not any(a[(y * W + x) * 4 + k] for y in range(405, H) for x in range(W) for k in range(3)))
    def clock(zone, page):
        d = D.Dash(zone=zone); d.beat(); d.command(D.CMD_PAGE, page); d.frame()
        for _ in range(30): d.ticks += 125; d.frame()
        return d.frame()[0]
    for name, page in (("status", D.PAGE_STATUS), ("compass", D.PAGE_COMPASS)):
        check(name + ": a clock without a time zone says UTC, it does not pass for the local time", clock(None, page) != clock(0, page))
    left, _ = sport_at(D.PAGE_SPORT, 4000, 0, side=0.6, ahead=0).frame()
    right, _ = sport_at(D.PAGE_SPORT, 4000, 0, side=-0.6, ahead=0).frame()
    half = lambda data: (count(data, INK, (190, 180, 316, 250)), count(data, INK, (324, 180, 450, 250)))
    check("in a corner to the right the dot is pushed to the left, and the other way round", half(left)[0] > 100 > half(left)[1] - 60 and half(right)[1] > 100 and half(left) != half(right), (half(left), half(right)))
    calm, _ = sport_at(D.PAGE_SPORT, 4000, 0, rpm=5800, gear=3).frame()
    shift, _ = sport_at(D.PAGE_SPORT, 4000, 0, rpm=6000, gear=3).frame()
    strip = (108, 42, 532, 72)
    check("the shift strip comes over 5,900 a minute, and only then", count(calm, RED, strip) == 0 and count(shift, RED, strip) > 2000, (count(calm, RED, strip), count(shift, RED, strip)))
    shut, _ = sport_at(D.PAGE_RANGE, 4000, 0, range_km=300, doors=0).frame()
    door, _ = sport_at(D.PAGE_RANGE, 4000, 0, range_km=300, doors=2).frame()
    check("an open door is told on every page", count(shut, RED, (92, 372, 548, 406)) == 0 and count(door, RED, (92, 372, 548, 406)) > 1500)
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
    check("about eight frames a second", 7 <= u.ctl.frames <= 9 and u.draws == u.ctl.frames, u.ctl.frames)
    check("every frame but the last was found on display", u.ctl.seen == u.ctl.frames - 1, (u.ctl.seen, u.ctl.frames))
    check("a picture that does not change is loaded once", u.uploads == 1 and u.last_picture is not None and len(u.last_picture) == W * H * 4)
    check("what was loaded is the calibration page", u.last_picture[:4] == bytes((255, 255, 255, 255)))
    check("the picture's top left is the display's top left", [round(v) for v in u.cornered] == [-1, -1, 0, 1, 1, -1, 1, 1, -1, 1, 0, 0, 1, 1, 1, 0], u.cornered)
    check("the layer is looked at before anything is taken", t.index("library") < t.index("display") and u.log_has("surface 1: 640 x 480, buffers 30000000 and 3012c000"), u.lines[:4])
    check("the layer is asked for only once the surface is ours, and before the first frame", t.index("current") < t.index("show") < t.index("draw"))
    check("at the end both buffers are wiped, and once more", u.clears == 3 and t[-(len(ORDER_END) - 1) - 6:-(len(ORDER_END) - 1)] == ["clear", "swap"] * 3, t[-16:])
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
    check("each second has its line in the log", v.log_has("second 1: ") and v.log_has("second 2: 8 frames") and not v.log_has("second 4"), v.lines)
    check("it watched the layer before and after", u.log_has("before: the picture changed 0 times") and u.log_has("after: the picture changed 0 times"))
    check("no position and no place is in the log", not any(w in " ".join(u.lines).lower() for w in ("lat", "lon", "position")), u.lines)

    u = Unit()
    u.run(20000)
    check("the short test: 20 seconds, about 160 frames, the seconds counted down", 150 <= u.ctl.frames <= 165 and u.ctl.left_s == 0 and u.result == DONE, u.ctl.frames)
    check("twenty lines for twenty seconds", sum(1 for ln in u.lines if ln.startswith("second ")) in (19, 20))

    u = Unit(stop_at=1000 + 400)
    r = u.run(20000)
    check("asked to stop while it watches: nothing is taken at all", r == STOPPED and "display" not in u.trace and u.left_behind() == [] and u.lines[-1] == "stopped", u.trace)
    u = Unit(stop_at=1000 + 3000)
    r = u.run(20000)
    check("asked to stop while it draws: wiped and given back, stopped", r == STOPPED and u.clears == 3 and u.left_behind() == [] and u.ctl.released == 1
          and 10 <= u.ctl.frames <= 20 and not u.log_has("after:"), (r, u.ctl.frames))

    u = Unit(flips=False)
    u.run(1000)
    check("a layer that never shows our frames: the run says so and still ends well", u.result == DONE and u.ctl.seen == 0 and u.log_has(" 0 of them seen on display"))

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
        if name in ("interval", "finish"): harmless += 1; ok = r == DONE
        elif name in ("shader", "program", "texture", "use", "corners") and u.ctl.plain: plain += 1; ok = r == DONE and u.boxes > 0
        else: ok = r == FAILED and u.ctl.failed_step > 0 and u.lines[-1].startswith("failed at step")
        if not ok: wrong.append((k, name, "result %d, plain %d, failed step %d" % (r, u.ctl.plain, u.ctl.failed_step)))
    check("whichever of them fails, nothing is left behind and the run says what happened", not wrong, wrong[:6])
    check("of these: %d go on with plain boxes, %d are harmless, %d cannot give back and say so" % (plain, harmless, kept), plain >= 5 and harmless == 2 and kept == 3, (plain, harmless, kept))


# ---------------------------------------------------------------- the rules around a run
class Env(C.Structure):
    _fields_ = [("log", C.CFUNCTYPE(None, C.c_char_p)), ("mark_there", C.CFUNCTYPE(ci)), ("mark_set", C.CFUNCTYPE(ci)), ("mark_clear", C.CFUNCTYPE(ci)),
                ("out_start", C.CFUNCTYPE(ci, u32)), ("out_stop", C.CFUNCTYPE(None)), ("out_status", C.CFUNCTYPE(None, C.POINTER(Ctl))), ("page", C.CFUNCTYPE(None, ci))]


LIB.run_state_json.restype = C.c_char_p
LIB.run_command.argtypes = [ci, ci, u32]
LIB.run_beat.argtypes = [u32, ci]
START, STOP, PAGE, UNLOCK = 1, 2, 3, 4


class Rules:
    """the rules with a made-up unit: a mark that can be there, and a run whose state the test sets"""

    def __init__(self, mark=False, can_mark=True, can_clear=True, can_start=True, real=None):
        self.mark, self.can_mark, self.can_clear, self.can_start, self.real = mark, can_mark, can_clear, can_start, real
        self.calls, self.lines, self.pages, self.limit, self.ticks = [], [], [], None, 5000
        self.st = Ctl()
        F = dict(Env._fields_)
        self.env = Env(F["log"](lambda line: self.lines.append(line.decode())), F["mark_there"](lambda: int(self.mark)), F["mark_set"](self.set),
                       F["mark_clear"](self.clear), F["out_start"](self.start), F["out_stop"](self.stop), F["out_status"](self.status),
                       F["page"](lambda page: self.pages.append(page)))
        LIB.run_init(C.byref(self.env))

    def set(self):
        self.calls.append("mark")
        if self.can_mark: self.mark = True
        return int(self.can_mark)

    def clear(self):
        self.calls.append("unmark")
        if self.can_clear: self.mark = False
        return int(self.can_clear)

    def start(self, limit):
        self.calls.append("start")
        self.limit = limit
        if not self.can_start: return 0
        if self.real is not None:                           # the run itself, on the played display, all at once
            self.real.run(limit)
            C.memmove(C.byref(self.st), C.byref(self.real.ctl), C.sizeof(Ctl))
        else:
            self.st = Ctl(busy=1, step=S["draw"], result=RUNNING, w=W, h=H, left_s=limit // 1000)
        return 1

    def stop(self): self.calls.append("stop"); self.st.stop = 1
    def status(self, to): C.memmove(to, C.byref(self.st), C.sizeof(Ctl))
    def cmd(self, what, value=0): LIB.run_command(what, value, self.ticks)

    def beat(self, ms=500, shown=1, frames=1):
        self.ticks += ms
        if self.st.busy: self.st.frames += frames
        LIB.run_beat(self.ticks, shown)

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
    check("at the start: idle, not locked, the calibration page, nothing asked of the unit", s["phase"] == "idle" and s["locked"] == 0 and s["page"] == 0 and r.pages == [0]
          and r.calls == [] and s["longOffered"] == 0 and s["version"] == "0.2.0-beta", (s, r.calls))
    check("and the position is not wanted for the calibration page", LIB.run_wants_position() == 0)
    r.beat(); r.beat(shown=0)
    check("time alone starts nothing", r.calls == [] and r.state()["phase"] == "idle")
    r.cmd(START, 1)
    check("the longer run is refused before a test has ended cleanly", r.calls == [] and "only after a test" in r.state()["why"], r.state())
    r.cmd(START, 7)
    check("a start of an unknown kind is nothing", r.calls == [])
    r.cmd(START, 0)
    check("Start: the mark first, then the run, for 20 seconds", r.calls == ["mark", "start"] and r.limit == 20000 and r.mark and r.state()["phase"] == "running", r.calls)
    r.cmd(START, 0); r.cmd(UNLOCK)
    check("a second Start while it runs is nothing", r.calls == ["mark", "start"])
    r.beat(); r.beat()
    s = r.state()
    check("while it runs the screen is told the step, the frames, the size and the seconds left", s["stepName"] == "draw" and s["frames"] == 2 and (s["w"], s["h"]) == (640, 480)
          and s["left"] == 20, s)
    r.ends(DONE)
    s = r.state()
    check("it ends by itself: done, the mark is gone, the longer run is now offered", s["phase"] == "done" and not r.mark and r.calls[-1] == "unmark" and s["longOffered"] == 1
          and s["markKept"] == 0 and "stop" not in r.calls, (s, r.calls))
    r.cmd(START, 1)
    check("the longer run: 2 minutes", r.limit == 120000 and r.state()["phase"] == "running" and r.state()["long"] == 1)
    r.cmd(STOP)
    check("Stop asks the run to end, and the screen says ending", r.calls[-1] == "stop" and r.state()["phase"] == "ending")
    r.cmd(STOP)
    check("Stop twice asks once", r.calls.count("stop") == 1)
    r.ends(STOPPED)
    check("stopped, the mark gone", r.state()["phase"] == "stopped" and not r.mark)

    r = Rules()
    r.cmd(START); r.beat(); r.beat(shown=0)
    check("the tile is closed while it runs: the run is asked to end", r.calls[-1] == "stop" and "tile was closed" in r.state()["why"], r.calls)
    r.ends(STOPPED)

    r = Rules()
    r.cmd(START)
    for _ in range(54): r.beat()
    check("27 seconds after a start of 20 it is asked to end: it ran over its time", r.calls[-1] == "stop" and "over its time" in r.state()["why"]
          and r.calls.count("stop") == 1, (r.calls, r.state()["why"]))

    r = Rules()
    r.cmd(START); r.beat(); r.beat()
    for _ in range(8): r.beat(frames=0)
    check("no frame for three seconds: it is asked to end, and the log says at which step", r.calls[-1] == "stop" and any("no frame for three seconds at step draw" in ln for ln in r.lines), r.lines)
    for _ in range(12): r.beat(frames=0)
    s = r.state()
    check("it still does not end after five more: stuck, the mark stays", s["phase"] == "stuck" and r.mark and s["markKept"] == 1 and "unmark" not in r.calls, s)
    r.cmd(START); r.cmd(UNLOCK)
    check("nothing can be started and the mark cannot be cleared while it is stuck", r.calls.count("start") == 1 and r.mark)
    r.ends(STOPPED, released=1)
    check("if it ends later after all and gave everything back, the mark goes, but no longer run is offered", not r.mark and r.state()["phase"] == "stopped" and r.state()["longOffered"] == 0
          and r.state()["markKept"] == 0, r.state())
    r.cmd(START, 1)
    check("and the longer run cannot be had then", r.calls.count("start") == 1 and "only after a test that ended cleanly" in r.state()["why"], r.state())
    r.cmd(START); r.beat(); r.ends(DONE, released=1)
    check("a short test that ends cleanly after that offers it again", r.state()["longOffered"] == 1, r.state())

    r = Rules()
    r.cmd(START); r.beat()
    r.st.failed_step, r.st.error = S["draw"], 0x300D
    r.ends(FAILED, released=1)
    s = r.state()
    check("a run that failed but gave everything back: failed, with the step and the number, the mark gone, no longer run", s["phase"] == "failed" and s["failedAt"] == "draw"
          and s["error"] == 0x300D and not r.mark and s["longOffered"] == 0, s)
    r.cmd(START)
    check("after a failure a new short test may be tried", r.state()["phase"] == "running")
    r.ends(DONE, released=0)
    s = r.state()
    check("a run that could not give everything back: the mark stays, and no longer run is offered", r.mark and s["markKept"] == 1 and s["longOffered"] == 0 and s["released"] == 0, s)

    r = Rules(mark=True)
    s = r.state()
    check("a start that finds the mark is locked, and says so in the log", s["locked"] == 1 and any("did not end as it should" in ln for ln in r.lines), (s, r.lines))
    r.cmd(START)
    check("locked: Start does nothing but say why", r.calls == [] and "Locked" in r.state()["why"])
    r.cmd(UNLOCK)
    check("the lock is cleared by hand: the mark is deleted", r.calls == ["unmark"] and not r.mark and r.state()["locked"] == 0)
    r.cmd(START)
    check("and then a test can be begun", r.calls[-2:] == ["mark", "start"])
    r.ends(DONE)
    r = Rules(mark=True, can_clear=False)
    r.cmd(UNLOCK)
    check("a mark that cannot be deleted keeps the lock", r.state()["locked"] == 1 and "could not be cleared" in r.state()["why"])

    r = Rules(can_mark=False)
    r.cmd(START)
    check("the mark cannot be written: no run at all", r.calls == ["mark"] and r.state()["phase"] == "idle" and "no test was begun" in r.state()["why"], r.calls)
    r = Rules(can_start=False)
    r.cmd(START)
    check("the run cannot be begun: the mark is taken away again", r.calls == ["mark", "start", "unmark"] and not r.mark and r.state()["phase"] == "failed")

    r = Rules()
    r.cmd(PAGE, 1)
    check("the compass page: the painter is told, and now the position is wanted", r.pages[-1] == 1 and r.state()["page"] == 1 and LIB.run_wants_position() == 1)
    r.cmd(PAGE, 2); r.cmd(PAGE, 9); r.cmd(PAGE, -1)
    check("the trip page; a page that is none changes nothing", r.pages[-1] == 2 and r.state()["page"] == 2)
    r.cmd(PAGE, 0)
    r.cmd(START)
    LIB.run_end()
    check("the app is closed while it runs: the run is asked to end", r.calls[-1] == "stop" and r.state()["phase"] == "ending")
    r.ends(STOPPED)
    check("and when it has, the mark is gone", not r.mark)
    r = Rules()
    r.cmd(START)
    for _ in range(3): r.beat()
    text = LIB.run_state_json().decode()
    check("what the screen is told is JSON of plain letters, under 640 bytes", json.loads(text) and len(text) < 640 and all(32 <= ord(ch) < 127 for ch in text), len(text))
    r.ends(DONE)

    print("-- the rules and a run together")
    fresh_painter()
    unit = Unit()
    r = Rules(real=unit)
    r.cmd(START)
    r.beat()
    s = r.state()
    check("Start, the whole run on the played display, and the end: done, 20 seconds of frames, all given back, the mark gone", s["phase"] == "done" and 150 <= s["frames"] <= 165
          and s["seen"] == s["frames"] - 1 and unit.left_behind() == [] and not r.mark and s["longOffered"] == 1 and s["plain"] == 0, s)
    unit = Unit(fail={"swap": 30})
    r = Rules(real=unit)
    r.cmd(START); r.beat()
    s = r.state()
    check("the same with a swap that fails: failed at draw, all given back, the mark gone, the longer run not offered", s["phase"] == "failed" and s["failedAt"] == "draw"
          and unit.left_behind() == [] and not r.mark and s["longOffered"] == 0, s)
    unit = Unit(fail={"drop_context": 1})
    r = Rules(real=unit)
    r.cmd(START); r.beat()
    check("and with a context that cannot be given back: the mark stays for the next start", r.mark and r.state()["markKept"] == 1)
    r2 = Rules(mark=r.mark)
    check("which is then locked", r2.state()["locked"] == 1)


if __name__ == "__main__":
    pictures()
    sport()
    run()
    every_call()
    rules()
    print("\n%d checks hold" % GOOD if not BAD else "\n%d of %d checks FAIL" % (BAD, GOOD + BAD))
    sys.exit(1 if BAD else 0)
