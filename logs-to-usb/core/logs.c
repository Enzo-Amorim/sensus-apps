/* SPDX-License-Identifier: MIT
 * Logs to USB - looking for the logs of the unit's apps, and copying them to a USB stick.
 *
 * Where logs are looked for (files whose names end in .log, nothing else):
 *   \HDD3\homebrew\logs\<App>\           the folder that homebrew apps share (aaayd's convention, SPAppstore docs/logging.md)
 *   \HDD3\Qt\<app's folder>\data\        where an app keeps its own files, and one level of folders in it (data\out ...)
 *   \Temp\
 *   \HDD6\ScreenShots_log\NNN_<date and time>_R\    what the unit itself wrote down about a restart: the newest four, and
 *                                        of each only the four files that say what failed (see record). The others there
 *                                        hold pictures of the screen and the unit's numbers, and are left alone.
 * Where they go: \UH<n>\SensusLogs\NNNN\<folder>\<file>, with NNNN a number that is not there yet, and index.txt
 * beside the folders, which says what was copied and what was not. Nothing that exists is ever replaced.
 *
 * The work is cut into steps (lg_step), each of which reads the names of one folder or copies at most LG_STEP bytes,
 * so that the screen stays alive on the one thread there is. */
#include "lg.h"

static const u16 SHARED[] = { '\\', 'H', 'D', 'D', '3', '\\', 'h', 'o', 'm', 'e', 'b', 'r', 'e', 'w', '\\', 'l', 'o', 'g', 's', 0 };
static const u16 APPS[] = { '\\', 'H', 'D', 'D', '3', '\\', 'Q', 't', 0 };
static const u16 TEMP[] = { '\\', 'T', 'e', 'm', 'p', 0 };
static const u16 RECORDS[] = { '\\', 'H', 'D', 'D', '6', '\\', 'S', 'c', 'r', 'e', 'e', 'n', 'S', 'h', 'o', 't', 's', '_', 'l', 'o', 'g', 0 };
static const u16 ROOT[] = { 0 };

enum { KIND_SHARED, KIND_DATA, KIND_INSIDE, KIND_TEMP, KIND_RESTART };
typedef struct {
  u16 from[LG_PATH];             /* the folder with the logs */
  u16 to[LG_NAME + 1];           /* its folder in the save, and its name on the screen */
  u8 kind, deep;                 /* deep: folders in it are looked into as well */
  u16 files, extra;              /* .log files that a save takes; and those it leaves out */
  u32 bytes;
} group;

enum { S_BEGIN, S_GROUP, S_FILE, S_COPY, S_END };
enum { LOOK_SHARED, LOOK_APPS, LOOK_TEMP, LOOK_RECORDS, LOOK_COUNT };

static const lg_env *env;
static group groups[LG_GROUPS];
static struct { u16 name[LG_NAME + 1]; } names[LG_PER_GROUP];        /* of the folder that is being copied */
static u8 chunk[LG_CHUNK];
static u8 taken[1250];                                   /* a bit for each number 0000 to 9999 */
static char list_json[6600], state[LG_STATE], line[1000];
static struct {
  int phase, then_save, was_shown, stick_seen;
  /* the look */
  int stage, shared_there;
  u32 at, n, left_out;
  u32 files, bytes, extra;                               /* of all folders, as of the last look */
  /* the save */
  int step, file_cut;
  u16 dest[LG_PATH], stick[12];
  u32 number, g, f, held, held_extra;
  void *index, *in, *out;
  u32 copied, copied_bytes, unread, cut, skipped, of;
  u32 file_bytes, file_size, file_left, file_error;
  /* what the screen is told */
  int kind, saved;                                       /* saved: the last save came to its end, with files on the stick */
  char said[416];                                        /* with saved, a size of s whose negative is no "divide" to the A9 check: see Makefile.unit */
} s;

/* ---- names ---- */

/* A name that can be a part of a path here and on a stick */
static int usable(const u16 *name, u32 most)
{
  u32 n = lg_wlen(name), i;
  if (!n || n > most) return 0;
  if (name[0] == '.' && (n == 1 || (n == 2 && name[1] == '.'))) return 0;
  if (name[n - 1] == ' ' || name[n - 1] == '.') return 0;
  for (i = 0; i < n; i++) {
    u16 c = name[i];
    if (c < 0x20 || c == '\\' || c == '/' || c == ':' || c == '*' || c == '?' || c == '"' || c == '<' || c == '>' || c == '|') return 0;
  }
  return 1;
}
static u16 lower(u16 c) { return c >= 'A' && c <= 'Z' ? (u16)(c + 32) : c; }
static int same(const u16 *a, const u16 *b) { while (*a && lower(*a) == lower(*b)) a++, b++; return lower(*a) == lower(*b); }
static void wcopy(u16 *to, u32 cap, const u16 *from)
{
  u32 i = 0;
  for (; from[i] && i + 1 < cap; i++) to[i] = from[i];
  to[i] = 0;
}

/* "040_20261103080507_R", a folder of the unit's own record of a restart -> its date and time, 14 digits; or 0.
 * Folders with other endings are records of something else (_DTC930086: a fault code). */
static const u16 *restart_of(const u16 *name)
{
  u32 i;
  for (i = 0; i < 18; i++) if (i == 3 ? name[i] != '_' : name[i] < '0' || name[i] > '9') return 0;
  return name[18] == '_' && lower(name[19]) == 'r' && !name[20] ? name + 4 : 0;
}
/* A file of such a folder that says what failed: the program, its registers, and the messages before it */
static int record(const u16 *name)
{
  static const char *const wanted[] = { "HL.TXT", "Exception.log", "Error.log", "SER_MSG.LOG" };
  u32 i;
  for (i = 0; i < 4; i++) if (lg_wlen(name) == lg_len(wanted[i]) && lg_wends(name, wanted[i])) return 1;
  return 0;
}
static int is_log(const group *g, const lg_found *f)
{
  return !f->folder && (g->kind == KIND_RESTART ? record(f->name) : lg_wends(f->name, ".log"));
}

/* ---- the names of a folder, LG_LISTED at the most ---- */

typedef struct { void *h; lg_found f; u32 n; } lister;
static int list_begin(lister *l, const u16 *folder, const char *which)
{
  u16 pattern[LG_PATH];
  l->n = 0;
  l->h = lg_join(pattern, folder, which, 0, 0, 0) ? env->find(pattern, &l->f) : 0;
  l->f.name[259] = 0;
  return l->h != 0;
}
static int list_next(lister *l, u32 most)
{
  if (++l->n >= most || !env->next(l->h, &l->f)) { env->find_end(l->h); l->h = 0; return 0; }
  l->f.name[259] = 0;
  return 1;
}

/* ---- what the screen is told ---- */

static void say(int kind, const char *text) { s.kind = kind; lg_copy(s.said, sizeof s.said, text); }
static lg_text said_begin(int kind) { lg_text t = { s.said, 0, sizeof s.said, 0 }; s.kind = kind; s.said[0] = 0; return t; }
static void put_dest(lg_text *t)                         /* SensusLogs\0003 */
{
  lg_put(t, "SensusLogs\\");
  lg_put_pad(t, s.number, 4);
}

/* ---- the look ---- */

static group *add(const u16 *a, const char *b, const u16 *c, const char *d, int kind, int deep)
{
  group *g;
  if (s.n >= LG_GROUPS) { s.left_out++; return 0; }
  g = &groups[s.n];
  if (!lg_join(g->from, a, b, c, d, 0)) { s.left_out++; return 0; }
  g->to[0] = 0;
  g->kind = (u8)kind; g->deep = (u8)deep;
  g->files = g->extra = 0; g->bytes = 0;
  return g;
}
/* The folder's name in the save: no two folders may have the same */
static void name_it(group *g, const char *a, const u16 *b, const char *c, const u16 *d)
{
  u32 n = 0, i;
  for (i = 0; a && a[i] && n < LG_NAME; i++) g->to[n++] = (u16)(u8)a[i];
  for (i = 0; b && b[i] && n < LG_NAME; i++) g->to[n++] = b[i];
  for (i = 0; c && c[i] && n < LG_NAME; i++) g->to[n++] = (u16)(u8)c[i];
  for (i = 0; d && d[i] && n < LG_NAME; i++) g->to[n++] = d[i];
  g->to[n] = 0;
  for (i = 0; i < s.n; i++) if (same(groups[i].to, g->to)) { s.left_out++; return; }
  s.n++;
}

static void look_begin(void)
{
  s.phase = LG_LOOKING;
  s.stage = LOOK_SHARED;
  s.at = 0; s.n = 0; s.left_out = 0;
}

static void count(group *g)
{
  lister l;
  if (!list_begin(&l, g->from, "\\*")) return;
  do {
    if (l.f.folder) {
      if (g->deep && usable(l.f.name, LG_PART)) {
        group *in = add(g->from, "\\", l.f.name, 0, KIND_INSIDE, 0);
        if (in) name_it(in, 0, g->to, "-", l.f.name);
      }
    } else if (is_log(g, &l.f)) {
      if (usable(l.f.name, LG_NAME) && g->files < LG_PER_GROUP) {
        g->files++;
        g->bytes = l.f.size_high || g->bytes + l.f.size < g->bytes ? 0xFFFFFFFFu : g->bytes + l.f.size;
      } else if (g->extra < 0xFFFF) g->extra++;
    }
  } while (list_next(&l, LG_LISTED));
}

static void look_done(void)
{
  lg_text t = { list_json, 0, sizeof list_json, 0 };
  u32 i, k = 0, shown = 0;
  for (i = 0; i < s.n; i++) if (groups[i].files || groups[i].extra) { if (k != i) groups[k] = groups[i]; k++; }
  s.n = k;
  s.files = s.bytes = s.extra = 0;
  for (i = 0; i < s.n; i++) {
    s.files += groups[i].files;
    s.extra += groups[i].extra;
    s.bytes = s.bytes + groups[i].bytes < s.bytes ? 0xFFFFFFFFu : s.bytes + groups[i].bytes;
  }
  lg_put(&t, "\"folders\":"); lg_put_u32(&t, s.n);
  lg_put(&t, ",\"files\":"); lg_put_u32(&t, s.files);
  lg_put(&t, ",\"size\":\""); lg_put_size(&t, s.bytes);
  lg_put(&t, "\",\"groups\":[");
  for (i = 0; i < s.n && i < LG_SHOWN; i++, shown++) {
    lg_put(&t, i ? ",{\"n\":" : "{\"n\":"); lg_put_json_wide(&t, groups[i].to, 44);
    lg_put(&t, ",\"f\":"); lg_put_u32(&t, groups[i].files);
    lg_put(&t, ",\"s\":\""); lg_put_size(&t, groups[i].bytes);
    lg_put(&t, "\"}");
  }
  lg_put(&t, "],\"more\":"); lg_put_u32(&t, s.n - shown);
  if (t.failed) lg_copy(list_json, sizeof list_json, "\"folders\":0,\"files\":0,\"size\":\"0 bytes\",\"groups\":[],\"more\":0");
  s.phase = LG_IDLE;
}

/* The newest records of a restart, the newest first. The unit numbers its folders in a ring, so the number says
 * nothing about the age; the date does. */
static void restarts(void)
{
  u16 newest[LG_RESTARTS][21];
  u32 n = 0, i, k;
  lister l;
  if (list_begin(&l, RECORDS, "\\*")) do {
    const u16 *when = l.f.folder ? restart_of(l.f.name) : 0;
    if (!when) continue;
    for (i = 0; i < n; i++) {
      for (k = 0; k < 14 && when[k] == newest[i][4 + k]; k++) {}
      if (k < 14 && when[k] > newest[i][4 + k]) break;
    }
    if (i >= LG_RESTARTS) continue;
    if (n < LG_RESTARTS) n++;
    for (k = n - 1; k > i; k--) wcopy(newest[k], 21, newest[k - 1]);
    wcopy(newest[i], 21, l.f.name);
  } while (list_next(&l, LG_LISTED));
  for (i = 0; i < n; i++) {
    group *g = add(RECORDS, "\\", newest[i], 0, KIND_RESTART, 0);
    u16 day[9], hour[7];
    wcopy(day, 9, newest[i] + 4);
    wcopy(hour, 7, newest[i] + 12);
    if (g) name_it(g, "Restart-", day, "-", hour);
  }
}

static void save_begin(void);
static void look_step(void)
{
  lister l;
  if (s.stage == LOOK_SHARED) {
    s.shared_there = env->is_folder(SHARED);
    if (list_begin(&l, SHARED, "\\*")) do {
      if (l.f.folder && usable(l.f.name, LG_NAME)) { group *g = add(SHARED, "\\", l.f.name, 0, KIND_SHARED, 0); if (g) name_it(g, 0, l.f.name, 0, 0); }
    } while (list_next(&l, LG_LISTED));
    s.stage = LOOK_APPS;
  } else if (s.stage == LOOK_APPS) {
    if (list_begin(&l, APPS, "\\*")) do {
      if (l.f.folder && usable(l.f.name, LG_PART)) { group *g = add(APPS, "\\", l.f.name, "\\data", KIND_DATA, 1); if (g) name_it(g, "Qt-", l.f.name, "-data", 0); }
    } while (list_next(&l, LG_LISTED));
    s.stage = LOOK_TEMP;
  } else if (s.stage == LOOK_TEMP) {
    group *g = add(TEMP, 0, 0, 0, KIND_TEMP, 0);
    if (g) name_it(g, "Temp", 0, 0, 0);
    s.stage = LOOK_RECORDS;
  } else if (s.stage == LOOK_RECORDS) {
    restarts();
    s.stage = LOOK_COUNT;
    s.at = 0;
  } else if (s.at < s.n) count(&groups[s.at++]);
  else {
    look_done();
    if (s.then_save) { s.then_save = 0; save_begin(); }
  }
}

/* ---- the sticks ---- */

/* \UH<digits>, the lowest number first: so the unit shows a stick (seen in the MIT hosts of sensus-slint and of
 * elliotnash's ihu-emmc-dump, which wrote to \UH10 in a car) */
static u32 sticks(u16 found[LG_STICKS][12])
{
  u32 numbers[LG_STICKS], n = 0, i, k;
  lister l;
  if (!list_begin(&l, ROOT, "\\UH*")) return 0;
  do {
    const u16 *name = l.f.name;
    u32 len = lg_wlen(name), v = 0;
    if (!l.f.folder || len < 3 || len > 9 || lower(name[0]) != 'u' || lower(name[1]) != 'h') continue;
    for (i = 2; i < len && name[i] >= '0' && name[i] <= '9'; i++) v = v * 10 + (u32)(name[i] - '0');
    if (i < len) continue;
    if (n == LG_STICKS) { if (v >= numbers[n - 1]) continue; n--; }       /* more than eight: the lowest stay */
    for (k = n; k > 0 && numbers[k - 1] > v; k--) { numbers[k] = numbers[k - 1]; wcopy(found[k], 12, found[k - 1]); }
    numbers[k] = v; wcopy(found[k], 12, name);
    n++;
  } while (list_next(&l, LG_LISTED));
  return n;
}

/* ---- the save ---- */

static void put_number(u16 *to, u32 v) { to[0] = (u16)('0' + v / 1000 % 10); to[1] = (u16)('0' + v / 100 % 10); to[2] = (u16)('0' + v / 10 % 10); to[3] = (u16)('0' + v % 10); to[4] = 0; }
static int is_taken(u32 v) { return taken[v >> 3] >> (v & 7) & 1; }
/* A number that no name in the folder has: one above the highest, or the lowest that is free; 0: none of 1 to 9999 */
static u32 free_number(const u16 *base)
{
  lister l;
  u32 i, highest = 0;
  for (i = 0; i < sizeof taken; i++) taken[i] = 0;
  if (list_begin(&l, base, "\\*")) do {
    const u16 *name = l.f.name;
    if (lg_wlen(name) == 4 && name[0] >= '0' && name[0] <= '9' && name[1] >= '0' && name[1] <= '9' && name[2] >= '0' && name[2] <= '9' && name[3] >= '0' && name[3] <= '9') {
      u32 v = (u32)(name[0] - '0') * 1000 + (u32)(name[1] - '0') * 100 + (u32)(name[2] - '0') * 10 + (u32)(name[3] - '0');
      taken[v >> 3] = (u8)(taken[v >> 3] | 1 << (v & 7));
      if (v > highest) highest = v;
    }
  } while (list_next(&l, 3 * LG_LISTED));
  if (highest < 9999) return highest + 1;
  for (i = 1; i <= 9999; i++) if (!is_taken(i)) return i;
  return 0;
}
static u32 next_free(u32 after)
{
  u32 i;
  taken[after >> 3] = (u8)(taken[after >> 3] | 1 << (after & 7));
  for (i = after + 1; i <= 9999; i++) if (!is_taken(i)) return i;
  for (i = 1; i < after; i++) if (!is_taken(i)) return i;
  return 0;
}

static void close_all(void)
{
  if (s.in) env->close(s.in);
  if (s.out) env->close(s.out);
  if (s.index) env->close(s.index);
  s.in = s.out = s.index = 0;
}
static lg_text line_begin(void) { lg_text t = { line, 0, sizeof line - 2, 0 }; line[0] = 0; return t; }
/* 1: the line is in index.txt. 0 with the error in s.file_error */
static int line_end(lg_text *t)
{
  u32 n = t->failed ? 0 : t->len, e = 0;
  if (t->failed) { lg_copy(line, sizeof line, "(a line that was too long)"); n = lg_len(line); }
  line[n] = '\r'; line[n + 1] = '\n';
  if (env->write(s.index, line, n + 2, &e)) return 1;
  s.file_error = e ? e : 1;
  return 0;
}

static int full(u32 error) { return error == 112 || error == 39; }
/* The stick takes no more: what is there stays, the rest is given up */
static void stopped(u32 error)
{
  lg_text t;
  if (s.index) {                                         /* a last line, if the stick still takes one */
    u32 e = 0;
    t = line_begin();
    lg_put(&t, "STOPPED: writing to the stick failed, error "); lg_put_u32(&t, error);
    if (full(error)) lg_put(&t, " (the stick is full)");
    lg_put(&t, ". "); lg_put_u32(&t, s.copied); lg_put(&t, " files were copied before.");
    line_end(&t);
    env->flush(s.index, &e);
  }
  close_all();
  t = said_begin(LG_SAID_PROBLEM);
  if (full(error)) lg_put(&t, "The stick is full: ");
  else { lg_put(&t, "Writing to the stick failed (error "); lg_put_u32(&t, error); lg_put(&t, "): "); }
  lg_put_u32(&t, s.copied); lg_put(&t, " of "); lg_put_u32(&t, s.of > s.copied ? s.of : s.copied);
  lg_put(&t, s.copied == 1 && s.of <= 1 ? " file is in " : " files are in "); put_dest(&t); lg_put(&t, ".");
  env->log(s.said);
  look_begin();                                          /* the screen's list is made anew, as after every save */
}

static void put_date(lg_text *t, u32 seconds)            /* 2026-12-28 01:50:07 */
{
  u32 days = seconds / 86400, rest = seconds % 86400;
  u32 z = days + 719468, era = z / 146097, doe = z - era * 146097;
  u32 yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365, y = yoe + era * 400;
  u32 doy = doe - (365 * yoe + yoe / 4 - yoe / 100), mp = (5 * doy + 2) / 153;
  u32 d = doy - (153 * mp + 2) / 5 + 1, m = mp < 10 ? mp + 3 : mp - 9;
  lg_put_pad(t, m <= 2 ? y + 1 : y, 4); lg_put(t, "-"); lg_put_pad(t, m, 2); lg_put(t, "-"); lg_put_pad(t, d, 2); lg_put(t, " ");
  lg_put_pad(t, rest / 3600, 2); lg_put(t, ":"); lg_put_pad(t, rest / 60 % 60, 2); lg_put(t, ":"); lg_put_pad(t, rest % 60, 2);
}

static void save_begin(void)
{
  u16 found[LG_STICKS][12], base[LG_PATH], path[LG_PATH], number[5];
  u32 n = sticks(found), i, error = 0, last = 0, tries;
  int none_free = 0;
  lg_text t;
  s.stick_seen = n > 0;
  if (!n) { say(LG_SAID_PROBLEM, "No USB stick was found. Put one in and tap Save to USB again."); return; }
  if (!s.n) {
    say(LG_SAID_PROBLEM, s.shared_there ? "No logs were found on the unit: nothing to save."
        : "No logs were found on the unit: there is no folder \\HDD3\\homebrew\\logs, and no app has a log of its own.");
    return;
  }
  s.index = s.in = s.out = 0;
  for (i = 0; i < n && !s.index; i++) {
    if (!lg_join(base, 0, "\\", found[i], "\\SensusLogs", 0)) continue;
    if (!env->is_folder(base) && !env->folder(base, &error) && !env->is_folder(base)) { last = error ? error : 1; continue; }
    s.number = free_number(base);
    if (!s.number) { none_free = 1; continue; }
    for (tries = 0; tries < 4 && s.number; tries++) {
      put_number(number, s.number);
      if (!lg_join(s.dest, base, "\\", number, 0, 0)) break;
      error = 0;
      if (env->folder(s.dest, &error)) break;
      if (error == 183 || error == 80 || env->is_folder(s.dest)) { s.number = next_free(s.number); s.dest[0] = 0; continue; }      /* somebody else made it meanwhile */
      last = error ? error : 1; s.dest[0] = 0;
      break;
    }
    if (!s.number) { none_free = 1; continue; }
    if (tries == 4 || !s.dest[0]) { if (!last) last = 183; continue; }
    if (!lg_join(path, s.dest, "\\index.txt", 0, 0, 0)) continue;
    error = 0;
    s.index = env->create(path, &error);
    if (!s.index) { last = error ? error : 1; continue; }
    wcopy(s.stick, 12, found[i]);
  }
  if (!s.index) {
    if (none_free && !last) say(LG_SAID_PROBLEM, "The stick holds 9999 saves in SensusLogs already. Use another stick, or delete old ones on a computer.");
    else if (full(last)) say(LG_SAID_PROBLEM, "The stick is full: nothing was saved.");
    else { t = said_begin(LG_SAID_PROBLEM); lg_put(&t, "The stick cannot be written to (error "); lg_put_u32(&t, last); lg_put(&t, "): nothing was saved."); }
    env->log(s.said);
    return;
  }
  s.phase = LG_SAVING;
  s.step = S_GROUP;
  s.g = 0;
  s.copied = s.copied_bytes = s.unread = s.cut = s.skipped = 0;
  s.of = s.files;
  s.file_error = 0;
  t = line_begin();
  lg_put(&t, "Logs to USB " LG_VERSION);
  if (!line_end(&t)) { stopped(s.file_error); return; }
  t = line_begin();
  lg_put(&t, "saved to "); put_dest(&t); lg_put(&t, " on \\"); lg_put_wide(&t, s.stick, 12);
  if (env->clock()) { lg_put(&t, ", "); put_date(&t, env->clock()); lg_put(&t, " UTC by the unit's clock"); }
  if (!line_end(&t)) { stopped(s.file_error); return; }
  t = line_begin();
  lg_put(&t, "Copied are files whose names end in .log, and HL.TXT from the unit's own records of a restart. Logs can hold private things: look before you pass them on.");
  if (!line_end(&t)) { stopped(s.file_error); return; }
  say(LG_SAID_NOTHING, "");
}

static void group_begin(void)
{
  group *g = &groups[s.g];
  u16 path[LG_PATH];
  u32 error = 0;
  lister l;
  lg_text t;
  if (!lg_join(path, s.dest, "\\", g->to, 0, 0)) { s.g++; return; }
  if (!env->folder(path, &error) && !env->is_folder(path)) { stopped(error ? error : 1); return; }
  s.held = s.held_extra = 0;
  if (list_begin(&l, g->from, "\\*")) do {
    if (!is_log(g, &l.f)) continue;
    if (usable(l.f.name, LG_NAME) && s.held < LG_PER_GROUP) wcopy(names[s.held++].name, LG_NAME + 1, l.f.name);
    else s.held_extra++;
  } while (list_next(&l, LG_LISTED));
  t = line_begin();
  if (!line_end(&t)) { stopped(s.file_error); return; }
  t = line_begin();
  lg_put_wide(&t, g->from, LG_PATH); lg_put(&t, "  ->  "); lg_put_wide(&t, g->to, LG_NAME);
  if (!line_end(&t)) { stopped(s.file_error); return; }
  s.f = 0;
  s.step = S_FILE;
}

static int note(const u16 *name, const char *what, u32 number, const char *after)
{
  lg_text t = line_begin();
  lg_put(&t, "    "); lg_put_wide(&t, name, LG_NAME); lg_put(&t, "    "); lg_put(&t, what);
  if (after) { lg_put_u32(&t, number); lg_put(&t, after); }
  if (line_end(&t)) return 1;
  stopped(s.file_error);
  return 0;
}

static void group_end(void)
{
  if (s.held_extra) {
    lg_text t = line_begin();
    lg_put(&t, "    + "); lg_put_u32(&t, s.held_extra);
    lg_put(&t, " more .log files here were NOT COPIED (64 files of a folder are taken, with names of up to 100 characters)");
    s.skipped += s.held_extra;
    if (!line_end(&t)) { stopped(s.file_error); return; }
  }
  s.g++;
  s.step = S_GROUP;
}

static void file_begin(void)
{
  group *g = &groups[s.g];
  u16 path[LG_PATH];
  u32 size = 0, high = 0, error = 0;
  const u16 *name;
  if (s.f >= s.held) { group_end(); return; }
  if (s.copied_bytes >= LG_TOTAL_MOST) {                 /* the rest is given up, and said */
    u32 i, rest = s.held - s.f + s.held_extra;
    lg_text t = line_begin();
    for (i = s.g + 1; i < s.n; i++) rest += (u32)groups[i].files + groups[i].extra;
    lg_put(&t, "The limit of 96 MB for one save is reached: "); lg_put_u32(&t, rest); lg_put(&t, " more files were NOT COPIED.");
    s.skipped += rest;
    if (!line_end(&t)) { stopped(s.file_error); return; }
    s.step = S_END;
    return;
  }
  name = names[s.f].name;
  s.f++;
  if (!lg_join(path, g->from, "\\", name, 0, 0)) { s.unread++; note(name, "NOT READ: its path is too long", 0, 0); return; }
  s.in = env->open(path, &size, &high, &error);
  if (!s.in) { s.unread++; note(name, "NOT READ: error ", error ? error : 1, ""); return; }
  s.file_cut = 0; s.file_bytes = 0; s.file_size = high ? 0xFFFFFFFFu : size; s.file_left = LG_FILE_MOST;
  if (high || size > LG_FILE_MOST) {                     /* the end says more than the beginning */
    s.file_cut = !high && env->seek(s.in, size - LG_FILE_MOST) ? 1 : 2;
    if (s.file_cut == 2 && !env->seek(s.in, 0)) { env->close(s.in); s.in = 0; s.unread++; note(name, "NOT READ: it is over 4 MB and cannot be read from a place in it", 0, 0); return; }
  }
  error = 0;
  if (!lg_join(path, s.dest, "\\", g->to, "\\", name)) { env->close(s.in); s.in = 0; s.unread++; note(name, "NOT COPIED: its path on the stick is too long", 0, 0); return; }
  s.out = env->create(path, &error);
  if (!s.out) {
    env->close(s.in); s.in = 0;
    if (error == 80 || error == 183) { s.unread++; note(name, "NOT COPIED: a file of this name is there already, error ", error, ""); return; }
    stopped(error ? error : 1);
    return;
  }
  s.step = S_COPY;
}

static void file_end(u32 read_error)
{
  const u16 *name = names[s.f - 1].name;
  u32 error = 0;
  lg_text t;
  env->close(s.in); s.in = 0;
  if (!env->flush(s.out, &error)) { stopped(error ? error : 1); return; }
  env->close(s.out); s.out = 0;
  s.copied++;
  t = line_begin();
  lg_put(&t, "    "); lg_put_wide(&t, name, LG_NAME); lg_put(&t, "    "); lg_put_u32(&t, s.file_bytes); lg_put(&t, " bytes");
  if (s.file_cut == 1) { lg_put(&t, ", THE END of "); lg_put_u32(&t, s.file_size); }
  if (s.file_cut == 2) lg_put(&t, ", THE BEGINNING of a longer file");
  if (read_error) { lg_put(&t, ", CUT: read error "); lg_put_u32(&t, read_error); lg_put(&t, " after them"); }
  if (s.file_cut || read_error) s.cut++;
  s.step = S_FILE;
  if (!line_end(&t)) stopped(s.file_error);
}

static void copy(void)
{
  u32 budget = LG_STEP;
  while (budget) {
    u32 want = s.file_left < LG_CHUNK ? s.file_left : LG_CHUNK, got = 0, error = 0;
    if (want > budget) want = budget;
    if (!want) { if (!s.file_cut) s.file_cut = 2; file_end(0); return; }        /* it grew beyond the limit while it was read */
    if (!env->read(s.in, chunk, want, &got, &error)) { file_end(error ? error : 1); return; }
    if (got > want) got = want;
    if (!got) { file_end(0); return; }
    error = 0;
    if (!env->write(s.out, chunk, got, &error)) { stopped(error ? error : 1); return; }
    s.file_bytes += got; s.copied_bytes += got; s.file_left -= got; budget -= got;
  }
}

static void save_end(void)
{
  u32 error = 0;
  lg_text t = line_begin();
  if (!line_end(&t)) { stopped(s.file_error); return; }
  t = line_begin();
  lg_put_u32(&t, s.copied); lg_put(&t, s.copied == 1 ? " file, " : " files, "); lg_put_u32(&t, s.copied_bytes); lg_put(&t, " bytes. ");
  lg_put_u32(&t, s.unread); lg_put(&t, " could not be read, "); lg_put_u32(&t, s.cut); lg_put(&t, " are cut, "); lg_put_u32(&t, s.skipped); lg_put(&t, " were left out.");
  if (s.left_out) { lg_put(&t, " "); lg_put_u32(&t, s.left_out); lg_put(&t, " folders were not looked into (96 are, and no two of the same name)."); }
  if (!line_end(&t)) { stopped(s.file_error); return; }
  if (!env->flush(s.index, &error)) { stopped(error ? error : 1); return; }
  close_all();
  t = said_begin(s.unread || s.cut || s.skipped ? LG_SAID_PROBLEM : LG_SAID_DONE);
  lg_put_u32(&t, s.copied); lg_put(&t, s.copied == 1 ? " file, " : " files, "); lg_put_size(&t, s.copied_bytes);
  lg_put(&t, " saved to "); put_dest(&t); lg_put(&t, ".");
  if (s.unread) { lg_put(&t, " "); lg_put_u32(&t, s.unread); lg_put(&t, " could not be read."); }
  if (s.cut) { lg_put(&t, " "); lg_put_u32(&t, s.cut); lg_put(&t, s.cut == 1 ? " is cut." : " are cut."); }
  if (s.skipped) { lg_put(&t, " "); lg_put_u32(&t, s.skipped); lg_put(&t, " were left out."); }
  if (s.unread || s.cut || s.skipped) lg_put(&t, " index.txt there says which.");
  lg_put(&t, " You can take the stick out.");
  s.saved = s.copied > 0;
  env->log(s.said);
  look_begin();
}

static void save_step(void)
{
  switch (s.step) {
    case S_GROUP: if (s.g < s.n) group_begin(); else s.step = S_END; break;
    case S_FILE: file_begin(); break;
    case S_COPY: copy(); break;
    default: save_end(); break;
  }
}

/* ---- what the host calls ---- */

void lg_init(const lg_env *e)
{
  u32 i;
  char *p = (char *)&s;
  env = e;
  for (i = 0; i < sizeof s; i++) p[i] = 0;
  lg_copy(list_json, sizeof list_json, "\"folders\":0,\"files\":0,\"size\":\"0 bytes\",\"groups\":[],\"more\":0");
}

void lg_command(int what, int value)
{
  (void)value;
  if (what != LG_CMD_SAVE || s.phase == LG_SAVING || s.then_save) return;
  s.then_save = 1;
  s.saved = 0;
  say(LG_SAID_NOTHING, "");
  if (s.phase == LG_IDLE) look_begin();                  /* a save begins with a fresh look */
}

void lg_beat(int shown)
{
  if (shown && s.phase != LG_SAVING) { u16 found[LG_STICKS][12]; s.stick_seen = sticks(found) > 0; }
  if (shown && !s.was_shown && s.phase == LG_IDLE) look_begin();
  s.was_shown = shown;
}

int lg_busy(void) { return s.phase != LG_IDLE; }

void lg_step(void)
{
  if (s.phase == LG_LOOKING) look_step();
  else if (s.phase == LG_SAVING) save_step();
}

const char *lg_state_json(void)
{
  lg_text t = { state, 0, sizeof state, 0 };
  lg_put(&t, "{\"v\":\"" LG_VERSION "\",\"phase\":"); lg_put_u32(&t, (u32)s.phase);
  lg_put(&t, ",\"saving\":"); lg_put_u32(&t, s.phase == LG_SAVING || s.then_save ? 1 : 0);
  lg_put(&t, ",\"stick\":"); lg_put_u32(&t, s.stick_seen ? 1 : 0);
  lg_put(&t, ","); lg_put(&t, list_json);
  lg_put(&t, ",\"done\":"); lg_put_u32(&t, s.phase == LG_SAVING ? s.copied : 0);
  lg_put(&t, ",\"of\":"); lg_put_u32(&t, s.phase == LG_SAVING ? (s.of > s.copied ? s.of : s.copied) : 0);
  lg_put(&t, ",\"kind\":"); lg_put_u32(&t, (u32)s.kind);
  lg_put(&t, ",\"saved\":"); lg_put_u32(&t, (u32)s.saved);
  lg_put(&t, ",\"said\":"); lg_put_json(&t, s.said);
  lg_put(&t, "}");
  if (t.failed) lg_copy(state, sizeof state, "{\"v\":\"" LG_VERSION "\",\"phase\":0,\"saving\":0,\"stick\":0,\"folders\":0,\"files\":0,\"size\":\"0 bytes\",\"groups\":[],\"more\":0,\"done\":0,\"of\":0,\"kind\":2,\"saved\":0,\"said\":\"The list is too long to show.\"}");
  return state;
}
