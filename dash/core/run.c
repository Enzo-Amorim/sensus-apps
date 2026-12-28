/* SPDX-License-Identifier: MIT
 * Dash - the rules around a run. See run.h. */
#include "run.h"

static struct {
  const run_env *env;
  int phase, locked, page, told_stall, mark_kept, well;
  u32 moved_at, asked_at;
  int frames_seen, step_seen;
  const char *why;                       /* why the last run ended, or why a start was refused; in words for the screen */
  out_ctl last;
  char state[640];
} g;

static const char *const PHASE[RUN_PHASES] = { "idle", "running", "ending", "done", "stopped", "failed", "stuck" };

static u32 put(char *t, u32 at, const char *s) { while (*s && at < sizeof g.state - 1) t[at++] = *s++; t[at] = 0; return at; }
static u32 put_u(char *t, u32 at, u32 v)
{
  char d[10];
  int n = 0;
  do d[n++] = (char)('0' + v % 10); while (v /= 10);
  while (n && at < sizeof g.state - 1) t[at++] = d[--n];
  t[at] = 0;
  return at;
}
static u32 pair(char *t, u32 at, const char *name, u32 v) { at = put(t, at, ",\""); at = put(t, at, name); at = put(t, at, "\":"); return put_u(t, at, v); }
static u32 word(char *t, u32 at, const char *name, const char *v)
{
  at = put(t, at, ",\""); at = put(t, at, name); at = put(t, at, "\":\"");
  for (; *v && at < sizeof g.state - 2; v++) if (*v != '"' && *v != '\\' && (unsigned char)*v >= 32 && (unsigned char)*v < 127) t[at++] = *v;
  t[at] = 0;
  return put(t, at, "\"");
}

static void say(const char *a, const char *b)
{
  char l[160];
  u32 n = 0;
  for (; *a && n < sizeof l - 1; a++) l[n++] = *a;
  for (; b && *b && n < sizeof l - 1; b++) l[n++] = *b;
  l[n] = 0;
  g.env->log(l);
}

void run_init(const run_env *env)
{
  g.env = env;
  g.phase = RUN_IDLE;
  g.told_stall = g.mark_kept = g.well = 0;
  g.page = RUN_PAGE_SPORT;
  g.why = "";
  g.locked = env->mark_there() == RUN_MARK_BEGUN;
  env->page(g.page);
  if (env->mark_there() == RUN_MARK_WELL) {
    say("the mark of a run that had gone well for a minute is on the unit: it was cut off. Not locked", 0);
    g.why = "Last time the drawing was cut off: the car was turned off, or the unit restarted.";
    env->mark_clear();
  }
  if (g.locked) say("the mark of a run is on the unit: the last run did not end as it should. Locked until the lock is cleared", 0);
}

static int under_way(void) { return g.phase == RUN_RUNNING || g.phase == RUN_ENDING || g.phase == RUN_STUCK; }

static void ask_stop(u32 ticks, const char *why)
{
  if (g.phase != RUN_RUNNING) return;
  say("asking the run to end: ", why);
  g.why = why;
  g.env->out_stop();
  g.phase = RUN_ENDING;
  g.asked_at = ticks;
}

void run_command(int what, int value, u32 ticks)
{
  if (!g.env) return;
  if (what == RUN_CMD_PAGE) {
    if (value < 0 || value >= RUN_PAGES) return;
    g.page = value;
    g.env->page(value);
  } else if (what == RUN_CMD_STOP) {
    ask_stop(ticks, "Stop was tapped");
  } else if (what == RUN_CMD_UNLOCK) {
    if (!g.locked || under_way()) return;
    if (g.env->mark_clear()) { g.locked = 0; g.why = ""; say("the lock was cleared by hand", 0); }
    else { g.why = "The lock could not be cleared."; say("the mark could not be deleted", 0); }
  } else if (what == RUN_CMD_START) {
    if (under_way()) return;
    if (g.locked) { g.why = "Locked: the last run did not end as it should."; return; }
    /* no run without the mark: it is what tells the next start if this one never ends */
    if (!g.env->mark_set(RUN_MARK_BEGUN)) { g.why = "The mark could not be written, so nothing was begun."; say("the mark could not be written: no run", 0); return; }
    g.moved_at = ticks;
    g.frames_seen = g.step_seen = 0;
    g.told_stall = g.mark_kept = g.well = 0;
    g.why = "";
    g.last = (out_ctl){ 0 };                             /* nothing of an earlier run is told with this one */
    g.last.released = 1;
    if (!g.env->out_start(0)) {
      g.env->mark_clear();
      g.phase = RUN_FAILED;
      g.why = "The drawing could not be begun.";
      say("the run could not be begun", 0);
      return;
    }
    g.phase = RUN_RUNNING;
    say("a run begins", 0);
  }
}

/* the run is over: what it left behind */
static void over(void)
{
  const out_ctl *s = &g.last;
  g.mark_kept = 1;
  if (!s->released) say("not everything was given back: the mark stays, and the next start will be locked", 0);
  else if (!g.env->mark_clear()) say("the mark could not be deleted: the next start will be locked", 0);
  else g.mark_kept = 0;
  if (s->result == OUT_DONE) g.phase = RUN_DONE;
  else if (s->result == OUT_STOPPED) g.phase = RUN_STOPPED;
  else g.phase = RUN_FAILED;
  say("the run is over: ", PHASE[g.phase]);
}

void run_beat(u32 ticks)
{
  if (!g.env || !under_way()) return;
  g.env->out_status(&g.last);
  if (!g.last.busy) { over(); return; }
  if (g.phase == RUN_STUCK) return;                      /* it may still end; nothing more can be done from here */
  if (g.last.frames != g.frames_seen || g.last.step != g.step_seen) { g.frames_seen = g.last.frames; g.step_seen = g.last.step; g.moved_at = ticks; }
  if (g.phase == RUN_RUNNING) {
    if (ticks - g.moved_at > RUN_STALL_MS) {
      if (!g.told_stall++) say("no frame for three seconds at step ", out_step_name(g.last.step));
      ask_stop(ticks, "no frame for three seconds");
    } else if (!g.well && g.last.step == OUT_DRAW && g.last.drawn_s >= RUN_WELL_S) {       /* a mark that is found after this is no reason to lock */
      g.well = 1;
      g.env->mark_set(RUN_MARK_WELL);
    }
  } else if (ticks - g.asked_at > RUN_GIVE_UP_MS) {      /* asked to end, and it does not */
    g.phase = RUN_STUCK;
    g.mark_kept = 1;
    if (g.well) g.env->mark_set(RUN_MARK_BEGUN);         /* this one is a reason */
    say("the run does not end, at step ", out_step_name(g.last.step));
  }
}

void run_end(void)
{
  if (g.env && (g.phase == RUN_RUNNING)) { say("the app is closed: asking the run to end", 0); g.why = "the app was closed"; g.env->out_stop(); g.phase = RUN_ENDING; }
}

int run_wants_data(void) { return under_way() && g.page != RUN_PAGE_FRAME; }

const char *run_state_json(void)
{
  char *t = g.state;
  const out_ctl *s = &g.last;
  int ran = g.phase != RUN_IDLE;
  u32 at = put(t, 0, "{\"version\":\"" RUN_VERSION "\"");
  at = word(t, at, "phase", PHASE[g.phase]);
  at = pair(t, at, "locked", (u32)g.locked);
  at = pair(t, at, "page", (u32)g.page);
  at = pair(t, at, "secs", ran ? (u32)s->drawn_s : 0);
  at = pair(t, at, "step", ran ? (u32)s->step : 0);
  at = word(t, at, "stepName", out_step_name(ran ? s->step : 0));
  at = pair(t, at, "frames", ran ? (u32)s->frames : 0);
  at = pair(t, at, "seen", ran ? (u32)s->seen : 0);
  at = pair(t, at, "others", ran ? (u32)s->others : 0);
  at = pair(t, at, "w", ran ? (u32)s->w : 0);
  at = pair(t, at, "h", ran ? (u32)s->h : 0);
  at = pair(t, at, "plain", ran ? (u32)s->plain : 0);
  at = pair(t, at, "error", ran ? s->error : 0);
  at = word(t, at, "failedAt", ran && s->failed_step ? out_step_name(s->failed_step) : "");
  at = pair(t, at, "released", ran && !under_way() ? (u32)s->released : 1);
  at = pair(t, at, "markKept", (u32)g.mark_kept);
  at = pair(t, at, "before", ran ? (u32)s->before : 0);
  at = pair(t, at, "after", ran ? (u32)s->after : 0);
  at = pair(t, at, "swapMs", ran ? s->slowest_swap : 0);
  at = pair(t, at, "paintMs", ran ? s->slowest_paint : 0);
  at = pair(t, at, "restored", ran && !under_way() ? (u32)s->restored : 0);
  at = pair(t, at, "unwiped", ran && !under_way() ? (u32)s->unwiped : 0);
  at = word(t, at, "why", g.why);
  put(t, at, "}");
  return t;
}
