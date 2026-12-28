/* SPDX-License-Identifier: MIT
 * Logs to USB - the logic against thousands of make-believe units that chance has made: folders and files with names
 * of every kind, sticks that fail, files that cannot be read. Built with the compiler's checks for memory and for
 * undefined behaviour (make fuzz). After every round it must hold that
 *   - nothing was made anywhere but under \UH<digits>\SensusLogs, and nothing where something was,
 *   - nothing was read that was not opened, written that was not made, or left open,
 *   - no file but one whose name ends in .log was opened,
 *   - the work came to an end in a bounded number of steps, none of which wrote more than LG_STEP bytes and a few lines,
 *   - what the screen is told is one JSON object of the expected beginning and end.
 *
 *     build/pc/fuzz ROUNDS [SEED] */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../core/lg.h"

enum { NODES = 12000, HANDLES = 64 };
typedef struct { u16 path[300]; int folder; u8 *data; u32 size; int fail_open; u32 fail_read_at; } node;
static node nodes[NODES];
static u32 n_nodes;
typedef struct { int kind; u32 node, at; u32 left[1]; } handle_head;
static struct { int kind; u32 node, at; u32 *list, n, i; } handles[HANDLES];       /* kind: 0 free, 1 find, 2 read, 3 write */
static unsigned long long seed;
static long long write_room;
static u32 p_create_fail, p_folder_fail, p_flush_fail, no_seek, clock_now;
static u32 step_written, made, opened;
static const char *broke;

static u32 rnd(void) { seed = seed * 6364136223846793005ULL + 1442695040888963407ULL; return (u32)(seed >> 33); }
static u32 below(u32 n) { return n ? rnd() % n : 0; }
static void stop(const char *why) { if (!broke) broke = why; }

static u16 low(u16 c) { return c >= 'A' && c <= 'Z' ? (u16)(c + 32) : c; }
static u32 wlen(const u16 *s) { u32 n = 0; while (s[n]) n++; return n; }
static int weq(const u16 *a, const u16 *b) { while (*a && low(*a) == low(*b)) a++, b++; return low(*a) == low(*b); }
enum { SLOTS = 32768 };                                  /* where a path is, by a sum of its letters: more than twice NODES */
static int slots[SLOTS];
static u32 slot_of(const u16 *path) { u32 h = 2166136261u; for (; *path; path++) h = (h ^ low(*path)) * 16777619u; return h % SLOTS; }
static int lookup(const u16 *path)
{
  for (u32 k = slot_of(path); slots[k]; k = (k + 1) % SLOTS) if (weq(nodes[slots[k] - 1].path, path)) return slots[k] - 1;
  return -1;
}
static int parent_is_folder(const u16 *path)
{
  u16 up[300];
  u32 n = wlen(path);
  if (n >= 300) return 0;
  memcpy(up, path, (n + 1) * 2);
  while (n && up[n - 1] != '\\') n--;
  if (!n) return 0;
  up[n - 1] = 0;
  if (!up[0]) return 1;                                  /* the root */
  int i = lookup(up);
  return i >= 0 && nodes[i].folder;
}
static int add(const u16 *path, int folder, u32 size)
{
  if (n_nodes >= NODES || wlen(path) >= 259 || lookup(path) >= 0) return -1;
  node *nd = &nodes[n_nodes];
  memset(nd, 0, sizeof *nd);
  memcpy(nd->path, path, (wlen(path) + 1) * 2);
  nd->folder = folder;
  nd->size = size;
  nd->fail_read_at = 0xFFFFFFFFu;
  if (!folder && size) { nd->data = malloc(size); memset(nd->data, (int)(size & 0xFF), size); }
  { u32 k = slot_of(path); while (slots[k]) k = (k + 1) % SLOTS; slots[k] = (int)n_nodes + 1; }
  return (int)n_nodes++;
}
static int grab(int kind)
{
  for (int i = 1; i < HANDLES; i++) if (!handles[i].kind) { memset(&handles[i], 0, sizeof handles[i]); handles[i].kind = kind; return i; }
  stop("more things open at once than the logic should ever have");
  return 0;
}
static int held(void *h, int kind)
{
  size_t i = (size_t)h;
  if (i < 1 || i >= HANDLES || handles[i].kind != kind) { stop("a handle that is not open, or of another kind"); return 0; }
  return (int)i;
}

/* ---- lg_env ---- */

static void e_log(const char *line) { (void)line; }
static int under(const u16 *path, const u16 *folder, u32 fl)      /* directly in that folder: gives where its name begins */
{
  u32 n = wlen(path);
  if (n <= fl + 1 || path[fl] != '\\') return 0;
  for (u32 i = 0; i < fl; i++) if (low(path[i]) != low(folder[i])) return 0;
  for (u32 i = fl + 1; i < n; i++) if (path[i] == '\\') return 0;
  return (int)fl + 1;
}
static void fill(lg_found *f, const node *nd, u32 name_at)
{
  u32 i = 0;
  for (; nd->path[name_at + i] && i < 259; i++) f->name[i] = nd->path[name_at + i];
  f->name[i] = 0;
  f->size = nd->size; f->size_high = 0; f->folder = nd->folder;
}
static void *e_find(const u16 *pattern, lg_found *first)
{
  u16 folder[300];
  u32 n = wlen(pattern), cut = n, uh;
  if (n >= 300) { stop("a pattern that is too long"); return 0; }
  while (cut && pattern[cut - 1] != '\\') cut--;
  if (!cut) { stop("a pattern without a folder"); return 0; }
  uh = pattern[cut] == 'U';                              /* "UH*" or "*" */
  if (!(uh ? pattern[cut + 1] == 'H' && pattern[cut + 2] == '*' && !pattern[cut + 3] : pattern[cut] == '*' && !pattern[cut + 1])) { stop("a pattern that is neither * nor UH*"); return 0; }
  memcpy(folder, pattern, (cut - 1) * 2);
  folder[cut - 1] = 0;
  if (folder[0]) { int i = lookup(folder); if (i < 0 || !nodes[i].folder) return 0; }
  int h = grab(1);
  if (!h) return 0;
  handles[h].list = malloc(sizeof(u32) * (n_nodes + 1));
  for (u32 i = 0; i < n_nodes; i++) {
    int at = under(nodes[i].path, folder, cut - 1);
    if (at && (!uh || (low(nodes[i].path[at]) == 'u' && low(nodes[i].path[at + 1]) == 'h'))) handles[h].list[handles[h].n++] = i;
  }
  if (!handles[h].n) { free(handles[h].list); handles[h].kind = 0; return 0; }
  handles[h].node = cut;                                 /* where names begin */
  fill(first, &nodes[handles[h].list[0]], cut);
  handles[h].i = 1;
  return (void *)(size_t)h;
}
static int e_next(void *hh, lg_found *f)
{
  int h = held(hh, 1);
  if (!h || handles[h].i >= handles[h].n) return 0;
  fill(f, &nodes[handles[h].list[handles[h].i++]], handles[h].node);
  return 1;
}
static void e_find_end(void *hh) { int h = held(hh, 1); if (h) { free(handles[h].list); handles[h].kind = 0; } }
static int e_is_folder(const u16 *path) { int i = lookup(path); return i >= 0 && nodes[i].folder; }
static void *e_open(const u16 *path, u32 *size, u32 *high, u32 *error)
{
  u32 n = wlen(path);
  int i = lookup(path);
  opened++;
  if (n < 4 || low(path[n - 1]) != 'g' || low(path[n - 2]) != 'o' || low(path[n - 3]) != 'l' || path[n - 4] != '.') stop("a file was opened whose name does not end in .log");
  if (n >= 3 && path[0] == '\\' && low(path[1]) == 'u' && low(path[2]) == 'h') stop("a file on a stick was opened to read");
  if (i < 0 || nodes[i].folder) { *error = 2; return 0; }
  if (nodes[i].fail_open) { *error = 32; return 0; }
  int h = grab(2);
  if (!h) { *error = 4; return 0; }
  handles[h].node = (u32)i;
  *size = nodes[i].size; *high = 0;
  return (void *)(size_t)h;
}
static int e_seek(void *hh, u32 where) { int h = held(hh, 2); if (!h || no_seek) return 0; handles[h].at = where; return 1; }
static int e_read(void *hh, void *to, u32 cap, u32 *got, u32 *error)
{
  int h = held(hh, 2);
  if (!h) { *error = 6; return 0; }
  node *nd = &nodes[handles[h].node];
  if (cap > LG_CHUNK) stop("a read of more than a chunk");
  if (handles[h].at >= nd->fail_read_at) { *error = 23; return 0; }
  u32 n = handles[h].at < nd->size ? nd->size - handles[h].at : 0;
  if (n > cap) n = cap;
  if (n > nd->fail_read_at - handles[h].at) n = nd->fail_read_at - handles[h].at;
  if (n) memcpy(to, nd->data + handles[h].at, n);
  handles[h].at += n;
  *got = n;
  return 1;
}
static int on_stick(const u16 *p)                         /* \UH<digits>\SensusLogs, or something under it */
{
  static const char want[] = "\\sensuslogs";
  u32 i = 3, k;
  if (p[0] != '\\' || low(p[1]) != 'u' || low(p[2]) != 'h' || p[3] < '0' || p[3] > '9') return 0;
  while (p[i] >= '0' && p[i] <= '9') i++;
  for (k = 0; want[k]; k++) if (low(p[i + k]) != (u16)want[k]) return 0;
  return p[i + k] == 0 || p[i + k] == '\\';
}
static void *e_create(const u16 *path, u32 *error)
{
  if (!on_stick(path)) { stop("a file was to be made outside \\UH<n>\\SensusLogs"); *error = 5; return 0; }
  if (lookup(path) >= 0) { *error = 80; return 0; }
  if (!parent_is_folder(path)) { *error = 3; return 0; }
  if (below(1000) < p_create_fail) { *error = 5; return 0; }
  int i = add(path, 0, 0), h = i >= 0 ? grab(3) : 0;
  if (!h) { *error = 8; return 0; }
  made++;
  handles[h].node = (u32)i;
  return (void *)(size_t)h;
}
static int e_write(void *hh, const void *from, u32 n, u32 *error)
{
  int h = held(hh, 3);
  (void)from;
  if (!h) { *error = 6; return 0; }
  if ((long long)n > write_room) { *error = 112; return 0; }
  write_room -= n;
  nodes[handles[h].node].size += n;                      /* the bytes themselves are the business of tests/test_core.py */
  step_written += n;
  return 1;
}
static int e_flush(void *hh, u32 *error) { if (!held(hh, 3)) { *error = 6; return 0; } if (below(1000) < p_flush_fail) { *error = 1117; return 0; } return 1; }
static void e_close(void *hh)
{
  size_t i = (size_t)hh;
  if (i < 1 || i >= HANDLES || (handles[i].kind != 2 && handles[i].kind != 3)) { stop("a close of something that is not an open file"); return; }
  handles[i].kind = 0;
}
static int e_folder(const u16 *path, u32 *error)
{
  if (!on_stick(path)) { stop("a folder was to be made outside \\UH<n>\\SensusLogs"); *error = 5; return 0; }
  if (lookup(path) >= 0) { *error = 183; return 0; }
  if (!parent_is_folder(path)) { *error = 3; return 0; }
  if (below(1000) < p_folder_fail) { *error = 19; return 0; }
  if (add(path, 1, 0) < 0) { *error = 8; return 0; }
  made++;
  return 1;
}
static u32 e_clock(void) { return clock_now; }

/* ---- a unit made by chance ---- */

static u32 put(u16 *to, u32 n, const char *s) { for (; *s; s++) to[n++] = (u16)(unsigned char)*s; to[n] = 0; return n; }
static u32 name(u16 *to, u32 n, int log)
{
  static const u16 odd[] = { 0xE9, 0x65E5, 0x672C, 0xD83D, 0xDE42, 0xD800, ' ', '.', '&', '%', '[', '<', ':', '*', '"', '|', '?', '/', 1, 0x7F, '-', '_' };
  u32 len = below(20) == 0 ? 80 + below(60) : 1 + below(14), i;
  for (i = 0; i < len; i++) to[n++] = below(8) ? (u16)('a' + below(26)) : below(3) ? (u16)('A' + below(26)) : odd[below(sizeof odd / 2)];
  to[n] = 0;
  if (log) n = put(to, n, below(6) ? ".log" : below(2) ? ".LOG" : below(2) ? ".txt" : ".log.old");
  return n;
}
static void folder_of_logs(u16 *path, u32 n, u32 most)
{
  u32 k, files = below(8) ? below(most) : below(90);
  if (add(path, 1, 0) < 0) return;
  for (k = 0; k < files; k++) {
    u32 e = n;
    path[e++] = '\\';
    e = name(path, e, 1);
    int i = add(path, below(12) == 0, below(30) == 0 ? LG_FILE_MOST + below(3000000) : below(4) ? below(3000) : below(200000));
    if (i >= 0 && !nodes[i].folder) {
      if (below(25) == 0) nodes[i].fail_open = 1;
      if (below(25) == 0) nodes[i].fail_read_at = below(nodes[i].size + 1);
    }
    path[n] = 0;
  }
}
static void build(void)
{
  u16 p[400];
  u32 n, k, apps;
  for (k = 0; k < n_nodes; k++) free(nodes[k].data);
  n_nodes = 0;
  memset(slots, 0, sizeof slots);
  memset(handles, 0, sizeof handles);
  if (below(10)) {
    put(p, 0, "\\HDD3"); add(p, 1, 0);
    if (below(8)) { put(p, 0, "\\HDD3\\homebrew"); add(p, 1, 0); n = put(p, 0, "\\HDD3\\homebrew\\logs"); add(p, 1, 0);
      apps = below(6) ? below(12) : below(130);
      for (k = 0; k < apps; k++) { u32 e = n; p[e++] = '\\'; e = name(p, e, 0); if (below(10)) folder_of_logs(p, e, 12); else add(p, 0, below(100)); }
    }
    if (below(8)) { n = put(p, 0, "\\HDD3\\Qt"); add(p, 1, 0);
      apps = below(14);
      for (k = 0; k < apps; k++) {
        u32 e = n, d, subs, j; p[e++] = '\\';
        if (below(4)) { char id[16]; snprintf(id, sizeof id, "0x%08X", 0xA0 + below(64)); e = put(p, e, id); } else e = name(p, e, 0);
        add(p, 1, 0);
        if (!below(4)) continue;
        d = put(p, e, "\\data");
        folder_of_logs(p, d, 6);
        subs = below(4);
        for (j = 0; j < subs; j++) { u32 f = d; p[f++] = '\\'; f = below(3) ? put(p, f, j ? "logs" : "out") : name(p, f, 0); folder_of_logs(p, f, 8); p[d] = 0; }
      }
    }
  }
  if (below(4)) { n = put(p, 0, "\\Temp"); folder_of_logs(p, n, below(20) ? 6 : 200); }
  for (k = below(4); k > 0; k--) {
    char stick[40];
    snprintf(stick, sizeof stick, below(6) ? "\\UH%u" : "\\UHX%u", below(3) ? below(40) : below(100000));
    n = put(p, 0, stick);
    if (add(p, below(15) != 0, 0) < 0 || !nodes[n_nodes - 1].folder) continue;
    if (below(3) == 0) { n = put(p, n, "\\SensusLogs"); add(p, below(12) != 0, 0);
      if (nodes[n_nodes - 1].folder) { u32 j, saves = below(5) ? below(6) : below(80) ? below(60) : 9999;
        for (j = 0; j < saves; j++) { char num[12]; snprintf(num, sizeof num, "\\%04u", saves == 9999 ? j + 1 : 1 + below(below(4) ? 30 : 9999)); put(p, n, num); add(p, below(8) != 0, 0); } } }
  }
  write_room = below(3) ? 1LL << 40 : (long long)below(below(2) ? 4000 : 4000000);
  p_create_fail = below(5) ? 0 : below(60);
  p_folder_fail = below(5) ? 0 : below(60);
  p_flush_fail = below(6) ? 0 : below(80);
  no_seek = below(8) == 0;
  clock_now = below(4) ? 1798422607u + below(100000) : below(2) ? 0 : rnd();
}

static void look_at_state(void)
{
  const char *s = lg_state_json();
  size_t n = strlen(s);
  if (n < 40 || n >= LG_STATE || strncmp(s, "{\"v\":\"" LG_VERSION "\",\"phase\":", sizeof "{\"v\":\"" LG_VERSION "\",\"phase\":" - 1) || s[n - 1] != '}' || s[n - 2] != '"') stop("the state is not the JSON object it should be");
  for (size_t i = 0; i < n; i++) if ((unsigned char)s[i] < 0x20) stop("a control character in the state");
}

static void run(u32 most, int wild)
{
  u32 steps = 0;
  while (lg_busy()) {
    if (++steps > most) { stop("the work did not come to an end"); return; }
    step_written = 0;
    lg_step();
    if (step_written > LG_STEP + 4000) stop("one step wrote more than it may");
    if (wild && below(40) == 0) lg_command(LG_CMD_SAVE, 0);
    if (wild && below(60) == 0) lg_beat((int)below(2));
    if (below(16) == 0) look_at_state();
  }
}

int main(int argc, char **argv)
{
  static const lg_env env = { e_log, e_find, e_next, e_find_end, e_is_folder, e_open, e_seek, e_read, e_create, e_write, e_flush, e_close, e_folder, e_clock };
  u32 rounds = argc > 1 ? (u32)strtoul(argv[1], 0, 10) : 1000, r, saves = 0, with_logs = 0;
  unsigned long long first = argc > 2 ? strtoull(argv[2], 0, 10) : 20261227;
  for (r = 0; r < rounds; r++) {
    seed = first + r * 7919ULL;
    build();
    made = opened = 0;
    lg_init(&env);
    look_at_state();
    lg_beat(1);
    run(400, 0);
    look_at_state();
    if (made) stop("a look made something");
    if (opened) stop("a look opened a file");
    for (u32 k = 1 + below(3); k > 0; k--) {
      lg_command(LG_CMD_SAVE, 0);
      run(60000, 1);
      look_at_state();
      for (int h = 1; h < HANDLES; h++) if (handles[h].kind) stop("something was left open after a save");
      if (below(3) == 0) write_room = 1LL << 40;         /* another stick, or room was made */
    }
    if (made) saves++;
    if (opened) with_logs++;
    if (broke) { printf("round %u (seed %llu): %s\n", r, first + r * 7919ULL, broke); return 1; }
  }
  printf("%u units made by chance, %u of them with logs that were opened, %u with something saved: nothing that must not happen happened\n", rounds, with_logs, saves);
  return 0;
}
