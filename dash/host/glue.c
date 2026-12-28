/* SPDX-License-Identifier: MIT
 * Dash - between host.cpp, which knows Qt and the unit's home screen, and the app's logic in core/: the mark file, the
 * car's position, speed and range for the painter, and the run on the driver display (gfx_unit.c). All of it on the
 * GUI thread.
 *
 * The app writes two files besides its log, both in its own data folder: output.on, the mark of a run under way, and
 * car.on, which is there only while the first of the car's numbers are being asked for. */
#include "host.h"
#include "dash.h"
#include "run.h"
#include "gps.h"
#include "car.h"
#include "gfx_unit.h"
#include "glue.h"

static wchar_t mark_path[320], car_path[320];

static void env_log(const char *line)
{
  wchar_t w[200];
  unsigned i = 0;
  for (; line[i] && i < 199; i++) w[i] = (unsigned char)line[i] < 128 ? (wchar_t)line[i] : L'?';
  w[i] = 0;
  ihu_log(L"[run] %s", w);
}
static int write_file(const wchar_t *path, const char *text)
{
  DWORD put = 0, n = 0;
  int good;
  HANDLE h = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE || !h) { ihu_log(L"[glue] a mark: error %u", GetLastError()); return 0; }
  while (text[n]) n++;
  good = WriteFile(h, text, n, &put, 0) && put == n && FlushFileBuffers(h);
  if (!good) ihu_log(L"[glue] a mark could not be written: error %u", GetLastError());
  CloseHandle(h);
  if (!good) DeleteFileW(path);
  return good;
}
static int is_there(const wchar_t *path) { return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES; }
/* the first letter says it: b, begun; w, went well for a minute. Whatever else is found counts as begun */
static int mark_there(void)
{
  char first = 0;
  DWORD got = 0;
  HANDLE h;
  if (!is_there(mark_path)) return RUN_MARK_NONE;
  h = CreateFileW(mark_path, GENERIC_READ, 0, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE || !h) return RUN_MARK_BEGUN;
  if (!ReadFile(h, &first, 1, &got, 0) || got != 1) first = 0;
  CloseHandle(h);
  return first == 'w' ? RUN_MARK_WELL : RUN_MARK_BEGUN;
}
static int mark_set(int mark)
{
  return write_file(mark_path, mark == RUN_MARK_WELL ? "well: a run on the driver display is under way and has gone well for a minute\r\n"
                                                     : "begun: a run on the driver display is under way\r\n");
}
static int mark_clear(void)
{
  if (DeleteFileW(mark_path) || !is_there(mark_path)) return 1;
  ihu_log(L"[glue] the mark could not be deleted: error %u", GetLastError());
  return 0;
}
static void env_page(int page)
{
  core_lock();
  dash_command(DASH_CMD_PAGE, page == RUN_PAGE_SPORT ? DASH_PAGE_SPORT : page == RUN_PAGE_RANGE ? DASH_PAGE_RANGE : page == RUN_PAGE_TRIP ? DASH_PAGE_TRIP : page == RUN_PAGE_COMPASS ? DASH_PAGE_COMPASS : DASH_PAGE_FRAME);
  core_unlock();
}
static void dash_log(const char *line) { (void)line; }   /* the painter's own lines can name places: they stay out of the log */
static int dash_load(char *t, u32 cap) { (void)t; (void)cap; return -1; }
static int dash_save(const char *t, u32 n) { (void)t; (void)n; return 1; }

/* ---- the car's position, for the trip, and for speed and heading where the car does not tell them. It is never logged. ---- */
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
  if (!run_wants_data()) { if (pos.asked) position_off(); return; }
  if (!pos.asked) {                                      /* once in each run */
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

/* ---- speed, direction and range, as the car tells them (car.c) ----
 * Nobody has seen these calls in a car yet. While they are new in a run, a file says so; if the app ends in that time,
 * the next start does without them, and speed and heading come from the positions. */
static struct { int asked, got, off, guarded, told; unsigned seen, read_at, lines; car_record was; } car;
static void car_off(void)
{
  if (car.got & 1) car_stop();
  if (car.guarded) { DeleteFileW(car_path); car.guarded = 0; }
  car.asked = car.got = 0;
}
static int differs(const car_record *a, const car_record *b)
{
  int k, n = a->range_unit != b->range_unit || a->fuel_unit != b->fuel_unit || a->roof != b->roof;
  for (k = 0; k < 5; k++) n |= a->door[k] != b->door[k];
  for (k = 0; k < 4; k++) n |= a->tyre[k] != b->tyre[k];
  return n;
}
static void record(void)
{
  car_record n;
  dash_car say = { 0 };
  if (!car_read(&n)) return;
  if ((!car.told || differs(&n, &car.was)) && car.lines < 60) {          /* to learn what the codes mean: a line when one changes */
    car.lines++;
    ihu_log(L"[car] doors %u %u %u %u %u roof %u, tyres %u %u %u %u, range %d (%d), consumption %d now %d (%d)", n.door[0], n.door[1], n.door[2], n.door[3], n.door[4], n.roof,
            n.tyre[0], n.tyre[1], n.tyre[2], n.tyre[3], n.range, n.range_unit, n.fuel_avg, n.fuel_now, n.fuel_unit);
  }
  if ((n.range_unit == 0 || n.range_unit == 1) && n.range > 0 && n.range < 3000) {       /* 0 is also what comes before the car has said anything */
    say.has = CAR_RANGE;
    say.range_km = n.range_unit ? (float)n.range * 1.609344f : (float)n.range;
  }
  core_lock();
  if ((n.range_unit == 0 || n.range_unit == 1) && (!car.told || n.range_unit != car.was.range_unit)) dash_command(DASH_CMD_MILES, n.range_unit);
  dash_news(&say);
  core_unlock();
  car.told = 1;
  car.was = n;
}
static void numbers(void)
{
  unsigned ticks, speed, direction, n;
  if (car.off || !run_wants_data()) { if (car.asked) car_off(); return; }
  if (!car.asked) {
    car.asked = 1;
    car.seen = 0;
    car.read_at = GetTickCount() - 1000;
    car.guarded = write_file(car_path, "the car's numbers are being asked for\r\n");
    car.got = car_start();
  }
  if (car.got & 1 && (n = car_motion(&ticks, &speed, &direction)) != car.seen) {
    if (!car.seen) ihu_log(L"[car] a speed came");
    car.seen = n;
    core_lock();
    dash_motion(ticks, (float)speed / 3.6f, (float)direction / 10);
    core_unlock();
  }
  if (GetTickCount() - car.read_at < 1000) return;
  car.read_at += 1000;
  if (car.got & 2) record();
  if (car.guarded && ++car.guarded > 15) { DeleteFileW(car_path); car.guarded = 0; }                  /* fifteen seconds went well */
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
  wsprintfW(car_path, L"%sdata\\car.on", dir);
  if (is_there(car_path)) {
    ihu_log(L"[car] the app ended while it asked for the car's numbers: not asked in this start");
    car.off = 1;
    DeleteFileW(car_path);
  }
  core_lock();
  dash_init(&painter, 0);
  core_unlock();
  run_init(&rules);
}
void glue_tick(void) { position(); numbers(); }
void glue_beat(int shown)
{
  dash_moment m = { 0, 0, 0, 0, 0, 0, 0, 0 };
  (void)shown;                                           /* on the home screen it draws on */
  now(&m.now_s, &m.now_ms);
  m.ticks = GetTickCount();
  m.gps = pos.state; m.lat = pos.lat; m.lon = pos.lon; m.fix_s = pos.fix_s; m.fix_ms = pos.fix_ms;
  core_lock();
  dash_beat(&m);
  core_unlock();
  run_beat(GetTickCount());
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
  run_beat(GetTickCount());
  position_off();
  car_off();
}
