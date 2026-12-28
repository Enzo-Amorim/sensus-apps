/* SPDX-License-Identifier: MIT
 * See ask.h. The form of the messages is that of the open standards ISO 13400-2 (the envelope) and ISO 14229 (the
 * question inside). The addresses and the values are those the owner's own reader found in his own car, a 2020 S60 T8. */
#include "ask.h"

enum { TESTER = 0x0E80, ENGINE = 0x1630, HEAD = 8, ROOM = 256 };
enum { M_REFUSED = 0x0000, M_LET_IN = 0x0005, M_LET_IN_ANSWER = 0x0006, M_ALIVE = 0x0007, M_ALIVE_ANSWER = 0x0008,
       M_QUESTION = 0x8001, M_TAKEN = 0x8002, M_NOT_TAKEN = 0x8003, M_WHO_ANSWER = 0x0004, M_LINES_ANSWER = 0x4002 };
enum { LOOK_MS = 3000, LOOK_MOST = 16, LOOK_AGAIN_MS = 2000, BUSY_MS = 10000, AGAIN_MS = 10000, TRIES = 2 };
enum { FREE = 0x00, BUSY = 0x12 };                   /* the "further action" byte, as this car uses it */
enum { WAIT_MS = 2000, PENDING_MS = 5000, MOST_MS = 20000, PACE_MS = 5000, REST_MS = 50 };

/* The two questions by datagram, as they go: who are you (any version), how many lines are open. */
static const u8 WHO[8] = { 0xFF, 0x00, 0x00, 0x01, 0, 0, 0, 0 };
static const u8 LINES[8] = { 0x02, 0xFD, 0x40, 0x01, 0, 0, 0, 0 };
/* What a look found; -1 where nothing was said. */
typedef struct { int further, open, allowed; } gate;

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

/* ---- the look before and between: two questions by datagram, no session ---- */
/* One datagram of the answers. It is taken whole or not at all, and only the three numbers are kept of it. */
static void heard(const u8 *p, u32 n, gate *g)
{
  u32 kind, size;
  if (n < HEAD || p[1] != (u8)~p[0] || p[4] || p[5]) return;
  kind = (u32)p[2] << 8 | p[3];
  size = (u32)p[6] << 8 | p[7];
  if (size != n - HEAD) return;
  if (kind == M_WHO_ANSWER && (size == 32 || size == 33)) g->further = p[HEAD + 31];
  if (kind == M_LINES_ANSWER && (size == 3 || size == 7)) { g->allowed = p[HEAD + 1]; g->open = p[HEAD + 2]; }
}
static void wipe(void) { volatile u8 *p = a.in; u32 i; for (i = 0; i < ROOM; i++) p[i] = 0; }   /* the chassis number was in there */
static gate look(void)
{
  gate g = { -1, -1, -1 };
  int sent = a.env->udp_send(WHO, sizeof WHO), many = 0;
  sent |= a.env->udp_send(LINES, sizeof LINES);
  if (sent) {
    u32 from = a.env->ticks(), went;
    while ((g.further < 0 || g.allowed < 0) && many < LOOK_MOST && (went = since(from)) < LOOK_MS && !a.env->stop()) {
      int got = a.env->udp_recv(a.in, ROOM, LOOK_MS - went < 100 ? LOOK_MS - went : 100);
      if (got < 0 || got > ROOM) break;
      if (!got) continue;
      many++;
      heard(a.in, (u32)got, &g);
      wipe();
    }
  }
  wipe();
  a.env->udp_close();
  return g;
}
static int full(gate g) { return g.allowed > 0 && g.open >= g.allowed; }
static int same(gate x, gate y) { return x.further == y.further && x.open == y.open && x.allowed == y.allowed; }
static void tell(const char *when, gate g)
{
  char t[120];
  u32 at = put(t, put(t, put(t, 0, "gateway "), when), ": ");
  if (g.further < 0 && g.allowed < 0) at = put(t, at, "no answer");
  else {
    if (g.further < 0) at = put(t, at, "no word on busy");
    else at = put(t, put_hex(t, put(t, at, g.further == FREE ? "free (0x" : g.further == BUSY ? "busy (0x" : "says (0x"), (u32)g.further, 2), ")");
    if (g.allowed < 0) at = put(t, at, ", no word on its lines");
    else at = put_int(t, put(t, put_int(t, put(t, at, ", lines open "), g.open), " of "), g.allowed);
  }
  a.env->log(t);
}
/* 0: asked to stop, and the conversation is over */
static int stay(u32 ms)
{
  u32 from = a.env->ticks(), went;
  while ((went = since(from)) < ms) {
    if (a.env->stop()) return over(ASK_STOPPED, 0);
    a.env->pause(ms - went < 100 ? ms - went : 100);
  }
  return a.env->stop() ? over(ASK_STOPPED, 0) : 1;
}
/* Looks, and while the module says it is busy looks again for ten seconds at the most. 1: go and connect.
 * Who holds the line is not known. One "free" in the middle of a wait can be the moment between a line being closed
 * and opened again: the line is not fought for. Only two answers in a row that say free end a wait; a look that nobody
 * answers says nothing. */
static int room(void)
{
  gate g = look(), said = g;
  u32 from = a.env->ticks();
  int spare = 0;
  tell("before", g);
  if (g.further == BUSY) {
    a.s->wait = ASK_WAIT_BUSY;
    for (;;) {
      if (since(from) + LOOK_AGAIN_MS >= BUSY_MS) return over(ASK_BUSY, 0);
      if (!stay(LOOK_AGAIN_MS)) return 0;
      g = look();
      if (!same(g, said) && g.further >= 0) { tell("while waiting", g); said = g; }
      spare = g.further >= 0 && g.further != BUSY ? spare + 1 : 0;
      if (spare == 2) break;
    }
    say("waited for the line, ms: ", (int)since(from));
    a.s->wait = ASK_GOING;
  }
  return a.env->stop() ? over(ASK_STOPPED, 0) : 1;
}
/* One connection. 1: it was closed before the module answered. */
static int visit(void)
{
  u32 from;
  int e;
  a.have = 0; a.began = a.env->ticks();
  a.s->step = ASK_DOOR;
  if ((e = a.env->open()) != 0) { say("no connection: ", e); over(ASK_NO_DOOR, e); return 0; }
  a.env->log("connected");
  from = a.env->ticks();
  talk();
  e = a.s->step == ASK_LET_IN && a.s->end == ASK_CLOSED;
  if (e) {
    char t[120];
    int why = a.env->why();
    u32 at = put(t, put_int(t, put(t, 0, "closed before an answer, after ms: "), (int)since(from)), why ? ", reset, error " : ", closed by the other side");
    if (why) put_int(t, at, why);
    a.env->log(t);
  }
  a.env->close();                                              /* on every way out: a tester that leaves without a word can keep the door shut for minutes */
  return e;
}
/* The whole of one tap. */
static void tap(void)
{
  gate g;
  int i, busy = 0, spare = 0;
  if (!room()) return;
  for (i = 0; i < TRIES; i++) {
    if (!visit()) return;
    g = look();
    tell("right after it was closed", g);
    if (g.further == BUSY) busy = 1;                           /* its count of lines may still hold ours: not counted here */
    if (g.further == FREE) spare = 1;
    if (i + 1 == TRIES) break;
    a.s->wait = ASK_WAIT_AGAIN;
    a.s->end = ASK_OPEN; a.s->code = 0;
    if (!stay(AGAIN_MS)) return;
    g = look();
    tell("10 s later", g);
    if (g.further == BUSY || full(g)) busy = 1;
    if (g.further == FREE) spare = 1;
    if (a.env->stop()) { over(ASK_STOPPED, 0); return; }
    a.s->wait = ASK_GOING;
  }
  if (busy || spare) a.s->end = busy ? ASK_BUSY : ASK_NOT_WANTED;       /* neither: it stays "closed" */
}

void ask_run(const ask_env *env, ask_state *s)
{
  static const ask_state none;
  *s = none;
  a.env = env; a.s = s; a.have = 0; a.began = env->ticks();
  s->step = ASK_DOOR;
  tap();
  s->wait = ASK_GOING;
  say("over. how far it came: ", s->step); say("how it ended: ", s->end); say("reason: ", s->code);
  if (s->answers) { say("answers in the last part: ", (int)s->answers); say("in ms: ", (int)s->pace_ms); say("the slowest, ms: ", (int)s->longest_ms); }
}
