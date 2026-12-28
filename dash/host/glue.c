/* SPDX-License-Identifier: MIT
 * Dash - between host.cpp, which knows Qt and the unit's home screen, and the app's logic in core/: the mark file, the
 * car's position for the painter, and the run on the driver display (gfx_unit.c). All of it on the GUI thread.
 *
 * The only file the app writes, besides its log, is data\output.on in its own folder: the mark of a run under way. */
#include "host.h"
#include "dash.h"
#include "run.h"
#include "gps.h"
#include "gfx_unit.h"
#include "glue.h"

static wchar_t mark_path[320];
static int shown_now;

static void env_log(const char *line)
{
  wchar_t w[200];
  unsigned i = 0;
  for (; line[i] && i < 199; i++) w[i] = (unsigned char)line[i] < 128 ? (wchar_t)line[i] : L'?';
  w[i] = 0;
  ihu_log(L"[run] %s", w);
}
static int mark_there(void) { return GetFileAttributesW(mark_path) != INVALID_FILE_ATTRIBUTES; }
static int mark_set(void)
{
  DWORD put = 0;
  int good;
  HANDLE h = CreateFileW(mark_path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE || !h) { ihu_log(L"[glue] the mark: error %u", GetLastError()); return 0; }
  good = WriteFile(h, "a run on the driver display is under way\r\n", 42, &put, 0) && put == 42 && FlushFileBuffers(h);
  if (!good) ihu_log(L"[glue] the mark could not be written: error %u", GetLastError());
  CloseHandle(h);
  if (!good) DeleteFileW(mark_path);
  return good;
}
static int mark_clear(void)
{
  if (DeleteFileW(mark_path) || !mark_there()) return 1;
  ihu_log(L"[glue] the mark could not be deleted: error %u", GetLastError());
  return 0;
}
static void env_page(int page)
{
  core_lock();
  dash_command(DASH_CMD_PAGE, page == RUN_PAGE_COMPASS ? DASH_PAGE_COMPASS : page == RUN_PAGE_TRIP ? DASH_PAGE_TRIP : page == RUN_PAGE_SPORT ? DASH_PAGE_SHOW : DASH_PAGE_FRAME);
  core_unlock();
}
static void dash_log(const char *line) { (void)line; }   /* the painter's own lines can name places: they stay out of the log */
static int dash_load(char *t, u32 cap) { (void)t; (void)cap; return -1; }
static int dash_save(const char *t, u32 n) { (void)t; (void)n; return 1; }

/* ---- the car's position, for the compass and the trip. It is never logged. ---- */
static struct { int asked, running, state; unsigned seen; i32 lat, lon; u32 fix_s, fix_ms; } pos;

/* Seconds since 1970 of the unit's UTC; 0 if it gives no date. */
static u32 seconds_of(const unsigned short *t)
{
  static const unsigned short before[12] = { 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334 };
  u32 y = t[0], m = t[1], p = y - 1, leap = (y % 4 == 0 && y % 100) || y % 400 == 0;
  if (y < 1970 || y > 2105 || m < 1 || m > 12 || t[3] < 1 || t[3] > 31 || t[4] > 23 || t[5] > 59 || t[6] > 60) return 0;
  return ((y - 1970) * 365 + (p / 4 - p / 100 + p / 400 - 477) + before[m - 1] + (m > 2 && leap) + t[3] - 1) * 86400 + t[4] * 3600u + t[5] * 60u + t[6];
}
static void now(u32 *s, u32 *ms)
{
  unsigned short t[8] = { 0 };
  DWORD ticks = GetTickCount();
  *s = net_clock(t) ? seconds_of(t) : 0;
  *ms = t[7] % 1000;
  if (*s) return;
  *s = ticks / 1000;                                     /* without a clock, time counts from the unit's start */
  *ms = ticks % 1000;
}
/* thousandths of an arcsecond to millionths of a degree: divided by 3.6, to the nearest */
static i32 millionths(int v)
{
  u32 a = v < 0 ? 0u - (u32)v : (u32)v, d = (a * 5 + 9) / 18;
  return v < 0 ? -(i32)d : (i32)d;
}
static int fits(int x, int y) { return (x || y) && x >= -648000000 && x <= 648000000 && y >= -324000000 && y <= 324000000; }
static void position_off(void)
{
  if (pos.running) gps_stop();
  pos.asked = pos.running = 0;
  pos.state = DASH_GPS_OFF;
}
static void position(void)
{
  static int odd;
  int x = 0, y = 0;
  unsigned n;
  if (!shown_now || !run_wants_position()) { if (pos.asked) position_off(); return; }
  if (!pos.asked) {                                      /* once each time a page that needs it is chosen and the app is on the screen */
    pos.asked = 1;
    pos.seen = 0;
    pos.running = gps_start() == 1;
    pos.state = pos.running ? DASH_GPS_ASKED : DASH_GPS_MISSING;
  }
  if (!pos.running) return;
  n = gps_read(&x, &y);                                  /* longitude first */
  if (n == pos.seen) return;
  pos.seen = n;
  if (!fits(x, y)) { if (!odd++) ihu_log(L"[gps] numbers came that are no position"); return; }
  if (pos.state != DASH_GPS_FIX) ihu_log(L"[gps] a position came");
  pos.state = DASH_GPS_FIX;
  pos.lon = millionths(x);
  pos.lat = millionths(y);
  now(&pos.fix_s, &pos.fix_ms);
}

/* ---- what host.cpp calls ---- */
void glue_start(void)
{
  static const dash_env painter = { dash_log, dash_load, dash_save };
  static const run_env rules = { env_log, mark_there, mark_set, mark_clear, gfx_start, gfx_stop, gfx_status, env_page };
  wchar_t dir[260];
  int n = (int)GetModuleFileNameW(0, dir, 260);
  while (n > 0 && dir[n - 1] != L'\\') n--;              /* "\HDD3\Qt\0x000000A9\app\" */
  for (n--; n > 0 && dir[n - 1] != L'\\'; n--) {}
  dir[n > 0 ? n : 0] = 0;                                /* "\HDD3\Qt\0x000000A9\": host.cpp has made data\ in it */
  wsprintfW(mark_path, L"%sdata\\output.on", dir);
  core_lock();
  dash_init(&painter, 0);
  core_unlock();
  run_init(&rules);
}
void glue_tick(void) { position(); }
void glue_beat(int shown)
{
  dash_moment m = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 };
  shown_now = shown;
  now(&m.now_s, &m.now_ms);
  m.ticks = GetTickCount();
  m.gps = pos.state; m.lat = pos.lat; m.lon = pos.lon; m.fix_s = pos.fix_s; m.fix_ms = pos.fix_ms;
  core_lock();
  dash_beat(&m);
  core_unlock();
  run_beat(GetTickCount(), shown);
}
void glue_command(int what, int value)
{
  ihu_log(L"[glue] the screen asks: %d, %d", what, value);
  run_command(what, value, GetTickCount());
}

const wchar_t *glue_state(unsigned *n)
{
  static char was[700];
  static wchar_t wide[700];
  const char *now_ = run_state_json();
  unsigned i = 0, same = 1;
  for (; now_[i] && i < sizeof was - 1; i++) { if (was[i] != now_[i]) same = 0; was[i] = now_[i]; }
  if (was[i]) same = 0;
  was[i] = 0;
  if (same && wide[0]) return 0;
  for (i = 0; was[i]; i++) wide[i] = (wchar_t)was[i];
  wide[i] = 0;
  *n = i;
  return wide;
}

/* The unit closes the app: let the run wipe its picture and give the layer back, but do not hang on a driver that
 * does not answer. If it has not ended by then the mark stays, and the next start is locked. */
void glue_end(void)
{
  int i;
  run_end();
  for (i = 0; i < 200 && gfx_busy(); i++) Sleep(10);
  if (gfx_busy()) ihu_log(L"[glue] the run has not ended after two seconds: not waiting any longer");
  run_beat(GetTickCount(), 0);
  position_off();
}
