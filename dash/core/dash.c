/* SPDX-License-Identifier: MIT
 * What the dashboard knows and how it draws it. See dash.h. */
#include "dash.h"

enum { BG = 0xff05070a, WHITE = 0xffffffff, GREY = 0xff8d97a2, DIM = 0xff39414b, RED = 0xffff6b57, GOLD = 0xffe3b341 };              /* the calibration frame */
enum { NIGHT = 0xff000000, INK = 0xfff6f1e4, ORANGE = 0xffff8a1f, VIOLET = 0xff8a5cf0, DEEP = 0xff2b1a52, LIVE = 0xff97ff4a };         /* the compass, as in sport.c */
enum { SAMPLES = 5, WINDOW_MS = 2300, OLD_MS = 3000 };          /* how fast speed and heading change: from the last five, two seconds */

static struct {
  dash_env env;
  u8 px[DASH_W * DASH_H * 4];
  canvas cv;
  int page, miles, swap;
  dash_moment now;
  int have;                       /* a position was taken */
  i32 lat, lon;                   /* the last one */
  u32 at_s, at_ms;                /* and when */
  float speed;                    /* metres a second, smoothed; below 0: not known */
  float course;                   /* degrees; where the car last drove to */
  int has_course;
  u32 last_fix_ticks;
  /* how the car moves */
  struct { u32 t; float v, c; } sample[SAMPLES];
  int samples, told;              /* told: the car itself told speed and heading, at told_ticks */
  u32 told_ticks;
  int has_g;
  float want_side, want_ahead, side, ahead;           /* in g: worked out, and as shown on the way there */
  /* the trip */
  float trip_m, top;
  u32 trip_ms, moving_ms;
  /* the picture */
  float shown;                    /* the compass as it stands in the picture, on its way to course */
  u32 painted_ticks, serial;
  int dirty, anew;                /* anew: painted even if the sport page would look the same */
  char state[512];
  /* the sport pages */
  int demo, was_sport;
  u32 demo_from, sign;
  dash_car on;                    /* what the last sport picture showed */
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
  sport_miles(miles);
  g.speed = -1;
  g.dirty = g.anew = 1;
}

void dash_command(int what, int value)
{
  if (what == DASH_CMD_PAGE && value >= 0 && value < DASH_PAGES) g.page = value;
  else if (what == DASH_CMD_MILES) { g.miles = value == 1; sport_miles(g.miles); }
  else if (what == DASH_CMD_SWAP) g.swap = value == 1;
  else if (what == DASH_CMD_DEMO) { if (g.demo != (value == 1)) g.was_sport = 0; g.demo = value == 1; }
  else if (what == DASH_CMD_RESET_TRIP) { g.trip_m = g.top = 0; g.trip_ms = g.moving_ms = 0; }
  else return;
  g.dirty = 1;
}

u32 dash_lap_ms(u32 ticks) { return g.was_sport ? since(ticks, g.demo_from) : 0; }
void dash_news(const dash_car *car) { g.car = *car; g.car.demo = 0; }

/* ---- how hard it brakes, pulls and turns, from how speed and heading change: the slope of a line through the last
 * two seconds. That is honest for a bend or a launch, about a second late, and blind to a bump. ---- */
static void moves(u32 ticks, float v, float c)
{
  int i, n = 0;
  float st = 0, sv = 0, sc = 0, stt = 0, stv = 0, stc = 0, d;
  if (g.samples && ticks == g.sample[g.samples - 1].t) return;
  if (g.samples && since(ticks, g.sample[g.samples - 1].t) > OLD_MS) g.samples = 0;
  if (g.samples) { float was = g.sample[g.samples - 1].c; c = v < 1.5f ? was : was + turn(c - was); }     /* unwound, so that north is no jump; standing, it does not turn */
  if (g.samples == SAMPLES) { for (i = 1; i < SAMPLES; i++) g.sample[i - 1] = g.sample[i]; g.samples--; }
  g.sample[g.samples].t = ticks; g.sample[g.samples].v = v; g.sample[g.samples].c = c;
  g.samples++;
  sport_speed(ticks, v);
  for (i = 0; i < g.samples; i++) if (since(ticks, g.sample[i].t) <= WINDOW_MS) {
    float t = -(float)(since(ticks, g.sample[i].t)) / 1000, dv = g.sample[i].v - v, dc = g.sample[i].c - c;
    st += t; sv += dv; sc += dc; stt += t * t; stv += t * dv; stc += t * dc;
    n++;
  }
  d = (float)n * stt - st * st;
  g.has_g = n >= 3 && d > 0.05f;
  if (!g.has_g) return;
  g.want_ahead = ((float)n * stv - st * sv) / d / 9.81f;
  g.want_side = ((float)n * stc - st * sc) / d * 0.0174533f * v / 9.81f;
  if (g.want_ahead > 1.5f) g.want_ahead = 1.5f; else if (g.want_ahead < -1.5f) g.want_ahead = -1.5f;
  if (g.want_side > 1.5f) g.want_side = 1.5f; else if (g.want_side < -1.5f) g.want_side = -1.5f;
}
static int is_told(u32 ticks) { return g.told && since(ticks, g.told_ticks) < OLD_MS; }
void dash_motion(u32 ticks, float speed, float course)
{
  if (!(speed >= 0 && speed < 100) || !(course >= 0 && course <= 360)) return;       /* a number that is none does not pass either */
  if (!is_told(ticks)) g.samples = 0;                /* the two sources are never mixed in one line */
  g.told = 1; g.told_ticks = ticks;
  g.speed = speed;
  if (speed > g.top) g.top = speed;
  if (speed >= 1.5f) { if (!g.has_course) g.shown = wrap(course); g.course = wrap(course); g.has_course = 1; }
  moves(ticks, speed, course);
  g.dirty = 1;
}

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
        int own = !is_told(now.ticks);
        u32 at = now.ticks - (u32)((i32)(now.now_s - now.fix_s) * 1000 + (i32)now.now_ms - (i32)now.fix_ms);      /* when it was taken, on the clock of the pictures */
        if (own && g.told) { g.told = 0; g.samples = 0; }
        if (own) g.speed = g.speed < 0 ? v : g.speed + 0.5f * (v - g.speed);
        if (own && v > 1.5f && far > 0.75f) {                                              /* standing, the positions wander and point nowhere */
          float c = wrap(m_atan2(east, north));
          g.course = g.has_course ? wrap(g.course + 0.6f * turn(c - g.course)) : c;
          if (!g.has_course) g.shown = g.course;
          g.has_course = 1;
          moves(at, v, c);
        } else if (own) moves(at, v < 0.5f ? 0 : v, g.course);
        if (v > 0.8f) { g.trip_m += far; g.moving_ms += (u32)(dt * 1000); }
        if (g.speed > g.top) g.top = g.speed;
        g.trip_ms += (u32)(dt * 1000);
      } else if (!is_told(now.ticks)) g.speed = -1;
    }
    g.have = 1;
    g.lat = now.lat; g.lon = now.lon; g.at_s = now.fix_s; g.at_ms = now.fix_ms;
    g.last_fix_ticks = now.ticks;
  }
  if (!is_told(now.ticks) && (now.gps != DASH_GPS_FIX || since(now.ticks, g.last_fix_ticks) > 5000)) g.speed = -1;    /* no news: say nothing rather than something old */
  if (g.page != DASH_PAGE_FRAME) g.dirty = 1;        /* the calibration frame never changes: it is painted once */
}

/* ---- drawing ---- */
static const char *point_of(float degrees)
{
  static const char *const NAMES[8] = { "N", "NE", "E", "SE", "S", "SW", "W", "NW" };
  return NAMES[(int)(wrap(degrees + 22.5f) / 45) & 7];
}

static void page_compass(void)
{
  static const char *const LETTERS[4] = { "N", "E", "S", "W" };
  const float cx = 320, cy = 244, r = 144;
  char t[24];
  int k, live = g.has_course;
  cv_ring(&g.cv, cx, cy, r - 4, r, 0, 360, live ? VIOLET : DEEP);
  for (k = 0; k < 72; k++) {
    float a = (float)k * 5 - g.shown, s = m_sin(a), c = m_cos(a);
    float inner = k % 18 == 0 ? r - 28 : k % 6 == 0 ? r - 22 : k % 2 == 0 ? r - 16 : r - 12;
    u32 colour = !live ? DEEP : k == 0 ? ORANGE : k % 6 == 0 ? LIVE : VIOLET;
    cv_line(&g.cv, cx + inner * s, cy - inner * c, cx + (r - 8) * s, cy - (r - 8) * c, k % 6 == 0 ? 4 : 2, colour);
  }
  for (k = 0; k < 4; k++) {
    float a = (float)k * 90 - g.shown, lr = r - 46;
    cv_text(&g.cv, &SPORT_SANS_M, cx + lr * m_sin(a), cy - lr * m_cos(a) + 11, CV_CENTRE, !live ? DEEP : k == 0 ? ORANGE : INK, LETTERS[k]);
  }
  cv_triangle(&g.cv, cx - 12, cy - r - 18, cx + 12, cy - r - 18, cx, cy - r - 2, live ? ORANGE : DEEP);     /* the car's nose */
  if (live) {
    u32 at = put_number(t, 0, (u32)m_round(wrap(g.shown)) % 360, 1);
    put_text(t, at, "\xc2\xb0");
    cv_text(&g.cv, &SPORT_SERIF_M, cx, cy + 12, CV_CENTRE, INK, point_of(g.shown));
    cv_text(&g.cv, &SPORT_SANS_M, cx, cy + 48, CV_CENTRE, LIVE, t);
  } else {
    const char *a = g.now.gps == DASH_GPS_MISSING ? "NO POSITION" : g.have ? "DRIVE TO SEE" : "WAITING FOR", *b = g.now.gps == DASH_GPS_MISSING ? "FROM THIS UNIT" : g.have ? "THE HEADING" : "THE POSITION";
    cv_text(&g.cv, &SPORT_SANS, cx, cy - 2, CV_CENTRE, INK, a);
    cv_text(&g.cv, &SPORT_SANS, cx, cy + 26, CV_CENTRE, INK, b);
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

/* what the pages are to show: what the car says, and beside it what is worked out here from position and speed */
static void gather(dash_car *c, u32 ticks, u32 dt_ms)
{
  float part = (float)dt_ms / 260;
  int known = g.has_g && g.samples && since(ticks, g.sample[g.samples - 1].t) < OLD_MS;
  *c = g.car;
  if (part > 1) part = 1;
  g.side += ((known ? g.want_side : 0) - g.side) * part;           /* two values a second, a dozen pictures: it glides from one to the next */
  g.ahead += ((known ? g.want_ahead : 0) - g.ahead) * part;
  if (!(c->has & CAR_G) && known) { c->has |= CAR_G; c->side = g.side; c->ahead = g.ahead; }
  if (!(c->has & CAR_SPEED) && g.speed >= 0) { c->has |= CAR_SPEED; c->speed = g.speed; }
  if (!(c->has & CAR_HEADING) && g.has_course) { c->has |= CAR_HEADING; c->heading = wrap((float)m_round(g.course)); }
  if (!(c->has & CAR_TRIP) && g.trip_ms) {
    c->has |= CAR_TRIP;
    c->trip_km = g.trip_m / 1000;
    c->average = g.moving_ms > 20000 ? g.trip_m / ((float)g.moving_ms / 1000) * 3.6f : -1;
    c->top = g.top > 0 ? g.top * 3.6f : -1;
    c->moving_s = g.moving_ms / 1000;
  }
}

/* A sport page is painted when it would look different from the last picture. The opening plays when the pages come
 * up, and when nothing was asked for a while: a run on the driver display begins with it. */
static void sport_frame(u32 ticks)
{
  u32 gap = since(ticks, g.painted_ticks), sign;
  int page = g.page - DASH_PAGE_SPORT;
  dash_car now;
  if (g.was_sport && !gap && !g.dirty) return;
  if (!g.was_sport || gap > 2000) { sport_begin(ticks); g.demo_from = ticks; g.was_sport = 1; g.dirty = g.anew = 1; }
  if (g.demo || g.page == DASH_PAGE_SHOW) demo_car(since(ticks, g.demo_from), &now);
  else gather(&now, ticks, gap);
  g.on = now;
  if (g.demo || g.page == DASH_PAGE_SHOW || g.car.has & CAR_SPEED) sport_speed(ticks, now.speed);
  sport_beat(&now, ticks);
  if (g.page == DASH_PAGE_SHOW) {                    /* the first 20 seconds are the opening, the launch, the braking and a corner */
    u32 at = (since(ticks, g.demo_from)) % DEMO_LAP_MS;
    page = at < 21000 ? SPORT_GRIP : at < 29000 ? SPORT_RANGE : at < 37000 ? SPORT_TRIP : SPORT_GRIP;
  }
  g.painted_ticks = ticks;
  sign = sport_sign(page, ticks);
  g.dirty = 0;
  if (sign == g.sign && !g.anew) return;
  g.anew = 0;
  g.sign = sign;
  sport_paint(&g.cv, page, ticks);
  g.serial++;
}

void dash_shown(dash_car *to) { *to = g.on; }

const u8 *dash_frame(u32 ticks, u32 *serial)
{
  if (g.page >= DASH_PAGE_SPORT) { sport_frame(ticks); if (serial) *serial = g.serial; return g.px; }
  if (g.was_sport && since(ticks, g.painted_ticks) < 2000) { dash_car now; gather(&now, ticks, since(ticks, g.painted_ticks)); sport_beat(&now, ticks); }       /* its ten minutes go on */
  if (m_abs(g.has_course ? turn(g.course - g.shown) : 0) > 0.05f) {                /* the compass follows in about a third of a second, never jumping */
    float dt = (float)(since(ticks, g.painted_ticks)) / 1000, part = dt * 6;
    if (part > 1 || dt < 0) part = 1;
    g.shown = wrap(g.shown + turn(g.course - g.shown) * part);
    g.dirty = 1;
  }
  g.painted_ticks = ticks;
  if (g.dirty) {
    g.dirty = 0;
    cv_clear(&g.cv, g.page == DASH_PAGE_FRAME ? BG : NIGHT);
    if (g.page == DASH_PAGE_FRAME) page_frame();
    else page_compass();
    g.serial++;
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
