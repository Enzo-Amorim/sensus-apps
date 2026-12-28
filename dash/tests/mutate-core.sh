#!/bin/sh
# SPDX-License-Identifier: MIT
# Breaks the run and its rules on purpose, one way at a time, in a scratch copy, and runs the tests on each: every
# line of the output must say that the break was NOTICED. A line that says MISSED is a hole in the tests.
#   sh tests/mutate-core.sh
# Each `run` names a file, a sed expression that breaks it, and what is broken then. Noticed means: checks of
# tests/test_core.py fail, or it ends badly, or the compiler refuses the file.
set -u
SRC=$(cd "$(dirname "$0")/.." && pwd)
T=${TMPDIR:-/tmp}/dash-mutate
missed=0; total=0
run() {
  total=$((total + 1))
  rm -rf "$T" && mkdir -p "$T" && cp -r "$SRC/core" "$SRC/pc" "$SRC/tests" "$SRC/tools" "$SRC/Makefile" "$T/"
  cd "$T" && sed -i "$2" "$1"
  if cmp -s "$1" "$SRC/$1"; then echo "NOT APPLIED (the source has changed, mend this line): $3"; missed=$((missed + 1)); return; fi
  if ! make pc >/dev/null 2>&1; then echo "NOTICED by the compiler: $3"; return; fi
  out=$(python3 tests/test_core.py 2>&1); code=$?
  n=$(printf '%s\n' "$out" | grep -c "^FAIL")
  if [ "$n" -gt 0 ] || [ "$code" -ne 0 ]; then
    echo "NOTICED ($n checks fail$([ "$code" -ne 0 ] && [ "$n" -eq 0 ] && echo ', the tests end badly')): $3"
  else echo "MISSED: $3"; missed=$((missed + 1)); fi
}
# ---- the run on the driver display
run core/out.c 's/  return i->w == OUT_W \&\& i->h == OUT_H \&\& i->shown \&\& i->back \&\& i->shown != i->back/  return i->w == OUT_W \&\& i->h == OUT_H \&\& i->shown \&\& i->back/' "a layer whose two buffers are one is taken"
run core/out.c 's/  return i->w == OUT_W \&\& i->h == OUT_H \&\& /  return /' "a layer of another size is taken"
run core/out.c 's/    if (ctl->stop) { good = 1; break; }  /    if (0) { good = 1; break; }  /' "a stop while watching still takes the display"
run core/out.c 's/    for (k = 0; k < OUT_WIPES; k++) { /    for (k = 0; k < 1; k++) { /' "only one of the two buffers is wiped"
run core/out.c 's/  if (is_current \&\& drew) {/  if (0) {/' "the picture is left on the display"
run core/out.c 's/    if (!g->current(u, d, 0, 0)) { egl_failed(\&r, "eglMakeCurrent to none"); gone = 0; }//' "the context stays current at the end"
run core/out.c 's/  if (s \&\& !g->drop_window(u, d, s)) { egl_failed(\&r, "eglDestroySurface"); gone = 0; }//' "the window surface is never given back"
run core/out.c 's/  if (c \&\& !g->drop_context(u, d, c)) { egl_failed(\&r, "eglDestroyContext"); gone = 0; }//' "the context is never given back"
run core/out.c 's/  if (s \&\& !g->drop_window(u, d, s)) { egl_failed(\&r, "eglDestroySurface"); gone = 0; }/  if (s \&\& !g->drop_window(u, d, s)) { egl_failed(\&r, "eglDestroySurface"); }/' "a surface that cannot be given back counts as given back"
run core/out.c 's/    if (tex) g->drop_texture(u, tex);//' "the texture is left behind"
run core/out.c 's/    if (fs) g->drop_shader(u, fs);//' "a shader is left behind"
run core/out.c 's/    if (t >= limit_ms) break;/    if (t >= limit_ms * 2) break;/' "a run goes on for twice its time"
run core/out.c 's/      if (!g->swap(u, d, s)) { egl_failed(\&r, "eglSwapBuffers while wiping"); good = 0; break; }/      g->swap(u, d, s);/' "a swap that fails while wiping is not noticed"
run core/out.c 's/    if (ctl->plain) { ctl->error = 0; ctl->failed_step = 0; g->gl_error(u); } /    if (ctl->plain) { good = 0; break; } /' "without a shader the run gives up instead of drawing plain frames"
run core/out.c 's/    if (k < OUT_WIPES) { ctl->unwiped = 1; /    if (0) { ctl->unwiped = 1; /' "a picture that could not be wiped is not told"
run core/out.c 's/  if (!r->ctl->failed_step) r->ctl->failed_step = r->ctl->step;/  r->ctl->failed_step = r->ctl->step;/' "the step that failed is overwritten by the steps of giving back"
run core/out.c 's/  ctl->released = gone;/  ctl->released = 1;/' "it always says that all was given back"
run core/out.c 's/  ctl->result = !good ? OUT_FAILED : ctl->stop ? OUT_STOPPED : OUT_DONE;/  ctl->result = ctl->stop ? OUT_STOPPED : OUT_DONE;/' "a failed run is called done"
# ---- the rules around it
run core/run.c 's/  g.locked = env->mark_there() ? 1 : 0;/  g.locked = 0;/' "the mark of a run that never ended is not looked for"
run core/run.c 's/    if (g.locked) { g.why = "Locked: the last run did not end as it should."; return; }//' "a locked app starts a run"
run core/run.c 's/    if (value == 1 \&\& !g.clean) { g.why = "The longer run is offered only after a test that ended cleanly."; return; }//' "the long run can be had at once"
run core/run.c 's/    if (!g.env->mark_set()) { g.why = "The mark could not be written, so no test was begun."; say("the mark could not be written: no run", 0); return; }/    g.env->mark_set();/' "a run begins though its mark could not be written"
run core/run.c 's/    g.limit = value ? RUN_LONG_MS : RUN_SHORT_MS;/    g.limit = RUN_LONG_MS;/' "the first test is two minutes"
run core/run.c 's/    if (!g.locked || under_way()) return;/    if (under_way()) return;/' "the lock button deletes the mark when nothing is locked"
run core/run.c 's/  if (!s->released) say("not everything was given back: the mark stays, and the next start will be locked", 0);/  if (0) say("", 0);/' "the mark is cleared though not all was given back"
run core/run.c 's/  if ((s->result == OUT_DONE || s->result == OUT_STOPPED) \&\& !g.mark_kept \&\& !g.was_stuck) g.clean = 1;/  g.clean = 1;/' "any end, a failed one too, offers the long run"
run core/run.c 's/    if (!shown) ask_stop(ticks, "the tile was closed");/    if (0) ask_stop(ticks, "");/' "a closed tile does not stop the run"
run core/run.c 's/    else if (ticks - g.started > g.limit + OUT_BEFORE_MS + RUN_OVER_MS) ask_stop(ticks, "it ran over its time");/    else if (0) ask_stop(ticks, "");/' "a run that goes over its time is left alone"
run core/run.c 's/    else if (ticks - g.moved_at > RUN_STALL_MS) {/    else if (0) {/' "a run that gives no frames is left alone"
run core/run.c 's/  } else if (ticks - g.asked_at > RUN_GIVE_UP_MS) { /  } else if (0) { /' "a run that does not end is waited for without end"
run core/run.c 's/    g.mark_kept = g.was_stuck = 1;/    g.mark_kept = 1;/' "a run that was given up and ends late still offers the long run"
run core/run.c 's/      g.env->mark_clear();\n      g.phase = RUN_FAILED;//; /    if (!g.env->out_start(g.limit)) {/,/say("the run could not be begun", 0);/ s/      g.env->mark_clear();//' "a run that could not be begun leaves its mark"
# ---- the painter's frame page
run core/dash.c 's/    float in = (float)k \* 20;/    float in = (float)k * 21;/' "the frames of the calibration page stand 21 pixels apart"
run core/dash.c 's/k \& 1 ? DASH_W - 16 : 6, k \& 2 ? DASH_H - 16 : 6, 10, 10, 0, CORNER\[k\]/k \& 1 ? DASH_W - 16 : 6, k \& 2 ? DASH_H - 16 : 6, 10, 10, 0, CORNER[3 - k]/' "the corner colours of the calibration page are swapped"
run core/dash.c 's/  cv_box(\&g.cv, 0, 0, DASH_W, DASH_H, 0, WHITE);/  cv_box(\&g.cv, 1, 1, DASH_W - 2, DASH_H - 2, 0, WHITE);/' "the outer line of the calibration page is not on the edge"
# ---- the sport pages
run core/sport.c 's/  if (!s.car.demo) return;/  return;/' "a made-up drive does not say DEMO"
run core/sport.c 's/  if (!s.car.demo) return;//' "the car's own numbers are called DEMO"
run core/sport.c 's/  float x = -v->side \* 100/  float x = v->side * 100/; s/, x = -v->side \* 100/, x = v->side * 100/' "the dot goes to the wrong side in a corner"
run core/sport.c 's/shift = (v->has \& CAR_RPM) \&\& v->rpm > SHIFT_RPM/shift = (v->has \& CAR_RPM) \&\& v->rpm > 5000/' "the shift strip comes too early"
run core/sport.c 's/  if ((v->has \& CAR_DOORS) \&\& v->doors) { /  if (0) { /' "an open door is not told"
run core/sport.c 's/  if (!went_on) {/  if (0) {/' "a sprint goes on over a gap"
run core/sport.c 's/now->speed >= goal) {/now->speed >= goal * 0.9f) {/' "the sprint ends at 90 km\/h"
run core/sport.c 's/  else seg(c, "---", CX, 222, 106, DEEP, NIGHT, CV_CENTRE);/  else seg(c, "412", CX, 222, 106, LIVE, NIGHT, CV_CENTRE);/' "a range that is not known is made up"
run core/dash.c 's/  if (!g.zone_told) {/  if (0) {/' "the compass gives UTC for the local time"
run core/sport.c 's/local ? "TIME" : "TIME UTC"/"TIME"/' "the status page gives UTC for the local time"
run core/dash.c 's/  if (g.demo || g.page == DASH_PAGE_SHOW) {/  if (g.demo) {/' "the show has no drive"
echo
if [ "$missed" -eq 0 ]; then echo "all $total breaks were noticed"; else echo "$missed of $total breaks were MISSED or could not be made"; exit 1; fi
