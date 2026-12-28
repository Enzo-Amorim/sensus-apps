/* SPDX-License-Identifier: MIT
 * The sport look. See sport.h. Everything lies inside x 88 to 552 and y 40 to 404 of the picture: the car's own dials
 * and its line of text cover the rest, as two owners measured in their cars. */
#include "sport.h"

enum { LABEL = 0xffff8a1f, LIVE = 0xff97ff4a, ACCENT = 0xff8a5cf0, DEEP = 0xff2b1a52, NIGHT = 0xff120a24, HOT = 0xffff2d2d, INK = 0xfff6f1e4, BLACK = 0xff000000, PLATE = 0xff070303 };
#define CX 320.0f
#define GY 214.0f
enum { CELLS_MOST = 120, USES = 44, USE_EVERY = 400, SHIFT_RPM = 5900, RPM_MOST = 7000, OPENING_MS = 2600, DONE_SHOWN_MS = 5000 };
enum { SPRINT_NONE, SPRINT_READY, SPRINT_RUNS, SPRINT_DONE };

static struct {
  dash_car car;
  u32 ticks, begun; int opening, had;
  struct { float x, y, m, heat; } cell[CELLS_MOST];
  int cells;
  float best;                                        /* the hardest corner so far */
  int sprint; u32 sprint_from, sprint_ms, sprint_done;
  float use[USES]; int uses; u32 use_at;
} s;

/* ---- small things ---- */
static u32 mix(u32 a, u32 b, float k)
{
  u32 o = 0xff000000;
  int i;
  if (k <= 0) return a;
  if (k >= 1) return b;
  for (i = 0; i < 24; i += 8) o |= (u32)m_round((float)((a >> i) & 255) + ((float)((b >> i) & 255) - (float)((a >> i) & 255)) * k) << i;
  return o;
}
static char *digits(char *t, u32 v, int least)       /* writes v, gives the end */
{
  char d[10];
  int n = 0;
  do { d[n++] = (char)('0' + v % 10); v /= 10; } while (v);
  while (n < least) d[n++] = '0';
  while (n) *t++ = d[--n];
  *t = 0;
  return t;
}
static u32 whole(float v) { return v <= 0 ? 0 : v > 9999999 ? 9999999 : (u32)(v + 0.5f); }
static float hyp(float x, float y) { return m_sqrt(x * x + y * y); }
static const char *point_of(float degrees)
{
  static const char *const NAMES[8] = { "N", "NE", "E", "SE", "S", "SW", "W", "NW" };
  return NAMES[(int)((degrees + 22.5f) / 45) & 7];
}

/* ---- shapes ---- */
static void rect(canvas *c, float x, float y, float w, float h, u32 colour) { cv_box(c, x, y, w, h, 0, colour); }
static void hexagon(float *p, float x, float y, float r, int flat)     /* flat: a side at the top, else a corner */
{
  int i;
  for (i = 0; i < 6; i++) { float a = (float)(i * 60 + (flat ? 0 : 30)); p[i * 2] = x + r * m_cos(a); p[i * 2 + 1] = y + r * m_sin(a); }
}
/* the diagonal stripes of a warning; they run with the time */
static void stripes(canvas *c, float x, float y, float w, float h, u32 colour, float run)
{
  float step = h * 2.1f, half = h * 1.05f, q;
  run -= step * (float)(int)(run / step);
  rect(c, x, y, w, h, BLACK);
  cv_clip(c, (int)x, (int)y, (int)w, (int)h);
  for (q = x - 2 * step + run; q < x + w; q += step) {
    float p[8] = { q, y + h + 1, q + h, y - 1, q + h + half, y - 1, q + half, y + h + 1 };
    cv_poly(c, p, 4, colour);
  }
  cv_clip(c, 0, 0, c->w, c->h);
}

/* ---- seven segments, leaning a little; the unlit ones show in off, if it is not 0. y is the foot of the digits ---- */
static float seg_width(const char *t, float h) { float w = 0; for (; *t; t++) w += *t == '.' || *t == ':' ? h * 0.2f : h * 0.62f; return w - h * 0.1f; }
static void seg_poly(canvas *c, float ox, float oy, const float *q, u32 colour)
{
  float p[12];
  int i;
  for (i = 0; i < 6; i++) { p[i * 2] = ox + q[i * 2] - 0.09f * q[i * 2 + 1]; p[i * 2 + 1] = oy + q[i * 2 + 1]; }
  cv_poly(c, p, 6, colour);
}
static void seg(canvas *c, const char *t, float x, float y, float h, u32 on, u32 off, int align)
{
  /* bits, from the lowest: a top, b upper right, c lower right, d foot, e lower left, f upper left, g middle */
  static const u8 LIT[10] = { 0x3f, 0x06, 0x5b, 0x4f, 0x66, 0x6d, 0x7d, 0x07, 0x7f, 0x6f };
  float w = h * 0.5f, k = h * 0.135f, g = h * 0.018f, e = k / 2, full = w - k, half = h / 2 - e, total = seg_width(t, h);
  x -= align == CV_CENTRE ? total / 2 : align == CV_RIGHT ? total : 0;
  for (; *t; t++) {
    int i, lit = *t >= '0' && *t <= '9' ? LIT[*t - '0'] : *t == '-' ? 0x40 : 0;
    if (*t == '.' || *t == ':') {
      if (*t == '.') rect(c, x - h * 0.03f, y - k, k, k, on);
      else { rect(c, x, y - h * 0.34f, k, k, on); rect(c, x + h * 0.03f, y - h * 0.72f, k, k, on); }
      x += h * 0.2f;
      continue;
    }
    for (i = 0; i < 7; i++) {
      static const signed char AT[7][3] = { { 0, 0, 0 }, { 1, 1, 0 }, { 1, 1, 1 }, { 0, 0, 2 }, { 1, 0, 1 }, { 1, 0, 0 }, { 0, 0, 1 } };      /* upright, right, from which level down */
      float level = AT[i][2] == 0 ? -h + e : AT[i][2] == 1 ? -h / 2 : -e, X = e + (AT[i][1] ? full : 0);
      u32 colour = lit >> i & 1 ? on : off;
      if (!colour) continue;
      if (AT[i][0]) { float q[12] = { X, level + g, X + e, level + e + g, X + e, level + half - e - g, X, level + half - g, X - e, level + half - e - g, X - e, level + e + g }; seg_poly(c, x, y, q, colour); }
      else { float q[12] = { X + g, level, X + e + g, level - e, X + full - e - g, level - e, X + full - g, level, X + full - e - g, level + e, X + e + g, level + e }; seg_poly(c, x, y, q, colour); }
    }
    x += h * 0.62f;
  }
}

static void sans(canvas *c, const char *t, float x, float y, u32 colour, int align) { cv_text(c, &SPORT_SANS, x, y, align, colour, t); }

/* ---- light bars along the edge of the car's dials: k 0..1 from the foot up, or from the top down ---- */
enum { RAIL_LIVE, RAIL_HOT, RAIL_RPM };
static float rail_edge(float y) { float d = y - 236, q = 208.0f * 208 - d * d, x = -109 + m_sqrt(q); return x < 14 ? 14 : x; }
static void rails(canvas *c, float k, int kind, int down)
{
  int i, side;
  for (i = 0; i < 28; i++) {
    float a = 396 - 342.0f * (float)i / 28, b = 396 - 342.0f * ((float)i + 0.7f) / 28, up = ((float)i + 0.5f) / 28, wa = CX - rail_edge(a), wb = CX - rail_edge(b);
    int on = down ? 1 - up <= k : up <= k;
    u32 colour = !on ? 0xff201340 : kind == RAIL_LIVE ? LIVE : kind == RAIL_HOT || k * RPM_MOST > SHIFT_RPM || up > 0.84f ? HOT : up > 0.62f ? LABEL : LIVE;
    for (side = -1; side <= 1; side += 2) {
      float f = (float)side, p[8] = { CX + f * wa, a, CX + f * wb, b, CX + f * (wb - 17), b, CX + f * (wa - 17), a };
      cv_poly(c, p, 4, colour);
    }
  }
}

/* every picture of a made-up drive says so */
static void demo_mark(canvas *c, float x, float y)
{
  float w;
  if (!s.car.demo) return;
  w = (float)cv_text_width(&SPORT_SANS, "DEMO") + 16;
  rect(c, x - w / 2, y - 19, w, 23, INK);
  sans(c, "DEMO", x, y, BLACK, CV_CENTRE);
}

/* ---- 1. the field of grip: every cell that the dot has crossed glows for a while ---- */
static void page_grip(canvas *c, const dash_car *v, u32 ticks)
{
  int i, shift = (v->has & CAR_RPM) && v->rpm > SHIFT_RPM, g_known = (v->has & CAR_G) != 0, geared = (v->has & CAR_GEAR) && v->gear > 0;
  float x = -v->side * 100, y = v->ahead * 100, g = hyp(v->side, v->ahead), p[12], far = hyp(x, y);
  char t[16];
  if (far > 112) { x *= 112 / far; y *= 112 / far; }                   /* the dot stays on the field; the number goes on */
  for (i = 0; i < s.cells; i++) {
    float h = s.cell[i].heat;
    hexagon(p, CX + s.cell[i].x, GY + s.cell[i].y, 11.6f, 0);
    if (shift) cv_poly(c, p, 6, mix(NIGHT, HOT, 0.5f));
    else if (h > 0.03f) cv_poly(c, p, 6, mix(BLACK, g > 0.8f ? HOT : LIVE, 0.2f + 0.8f * h));
    else { cv_poly(c, p, 6, NIGHT); cv_poly_line(c, p, 6, s.cell[i].m > 88 ? 1.8f : 1, DEEP); }
  }
  hexagon(p, CX, GY, 138, 1);
  cv_poly_line(c, p, 6, 3, shift ? HOT : ACCENT);
  hexagon(p, CX, GY, 131, 1);
  cv_poly_line(c, p, 6, 1, shift ? HOT : ACCENT);
  if (geared) { t[0] = (char)('0' + v->gear % 10); t[1] = 0; cv_text(c, &SPORT_GEAR, CX, GY + 62, CV_CENTRE, INK, t); }
  if (g_known && (g > 0.1f || !geared)) {
    float d1[8] = { CX + x, GY + y - 17, CX + x + 17, GY + y, CX + x, GY + y + 17, CX + x - 17, GY + y }, d2[8] = { CX + x, GY + y - 11, CX + x + 11, GY + y, CX + x, GY + y + 11, CX + x - 11, GY + y };
    if (!geared) {                                   /* with no gear in the way: hairlines through the dot */
      cv_line(c, CX - 128 + m_abs(y) * 0.577f, GY + y, CX + 128 - m_abs(y) * 0.577f, GY + y, 1.6f, 0x90f6f1e4);
      cv_line(c, CX + x, GY - 112, CX + x, GY + 112, 1.6f, 0x90f6f1e4);
    }
    cv_poly(c, d1, 4, BLACK);
    cv_poly(c, d2, 4, INK);
  }
  if (!g_known) cv_text(c, &SPORT_SERIF, CX, GY + 12, CV_CENTRE, LABEL, "NO SENSOR");
  if (v->has & CAR_RPM) rails(c, v->rpm / RPM_MOST, RAIL_RPM, 0);
  else if (v->ahead >= 0) rails(c, g_known ? v->ahead / 0.75f : 0, RAIL_LIVE, 0);
  else rails(c, g_known ? -v->ahead / 0.8f : 0, RAIL_HOT, 1);
  /* below: the clock of a sprint, or the grip */
  if (s.sprint == SPRINT_READY || s.sprint == SPRINT_RUNS || (s.sprint == SPRINT_DONE && ticks - s.sprint_done < DONE_SHOWN_MS)) {
    u32 ms = s.sprint == SPRINT_RUNS ? ticks - s.sprint_from : s.sprint == SPRINT_DONE ? s.sprint_ms : 0;
    char *e = digits(t, ms / 1000 % 100, 2);
    *e++ = '.';
    digits(e, ms / 10 % 100, 2);
    sans(c, "0-100 KM/H", 122, 377, LABEL, CV_LEFT);
    sans(c, s.sprint == SPRINT_RUNS ? "RUNNING" : s.sprint == SPRINT_DONE ? "DONE" : "READY", 122, 399, s.sprint == SPRINT_RUNS ? LIVE : INK, CV_LEFT);
    seg(c, t, 518, 399, 50, s.sprint == SPRINT_DONE ? INK : LIVE, NIGHT, CV_RIGHT);
  } else if (g_known) {
    char *e = digits(t, whole(g * 100) / 100, 1);
    *e++ = '.';
    digits(e, whole(g * 100) % 100, 2);
    sans(c, "GRIP", 118, 377, LABEL, CV_LEFT);
    sans(c, "NOW", 118, 399, INK, CV_LEFT);
    seg(c, t, 170, 399, 44, LIVE, NIGHT, CV_LEFT);
    e = digits(t, whole(s.best * 100) / 100, 1);
    *e++ = '.';
    digits(e, whole(s.best * 100) % 100, 2);
    sans(c, "BEST", 522, 377, LABEL, CV_RIGHT);
    sans(c, "CORNER", 522, 399, INK, CV_RIGHT);
    seg(c, t, 448, 399, 44, INK, NIGHT, CV_RIGHT);
  }
  if (shift) {
    stripes(c, 108, 42, 424, 30, HOT, (float)(ticks % 100000) * 0.06f);
    rect(c, 232, 42, 176, 30, BLACK);
    cv_text(c, &SPORT_KANJI, 242, 69, CV_LEFT, HOT, "\xe5\xa4\x89\xe9\x80\x9f");
    cv_text(c, &SPORT_SERIF, 400, 70, CV_RIGHT, HOT, "SHIFT");
  }
  demo_mark(c, CX, 92);
}

/* ---- 2. the countdown ---- */
static void page_range(canvas *c, const dash_car *v)
{
  static const float OUT[12] = { 138, 52, 524, 52, 524, 220, 502, 242, 116, 242, 116, 74 }, IN[12] = { 142, 60, 516, 60, 516, 216, 498, 234, 124, 234, 124, 78 };
  static const char *const STATE[3] = { "CHARGE", "LOW", "NORMAL" };
  int battery = (v->has & CAR_LEFT) != 0, known = battery || (v->has & CAR_RANGE), i, state = battery ? (v->left_s < 300 ? 0 : v->left_s < 900 ? 1 : 2) : v->range_km < 30 ? 0 : v->range_km < 60 ? 1 : 2;
  float sum = 0, most = 18, average;
  u32 colour = state < 2 && known ? HOT : LIVE;
  char t[16], *e;
  cv_poly(c, OUT, 6, PLATE);
  cv_poly_line(c, OUT, 6, 5, LABEL);
  cv_poly_line(c, IN, 6, 1.5f, LABEL);
  /* 活動可能時間, the time left to act; 航続可能距離, the distance left to drive */
  cv_text(c, &SPORT_KANJI, 140, 98, CV_LEFT, LABEL, battery ? "\xe6\xb4\xbb\xe5\x8b\x95\xe5\x8f\xaf\xe8\x83\xbd\xe6\x99\x82\xe9\x96\x93" : "\xe8\x88\xaa\xe7\xb6\x9a\xe5\x8f\xaf\xe8\x83\xbd\xe8\xb7\x9d\xe9\x9b\xa2");
  sans(c, battery ? "ELECTRIC DRIVE" : "RANGE REMAINING", 502, 83, LABEL, CV_RIGHT);
  sans(c, battery ? "TIME REMAINING" : "KILOMETRES", 502, 104, mix(NIGHT, LABEL, 0.75f), CV_RIGHT);
  if (battery) {
    u32 hundredths = v->left_s <= 0 ? 0 : (u32)(v->left_s * 100);
    if (hundredths > 599999) hundredths = 599999;                      /* 99:59.99 */
    e = digits(t, hundredths / 6000, 2);
    *e++ = ':';
    e = digits(e, hundredths / 100 % 60, 2);
    *e++ = ':';
    digits(e, hundredths % 100, 2);
    seg(c, t, CX - 4, 218, 90, colour, NIGHT, CV_CENTRE);
  } else if (known) { digits(t, whole(v->range_km) % 1000, 1); seg(c, t, CX, 222, 106, colour, NIGHT, CV_CENTRE); }
  else seg(c, "---", CX, 222, 106, DEEP, NIGHT, CV_CENTRE);
  for (i = 0; i < 3; i++) {
    float x = 116 + (float)i * 138;
    int on = known && state == i;
    rect(c, x, 254, 132, 30, on ? (i < 2 ? HOT : LABEL) : NIGHT);
    if (!on) { float p[8] = { x, 254, x + 132, 254, x + 132, 284, x, 284 }; cv_poly_line(c, p, 4, 2, DEEP); }
    sans(c, i == 0 && !battery ? "REFUEL" : STATE[i], x + 66, 277, on ? BLACK : 0xff6a3d42, CV_CENTRE);
  }
  /* what it drank */
  sans(c, "L / 100 KM", 116, 312, LABEL, CV_LEFT);
  rect(c, 116, 397, 408, 2, DEEP);
  for (i = 0; i < s.uses; i++) sum += s.use[i];
  average = s.uses ? sum / (float)s.uses : 0;
  for (i = 0; i < s.uses; i++) {
    float w = 408.0f / USES, k = s.use[i] / most;
    if (k > 1) k = 1;
    if (k < 0.04f) k = 0.04f;
    rect(c, 116 + (float)(USES - s.uses + i) * w, 396 - k * 70, w - 2.4f, k * 70, s.use[i] < 0.5f ? LIVE : s.use[i] > average ? LABEL : ACCENT);
  }
  if (s.uses > 4) {
    float x, y = 396 - (average > most ? most : average) / most * 70;
    for (x = 116; x < 524; x += 12) rect(c, x, y, 6, 2, INK);
    t[0] = 0;
    e = digits(t, whole(average * 10) / 10, 1);
    *e++ = '.';
    digits(e, whole(average * 10) % 10, 1);
    { int w = cv_text(c, &SPORT_SANS, 524, 312, CV_RIGHT, INK, t); sans(c, "AVERAGE ", 524 - (float)w, 312, INK, CV_RIGHT); }
  }
  demo_mark(c, CX, 312);
}

/* ---- 3. the cells that watch the car ---- */
static void watch(canvas *c, float x, float y, u32 colour, int solid)
{
  float p[12];
  hexagon(p, x, y, 80, 1);
  cv_poly(c, p, 6, solid ? colour : NIGHT);
  cv_poly_line(c, p, 6, 4, colour);
  if (!solid) { hexagon(p, x, y, 72, 1); cv_poly_line(c, p, 6, 1.2f, colour); }
}
static const char *part_of(u32 bits)
{
  static const char *const NAME[6] = { "FRONT LEFT", "FRONT RIGHT", "REAR LEFT", "REAR RIGHT", "BOOT", "BONNET" };
  int i;
  if (bits & (bits - 1)) return "MORE THAN ONE";
  for (i = 0; i < 6; i++) if (bits >> i & 1) return NAME[i];
  return "SEE THE CAR";
}
/* 正常 all well, 警告 warning, 不明 not known: green, red, or only an outline */
static void check(canvas *c, float x, float y, const char *name, const char *good, int known, u32 bad, u32 ticks)
{
  u32 colour = !known ? ACCENT : bad ? (ticks / 400 % 2 ? HOT : mix(NIGHT, HOT, 0.6f)) : LIVE, ink = !known ? ACCENT : bad ? INK : 0xff071003;
  watch(c, x, y, colour, known);
  sans(c, name, x, y - 33, ink, CV_CENTRE);
  cv_text(c, &SPORT_KANJI_M, x, y + 15, CV_CENTRE, ink, !known ? "\xe4\xb8\x8d\xe6\x98\x8e" : bad ? "\xe8\xad\xa6\xe5\x91\x8a" : "\xe6\xad\xa3\xe5\xb8\xb8");
  sans(c, !known ? "NOT KNOWN" : bad ? part_of(bad) : good, x, y + 45, ink, CV_CENTRE);
}
static void page_status(canvas *c, const dash_car *v, u32 ticks, u32 minutes, int local)
{
  static const signed char AROUND[6][2] = { { -1, -2 }, { 1, -2 }, { -2, -1 }, { 2, -1 }, { -2, 1 }, { 2, 1 } };
  const float cy = 210, dx = 131, dy = 76;
  char t[16], *e;
  float p[12];
  int i;
  for (i = 0; i < 6; i++) { hexagon(p, CX + (float)AROUND[i][0] * dx, cy + (float)AROUND[i][1] * dy, 77, 1); cv_poly_line(c, p, 6, 2, DEEP); }
  watch(c, CX, cy - dy, LABEL, 0);
  sans(c, local ? "TIME" : "TIME UTC", CX, cy - dy - 38, LABEL, CV_CENTRE);
  e = digits(t, minutes / 60 % 24, 1);
  *e++ = ':';
  digits(e, minutes % 60, 2);
  cv_text(c, &SPORT_SERIF_M, CX, cy - dy + 14, CV_CENTRE, INK, t);
  if (v->has & CAR_HEADING) {
    float h = v->heading;
    while (h < 0) h += 360;
    while (h >= 360) h -= 360;
    e = digits(t, (u32)m_round(h) % 360, 1);
    *e++ = (char)0xc2; *e++ = (char)0xb0; *e = 0;
    sans(c, point_of(h), CX - 8, cy - dy + 47, LABEL, CV_RIGHT);
    sans(c, t, CX, cy - dy + 47, LABEL, CV_LEFT);
  }
  check(c, CX - dx, cy, "TYRES", "ALL FOUR OK", (v->has & CAR_TYRES) != 0, v->tyres, ticks);
  check(c, CX + dx, cy, "DOORS", "ALL SHUT", (v->has & CAR_DOORS) != 0, v->doors, ticks);
  watch(c, CX, cy + dy, LABEL, 0);
  sans(c, "RANGE", CX, cy + dy - 33, LABEL, CV_CENTRE);
  if (v->has & CAR_RANGE) { digits(t, whole(v->range_km) % 1000, 1); seg(c, t, CX, cy + dy + 23, 44, v->range_km < 60 ? HOT : LIVE, NIGHT, CV_CENTRE); }
  else seg(c, "---", CX, cy + dy + 23, 44, DEEP, NIGHT, CV_CENTRE);
  sans(c, "KM", CX, cy + dy + 49, LABEL, CV_CENTRE);
  if ((v->has & CAR_TRIP) && !((v->has & CAR_DOORS) && v->doors)) {
    e = digits(t, whole(v->trip_km * 10) / 10, 1);
    *e++ = '.';
    digits(e, whole(v->trip_km * 10) % 10, 1);
    sans(c, "TRIP KM", 116, 364, LABEL, CV_LEFT);
    seg(c, t, 114, 402, 30, INK, 0, CV_LEFT);
    digits(t, whole(v->average), 1);
    sans(c, "AVERAGE KM/H", 524, 364, LABEL, CV_RIGHT);
    seg(c, t, 524, 402, 30, INK, 0, CV_RIGHT);
  }
  demo_mark(c, CX, 60);
}

/* ---- the opening: the cells light up from the middle, then two words ---- */
static void opening(canvas *c, u32 ms)
{
  float k = (float)ms / 1500, p[12];
  int i, j;
  for (i = -7; i <= 7; i++) for (j = -9; j <= 9; j++) {
    float x = CX + (float)i * 51, y = 222 + (float)j * 29.444f, a = k * 1.5f - hyp(x - CX, y - 222) / 330;
    if ((i + j) & 1 || a < 0 || y < -30 || y > 510) continue;
    hexagon(p, x, y, 31.5f, 1);
    cv_poly(c, p, 6, a < 0.12f ? LIVE : a < 0.5f ? mix(LIVE, NIGHT, (a - 0.12f) / 0.38f) : NIGHT);
    cv_poly_line(c, p, 6, 1.5f, a < 0.5f ? LIVE : ACCENT);
  }
  if (ms < 700) return;
  rect(c, 150, 148, 340, 148, BLACK);
  stripes(c, 150, 140, 340, 14, LABEL, (float)ms * 0.06f);
  stripes(c, 150, 290, 340, 14, LABEL, (float)ms * 0.06f);
  cv_text(c, &SPORT_KANJI_L, CX, 240, CV_CENTRE, LABEL, "\xe8\xb5\xb7\xe5\x8b\x95");
  if (ms > 1000) cv_text(c, &SPORT_SERIF, CX, 280, CV_CENTRE, LIVE, "DASH READY");
  demo_mark(c, CX, 325);
}

/* ---- what dash.c calls ---- */
void sport_init(void)
{
  int i, j;
  u32 k;
  for (k = 0; k < sizeof s; k++) ((u8 *)&s)[k] = 0;
  for (j = -8; j <= 8; j++) for (i = -9; i <= 9; i++) {
    float x = ((float)i + (float)(j & 1) / 2) * 22.863f, y = (float)j * 19.8f, a = m_abs(x) * 0.866f + m_abs(y) * 0.5f, m = m_abs(y) > a ? m_abs(y) : a;
    if (m >= 103 || s.cells >= CELLS_MOST) continue;
    s.cell[s.cells].x = x; s.cell[s.cells].y = y; s.cell[s.cells].m = m;
    s.cells++;
  }
}

u32 sport_sprint_ms(void) { return s.sprint == SPRINT_DONE ? s.sprint_ms : 0; }

void sport_begin(u32 ticks) { s.opening = 1; s.begun = ticks; s.sprint = SPRINT_NONE; }

void sport_beat(const dash_car *now, u32 ticks)
{
  float dt = (float)(ticks - s.ticks) / 1000, x = -now->side * 100, y = now->ahead * 100, before = s.car.speed;
  int i, went_on = s.had && dt >= 0 && dt < 1;       /* after a gap nothing is carried over */
  if (!went_on) { dt = 0; s.uses = 0; s.use_at = ticks; s.sprint = SPRINT_NONE; }
  s.car = *now;
  s.ticks = ticks;
  s.had = 1;
  for (i = 0; i < s.cells; i++) {
    float far = hyp(s.cell[i].x - x, s.cell[i].y - y), h = s.cell[i].heat * (dt > 0.55f ? 0 : 1 - dt * 1.8f);
    if (now->has & CAR_G && hyp(x, y) > 10) { if (far < 17) h = 1; else if (far < 34 && h < 0.4f) h = 0.4f; }
    s.cell[i].heat = h;
  }
  if (now->has & CAR_G && m_abs(now->side) > s.best) s.best = m_abs(now->side);
  if (now->has & CAR_SPEED) {                        /* the sprint: from standing still to 100 km/h */
    const float goal = 27.7778f;
    if (now->speed < 0.3f) s.sprint = SPRINT_READY;
    else if (s.sprint == SPRINT_READY) { s.sprint = SPRINT_RUNS; s.sprint_from = ticks - (u32)(dt * 1000); }
    else if (s.sprint == SPRINT_RUNS && now->speed >= goal) {
      float part = now->speed > before ? (now->speed - goal) / (now->speed - before) : 0;       /* it passed 100 between two pictures */
      s.sprint = SPRINT_DONE;
      s.sprint_done = ticks;
      s.sprint_ms = ticks - (u32)(part * dt * 1000) - s.sprint_from;
    } else if (s.sprint == SPRINT_RUNS && ticks - s.sprint_from > 60000) s.sprint = SPRINT_NONE;
  } else s.sprint = SPRINT_NONE;
  if (now->has & CAR_USE) while (ticks - s.use_at >= USE_EVERY) {
    s.use_at += USE_EVERY;
    if (s.uses == USES) { for (i = 1; i < USES; i++) s.use[i - 1] = s.use[i]; s.uses--; }
    s.use[s.uses++] = now->use < 0 ? 0 : now->use;
  }
}

void sport_paint(canvas *c, int page, u32 ticks, u32 minutes, int local)
{
  const dash_car *v = &s.car;
  cv_clear(c, BLACK);
  if (s.opening) { if (ticks - s.begun < OPENING_MS) { opening(c, ticks - s.begun); return; } s.opening = 0; }
  if (page == SPORT_RANGE) page_range(c, v);
  else if (page == SPORT_STATUS) page_status(c, v, ticks, minutes, local);
  else page_grip(c, v, ticks);
  if ((v->has & CAR_DOORS) && v->doors) {            /* whichever page is shown */
    stripes(c, 92, 372, 456, 34, HOT, (float)(ticks % 100000) * 0.04f);
    rect(c, 176, 372, 288, 34, BLACK);
    cv_text(c, &SPORT_KANJI, 190, 401, CV_LEFT, HOT, "\xe8\xad\xa6\xe5\x91\x8a");
    cv_text(c, &SPORT_SERIF, 450, 402, CV_RIGHT, HOT, v->doors == 16 ? "BOOT OPEN" : v->doors == 32 ? "BONNET OPEN" : "DOOR OPEN");
  }
}
