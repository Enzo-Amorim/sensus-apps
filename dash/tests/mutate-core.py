#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Breaks the run, its rules and the painter on purpose, one way at a time, each in a scratch copy, and runs the tests
on it: every line of the output must say that the break was NOTICED. A line that says MISSED is a hole in the tests.

    python3 tests/mutate-core.py            JOBS=n: so many at once (a third less than the processors without it)

Each entry of BREAKS names a file, the text that is replaced, what stands there then, and what is broken by that.
Noticed means: checks of tests/test_core.py fail, or it ends badly, or the compiler refuses the file."""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, RUN, DASH, SPORT = "core/out.c", "core/run.c", "core/dash.c", "core/sport.c"
PARTS = {OUT: "run layer every_call", RUN: "rules", DASH: "pictures sport motion", SPORT: "sport motion", "core/canvas.h": "motion"}        # the parts of the tests that are about a file; all of them if these see nothing

BREAKS = [
    # ---- the run on the driver display
    (OUT, "&& i->shown != i->back && !(", "&& !(", "a layer whose two buffers are one is taken"),
    (OUT, "return i->w == OUT_W && i->h == OUT_H && i->shown", "return i->shown", "a layer of another size is taken"),
    (OUT, "if (ctl->stop) { good = 1; break; }", "if (0) { good = 1; break; }", "a stop while watching still takes the display"),
    (OUT, "for (k = ctl->restored ? OUT_WIPES : 0; k < OUT_WIPES; k++) {", "for (k = OUT_WIPES - 1; k < OUT_WIPES; k++) {", "only one of the two buffers is wiped"),
    (OUT, "if (is_current && drew) {", "if (0) {", "the picture is left on the display"),
    (OUT, 'if (!g->current(u, d, 0, 0)) { egl_failed(&r, "eglMakeCurrent to none"); gone = 0; }', "", "the context stays current at the end"),
    (OUT, 'if (s && !g->drop_window(u, d, s)) { egl_failed(&r, "eglDestroySurface"); gone = 0; }', "", "the window surface is never given back"),
    (OUT, 'if (c && !g->drop_context(u, d, c)) { egl_failed(&r, "eglDestroyContext"); gone = 0; }', "", "the context is never given back"),
    (OUT, 'egl_failed(&r, "eglDestroySurface"); gone = 0;', 'egl_failed(&r, "eglDestroySurface");', "a surface that cannot be given back is not told"),
    (OUT, "if (tex) g->drop_texture(u, tex);", "", "the texture is left behind"),
    (OUT, "if (fs) g->drop_shader(u, fs);", "", "a shader is left behind"),
    (OUT, "if (limit_ms && t >= limit_ms) break;", "if (limit_ms && t >= limit_ms * 2) break;", "a run goes on for twice its limit"),
    (OUT, "if (limit_ms && t >= limit_ms) break;", "if (t >= limit_ms) break;", "a run without a limit ends at once"),
    (OUT, 'if (!g->swap(u, d, s)) { egl_failed(&r, "eglSwapBuffers while wiping"); good = 0; break; }', "g->swap(u, d, s);", "a swap that fails while wiping is not noticed"),
    (OUT, "if (ctl->plain) { ctl->error = 0; ctl->failed_step = 0; g->gl_error(u); }", "if (ctl->plain) { good = 0; break; }", "without a shader the run gives up instead of drawing plain frames"),
    (OUT, "if (k < OUT_WIPES) { ctl->unwiped = 1;", "if (0) { ctl->unwiped = 1;", "a picture that could not be wiped is not told"),
    (OUT, "if (!r->ctl->failed_step) r->ctl->failed_step = r->ctl->step;", "r->ctl->failed_step = r->ctl->step;", "the step that failed is overwritten by the steps of giving back"),
    (OUT, "ctl->released = gone;", "ctl->released = 1;", "it always says that all was given back"),
    (OUT, "ctl->result = !good ? OUT_FAILED : ctl->stop", "ctl->result = ctl->stop", "a failed run is called done"),
    # ---- the map that was there before, and the navigation beside us
    (OUT, "have = g->read(u, i.shown, kept, BYTES);", "have = g->read(u, i.back, kept, BYTES) && 0;", "the map is never copied"),
    (OUT, "to[k] = from[order[k]];", "to[k] = from[k];", "the map comes back with red and blue exchanged"),
    (OUT, "kept + ((up ? OUT_H - 1 - y : y) * OUT_W + x) * 4;", "kept + (y * OUT_W + x) * 4;", "the map comes back upside down where rows go up"),
    (OUT, "if (good && have && !ctl->plain) {", "if (good && !ctl->plain) {", "a map that could not be copied is put back all the same"),
    (OUT, "if (lit ? v < FAINT - 4 || v > FAINT + 4 : v > 4) return 0;", "", "any order of bytes is believed"),
    (OUT, "else if (i.shown != ours) { c->others++; again = 1; next = g->ticks(r->u); break; }", "", "the navigation's picture stays until the next frame, uncounted"),
    (OUT, "if (!looks) ours = i.shown;", "if (!looks) ours = was;", "our own frame is taken for somebody else's"),
    (OUT, "(told < OUT_REPORTS ? 1000 : OUT_REPORT_MS)", "1000", "a long run fills the log"),
    # ---- the rules around it
    (RUN, "g.locked = env->mark_there() == RUN_MARK_BEGUN;", "g.locked = 0;", "the mark of a run that never ended is not looked for"),
    (RUN, "g.locked = env->mark_there() == RUN_MARK_BEGUN;", "g.locked = env->mark_there() != 0;", "a run that had gone well locks the next start"),
    (RUN, 'if (g.locked) { g.why = "Locked: the last run did not end as it should."; return; }', "", "a locked app starts a run"),
    (RUN, "if (!g.env->mark_set(RUN_MARK_BEGUN)) {", "g.env->mark_set(RUN_MARK_BEGUN); if (0) {", "a run begins without its mark"),
    (RUN, "if (!g.locked || under_way()) return;", "if (under_way()) return;", "the lock button deletes the mark when nothing is locked"),
    (RUN, 'if (!s->released) say("not everything', 'if (0) say("not everything', "the mark is cleared though not all was given back"),
    (RUN, "if (ticks - g.moved_at > RUN_STALL_MS) {", "if (0) {", "a run that gives no frames is left alone"),
    (RUN, "|| g.last.step != g.step_seen)", ")", "steps that follow each other are taken for a standstill"),
    (RUN, "} else if (ticks - g.asked_at > RUN_GIVE_UP_MS) {", "} else if (0) {", "a run that does not end is waited for without end"),
    (RUN, "g.last.drawn_s >= RUN_WELL_S)", "g.last.drawn_s >= 5)", "a run is called well after five seconds"),
    (RUN, "if (g.well) g.env->mark_set(RUN_MARK_BEGUN);", "", "a run that got stuck late does not lock the next start"),
    (RUN, "    if (!g.env->out_start(0)) {\n      g.env->mark_clear();", "    if (!g.env->out_start(0)) {", "a run that could not be begun leaves its mark"),
    (RUN, "    g.last = (out_ctl){ 0 };", "", "a new start tells the numbers of the run before"),
    (RUN, "return under_way() && g.page != RUN_PAGE_FRAME;", "return 1;", "the car's data is asked for while nothing is drawn"),
    # ---- the painter: the calibration frame
    (DASH, "float in = (float)k * 20;", "float in = (float)k * 21;", "the frames of the calibration page stand 21 points apart"),
    (DASH, "0, CORNER[k]", "0, CORNER[3 - k]", "the corner colours of the calibration page are exchanged"),
    (DASH, "cv_box(&g.cv, 0, 0, DASH_W, DASH_H, 0, WHITE);", "cv_box(&g.cv, 1, 1, DASH_W - 2, DASH_H - 2, 0, WHITE);", "the outer line of the calibration page is not on the edge"),
    # ---- what is worked out from speed and direction
    (DASH, "c = v < 1.5f ? was : was + turn(c - was);", "c = v < 1.5f ? was : c;", "north makes a jump in every bend"),
    (DASH, "c = v < 1.5f ? was : was + turn(c - was);", "c = was + turn(c - was);", "a car that stands turns"),
    (DASH, "g.want_side = ((float)n", "g.want_side = -((float)n", "right and left are exchanged"),
    (DASH, "g.want_ahead = ((float)n", "g.want_ahead = -((float)n", "braking is told as pulling away"),
    (DASH, "/ 9.81f;\n  g.want_side", "/ 8.0f;\n  g.want_side", "a g is not a g"),
    (DASH, "if (!(speed >= 0 && speed < 100) || !(course >= 0 && course <= 360)) return;", "", "a number that is none is taken"),
    (DASH, "static int is_told(u32 ticks) { return g.told && since(ticks, g.told_ticks) < OLD_MS; }", "static int is_told(u32 ticks) { (void)ticks; return g.told; }", "an old speed stays on the screen"),
    (DASH, "g.samples && since(ticks, g.sample[g.samples - 1].t) < OLD_MS;", "g.samples;", "an old G stays on the screen"),
    ("core/canvas.h", "return d > 0 ? (u32)d : 0;", "return (u32)d;", "a stamp a moment ahead counts as 49 days ago"),
    (DASH, "if (sign == g.sign && !g.anew) return;", "if (sign == g.sign) return;\n  sign++;", "a page is painted anew though nothing changed"),
    (DASH, "if (g.demo || g.page == DASH_PAGE_SHOW) demo_car", "if (g.demo) demo_car", "the show has no drive"),
    # ---- the sport pages
    (SPORT, "  if (!s.car.demo) return;", "  return;", "a made-up drive does not say DEMO"),
    (SPORT, "  if (!s.car.demo) return;", "", "the car's own numbers are called DEMO"),
    (SPORT, "float x = -v->side * 100", "float x = v->side * 100", "the dot goes to the wrong side in a corner"),
    (SPORT, "v->rpm > SHIFT_RPM, g_known", "v->rpm > 5000, g_known", "the shift strip comes too early"),
    (SPORT, "if ((v->has & CAR_DOORS) && v->doors) {", "if (0) {", "an open door is not told"),
    (SPORT, 'else seg(c, "---", CX, 235, 94, DEEP', 'else seg(c, "412", CX, 235, 94, LIVE', "a range that is not known is made up"),
    (SPORT, "if (gap > 2500) {", "if (0) {", "a sprint goes on over a gap"),
    (SPORT, "if (v >= goal()) {", "if (v >= goal() * 0.9f) {", "the sprint ends at 90 km/h"),
    (SPORT, "s.miles ? 26.8224f : 27.7778f", "27.7778f", "0 to 60 mph is measured to 62"),
    (SPORT, "s.sprint_from = ticks - gap - (u32)(back < most ? back : most);", "s.sprint_from = ticks - gap;", "the moment it set off is taken from the first speed after it"),
    (SPORT, "< goal() * (float)(since(ticks, s.sprint_from)) / 16000", "< 0", "an ordinary start is told as a sprint"),
    (SPORT, "static float edge(float y) { float d = y - 255, x = -156", "static float edge(float y) { float d = y - 255, x = -176", "the light bars run under the dials"),
]


def one(entry):
    path, old, new, what = entry
    with tempfile.TemporaryDirectory(prefix="dash-mutate-") as t:
        for name in ("core", "pc", "tests", "tools"): shutil.copytree(os.path.join(HERE, name), os.path.join(t, name), ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("Makefile", "app.conf"): shutil.copy(os.path.join(HERE, name), t)
        p = os.path.join(t, path)
        with open(p, encoding="utf-8") as f: text = f.read()
        if text.count(old) != 1: return False, "NOT APPLIED (the source has changed, mend this entry): " + what
        with open(p, "w", encoding="utf-8") as f: f.write(text.replace(old, new))
        # an unused name is no fault that the tests are for: the compiler may not refuse the break for that alone
        made = subprocess.run(["make", "pc", "PC_EXTRA=-Wno-unused"], cwd=t, capture_output=True, text=True)
        if made.returncode: return True, "NOTICED by the compiler: " + what
        for parts in (PARTS[path].split(), []):
            try: r = subprocess.run([sys.executable, "tests/test_core.py", *parts], cwd=t, capture_output=True, text=True, timeout=240)
            except subprocess.TimeoutExpired: return True, "NOTICED (the tests do not end): " + what
            n = sum(ln.startswith("FAIL") for ln in r.stdout.splitlines())
            if n or r.returncode: return True, "NOTICED (%s): %s" % ("%d checks fail" % n if n else "the tests end badly", what)
        return False, "MISSED: " + what


def main():
    jobs = int(os.environ.get("JOBS") or max(1, (os.cpu_count() or 3) * 2 // 3))
    missed = 0
    with ThreadPoolExecutor(jobs) as pool:
        for good, line in pool.map(one, BREAKS):
            print(line, flush=True)
            missed += not good
    print("\nall %d breaks were noticed" % len(BREAKS) if not missed else "\n%d of %d breaks were MISSED or could not be made" % (missed, len(BREAKS)))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
