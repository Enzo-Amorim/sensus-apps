/* SPDX-License-Identifier: MIT
 * The app's logic as a library for a PC: what host/ is on the unit, in the fewest lines. tools/pchost.py calls it. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../core/nb.h"

static char settings_path[512];
static FILE *log_file;
static long allocations;

static void *pc_alloc(u32 n) { allocations++; return malloc(n); }
static void pc_free(void *p) { if (p) allocations--; free(p); }
static void pc_log(const char *line) { if (log_file) { fprintf(log_file, "%s\n", line); fflush(log_file); } }
static int pc_load(char *text, u32 cap)
{
  FILE *f = fopen(settings_path, "rb");
  int n;
  if (!f) return -1;
  n = (int)fread(text, 1, cap, f);
  fclose(f);
  return n;
}
static int pc_save(const char *text, u32 n)
{
  FILE *f = fopen(settings_path, "wb");
  int ok;
  if (!f) return 0;
  ok = fwrite(text, 1, n, f) == n;
  return fclose(f) == 0 && ok;
}

void pc_start(const char *settings, const char *log, int miles)
{
  static const nb_env env = { pc_alloc, pc_free, pc_log, pc_load, pc_save };
  snprintf(settings_path, sizeof settings_path, "%s", settings);
  if (log_file) fclose(log_file);
  log_file = log && *log ? fopen(log, "a") : 0;
  nb_init(&env, miles);
}
void pc_beat(u32 now_s, u32 now_ms, u32 ticks, int gps, i32 lat, i32 lon, u32 fix_s, u32 fix_ms)
{
  nb_moment m = { now_s, now_ms, ticks, gps, lat, lon, fix_s, fix_ms };
  nb_beat(&m);
}
long pc_allocations(void) { return allocations; }       /* blocks the logic holds: the tests watch that it does not grow */
