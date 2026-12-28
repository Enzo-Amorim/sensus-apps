/* SPDX-License-Identifier: MIT
 * What the dashboard knows and how it draws it. See dash.h. */
#include "dash.h"

enum { BG = 0xff05070a, WHITE = 0xffffffff, GREY = 0xff8d97a2, DIM = 0xff39414b, FAINT = 0xff1b2128, GOLD = 0xffe3b341, RED = 0xffff6b57 };
enum { HISTORY = 120, HISTORY_EVERY = 5000 };       /* the speed of the last ten minutes, a value every five seconds */

static struct {
  dash_env env;
  u8 px[DASH_W * DASH_H * 4];
  canvas cv;
  int page, miles, zone, zone_told, swap;
  dash_moment now;
  int have;                       /* a position was taken */
  i32 lat, lon;                   /* the last one */
  u32 at_s, at_ms;                /* and when */
  float speed;                    /* metres a second, smoothed; below 0: not known */
  float course;                   /* degrees; where the car last drove to */
  int has_course;
  u32 last_fix_ticks;
  /* the trip */
  float trip_m, top;
  u32 trip_ms, moving_ms;
  float history[HISTORY];
  u32 history_n, history_at;
  /* the picture */
  float shown;                    /* the compass as it stands in the picture, on its way to course */
  u32 painted_ticks, serial;
  int dirty;
  char state[512];
  /* the sport pages */
  int demo, was_sport;
  u32 demo_from;
  dash_car car;
} g;

/* ---- small things ---- */
static u32 put_text(char *t, u32 at, const char *s) { while (*s) t[at++] = *s++; t[at] = 0; return at; }
static u32 put_number(char *t, u32 at, u32 v, u32 least)
{
  char d[12];
  u32 n = 0;
  do { d[n++] = (char)('0' + v % 10); v /= 10; } while (v);
  while (n < least) d[n++] = '0';
  while (n) t[at++] = d[--n];
  t[at] = 0;
  return at;
}
static u32 put_tenths(char *t, u32 at, float v)        /* 12.3 */
{
  u32 x = (u32)(v * 10 + 0.5f);
  at = put_number(t, at, x / 10, 1);
  t[at++] = '.';
  return put_number(t, at, x % 10, 1);
}
static float turn(float a) { while (a > 180) a -= 360; while (a < -180) a += 360; return a; }   /* the short way round */
static float wrap(float a) { while (a >= 360) a -= 360; while (a < 0) a += 360; return a; }

void dash_init(const dash_env *env, int miles)
{
  u32 i;
  for (i = 0; i < sizeof g; i++) ((u8 *)&g)[i] = 0;
  g.env = *env;
  g.cv.px = g.px; g.cv.w = DASH_W; g.cv.h = DASH_H;
  cv_clip(&g.cv, 0, 0, DASH_W, DASH_H);
  sport_init();
  g.miles = miles;
  g.speed = -1;
  g.dirty = 1;
}

void dash_command(int what, int value)
{
  if (what == DASH_CMD_PAGE && value >= 0 && value < DASH_PAGES) g.page = value;
  else if (what == DASH_CMD_MILES) g.miles = value == 1;
  else if (what == DASH_CMD_ZONE && value >= -840 && value <= 840) { g.zone = value; g.zone_told = 1; }
  else if (what == DASH_CMD_SWAP) g.swap = value == 1;
  else if (what == DASH_CMD_DEMO) { if (g.demo != (value == 1)) g.was_sport = 0; g.demo = value == 1; }
  else if (what == DASH_CMD_RESET_TRIP) { g.trip_m = g.top = 0; g.trip_ms = g.moving_ms = 0; g.history_n = 0; }
  else return;
  g.dirty = 1;
}

u32 dash_lap_ms(u32 ticks) { return g.was_sport ? ticks - g.demo_from : 0; }
void dash_news(const dash_car *car) { g.car = *car; g.car.demo = 0; }

void dash_beat(const dash_moment *m)
{
  dash_moment now = *m;
  if (g.swap) { i32 t = now.lat; now.lat = now.lon; now.lon = t; }
  g.now = now;
  if (now.gps == DASH_GPS_FIX && (!g.have || now.fix_s != g.at_s || now.fix_ms != g.at_ms)) {
    if (g.have) {
      float dt = (float)(i32)(now.fix_s - g.at_s) + ((float)now.fix_ms - (float)g.at_ms) / 1000;
      float north = (float)(now.lat - g.lat) * 0.111195f;                       /* metres: a millionth of a degree is 0.111 m */
      float east = (float)(now.lon - g.lon) * 0.111195f * m_cos((float)now.lat / 1e6f);
      float far = m_sqrt(north * north + east * east);
      if (dt > 0.15f && dt < 10 && far / dt < 90) {                             /* else a gap or a jump: begin again from here */
        float v = far / dt;
        g.speed = g.speed < 0 ? v : g.speed + 0.5f * (v - g.speed);
        if (v > 1.5f && far > 2) {                                              /* standing, the positions wander and point nowhere */
          float c = wrap(m_atan2(east, north));
          g.course = g.has_course ? wrap(g.course + 0.6f * turn(c - g.course)) : c;
          if (!g.has_course) g.shown = g.course;
          g.has_course = 1;
        }
        if (v > 0.8f) { g.trip_m += far; g.moving_ms += (u32)(dt * 1000); }
        if (g.speed > g.top) g.top = g.speed;
        g.trip_ms += (u32)(dt * 1000);
        if (g.trip_ms - g.history_at >= HISTORY_EVERY || !g.history_n) {
          u32 i;
          g.history_at = g.trip_ms;
          if (g.history_n == HISTORY) { for (i = 1; i < HISTORY; i++) g.history[i - 1] = g.history[i]; g.history_n--; }
          g.history[g.history_n++] = g.speed;
        }
      } else g.speed = -1;
    }
    g.have = 1;
    g.lat = now.lat; g.lon = now.lon; g.at_s = now.fix_s; g.at_ms = now.fix_ms;
    g.last_fix_ticks = now.ticks;
  }
  if (now.gps != DASH_GPS_FIX || now.ticks - g.last_fix_ticks > 5000) g.speed = -1;    /* no news: say nothing rather than something old */
  if (g.page != DASH_PAGE_FRAME) g.dirty = 1;        /* the calibration frame never changes: it is painted once */
}

/* ---- drawing ---- */
static float kmh(float mps) { return mps * (g.miles ? 2.236936f : 3.6f); }
static const char *speed_unit(void) { return g.miles ? "mph" : "km/h"; }
static void label(float x, float y, int align, const char *name, const char *value, const char *unit)
{
  int w;
  cv_text(&g.cv, &FONT_S, x, y, align, GREY, name);
  if (align == CV_CENTRE) {
    int vw = cv_text_width(&FONT_M, value), uw = *unit ? cv_text_width(&FONT_S, unit) + 5 : 0;
    float left = x - (float)(vw + uw) / 2;
    cv_text(&g.cv, &FONT_M, left, y + 30, CV_LEFT, WHITE, value);
    if (*unit) cv_text(&g.cv, &FONT_S, left + (float)vw + 5, y + 30, CV_LEFT, GREY, unit);
    return;
  }
  w = cv_text(&g.cv, &FONT_M, x, y + 30, align, WHITE, value);
  (void)w;
}
static void clock_text(char *t)
{
  u32 minutes = (u32)((i32)(g.now.now_s / 60) + g.zone) % 1440, at;
  at = put_number(t, 0, minutes / 60, 2);
  t[at++] = ':';
  at = put_number(t, at, minutes % 60, 2);
  if (!g.zone_told) { t[at++] = ' '; t[at++] = 'U'; t[at++] = 'T'; t[at++] = 'C'; t[at] = 0; }
}
static const char *point_of(float degrees)
{
  static const char *const NAMES[8] = { "N", "NE", "E", "SE", "S", "SW", "W", "NW" };
  return NAMES[(int)(wrap(degrees + 22.5f) / 45) & 7];
}

static void page_compass(void)
{
  static const char *const LETTERS[4] = { "N", "E", "S", "W" };
  const float cx = 320, cy = 226, r = 166;
  char t[24];
  int k, live = g.has_course && g.now.gps == DASH_GPS_FIX;
  u32 at;
  cv_ring(&g.cv, cx, cy, r - 3, r, 0, 360, live ? DIM : FAINT);
  for (k = 0; k < 72; k++) {
    float a = (float)k * 5 - g.shown, s = m_sin(a), c = m_cos(a);
    float inner = k % 18 == 0 ? r - 30 : k % 6 == 0 ? r - 24 : k % 2 == 0 ? r - 16 : r - 11;
    u32 colour = !live ? FAINT : k == 0 ? GOLD : k % 6 == 0 ? WHITE : DIM;
    cv_line(&g.cv, cx + inner * s, cy - inner * c, cx + (r - 6) * s, cy - (r - 6) * c, k % 6 == 0 ? 3 : 2, colour);
  }
  for (k = 0; k < 4; k++) {
    float a = (float)k * 90 - g.shown, lr = r - 50;
    cv_text(&g.cv, &FONT_M, cx + lr * m_sin(a), cy - lr * m_cos(a) + 9, CV_CENTRE, !live ? DIM : k == 0 ? GOLD : GREY, LETTERS[k]);
  }
  cv_triangle(&g.cv, cx - 11, cy - r - 20, cx + 11, cy - r - 20, cx, cy - r - 3, live ? GOLD : DIM);     /* the car's nose */
  if (live) {
    int w, dw;
    at = put_number(t, 0, (u32)m_round(wrap(g.shown)) % 360, 1);
    w = cv_text_width(&FONT_XL, t);
    dw = cv_text_width(&FONT_L, "\xc2\xb0");
    cv_text(&g.cv, &FONT_XL, cx - (float)(w + dw) / 2 + (float)dw / 2, cy + 18, CV_LEFT, WHITE, t);
    cv_text(&g.cv, &FONT_L, cx + (float)(w + dw) / 2 - (float)dw + (float)dw / 2 + 2, cy - 4, CV_LEFT, GREY, "\xc2\xb0");
    cv_text(&g.cv, &FONT_M, cx, cy + 56, CV_CENTRE, GOLD, point_of(g.shown));
  } else {
    cv_text(&g.cv, &FONT_M, cx, cy - 2, CV_CENTRE, GREY, g.now.gps == DASH_GPS_MISSING ? "No position" : g.now.gps == DASH_GPS_OFF ? "Position is off" : g.have ? "Drive to see" : "Waiting for");
    cv_text(&g.cv, &FONT_M, cx, cy + 28, CV_CENTRE, GREY, g.now.gps == DASH_GPS_MISSING ? "from this unit" : g.now.gps == DASH_GPS_OFF ? "" : g.have ? "the heading" : "the position");
  }
  /* the row under the compass */
  if (g.now.has_alt && g.now.gps == DASH_GPS_FIX) {
    float alt = (float)g.now.alt_dm / 10;
    i32 v = m_round(g.miles ? alt * 3.28084f : alt);
    at = 0;
    if (v < 0) { t[at++] = '-'; v = -v; }
    put_number(t, at, (u32)v, 1);
    label(176, 432, CV_CENTRE, "ALTITUDE", t, g.miles ? "ft" : "m");
  } else label(176, 432, CV_CENTRE, "ALTITUDE", "\xe2\x80\x93", "");
  if (g.speed >= 0) { put_number(t, 0, (u32)m_round(kmh(g.speed)), 1); label(320, 432, CV_CENTRE, "GPS SPEED", t, speed_unit()); }
  else label(320, 432, CV_CENTRE, "GPS SPEED", "\xe2\x80\x93", "");
  clock_text(t);
  label(464, 432, CV_CENTRE, "TIME", t, "");
}

static void big(float x, float y, const char *name, const char *value, const char *unit)
{
  int w;
  cv_text(&g.cv, &FONT_S, x, y, CV_LEFT, GREY, name);
  w = cv_text(&g.cv, &FONT_XL, x - 3, y + 62, CV_LEFT, WHITE, value);
  cv_text(&g.cv, &FONT_M, x + (float)w + 6, y + 62, CV_LEFT, GREY, unit);
}
static void page_trip(void)
{
  const float left = 132, right = 508;
  char t[24];
  u32 at, minutes = g.trip_ms / 60000, i;
  float far = g.trip_m / (g.miles ? 1609.344f : 1000), top = 1;
  cv_text(&g.cv, &FONT_S, 320, 40, CV_CENTRE, GOLD, "TRIP");
  put_tenths(t, 0, far);
  big(left, 72, "DISTANCE", t, g.miles ? "mi" : "km");
  at = put_number(t, 0, minutes / 60, 1);
  t[at++] = ':';
  put_number(t, at, minutes % 60, 2);
  big(left, 168, "TIME", t, "h");
  put_number(t, 0, g.moving_ms > 20000 ? (u32)m_round(kmh(g.trip_m / ((float)g.moving_ms / 1000))) : 0, 1);
  label(right - 150, 96, CV_LEFT, "AVERAGE", g.moving_ms > 20000 ? t : "\xe2\x80\x93", "");
  put_number(t, 0, (u32)m_round(kmh(g.top)), 1);
  label(right - 150, 192, CV_LEFT, "TOP", g.top > 0 ? t : "\xe2\x80\x93", "");
  cv_text(&g.cv, &FONT_S, right, 96, CV_RIGHT, DIM, speed_unit());
  cv_text(&g.cv, &FONT_S, right, 192, CV_RIGHT, DIM, speed_unit());
  /* the speed of the last ten minutes */
  cv_text(&g.cv, &FONT_S, left, 296, CV_LEFT, GREY, "LAST 10 MIN");
  cv_box(&g.cv, left, 440, right - left, 2, 0, FAINT);
  for (i = 0; i < g.history_n; i++) if (g.history[i] > top) top = g.history[i];
  if (top < 14) top = 14;                                                         /* a quiet trip is not blown up to fill the height */
  for (i = 1; i < g.history_n; i++) {
    float x0 = left + (right - left) * (float)(HISTORY - g.history_n + i - 1) / (HISTORY - 1), x1 = left + (right - left) * (float)(HISTORY - g.history_n + i) / (HISTORY - 1);
    float v0 = g.history[i - 1] < 0 ? 0 : g.history[i - 1], v1 = g.history[i] < 0 ? 0 : g.history[i];
    cv_line(&g.cv, x0, 438 - 118 * v0 / top, x1, 438 - 118 * v1 / top, 3, GOLD);
  }
  if (g.history_n < 2) cv_text(&g.cv, &FONT_S, 320, 384, CV_CENTRE, DIM, "nothing driven yet");
  else {
    put_number(t, 0, (u32)m_round(kmh(top)), 1);
    cv_text(&g.cv, &FONT_S, right, 296, CV_RIGHT, DIM, t);
  }
}

/* For the first time in a car: which part of the picture do the car's own dials leave to be seen? */
static void page_frame(void)
{
  static const u32 CORNER[4] = { RED, 0xff4ade80, 0xff5aa2ff, 0xffffe14a };
  char t[8];
  int k;
  cv_box(&g.cv, 0, 0, DASH_W, DASH_H, 0, WHITE);
  cv_box(&g.cv, 3, 3, DASH_W - 6, DASH_H - 6, 0, BG);
  for (k = 1; k <= 7; k++) {
    float in = (float)k * 20;
    u32 colour = k % 2 ? DIM : GREY;
    cv_box(&g.cv, in, in, DASH_W - 2 * in, 2, 0, colour);
    cv_box(&g.cv, in, DASH_H - in - 2, DASH_W - 2 * in, 2, 0, colour);
    cv_box(&g.cv, in, in, 2, DASH_H - 2 * in, 0, colour);
    cv_box(&g.cv, DASH_W - in - 2, in, 2, DASH_H - 2 * in, 0, colour);
    put_number(t, 0, (u32)in, 1);
    cv_text(&g.cv, &FONT_S, in + 6, 150 + (float)k * 26, CV_LEFT, WHITE, t);            /* each a line lower, so that they do not run into each other */
    cv_text(&g.cv, &FONT_S, DASH_W - in - 6, 150 + (float)k * 26, CV_RIGHT, WHITE, t);
    if (k <= 5) cv_text(&g.cv, &FONT_S, 400 + (float)k * 2, in + 19, CV_LEFT, WHITE, t);
    if (k <= 5) cv_text(&g.cv, &FONT_S, 400 + (float)k * 2, DASH_H - in - 8, CV_LEFT, WHITE, t);
  }
  for (k = 0; k < 4; k++) cv_box(&g.cv, k & 1 ? DASH_W - 16 : 6, k & 2 ? DASH_H - 16 : 6, 10, 10, 0, CORNER[k]);
  cv_line(&g.cv, 300, 210, 340, 210, 2, GOLD);
  cv_line(&g.cv, 320, 190, 320, 230, 2, GOLD);
  cv_text(&g.cv, &FONT_M, 320, 268, CV_CENTRE, WHITE, "Which numbers");
  cv_text(&g.cv, &FONT_M, 320, 298, CV_CENTRE, WHITE, "can you see?");
}

/* The sport pages move all the time: a new picture whenever it is a new moment. The opening plays when they come up,
 * and when nothing was painted for a while: a run on the driver display begins with it. */
static void sport_frame(u32 ticks)
{
  u32 gap = ticks - g.painted_ticks;
  int page = g.page - DASH_PAGE_SPORT;
  if (g.was_sport && !gap && !g.dirty) return;
  if (!g.was_sport || gap > 2000) { sport_begin(ticks); g.demo_from = ticks; g.was_sport = 1; }
  if (g.demo || g.page == DASH_PAGE_SHOW) { dash_car made_up; demo_car(ticks - g.demo_from, &made_up); sport_beat(&made_up, ticks); }
  else sport_beat(&g.car, ticks);
  if (g.page == DASH_PAGE_SHOW) {                    /* the first 20 seconds are the opening, the launch, the braking and a corner */
    u32 at = (ticks - g.demo_from) % DEMO_LAP_MS;
    page = at < 21000 ? SPORT_GRIP : at < 29000 ? SPORT_RANGE : at < 37000 ? SPORT_STATUS : SPORT_GRIP;
  }
  sport_paint(&g.cv, page, ticks, (u32)((i32)(g.now.now_s / 60) + g.zone) % 1440, g.zone_told);
  g.painted_ticks = ticks;
  g.dirty = 0;
  g.serial++;
}

const u8 *dash_frame(u32 ticks, u32 *serial)
{
  if (g.page >= DASH_PAGE_SPORT) { sport_frame(ticks); if (serial) *serial = g.serial; return g.px; }
  g.was_sport = 0;
  {
  float gap = g.has_course ? turn(g.course - g.shown) : 0;
  if (m_abs(gap) > 0.05f) {                           /* the compass follows in about a third of a second, never jumping */
    float dt = (float)(ticks - g.painted_ticks) / 1000, part = dt * 6;
    if (part > 1 || dt < 0) part = 1;
    g.shown = wrap(g.shown + gap * part);
    g.dirty = 1;
  }
  g.painted_ticks = ticks;
  if (g.dirty) {
    g.dirty = 0;
    cv_clear(&g.cv, BG);
    if (g.page == DASH_PAGE_TRIP) page_trip();
    else if (g.page == DASH_PAGE_FRAME) page_frame();
    else page_compass();
    g.serial++;
  }
  }
  if (serial) *serial = g.serial;
  return g.px;
}

const char *dash_state_json(void)
{
  u32 at = put_text(g.state, 0, "{\"page\":");
  at = put_number(g.state, at, (u32)g.page, 1);
  at = put_text(g.state, at, ",\"miles\":");
  at = put_text(g.state, at, g.miles ? "true" : "false");
  at = put_text(g.state, at, ",\"gps\":");
  at = put_number(g.state, at, (u32)g.now.gps, 1);
  at = put_text(g.state, at, ",\"course\":");
  at = g.has_course ? put_tenths(g.state, at, g.course) : put_text(g.state, at, "null");
  at = put_text(g.state, at, ",\"speed\":");
  at = g.speed >= 0 ? put_tenths(g.state, at, g.speed) : put_text(g.state, at, "null");
  at = put_text(g.state, at, ",\"trip_m\":");
  at = put_number(g.state, at, (u32)g.trip_m, 1);
  at = put_text(g.state, at, ",\"trip_ms\":");
  at = put_number(g.state, at, g.trip_ms, 1);
  at = put_text(g.state, at, ",\"top\":");
  at = put_tenths(g.state, at, g.top);
  at = put_text(g.state, at, ",\"version\":\"" DASH_VERSION "\"}");
  return g.state;
}
