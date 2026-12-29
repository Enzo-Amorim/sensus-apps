/* SPDX-License-Identifier: MIT */
#include "sound.h"
/* Part numbers in the message: from the Player's part to the part that owns the output. The controller answers the
 * Player, which is where the values are read back. Read in code, not seen in a car. */
enum { FROM = 0x2F, TO = 1, CALL = 0x24, CHANNEL = 1 };
enum { ASK_SOUND = 0x0C, SET_BAND = 0x1D, ASK_BANDS = 0x23, SET_BASS = 0x06, SET_SUB = 0x18, WHOLE = 0x80 };     /* WHOLE: what the Player puts before the level of a tone */
enum { GAP = 120, WAIT = 100, WAITS = 20, HOME = 3 };   /* ms between messages; looks for an answer: 2 s at the most */

int snd_bands(int type) { return type == 2 || type == 3 ? 5 : type == 1 || type == 4 ? 9 : 0; }
static int inside(int v) { return v >= SND_LOW && v <= SND_HIGH; }

/* the only place that makes a message */
static int say(const snd_env *e, snd_state *s, int what, int band, int level)
{
  u8 p[SND_PACKET] = { FROM, TO, CALL, 0, 0, 0, 0, 1, 0, 0, 0, CHANNEL, 0, 0 };
  u32 n = 12;
  if (what == SET_BAND) {
    if (band < 1 || band > s->bands || !inside(level)) return 0;
    p[12] = (u8)band; p[13] = (u8)(level & 0xFF); n = 14;
  } else if (what == SET_BASS || what == SET_SUB) {
    if (!inside(level)) return 0;
    p[12] = WHOLE; p[13] = (u8)(level & 0xFF); n = 14;
  } else if (what != ASK_BANDS && what != ASK_SOUND) return 0;
  p[8] = (u8)what;
  p[5] = (u8)(s->sent & 0xFF); p[6] = (u8)(s->sent >> 8 & 0xFF);
  if (!e->send(p, n)) return 0;
  s->sent++;
  e->pause(GAP);
  return 1;
}
static int good(const snd_seen *k)
{
  int i;
  for (i = 0; i < snd_bands(k->type); i++) if (!inside(k->level[i])) return 0;      /* what stands above the car's own bands says nothing */
  return snd_bands(k->type) != 0;
}
/* Asks, then looks until the values can be read; with want, until they are those. 0, or why not. */
static int fetch(const snd_env *e, snd_state *s, const int *want, int home)
{
  snd_seen k;
  int i, j, r, seen = 0, right = 0, sure = s->sure;
  /* values that were not there before prove that the answer is new; the same as before may be an old answer */
  for (j = 0; want && j < s->bands; j++) if (want[j] != s->shown[j]) sure = 1;
  s->sure = 0;
  if (!say(e, s, ASK_BANDS, 0, 0)) return SND_E_SEND;
  if (home && e->stop()) return SND_STOPPED;   /* closing: put back and asked, so that the car's own menu is right; nobody looks */
  for (i = 0; i < WAITS; i++) {
    if (e->stop()) return SND_STOPPED;
    e->pause(WAIT);
    r = e->look(&k);
    if (r == SND_NO_PLAYER) return SND_E_PLAYER;
    if (r == SND_OTHER_BUILD) return SND_E_BUILD;
    right = 0;                                 /* the last look counts */
    if (r != SND_SEEN) continue;
    if (!snd_bands(k.type)) { seen = -1; continue; }
    if (s->bands && s->bands != snd_bands(k.type)) { if (snd_bands(k.type) < s->bands) s->bands = snd_bands(k.type); return SND_E_TYPE; }
    if (!good(&k)) continue;
    seen = 1;
    s->bands = snd_bands(k.type); s->preset = k.preset;
    for (j = 0; j < SND_BANDS; j++) s->level[j] = s->shown[j] = k.level[j];
    for (j = 0; want && j < s->bands && want[j] == k.level[j]; j++) { }
    right = !want || j == s->bands;
    if (right && sure) { s->sure = 1; return 0; }
  }
  if (right) return 0;                         /* not sure: what stands there after the whole wait */
  return seen > 0 ? SND_E_DIFFERENT : seen < 0 ? SND_E_TYPE : SND_E_SILENT;
}
/* moves the bands that differ, one after the other; on the way home (home = 1) also while the app is closing */
static int move(const snd_env *e, snd_state *s, const int *want, int home)
{
  int i, r = 0;
  for (i = 0; i < s->bands; i++) {
    if (want[i] == s->level[i]) continue;
    if (!home && e->stop()) return SND_STOPPED;
    if (!say(e, s, SET_BAND, i + 1, want[i])) { if (!home) return SND_E_SEND; r = SND_E_SEND; }
  }
  i = fetch(e, s, want, home);
  return r ? r : i;
}
int snd_boosted(int tone, int first, int step)
{
  static const int MORE[SND_STEPS][SND_TONES] = { { 0, 0 }, { 2, 3 }, { 4, 6 }, { 6, 9 } };
  int v;
  if (!inside(first)) return first;            /* no level at all: a car without a subwoofer may show anything */
  v = first + MORE[step][tone];
  if (v > SND_TOP) v = SND_TOP;
  return v > first ? v : first;
}
/* As fetch(), for bass and subwoofer. A subwoofer outside the range is one the car does not have: it is left alone. The
 * answer carries no mark of its own, so without a value that proves it new the whole wait is waited. */
static int fetch_tone(const snd_env *e, snd_state *s, const int *want, int home)
{
  snd_seen k;
  int i, j, r, seen = 0, right = 0, sure = s->tone_sure;
  for (j = 0; want && j < SND_TONES; j++) if (want[j] != s->tone[j]) sure = 1;
  s->tone_sure = 0;
  if (!say(e, s, ASK_SOUND, 0, 0)) return SND_E_SEND;
  if (home && e->stop()) return SND_STOPPED;
  for (i = 0; i < WAITS; i++) {
    if (e->stop()) return SND_STOPPED;
    e->pause(WAIT);
    r = e->look(&k);
    if (r == SND_NO_PLAYER) return SND_E_PLAYER;
    if (r == SND_OTHER_BUILD) return SND_E_BUILD;
    right = 0;
    if (r != SND_SEEN || !inside(k.tone[SND_BASS])) continue;
    seen = 1;
    for (j = 0; j < SND_TONES; j++) s->tone[j] = k.tone[j];
    for (j = 0; want && j < SND_TONES && want[j] == k.tone[j]; j++) { }
    right = !want || j == SND_TONES;
    if (right && sure) { s->tone_sure = 1; break; }
  }
  if (right) { s->tone_read = 1; return 0; }
  return seen ? SND_E_DIFFERENT : SND_E_SILENT;
}
/* `from`: what the car is taken to have, or 0. Says those that differ, or all, then asks. */
static int move_tone(const snd_env *e, snd_state *s, const int *from, const int *want, int home)
{
  static const int SAY[SND_TONES] = { SET_BASS, SET_SUB };
  int j, r = 0, had[SND_TONES];
  for (j = 0; j < SND_TONES; j++) had[j] = from ? from[j] : 0;        /* from may be s->tone, which the asking changes */
  for (j = 0; j < SND_TONES; j++) {
    if ((from && want[j] == had[j]) || !inside(want[j])) continue;
    if (!home && e->stop()) return SND_STOPPED;
    if (!say(e, s, SAY[j], 0, want[j])) { if (!home) return SND_E_SEND; r = SND_E_SEND; }
  }
  j = fetch_tone(e, s, want, home);
  return r ? r : j;
}
/* Brings bass and subwoofer to where they must be, whatever was lost before: all is said, and an answer that may be an
 * old one is believed only when it comes a second time. 0 if it is so. */
static int settle(const snd_env *e, snd_state *s, const int *want, int home)
{
  int i, r = SND_E_SILENT, seen = 0;
  for (i = 0; i < HOME; i++) {
    r = move_tone(e, s, 0, want, home);
    if (r == SND_STOPPED || (r == 0 && (s->tone_sure || seen++))) return r;
  }
  return r;
}
static int boost(const snd_env *e, const int *wish, snd_state *s)
{
  int first[SND_TONES], before[SND_TONES], want[SND_TONES], meant[SND_TONES], j, r, back, was = s->boost, step = wish ? wish[0] : -1;
  if (step < 0 || step >= SND_STEPS) return SND_E_WISH;
  if (step == 0 && !s->has_tone) return SND_DONE;        /* it was never on */
  if ((r = fetch(e, s, 0, 0)) != 0) return r;            /* the Player's values count only once it has an answer about the bands */
  if (!was) s->tone_sure = 0;                            /* what is kept as "without the boost" is waited for in full */
  if ((r = fetch_tone(e, s, 0, 0)) != 0) return r;
  for (j = 0; j < SND_TONES; j++) {
    before[j] = s->tone[j];
    first[j] = s->has_tone && was ? s->tone_first[j] : s->tone[j];
    want[j] = snd_boosted(j, first[j], step);
    if (s->deaf >> j & 1) want[j] = first[j];
    if (!inside(before[j]) || !inside(first[j])) want[j] = before[j];     /* this car has no such thing */
    meant[j] = want[j];
  }
  if (!e->keep_tone(first, step)) return SND_E_KEEP;     /* before anything moves: also what the step is, so that a lost end is seen */
  for (j = 0; j < SND_TONES; j++) s->tone_first[j] = first[j];
  s->has_tone = 1;
  if (step == 0) {                       /* there is no going back from here, only on */
    if ((r = settle(e, s, want, 0)) == SND_STOPPED) settle(e, s, want, 1);
    if (r == 0) s->boost = 0; else e->keep_tone(first, was);        /* not seen to arrive: "off" stays open */
    return r ? r : SND_DONE;
  }
  s->boost = step;
  r = move_tone(e, s, before, want, 0);
  if (r == SND_E_DIFFERENT) r = move_tone(e, s, s->tone, want, 0);              /* a lost message: once more */
  if (r == SND_E_DIFFERENT) {                    /* one of the two does nothing in this car: keep the other */
    int took = 0, not = 0;
    for (j = 0; j < SND_TONES; j++) if (want[j] != before[j]) { if (s->tone[j] == want[j]) took |= 1 << j; else not |= 1 << j; }
    if (took && not) {
      for (j = 0; j < SND_TONES; j++) if (not >> j & 1) meant[j] = before[j];
      r = move_tone(e, s, want, meant, 0);               /* said again although the car shows it: it may only be late */
      if (r == 0) { s->deaf |= not; e->log("one of bass and subwoofer does nothing in this car"); }
    }
  }
  if (r == 0) return SND_DONE;
  /* Back to what it was. If nobody saw it arrive (the app is closing, or it failed), the file keeps the step: then
   * "off" stays open, and the values without the boost stay known. */
  back = settle(e, s, before, 1);
  if (back == 0) { s->boost = was; e->keep_tone(first, was); }
  return r;
}
static int run(const snd_env *e, enum snd_job job, const int *wish, snd_state *s)
{
  int before[SND_BANDS], want[SND_BANDS], i, r, back;
  snd_seen k;
  r = e->look(&k);                             /* the version is checked before the first message */
  if (r == SND_NO_PLAYER) return SND_E_PLAYER;
  if (r == SND_OTHER_BUILD) return SND_E_BUILD;
  if (job == SND_BOOST) return boost(e, wish, s);
  if (job == SND_TONE) { s->tone_sure = 0; return (r = fetch(e, s, 0, 0)) != 0 || (r = fetch_tone(e, s, 0, 0)) != 0 ? r : SND_DONE; }
  if (job == SND_READ && !say(e, s, ASK_SOUND, 0, 0)) return SND_E_SEND;
  if ((r = fetch(e, s, 0, 0)) != 0) return r;
  if (job == SND_READ) return SND_DONE;
  if (s->preset != 0 && s->preset != SND_NO_PRESET) return SND_E_CUSTOM;
  for (i = 0; i < SND_BANDS; i++) before[i] = want[i] = s->level[i];
  if (job == SND_TRY) want[0] = before[0] < SND_HIGH ? before[0] + 1 : before[0] - 1;
  else for (i = 0; i < s->bands; i++) { if (!wish || !inside(wish[i])) return SND_E_WISH; want[i] = wish[i]; }
  if (!s->has_first) {
    if (!e->keep(before, s->bands)) return SND_E_KEEP;
    for (i = 0; i < SND_BANDS; i++) s->first[i] = before[i];
    s->has_first = 1;
  }
  r = move(e, s, want, 0);
  if (job == SND_SET && r == 0) return SND_DONE;
  /* the try, or something went wrong on the way: back to what it was. Which bands moved is not known then, so
   * every band is said again that was meant to move. */
  for (i = 0; i < s->bands; i++) if (want[i] != before[i]) s->level[i] = want[i];
  if (r) s->sure = 0;                          /* the old values may stand in the Player still: they prove nothing */
  for (i = 0, back = 1; i < HOME && back && back != SND_STOPPED; i++) {
    int j;
    for (j = 0; back == SND_E_SEND && j < s->bands; j++) if (want[j] != before[j]) s->level[j] = want[j];
    back = move(e, s, before, 1);
  }
  if (r) return r;
  if (back) return back;
  s->moved = 1;
  return SND_DONE;
}
int snd_run(const snd_env *e, enum snd_job job, const int *wish, snd_state *s)
{
  s->end = SND_OPEN;
  s->end = run(e, job, wish, s);
  e->log(s->end == SND_DONE ? "done" : "ended early");
  return s->end;
}
