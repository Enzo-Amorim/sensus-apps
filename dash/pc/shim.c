/* SPDX-License-Identifier: MIT
 * The dashboard's logic as a library for a PC: tools/dash.py loads it for the preview and the tests. */
#include <stdio.h>
#include "../core/dash.h"

static void pc_log(const char *line) { fprintf(stderr, "[dash] %s\n", line); }
static int pc_load(char *t, u32 cap) { (void)t; (void)cap; return -1; }
static int pc_save(const char *t, u32 n) { (void)t; (void)n; return 1; }
void pc_start(int miles) { static const dash_env env = { pc_log, pc_load, pc_save }; dash_init(&env, miles); }
void pc_beat(u32 now_s, u32 now_ms, u32 ticks, int gps, i32 lat, i32 lon, int has_alt, i32 alt_dm, u32 fix_s, u32 fix_ms)
{
  dash_moment m = { now_s, now_ms, ticks, gps, lat, lon, has_alt, alt_dm, fix_s, fix_ms };
  dash_beat(&m);
}
