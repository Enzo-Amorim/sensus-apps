/* SPDX-License-Identifier: MIT
 * Sound - between the screen and core/sound.h: one tap is one run of snd_run on a thread of its own, the wish and the
 * saved places are kept here, and the screen is told what came of it. Nothing is sent before the person taps.
 *
 * The app's own file, data\sound.txt, holds the values from before this app changed anything. They are written once,
 * before the first change, and carried over every time the file is written anew. */
#include "host.h"
#include "unit.h"
#include "glue.h"

enum { CMD_READ = 1, CMD_TRY, CMD_SET, CMD_BACK, CMD_WISH, CMD_KEEP, CMD_USE, CMD_TONE, CMD_BOOST };
enum { STATE = 1024, FILE_MOST = 1024, PLACES = 3, ALL = (1 << SND_BANDS) - 1, END_WAITS = 240, END_STEP = 25 /* 6 s */ };
typedef struct { int n, level[SND_BANDS]; } row;         /* n: how many bands it has; 0, it is empty */

static snd_state state;                                  /* one for the program's life, never copied or cleared: the core remembers in it what it is sure of. Written by the second thread */
static volatile int busy, stop, build, seen;             /* seen: the values of the car were read once since the start */
static int job, running, all_back;                       /* all_back: this job is "put my old sound back" */

static row begin, own[PLACES];                           /* what the file holds, with state.bands and state.moved */
static int ready, saved_bands, saved_moved;              /* ready: the file was read, or there is none. Until then it is never written */
static int tone[1 + SND_TONES], tone_n;                  /* also in the file: the boost's step, then bass and subwoofer without it */
static wchar_t file_path[320], new_path[320];

static int wish[SND_BANDS], sending[SND_BANDS];          /* the present wish; the copy the second thread works with */
static unsigned have, mine;                              /* bit per band: the wish has a level; the person chose it since the last start */

static int inside(int v) { return v >= SND_LOW && v <= SND_HIGH; }

/* ---- text ---- */
static unsigned put(char *t, unsigned at, const char *s) { while (*s && at < STATE - 1) t[at++] = *s++; t[at] = 0; return at; }
static unsigned put_number(char *t, unsigned at, int v)
{
  char d[12], o[13];
  int n = 0, k = 0;
  unsigned u = v < 0 ? 0u - (unsigned)v : (unsigned)v;
  do d[n++] = (char)('0' + u % 10); while (u /= 10);
  if (v < 0) o[k++] = '-';
  while (n) o[k++] = d[--n];
  o[k] = 0;
  return put(t, at, o);
}
static unsigned put_row(char *t, unsigned at, const int *v, int n, const char *between)
{
  int i;
  for (i = 0; i < n; i++) at = put_number(t, i ? put(t, at, between) : at, v[i]);
  return at;
}
static void log_text(const wchar_t *what, const char *s)
{
  wchar_t w[200];
  unsigned i = 0;
  for (; s[i] && i < 199; i++) w[i] = (unsigned char)s[i] < 128 ? (wchar_t)s[i] : L'?';
  w[i] = 0;
  ihu_log(L"%s %s", what, w);
}

/* ---- the file ---- */
static int is_there(const wchar_t *path) { return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES; }
/* the bytes read, or -1 */
static int read_file(const wchar_t *path, char *t, DWORD most)
{
  DWORD got = 0;
  int good;
  HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE || !h) return -1;
  good = ReadFile(h, t, most, &got, 0) != 0;
  CloseHandle(h);
  return good ? (int)got : -1;
}
/* The numbers of the line that begins with this name: how many, or -1 if there is no such line or one of its words is
 * no number of this kind. The text ends with a 0. */
static int line_of(const char *t, const char *name, int low, int high, int *v, int most)
{
  while (*t) {
    const char *s = t, *n = name;
    int count = 0;
    while (*t && *t != '\n') t++;
    if (*t) t++;
    while (*n && *s == *n) { s++; n++; }
    if (*n || (*s != ' ' && *s != '\r' && *s != '\n' && *s)) continue;
    for (;;) {
      int minus, x = 0, digits = 0;
      while (*s == ' ') s++;
      if (*s == '\r' || *s == '\n' || !*s) return count;
      minus = *s == '-';
      for (s += minus; *s >= '0' && *s <= '9' && digits < 6; s++, digits++) x = x * 10 + *s - '0';
      if (minus) x = -x;
      if (!digits || (*s != ' ' && *s != '\r' && *s != '\n' && *s) || x < low || x > high || count == most) return -1;
      v[count++] = x;
    }
  }
  return -1;
}
static void row_of(const char *t, const char *name, int bands, row *r)
{
  int i;
  r->n = line_of(t, name, SND_LOW, SND_HIGH, r->level, SND_BANDS);
  if (r->n < 1 || r->n != bands) r->n = 0;
  for (i = r->n; i < SND_BANDS; i++) r->level[i] = 0;
}

static unsigned file_text(char *t)
{
  static const char *const NAMES[PLACES] = { "\nown0 ", "\nown1 ", "\nown2 " };
  unsigned at = put_number(t, put(t, 0, "v 1\nbands "), state.bands);
  int i;
  at = put_number(t, put(t, at, "\nmoved "), state.moved);
  if (tone_n) at = put_row(t, put(t, at, "\ntone "), tone, 1 + SND_TONES, " ");      /* the boost's step, then bass and subwoofer without it */
  at = put_row(t, put(t, at, "\nbegin "), begin.level, begin.n, " ");
  for (i = 0; i < PLACES; i++) at = put_row(t, put(t, at, NAMES[i]), own[i].level, own[i].n, " ");
  return put(t, at, "\n");
}
/* Written under a second name, read back, and only then put in the place of the old one. If the power goes in between,
 * the second name is what the next start finds. 1 if it is safe. Never called by two threads: see `busy`. */
static int save(void)
{
  static char t[STATE], back[STATE];
  static BOOL (*move)(const wchar_t *from, const wchar_t *to);
  unsigned n;
  DWORD done = 0;
  int good;
  HANDLE h, core;
  if (!ready) { ihu_log(L"[file] not written: the old one could not be read"); return 0; }
  if (!move && (core = LoadLibraryW(L"coredll.dll")) != 0) *(void **)&move = (void *)GetProcAddressW(core, L"MoveFileW");
  if (!move) return 0;
  n = file_text(t);
  h = CreateFileW(new_path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE || !h) { ihu_log(L"[file] cannot be made: error %u", GetLastError()); return 0; }
  good = WriteFile(h, t, n, &done, 0) && done == n && FlushFileBuffers(h);
  CloseHandle(h);
  if (!good || read_file(new_path, back, sizeof back) != (int)n || memcmp(t, back, n)) {
    ihu_log(L"[file] cannot be written: error %u", GetLastError());
    DeleteFileW(new_path);
    return 0;
  }
  if (is_there(file_path) && !DeleteFileW(file_path)) { ihu_log(L"[file] the old one stays: error %u", GetLastError()); return 0; }
  if (!move(new_path, file_path)) { ihu_log(L"[file] the new one keeps its second name: error %u", GetLastError()); return 0; }
  saved_bands = state.bands;
  saved_moved = state.moved;
  ihu_log(L"[file] saved");
  return 1;
}
/* Once at the start, and again now and then if the file is there and cannot be opened. */
static void load(void)
{
  static char t[FILE_MOST + 1];
  static int told;
  int v[1], n, i, bands;
  const wchar_t *from = is_there(file_path) ? file_path : is_there(new_path) ? new_path : 0;
  if (!from) { ready = 1; ihu_log(L"[file] none yet"); return; }
  n = read_file(from, t, FILE_MOST);
  if (n < 0) {
    if (!told) ihu_log(L"[file] is there and cannot be read: error %u", GetLastError());
    told = 1;
    return;
  }
  t[n] = 0;
  if (line_of(t, "v", 0, 99999, v, 1) == 1 && v[0] > 1) {              /* a later version of this app wrote it: hands off */
    if (!told) ihu_log(L"[file] is of a later version: %d", v[0]);
    told = 1;
    return;
  }
  bands = line_of(t, "bands", 0, SND_BANDS, v, 1) == 1 && (v[0] == 5 || v[0] == 9) ? v[0] : 0;
  if (state.bands && state.bands != bands) bands = 0;                  /* read late, and the car says something else */
  row_of(t, "begin", bands, &begin);
  if (from == new_path && line_of(t, "own2", SND_LOW, SND_HIGH, state.first, SND_BANDS) < 0) begin.n = 0;     /* its last line is missing: it was never finished */
  for (i = 0; i < PLACES; i++) row_of(t, i == 0 ? "own0" : i == 1 ? "own1" : "own2", bands, &own[i]);
  if (bands) state.bands = bands;
  saved_bands = bands;
  saved_moved = state.moved = bands && line_of(t, "moved", 0, 1, v, 1) == 1 && v[0];
  state.has_first = begin.n > 0;
  tone_n = line_of(t, "tone", -13, SND_HIGH, tone, 1 + SND_TONES) == 1 + SND_TONES && tone[0] >= 0 && tone[0] < SND_STEPS;
  state.has_tone = tone_n;
  state.boost = tone_n ? tone[0] : 0;
  for (i = 0; i < SND_TONES; i++) state.tone_first[i] = tone_n ? tone[1 + i] : 0;
  for (i = 0; i < SND_BANDS; i++) state.first[i] = begin.level[i];
  ready = 1;
  file_text(t);
  for (i = 0; t[i]; i++) if (t[i] == '\n') t[i] = '/';
  log_text(L"[file] read:", t);
}

/* ---- the second thread ---- */
static void env_pause(u32 ms) { Sleep(ms); }
static int env_stop(void) { return stop; }
static void env_log(const char *s) { log_text(L"[sound]", s); }
static int env_look(snd_seen *s)
{
  int r = player_look(s);
  if (r != SND_NO_PLAYER) build = r != SND_OTHER_BUILD;
  if (r == SND_SEEN && snd_bands(s->type)) seen = 1;
  return r;
}
static int env_keep(const int *level, int n)
{
  int i;
  for (i = 0; i < SND_BANDS; i++) begin.level[i] = i < n ? level[i] : 0;
  begin.n = n;
  if (save()) return 1;
  begin.n = 0;
  return 0;
}
static int env_keep_tone(const int *t, int step)
{
  int i, was[1 + SND_TONES], n = tone_n;
  for (i = 0; i <= SND_TONES; i++) was[i] = tone[i];
  tone[0] = step; tone_n = 1;
  for (i = 0; i < SND_TONES; i++) tone[1 + i] = t[i];
  if (save()) return 1;
  for (i = 0; i <= SND_TONES; i++) tone[i] = was[i];
  tone_n = n;
  return 0;
}
static DWORD work(void *none)
{
  static const snd_env env = { packet_send, env_look, env_pause, env_stop, env_keep, env_log, env_keep_tone };
  int off[1] = { 0 }, first_end = SND_DONE;
  (void)none;
  if (all_back && state.boost) first_end = snd_run(&env, SND_BOOST, off, &state);      /* the old sound is the one without the boost */
  snd_run(&env, (enum snd_job)job, sending, &state);
  if (state.end == SND_DONE) state.end = first_end;
  ihu_log(L"[glue] job %d ended: %d. Bands %d, messages so far %u", job, state.end, state.bands, state.sent);
  if (ready && state.bands && (state.bands != saved_bands || state.moved != saved_moved)) save();
  __atomic_store_n(&busy, 0, __ATOMIC_RELEASE);
  return 0;
}
static void begin_job(int what, int step, int all)
{
  HANDLE t;
  int i;
  for (i = 0; i < SND_BANDS; i++) sending[i] = wish[i];
  if (what == SND_BOOST) sending[0] = step;
  if (what == SND_SET) mine = 0;
  job = what;
  all_back = all;
  stop = 0;
  running = 1;
  __atomic_store_n(&busy, 1, __ATOMIC_RELEASE);
  t = CreateThread(0, 0x40000, work, 0, 0x10000 /* STACK_SIZE_PARAM_IS_A_RESERVATION */, 0);
  if (t) { CloseHandle(t); return; }
  ihu_log(L"[glue] no thread: error %u", GetLastError());
  state.end = SND_STOPPED;
  busy = 0;
}
/* The last run is over: bands the person has not chosen a level for since then wish for what the car has */
static int idle(void)
{
  int i;
  if (__atomic_load_n(&busy, __ATOMIC_ACQUIRE)) return 0;
  if (running && seen) {
    for (i = 0; i < SND_BANDS; i++) if (!(mine >> i & 1)) wish[i] = i < state.bands ? state.level[i] : 0;
    have = ALL;
  }
  running = 0;
  return 1;
}

/* ---- what the screen is told ---- */
static unsigned pair(char *t, unsigned at, const char *name, int v) { return put_number(t, put(t, put(t, put(t, at, ",\""), name), "\":"), v); }
static unsigned list(char *t, unsigned at, const int *v, int n) { return put(t, put_row(t, put(t, at, "["), v, n, ","), "]"); }
/* nine numbers, of which those above the car's own bands are 0: nobody knows what the Player holds there */
static unsigned nine(char *t, unsigned at, const int *v)
{
  int i, w[SND_BANDS];
  for (i = 0; i < SND_BANDS; i++) w[i] = i < state.bands ? v[i] : 0;
  return list(t, at, w, SND_BANDS);
}

const wchar_t *glue_state(unsigned *n)
{
  static char now[STATE];
  static wchar_t sent[STATE];
  unsigned at, i;
  int at_work = !idle();                                 /* asked first: once it is 0, nothing below changes any more */
  at = pair(now, put(now, 0, "{\"v\":1"), "ready", ready);
  at = pair(now, at, "busy", at_work); at = pair(now, at, "job", job); at = pair(now, at, "end", state.end);
  at = pair(now, at, "bands", state.bands); at = pair(now, at, "preset", state.preset); at = pair(now, at, "first", state.has_first); at = pair(now, at, "moved", state.moved);
  at = nine(now, put(now, at, ",\"level\":"), state.level);
  at = nine(now, put(now, at, ",\"begin\":"), state.first);
  at = pair(now, at, "boost", state.boost); at = pair(now, at, "toned", state.has_tone); at = pair(now, at, "toneread", state.tone_read); at = pair(now, at, "deaf", state.deaf);
  at = list(now, put(now, at, ",\"tone\":"), state.tone, SND_TONES);
  at = list(now, put(now, at, ",\"plain\":"), state.tone_first, SND_TONES);
  at = put(now, at, ",\"own\":[");
  for (i = 0; i < PLACES; i++) at = list(now, i ? put(now, at, ",") : at, own[i].level, own[i].n);
  at = put(now, pair(now, put(now, at, "]"), "build", build), "}");
  for (i = 0; i <= at && now[i] == (char)sent[i]; i++) { }
  if (i > at) return 0;
  for (i = 0; i <= at; i++) sent[i] = (wchar_t)now[i];
  *n = at;
  return sent;
}

/* ---- what host.cpp calls ---- */
void glue_start(const wchar_t *base)
{
  wsprintfW(file_path, L"%sdata\\sound.txt", base);
  wsprintfW(new_path, L"%sdata\\sound.new", base);
  load();
}
void glue_tick(void) { }
void glue_beat(int shown) { (void)shown; if (idle() && !ready) load(); }

static void start_set(const row *from)                   /* from: 0, the present wish */
{
  int i;
  /* the way back is open whenever the first values are known: after a try that failed it is needed most */
  if (!state.bands || (!state.moved && from != &begin)) { ihu_log(L"[glue] not before the one step was tried"); return; }
  if (from) {
    if (from->n != state.bands) { ihu_log(L"[glue] there is nothing to go to"); return; }
    for (i = 0; i < from->n; i++) wish[i] = from->level[i];
    have |= (1u << from->n) - 1;
  }
  for (i = 0; i < state.bands; i++) if (!(have >> i & 1)) { ihu_log(L"[glue] band %d has no level: the car's were not read yet", i + 1); return; }
  begin_job(SND_SET, 0, from == &begin);
}
void glue_command(int what, int value)
{
  int free = idle(), band = value >> 6, i;
  ihu_log(L"[glue] the screen asks: %d, %d", what, value);
  if (what == CMD_WISH) {
    if (value < 0 || band >= (state.bands ? state.bands : SND_BANDS) || !inside((value & 63) - 12)) return;
    wish[band] = (value & 63) - 12;
    have |= 1u << band;
    mine |= 1u << band;
    return;
  }
  if (!free) return;
  switch (what) {
    case CMD_READ: begin_job(SND_READ, 0, 0); break;
    case CMD_TRY:  begin_job(SND_TRY, 0, 0); break;
    case CMD_TONE: begin_job(SND_TONE, 0, 0); break;
    case CMD_BOOST:
      if (value < 0 || value >= SND_STEPS || (value && !state.moved)) { ihu_log(L"[glue] no such step, or not before the one step was tried"); return; }
      begin_job(SND_BOOST, value, 0);
      break;
    case CMD_SET:  start_set(0); break;
    case CMD_BACK: start_set(&begin); break;
    case CMD_KEEP:
      if (value < 0 || value >= PLACES || !state.bands) return;
      for (i = 0; i < state.bands; i++) if (!(have >> i & 1)) return;
      {
        row was = own[value];
        for (i = 0; i < SND_BANDS; i++) own[value].level[i] = i < state.bands ? wish[i] : 0;
        own[value].n = state.bands;
        if (!save()) own[value] = was;                   /* the screen shows what is kept, not what was asked */
      }
      break;
    case CMD_USE:
      if (value >= 0 && value < PLACES) start_set(&own[value]);
      break;
  }
}
/* The bands go back first. That is ten messages at the most (nine bands and one question), 120 ms apart: a second and a
 * half, and what the unit takes to accept each. The unit gives an app thirty seconds to end before it ends it by force
 * (read in its code, where a file of settings could make it another number; not seen in a car). */
void glue_end(void)
{
  int i;
  stop = 1;
  for (i = 0; i < END_WAITS && __atomic_load_n(&busy, __ATOMIC_ACQUIRE); i++) Sleep(END_STEP);
  if (__atomic_load_n(&busy, __ATOMIC_ACQUIRE)) ihu_log(L"[glue] closed in the middle: bands may not be back. The app's file has the first values");
  else ihu_log(L"[glue] nothing is left to do");
}
