/* SPDX-License-Identifier: MIT
 * See ask.h. The form of the messages is that of the open standards ISO 13400-2 (the envelope) and ISO 14229 (the
 * question inside). The addresses and the values are those the owner's own reader found in his own car, a 2020 S60 T8. */
#include "ask.h"

enum { TESTER = 0x0E80, ENGINE = 0x1630, HEAD = 8, ROOM = 256 };
enum { M_REFUSED = 0x0000, M_LET_IN = 0x0005, M_LET_IN_ANSWER = 0x0006, M_ALIVE = 0x0007, M_ALIVE_ANSWER = 0x0008,
       M_QUESTION = 0x8001, M_TAKEN = 0x8002, M_NOT_TAKEN = 0x8003 };
enum { WAIT_MS = 2000, PENDING_MS = 5000, MOST_MS = 20000, PACE_MS = 5000, REST_MS = 50 };

/* Everything that can be asked. Speed is first: a car that drives is asked nothing more. */
static const struct { u16 id; u8 bytes; short times, by, plus; const char *name, *unit; } LIST[ASK_VALUES] = {
  { 0xF40D, 1, 10,   1,    0, "Speed", "km/h" },
  { 0xF40C, 2, 10,   4,    0, "Engine speed", "rpm" },
  { 0xF405, 1, 10,   1, -400, "Coolant", "\xC2\xB0""C" },
  { 0xF40B, 1, 10,   1,    0, "Manifold pressure", "kPa" },
  { 0xF45B, 1, 1000, 255,  0, "Hybrid battery", "%" },
  { 0xF442, 2, 1,    100,  0, "12 V supply", "V" },
};
const char *ask_name(int i) { return i >= 0 && i < ASK_VALUES ? LIST[i].name : ""; }
const char *ask_unit(int i) { return i >= 0 && i < ASK_VALUES ? LIST[i].unit : ""; }

static struct { const ask_env *env; ask_state *s; u32 began; u8 in[ROOM]; u32 have; } a;

/* ---- the log: what happened and the numbers of the list, nothing that tells one car from another ---- */
static u32 put(char *t, u32 at, const char *s) { while (*s && at < 110) t[at++] = *s++; t[at] = 0; return at; }
static u32 put_hex(char *t, u32 at, u32 v, int digits) { while (digits-- && at < 110) t[at++] = "0123456789ABCDEF"[v >> 4 * digits & 15]; t[at] = 0; return at; }
static u32 put_int(char *t, u32 at, int v)
{
  char d[12]; int n = 0; u32 u = v < 0 ? 0u - (u32)v : (u32)v;
  if (v < 0 && at < 110) t[at++] = '-';
  do d[n++] = (char)('0' + u % 10); while (u /= 10);
  while (n && at < 110) t[at++] = d[--n];
  t[at] = 0;
  return at;
}
static void say(const char *what, int v) { char t[120]; put_int(t, put(t, 0, what), v); a.env->log(t); }

static int over(int end, int code) { if (a.s->end == ASK_OPEN) { a.s->code = code; a.s->end = end; } return 0; }
static u32 since(u32 from) { return a.env->ticks() - from; }

/* ---- the envelope ---- */
static int post(u32 kind, const u8 *p, u32 n)
{
  u8 m[HEAD + 16];
  u32 i;
  if (n > 16) return 0;
  m[0] = 0x02; m[1] = 0xFD; m[2] = (u8)(kind >> 8); m[3] = (u8)kind; m[4] = m[5] = m[6] = 0; m[7] = (u8)n;
  for (i = 0; i < n; i++) m[HEAD + i] = p[i];
  return a.env->send(m, HEAD + n) ? 1 : over(ASK_CLOSED, 0);
}
/* The message that has come in whole: its kind, with its content at a.in + HEAD and its length in *n. -1: that is no message; -2: none yet. */
static int whole(u32 *n)
{
  u32 size;
  if (a.have < HEAD) return -2;
  size = (u32)a.in[6] << 8 | a.in[7];
  if (a.in[0] != (u8)~a.in[1] || a.in[4] || a.in[5]) { over(ASK_GARBLED, 0); return -1; }
  if (size > ROOM - HEAD) { over(ASK_GARBLED, (int)size); return -1; }
  if (a.have < HEAD + size) return -2;
  *n = size;
  return a.in[2] << 8 | a.in[3];
}
/* waits for the next message. -1: the conversation is over */
static int next(u32 from, u32 wait, u32 *n)
{
  for (;;) {
    u32 went = since(from);
    int got, kind = whole(n);
    if (kind != -2) return kind;
    if (a.env->stop()) { over(ASK_STOPPED, 0); return -1; }
    if (went >= wait || since(a.began) >= MOST_MS) { over(ASK_SILENT, 0); return -1; }
    got = a.env->recv(a.in + a.have, ROOM - a.have, wait - went < 100 ? wait - went : 100);
    if (got < 0 || (u32)got > ROOM - a.have) { over(ASK_CLOSED, 0); return -1; }
    a.have += (u32)got;
  }
}
static void drop(u32 n) { u32 i, k = HEAD + n; for (i = k; i < a.have; i++) a.in[i - k] = a.in[i]; a.have -= k; }
static int mine(const u8 *p) { return p[0] == TESTER >> 8 && p[1] == (TESTER & 255); }
static int alive(void) { static const u8 me[2] = { TESTER >> 8, TESTER & 255 }; return post(M_ALIVE_ANSWER, me, 2); }

/* ---- the three things it does ---- */
static int let_in(void)
{
  static const u8 me[7] = { TESTER >> 8, TESTER & 255, 0, 0, 0, 0, 0 };
  u32 from = a.env->ticks(), n;
  if (!post(M_LET_IN, me, 7)) return 0;
  for (;;) {
    int kind = next(from, WAIT_MS, &n), code = a.in[HEAD + 4];
    if (kind < 0) return 0;
    if (kind == M_REFUSED) return over(ASK_NOT_LET_IN, n ? a.in[HEAD] : 0);
    if (kind == M_LET_IN_ANSWER && n < 9) return over(ASK_GARBLED, (int)n);
    if (kind == M_LET_IN_ANSWER && mine(a.in + HEAD)) {
      say("the module's answer to this tester: ", code);
      drop(n);
      return code == 0x10 ? 1 : over(ASK_NOT_LET_IN, code);
    }
    drop(n);
    if (kind == M_ALIVE && !alive()) return 0;
  }
}
static int one(int i, u32 *took)
{
  const u8 q[7] = { TESTER >> 8, TESTER & 255, ENGINE >> 8, ENGINE & 255, 0x22, (u8)(LIST[i].id >> 8), (u8)LIST[i].id };
  u32 from = a.env->ticks(), asked = from, wait = WAIT_MS, n;
  if (a.env->stop()) return over(ASK_STOPPED, 0);
  if (!post(M_QUESTION, q, 7)) return 0;
  for (;;) {
    int kind = next(from, wait, &n);
    const u8 *p = a.in + HEAD;
    if (kind < 0) return 0;
    if (kind == M_REFUSED) return over(ASK_NOT_PASSED, n ? p[0] : 0);
    if (kind == M_NOT_TAKEN) return over(ASK_NOT_PASSED, n > 4 ? p[4] : 0);
    if (kind == M_QUESTION && n >= 7 && p[0] == ENGINE >> 8 && p[1] == (ENGINE & 255) && mine(p + 2)) {
      if (p[4] == 0x7F && p[5] == 0x22) {
        int why = p[6];
        drop(n);
        if (why == 0x78) { from = a.env->ticks(); wait = PENDING_MS; continue; }      /* "wait, it is coming" */
        a.s->value[i].has = 0;
        *took = since(asked);
        return over(ASK_REFUSED, why);
      }
      if (p[4] == 0x62 && p[5] == q[5] && p[6] == q[6]) {
        int raw;
        char t[120];
        if (n != 7u + LIST[i].bytes) return over(ASK_GARBLED, (int)n);
        raw = LIST[i].bytes == 2 ? p[7] << 8 | p[8] : p[7];
        drop(n);
        a.s->value[i].tenths = raw * LIST[i].times / LIST[i].by + LIST[i].plus;
        a.s->value[i].has = 1;
        *took = since(asked);
        if (a.s->step != ASK_PACE) { put_hex(t, put(t, put_int(t, put(t, put(t, 0, LIST[i].name), ": "), a.s->value[i].tenths), " tenths, raw 0x"), (u32)raw, 4); a.env->log(t); }
        return 1;
      }
    }
    drop(n);
    if (kind == M_ALIVE && !alive()) return 0;
  }
}
/* a pause between two questions, all of it, and what still comes meanwhile is let go */
static int rest(void)
{
  u32 from = a.env->ticks(), went, n;
  while ((went = since(from)) < REST_MS) {
    int kind, got = a.env->recv(a.in + a.have, ROOM - a.have, REST_MS - went);
    if (got < 0 || (u32)got > ROOM - a.have) return over(ASK_CLOSED, 0);
    a.have += (u32)got;
    while ((kind = whole(&n)) >= 0) { drop(n); if (kind == M_ALIVE && !alive()) return 0; }
    if (kind == -1) return 0;
  }
  return 1;
}
static int parked(void) { return a.s->value[0].tenths == 0 ? 1 : over(ASK_MOVES, 0); }

static void talk(void)
{
  u32 took, from, n = 0;
  int i, other = 0, why = 0;
  a.s->step = ASK_LET_IN;
  if (!let_in()) return;
  a.s->step = ASK_FIRST;
  if (!one(0, &took) || !parked()) return;
  a.s->step = ASK_ALL;
  for (i = 1; i < ASK_VALUES; i++) {
    if (one(i, &took)) { if (!other) other = i; continue; }
    if (a.s->end != ASK_REFUSED) return;
    why = a.s->code;
    say("this value is refused, reason ", a.s->code);          /* one value that this car does not have does not end it */
    a.s->end = ASK_OPEN; a.s->code = 0;
  }
  if (!other) { over(ASK_REFUSED, why); return; }              /* the speed alone is no dashboard */
  a.s->step = ASK_PACE;                                        /* how often could a dashboard be told? speed and rpm in turn, five seconds */
  for (from = a.env->ticks(), i = 0; since(from) < PACE_MS; i = i ? 0 : other) {
    if (!one(i, &took)) return;
    if (!i && !parked()) return;
    n++;
    a.s->answers = n; a.s->pace_ms = since(from);
    if (took > a.s->longest_ms) a.s->longest_ms = took;
    if (!rest()) return;
  }
  a.s->step = ASK_DONE;
  over(ASK_ANSWERED, 0);
}

void ask_run(const ask_env *env, ask_state *s)
{
  static const ask_state none;
  int e;
  *s = none;
  a.env = env; a.s = s; a.have = 0; a.began = env->ticks();
  s->step = ASK_DOOR;
  if ((e = env->open()) != 0) { say("no connection: ", e); over(ASK_NO_DOOR, e); return; }
  env->log("connected");
  talk();
  env->close();                                                /* on every way out: a tester that leaves without a word can keep the door shut for minutes */
  say("closed. how far it came: ", s->step); say("how it ended: ", s->end); say("reason: ", s->code);
  if (s->answers) { say("answers in the last part: ", (int)s->answers); say("in ms: ", (int)s->pace_ms); say("the slowest, ms: ", (int)s->longest_ms); }
}
