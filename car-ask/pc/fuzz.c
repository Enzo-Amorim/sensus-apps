/* SPDX-License-Identifier: MIT
 * Ask the Car - the conversation against thousands of make-believe modules that chance has made: right answers,
 * damaged ones and plain noise, late, cut up and glued together, on a clock that may wrap around. Built with the
 * compiler's checks for memory and for undefined behaviour (make fuzz). After every round it must hold that
 *   - the conversation came to an end, in at most MOST_MS of its own clock and a bounded number of calls,
 *   - at most two connections, close called exactly once for each open that went well, never otherwise, and nothing
 *     sent or heard without one,
 *   - by datagram only the two standard questions, never while connected, each look closed, and no connection while
 *     the gateway's last word was that it is busy,
 *   - every message sent is routing activation, the answer to an alive check, or "read one of the six values",
 *   - no question was sent before something had come in since the one before; where nothing is damaged, none before
 *     all that answered the one before had been taken (with a doubled or made-up answer the module can be a step
 *     ahead: a refusal does not say which value it refuses),
 *   - no line of the log is long or has anything but plain letters and numbers.
 *
 *     build/pc/fuzz ROUNDS [SEED] */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../core/ask.h"

enum { MOST_MS = 140000, MOST_CALLS = 200000, PIPE = 4096 };
static const u16 ids[ASK_VALUES] = { 0xF40D, 0xF40C, 0xF405, 0xF40B, 0xF45B, 0xF442 };
static const u8 sizes[ASK_VALUES] = { 1, 2, 1, 1, 1, 2 };

static unsigned long long seed;
static u32 rnd(void) { seed = seed * 6364136223846793005ULL + 1442695040888963407ULL; return (u32)(seed >> 33); }
static u32 below(u32 n) { return n ? rnd() % n : 0; }

static u8 pipe_[PIPE];
static u32 held, now_, began, calls, sends, damage, noise, delay, stop_after, close_after, send_fails, open_error;
static int opens, closes, stopped, heard, asked_one, clean, live, looking;
/* the gateway: what of its datagrams is still to come in this look, its last word on busy, and how it behaves */
static u32 grams, gate_busy, gate_mute;
static int said_busy;
static const char *broke;
static void stop(const char *why) { if (!broke) broke = why; }
static void count(void)
{
  if (++calls < MOST_CALLS) return;
  stop("the conversation did not come to an end");
  printf("seed of the round that hangs: %llu\n", seed);
  exit(1);
}

/* ---- what comes in ---- */
static void feed(const u8 *p, u32 n) { if (n <= PIPE - held) { memcpy(pipe_ + held, p, n); held += n; } }
static void message(u32 kind, const u8 *body, u32 n)
{
  u8 m[8 + 600];
  u32 len = 8 + n, i;
  if (n > 600) return;
  m[0] = 2; m[1] = 0xFD; m[2] = (u8)(kind >> 8); m[3] = (u8)kind; m[4] = m[5] = 0; m[6] = (u8)(n >> 8); m[7] = (u8)n;
  if (n) memcpy(m + 8, body, n);
  if (below(1000) < damage) {
    switch (below(8)) {
      case 0: m[below(len)] ^= (u8)(1 << below(8)); break;          /* one bit */
      case 1: m[below(len)] = (u8)rnd(); break;
      case 2: m[4 + below(4)] = (u8)rnd(); break;                   /* the length says something else */
      case 3: len = below(len); break;                              /* cut off */
      case 4: feed(m, len); break;                                  /* twice */
      case 5: for (i = below(30); i; i--) { u8 b = (u8)rnd(); feed(&b, 1); } break;
      case 6: if (len > 8) { len -= 1 + below(len - 8); m[7] = (u8)(len - 8); } break;       /* a shorter one, rightly told */
      default: { u32 more = 1 + below(300); memset(m + len, (int)rnd(), len + more <= sizeof m ? more : 0); if (len + more <= sizeof m) { len += more; m[6] = (u8)((len - 8) >> 8); m[7] = (u8)(len - 8); } }
    }
  }
  feed(m, len);
}
static void answer(const u8 *q)
{
  u8 b[16] = { 0x16, 0x30, 0x0E, 0x80 };
  u32 i, k = 0, n;
  while (k < ASK_VALUES - 1 && ids[k] != (q[13] << 8 | q[14])) k++;
  if (below(20) == 0) message(0x8002, b, 5);
  if (below(40) == 0) message(0x0007, 0, 0);
  if (below(30) == 0) { b[4] = 0x7F; b[5] = 0x22; b[6] = 0x78; message(0x8001, b, 7); }
  if (below(25) == 0) { b[4] = 0x7F; b[5] = 0x22; b[6] = below(3) ? 0x31 : (u8)rnd(); message(0x8001, b, 7); return; }
  if (below(300) == 0) { b[4] = (u8)rnd(); message(below(2) ? 0x8003 : 0x0000, b, below(6)); return; }
  b[4] = 0x62; b[5] = q[13]; b[6] = q[14];
  n = sizes[k];
  for (i = 0; i < n; i++) b[7 + i] = k == 0 ? (below(60) == 0 ? (u8)rnd() : 0) : (u8)rnd();
  message(0x8001, b, 7 + n);
}

/* ---- ask_env ---- */
static int e_open(void)
{
  if (live || looking) stop("opened while something was open");
  if (opens >= 2) stop("a third connection");
  if (!opens && said_busy) stop("connected while the gateway said busy");
  opens++; held = 0; asked_one = heard = 0;
  if (open_error) return (int)open_error;
  live = 1;
  return 0;
}
static int e_why(void) { return below(2) ? 0 : 10054; }
static int e_udp_send(const u8 *p, u32 n)
{
  static const u8 who[8] = { 0xFF, 0, 0, 1 }, lines[8] = { 2, 0xFD, 0x40, 1 };
  count();
  if (live) stop("a datagram while connected");
  if (n != 8 || (memcmp(p, who, 8) && memcmp(p, lines, 8))) stop("a datagram that may not be sent");
  if (!looking) { looking = 1; grams = below(100) < gate_mute ? 0 : 3; }
  return below(50) != 0;
}
static int e_udp_recv(u8 *p, u32 room, u32 ms)
{
  u8 m[64] = { 2, 0xFD };
  u32 n, k;
  count();
  if (!looking) stop("a datagram heard without a question");
  if (ms > 100) stop("asked to wait longer than a tenth of a second");
  if (below(200) == 0) return -1;
  if (!grams || below(3) == 0) { now_ += ms; return 0; }
  grams--; now_ += below(30);
  if (grams & 1) {                                              /* who are you */
    u8 b = below(100) < gate_busy ? 0x12 : below(20) ? 0 : (u8)rnd();
    m[3] = 4; m[7] = 33; m[39] = b; n = 41;
    for (k = 8; k < 39; k++) m[k] = (u8)rnd();
    said_busy = b == 0x12;
  } else { m[2] = 0x40; m[3] = 2; m[7] = 3; m[9] = (u8)below(3); m[10] = (u8)below(3); n = 11; }
  if (below(1000) < damage) { said_busy = 0; for (k = 1 + below(4); k; k--) m[below(n)] = (u8)rnd(); if (below(3) == 0) n = below(64); }
  if (n > room) return -1;
  memcpy(p, m, n);
  return (int)n;
}
static void e_udp_close(void) { if (live) stop("a look while connected"); looking = 0; }
static void e_pause(u32 ms) { count(); if (ms > 100) stop("a pause longer than a tenth of a second"); now_ += ms; }
static int e_send(const u8 *p, u32 n)
{
  static const u8 routing[15] = { 2, 0xFD, 0, 5, 0, 0, 0, 7, 0x0E, 0x80, 0, 0, 0, 0, 0 };
  static const u8 alive[10] = { 2, 0xFD, 0, 8, 0, 0, 0, 2, 0x0E, 0x80 };
  static const u8 question[13] = { 2, 0xFD, 0x80, 1, 0, 0, 0, 7, 0x0E, 0x80, 0x16, 0x30, 0x22 };
  count();
  if (!live) stop("sent without an open connection");
  sends++;
  if (stop_after && sends >= stop_after) stopped = 1;
  if (send_fails && sends >= send_fails) return 0;
  if (n == sizeof routing && !memcmp(p, routing, n)) {
    u8 b[9] = { 0x0E, 0x80, 0x16, 0x01, 0x10, 0, 0, 0, 0 };
    if (below(30) == 0) b[4] = (u8)rnd();
    if (below(30) == 0) message(0x0007, 0, 0);
    message(0x0006, b, 9);
  } else if (n == sizeof alive && !memcmp(p, alive, n)) {
  } else if (n == 15 && !memcmp(p, question, sizeof question)) {
    u32 k = 0;
    while (k < ASK_VALUES && ids[k] != (p[13] << 8 | p[14])) k++;
    if (k == ASK_VALUES) stop("a value that is not on the list was asked for");
    else {
      if (clean && asked_one && (!heard || held)) stop("a second question while the first is still out");
      asked_one = 1; heard = 0;
      answer(p);
    }
  } else stop("a message that may not be sent");
  return 1;
}
static int e_recv(u8 *p, u32 room, u32 ms)
{
  u32 n, i;
  count();
  if (!live) stop("heard without an open connection");
  if (!room) stop("asked to hear into no room");
  if (ms > 100) stop("asked to wait longer than a tenth of a second");
  if (close_after && sends >= close_after && below(3) == 0) return -1;
  if (noise && below(1000) < noise) { u8 b[64]; n = 1 + below(64); for (i = 0; i < n; i++) b[i] = (u8)rnd(); feed(b, n); }
  if (!held || below(100) < delay) { now_ += ms; return 0; }
  now_ += below(30);
  n = held < room ? held : room;
  if (below(3) == 0) n = 1 + below(n);
  memcpy(p, pipe_, n);
  memmove(pipe_, pipe_ + n, held - n);
  held -= n;
  heard = 1;
  return (int)n;
}
static void e_close(void) { if (!live) stop("closed what was not open"); live = 0; closes++; }
static u32 e_ticks(void) { count(); return now_; }
static void e_log(const char *line)
{
  size_t n = strlen(line);
  if (n >= 110) stop("a long line in the log");
  for (size_t i = 0; i < n; i++) if ((unsigned char)line[i] < 0x20 || (unsigned char)line[i] > 0x7E) stop("a line in the log that is not plain");
}
static int e_stop(void) { return stopped; }

int main(int argc, char **argv)
{
  static const ask_env env = { e_open, e_send, e_recv, e_close, e_ticks, e_log, e_stop,
                               e_why, e_udp_send, e_udp_recv, e_udp_close, e_pause };
  u32 rounds = argc > 1 ? (u32)strtoul(argv[1], 0, 10) : 1000, r, ends[ASK_NOT_WANTED + 1] = { 0 };
  unsigned long long first = argc > 2 ? strtoull(argv[2], 0, 10) : 20261227;
  for (r = 0; r < rounds; r++) {
    ask_state s;
    seed = first + r * 7919ULL;
    held = calls = sends = 0;
    opens = closes = stopped = heard = asked_one = live = looking = said_busy = 0;
    gate_busy = below(4) ? 0 : below(3) ? 60 : 100;
    gate_mute = below(4) ? 5 : 100;
    damage = below(2) ? below(15) : below(3) ? 0 : below(400);
    noise = below(6) ? 0 : 1 + below(below(2) ? 5 : 500);
    delay = below(4) ? below(10) : below(100);
    stop_after = below(10) ? 0 : 1 + below(60);
    close_after = below(10) ? 0 : 1 + below(60);
    send_fails = below(15) ? 0 : 1 + below(60);
    open_error = below(30) ? 0 : 10061;
    now_ = began = below(3) == 0 ? 0u - below(25000) : rnd();
    clean = !damage && !noise;
    if (!clean && below(50) == 0) { u8 b[PIPE]; u32 i, n = 1 + below(600); for (i = 0; i < n; i++) b[i] = (u8)rnd(); feed(b, n); }   /* noise before anything */
    ask_run(&env, &s);
    if (closes != (open_error ? 0 : opens) || live || looking) stop("close was not called exactly once for an open that went well");
    if (now_ - began > MOST_MS) stop("it took longer than it may");
    if (s.end <= ASK_OPEN || s.end > ASK_NOT_WANTED || s.step <= ASK_NOT || s.step > ASK_DONE) stop("an end or a step that there is not");
    else ends[s.end]++;
    if (broke) { printf("round %u (seed %llu): %s\n", r, first + r * 7919ULL, broke); return 1; }
  }
  printf("%u modules made by chance (answered %u, no door %u, silent %u, not let in %u, not passed %u, refused %u, closed %u, garbled %u, moves %u, stopped %u, busy %u, not wanted %u): nothing that must not happen happened\n",
         rounds, ends[1], ends[2], ends[3], ends[4], ends[5], ends[6], ends[7], ends[8], ends[9], ends[10], ends[11], ends[12]);
  return 0;
}
