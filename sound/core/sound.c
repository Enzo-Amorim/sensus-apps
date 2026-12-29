/* SPDX-License-Identifier: MIT */
#include "sound.h"
/* Part numbers in the message: from the Player's part to the part that owns the output. The controller answers the
 * Player, which is where the values are read back. Read in code, not seen in a car. */
enum { FROM = 0x2F, TO = 1, CALL = 0x24, CHANNEL = 1 };
enum { ASK_SOUND = 0x0C, SET_BAND = 0x1D, ASK_BANDS = 0x23 };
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
static int run(const snd_env *e, enum snd_job job, const int *wish, snd_state *s)
{
  int before[SND_BANDS], want[SND_BANDS], i, r, back;
  snd_seen k;
  r = e->look(&k);                             /* the version is checked before the first message */
  if (r == SND_NO_PLAYER) return SND_E_PLAYER;
  if (r == SND_OTHER_BUILD) return SND_E_BUILD;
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
