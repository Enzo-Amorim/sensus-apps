/* SPDX-License-Identifier: MIT
 * Sound - core/sound.c against thousands of make-believe cars that chance has made: right answers, late ones, none,
 * values that no car has, a type that changes, a unit that refuses, a file that cannot be written, an app that is
 * closed at any moment. Built with the compiler's checks for memory and for undefined behaviour (make fuzz). After
 * every job it must hold that
 *   - every message is one of the three sentences, byte for byte, with its running number, and 14 bytes at the most,
 *   - a band is from 1 to the number of bands last shown, a level from -12 to 12, and none moves before the first
 *     values were written down,
 *   - nothing is sent when the first look says it is another build, or that nobody is there,
 *   - the job ends with a known end, after a bounded number of calls and of its own time,
 *   - SND_SET never says it is done while the car has something else, in a car that does nothing wrong,
 *   - the first values never change once they are written down.
 * Whether the car is back where it was is tests/test_core.py's to prove.
 *
 *     build/pc/fuzz ROUNDS [SEED] */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../core/sound.h"

enum { MOST_CALLS = 2000, MOST_MS = 16000, MOST_BOOST = 22000, JOBS = 6, QUEUE = 64 };

static unsigned long long seed;
static u32 rnd(void) { seed = seed * 6364136223846793005ULL + 1442695040888963407ULL; return (u32)(seed >> 33); }
static u32 below(u32 n) { return n ? rnd() % n : 0; }

static snd_state s;
static snd_seen car, memory, queue[QUEUE];
static u32 due[QUEUE], many, now_, calls, last_due, delay, lost, refused, noise, stop_after;
static int build, good, stopped, bands_shown, safe, sent_now, looks_now, first_look, kept_level[SND_BANDS], kept_n;
static const char *broke;
static void bad(const char *why) { if (!broke) broke = why; }
static void count(void)
{
  if (++calls > MOST_CALLS) { printf("a job does not come to its end\n"); exit(1); }
  if (stop_after && calls >= stop_after) stopped = 1;
}
static int number_of(int type) { return type == 2 || type == 3 ? 5 : type == 1 || type == 4 ? 9 : 0; }
static int wild(void) { u32 k = below(6); return k == 0 ? (int)0x80000000u : k == 1 ? 0x7FFFFFFF : k == 2 ? 13 : k == 3 ? -13 : k == 4 ? (int)(rnd() ^ rnd() << 16) : (int)below(256); }

static int e_send(const u8 *p, u32 n)
{
  static const u8 head[5] = { 0x2F, 0x01, 0x24, 0, 0 };
  u8 copy[SND_PACKET];
  int level;
  count();
  sent_now++;
  if (n != 12 && n != 14) { bad("a message of another length"); return 0; }
  memcpy(copy, p, n);                                         /* reads every byte: the address checker sees a short one */
  if (memcmp(copy, head, 5) || copy[5] != (s.sent & 255) || copy[6] != (s.sent >> 8 & 255) || copy[7] != 1 || copy[9] || copy[10] || copy[11] != 1) bad("a message with another head");
  if (looks_now == 0) bad("sent before the first look");
  if (first_look == SND_OTHER_BUILD || first_look == SND_NO_PLAYER) bad("sent to another build, or to nobody");
  if (copy[8] == 0x06 || copy[8] == 0x18) {
    level = copy[13] > 127 ? copy[13] - 256 : copy[13];
    if (n != 14 || copy[12] != 0x80 || level < -12 || level > 12) bad("a bass or subwoofer outside the range");
    if (below(1000) < refused) return 0;
    if (below(1000) >= lost) car.tone[copy[8] == 0x18] = level;
    return 1;
  }
  if (copy[8] == 0x1D) {
    if (n != 14) { bad("a band without its level"); return 0; }
    level = copy[13] > 127 ? copy[13] - 256 : copy[13];
    if (copy[12] < 1 || copy[12] > bands_shown) bad("a band above the number last shown");
    if (level < -12 || level > 12) bad("a level outside the range");
    if (!safe) bad("moved before the first values were safe");
    if (below(1000) < refused) return 0;
    if (below(1000) >= lost && copy[12] >= 1 && copy[12] <= SND_BANDS) { car.level[copy[12] - 1] = level; car.preset = SND_NO_PRESET; }
    return 1;
  }
  if (n != 12 || (copy[8] != 0x0C && copy[8] != 0x23)) bad("not one of the three sentences");
  if (below(1000) < refused) return 0;
  if (below(1000) >= lost && many < QUEUE) {
    snd_seen a = car;
    if (below(1000) < noise) { u32 k = below(12); if (k < SND_BANDS) a.level[k] = wild(); else if (k == 9) a.type = wild(); else a.preset = wild(); }
    last_due = now_ + below(delay) > last_due ? now_ + below(delay) : last_due;
    queue[many] = a; due[many++] = last_due;
  }
  return 1;
}
static int e_look(snd_seen *k)
{
  u32 i, left = 0;
  int r = build;
  count();
  looks_now++;
  for (i = 0; i < many; i++) if (due[i] <= now_) memory = queue[i]; else { queue[left] = queue[i]; due[left++] = due[i]; }
  many = left;
  if (r == SND_SEEN && below(1000) < noise) r = below(3) == 0 ? SND_NOT_YET : below(2) ? SND_OTHER_BUILD : SND_NO_PLAYER;
  if (looks_now == 1) first_look = r;
  if (r != SND_SEEN) { if (below(2)) memset(k, (int)rnd(), sizeof *k); return r; }
  *k = memory;
  if (number_of(k->type)) bands_shown = number_of(k->type);
  return r;
}
static void e_pause(u32 ms) { count(); if (!ms || ms > 500) bad("a strange pause"); now_ += ms; }
static int e_stop(void) { count(); return stopped; }
static int e_keep(const int *level, int n)
{
  int i;
  count();
  if (safe) bad("the first values are written a second time");
  if (n != 5 && n != 9) { bad("a strange number of first values"); return 0; }
  for (i = 0; i < n; i++) if (level[i] < -12 || level[i] > 12) bad("a first value outside the range");
  if (below(12) == 0) return 0;
  for (i = 0; i < n; i++) kept_level[i] = level[i];
  kept_n = n; safe = 1;
  return 1;
}
static int e_keep_tone(const int *tone, int step)
{
  count();
  if (step < 0 || step > 3) bad("a step that there is not");
  (void)tone;
  return below(12) != 0;
}
static void e_log(const char *line) { if (strlen(line) > 100) bad("a long line in the log"); }

int main(int argc, char **argv)
{
  static const snd_env env = { e_send, e_look, e_pause, e_stop, e_keep, e_log, e_keep_tone };
  static const char *const names[] = { "open", "done", "no player", "build", "silent", "type", "custom", "keep", "send", "different", "wish", "stopped" };
  u32 rounds = argc > 1 ? (u32)strtoul(argv[1], 0, 10) : 1000, r, j, i, ends[SND_STOPPED + 1] = { 0 };
  unsigned long long first = argc > 2 ? strtoull(argv[2], 0, 10) : 20261228;
  for (r = 0; r < rounds; r++) {
    seed = first + r * 7919ULL;
    for (i = 0; i < 4; i++) rnd();
    memset(&s, 0, sizeof s);
    many = now_ = last_due = 0; safe = stopped = bands_shown = kept_n = 0;
    build = below(20) ? SND_SEEN : below(2) ? SND_OTHER_BUILD : SND_NO_PLAYER;
    car.type = below(10) ? 1 + (int)below(4) : (int)below(256);
    car.preset = below(12) ? (below(3) ? 0 : SND_NO_PRESET) : (int)below(256);
    for (i = 0; i < SND_BANDS; i++) car.level[i] = (int)below(25) - 12;
    memory = car;
    if (below(4) == 0) memset(&memory, below(2) ? 0xFF : 0, sizeof memory);
    good = below(3) == 0;
    delay = good ? 200 : below(3) ? 1 + below(1900) : 1 + below(6000);
    lost = good || below(2) ? 0 : below(400);
    refused = good || below(3) ? 0 : below(300);
    noise = good || below(2) ? 0 : below(300);
    for (j = 0; j < JOBS; j++) {
      int wish[SND_BANDS], *w, end, was = s.has_first;
      enum snd_job job = (enum snd_job)(below(4) ? below(3) : 3 + below(2));
      u32 began = now_;
      w = below(30) ? wish : 0;
      for (i = 0; i < SND_TONES; i++) if (below(8) == 0) car.tone[i] = below(6) ? (int)below(25) - 12 : wild();
      for (i = 0; i < SND_BANDS; i++) wish[i] = below(40) ? (int)below(25) - 12 : wild();
      if (job == SND_BOOST && below(20)) wish[0] = (int)below(4);
      calls = 0; sent_now = looks_now = 0; first_look = SND_NOT_YET;
      stop_after = !good && below(6) == 0 ? 1 + below(150) : 0;
      if (!good && below(40) == 0) car.type = (int)below(6);
      end = snd_run(&env, job, w, &s);
      if (end != s.end || end <= SND_OPEN || end > SND_STOPPED) { bad("an end that there is not"); end = 0; }
      ends[end]++;
      if (now_ - began > (job == SND_BOOST ? MOST_BOOST : MOST_MS)) bad("a job took longer than it may");
      if (s.has_first != safe) bad("the first values are safe, or not, and it says otherwise");
      if (was && !s.has_first) bad("the first values are forgotten");
      for (i = 0; i < (u32)kept_n; i++) if (s.first[i] != kept_level[i]) bad("the first values have changed");
      if (s.bands != 0 && s.bands != 5 && s.bands != 9) bad("a number of bands that there is not");
      if (good && end == SND_DONE) for (i = 0; i < (u32)s.bands; i++) {
        if (s.level[i] != car.level[i]) bad("it tells other levels than the car has");
        if (job == SND_SET && car.level[i] != wish[i]) bad("done, and the car has something else");
      }
      if (stopped) { stopped = 0; s.sent = below(2) ? s.sent : 0xFFFFFFF0u; }
      now_ += below(3000);
      if (broke) { printf("round %u (seed %llu), job %u: %s\n", r, first + r * 7919ULL, j, broke); return 1; }
    }
  }
  printf("%u cars made by chance, %d jobs each (", rounds, JOBS);
  for (i = 1; i <= SND_STOPPED; i++) printf("%s%s %u", i > 1 ? ", " : "", names[i], ends[i]);
  printf("): nothing that must not happen happened\n");
  return 0;
}
