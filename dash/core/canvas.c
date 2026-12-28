/* SPDX-License-Identifier: MIT
 * The painter. Every shape is worked out as a distance to its edge, so that edges come out smooth without drawing
 * anything twice as large; only the points of a shape's own box are looked at. */
#include "canvas.h"

/* ---- mathematics ---- */
float m_abs(float v) { return v < 0 ? -v : v; }
int m_round(float v) { return (int)(v < 0 ? v - 0.5f : v + 0.5f); }
float m_sqrt(float v)
{
  union { float f; u32 i; } u;
  float r;
  if (!(v > 0)) return 0;
  u.f = v;
  u.i = 0x1fbd1df5 + (u.i >> 1);                     /* near enough to begin with */
  r = u.f;
  r = 0.5f * (r + v / r);
  r = 0.5f * (r + v / r);
  r = 0.5f * (r + v / r);
  return r;
}
static float sine_of(float x)                         /* x in -90..90 degrees */
{
  float r = x * 0.017453292f, r2 = r * r;
  return r * (1 - r2 * (1.0f / 6 - r2 * (1.0f / 120 - r2 * (1.0f / 5040 - r2 * (1.0f / 362880)))));
}
float m_sin(float d)
{
  d -= 360.0f * (float)(int)(d / 360.0f);
  if (d > 180) d -= 360;
  if (d < -180) d += 360;
  if (d > 90) d = 180 - d;
  if (d < -90) d = -180 - d;
  return sine_of(d);
}
float m_cos(float d) { return m_sin(d + 90); }
float m_atan2(float y, float x)
{
  float ax = m_abs(x), ay = m_abs(y), z, z2, a;
  if (ax == 0 && ay == 0) return 0;
  z = ax > ay ? ay / ax : ax / ay;
  z2 = z * z;
  a = z * (0.9998660f - z2 * (0.3302995f - z2 * (0.1801410f - z2 * 0.0851330f))) * 57.29578f;
  if (ay > ax) a = 90 - a;
  if (x < 0) a = 180 - a;
  return y < 0 ? -a : a;
}

/* ---- points ---- */
static float clamp01(float v) { return v < 0 ? 0 : v > 1 ? 1 : v; }
static void put(canvas *c, int x, int y, u32 colour, u32 cover)      /* cover 0..255 */
{
  u8 *p = c->px + ((u32)y * (u32)c->w + (u32)x) * 4;
  u32 a = ((colour >> 24) * cover + 127) / 255, na = 255 - a;
  if (!a) return;
  p[0] = (u8)((((colour >> 16) & 255) * a + p[0] * na + 127) / 255);
  p[1] = (u8)((((colour >> 8) & 255) * a + p[1] * na + 127) / 255);
  p[2] = (u8)(((colour & 255) * a + p[2] * na + 127) / 255);
  p[3] = (u8)(a + (p[3] * na + 127) / 255);
}
typedef struct { int x0, y0, x1, y1; } span;                         /* the points to look at; x1 and y1 are past the end */
static int inside(const canvas *c, span *s, float x0, float y0, float x1, float y1)
{
  s->x0 = (int)(x0 - 1); s->y0 = (int)(y0 - 1); s->x1 = (int)(x1 + 2); s->y1 = (int)(y1 + 2);
  if (s->x0 < c->x0) s->x0 = c->x0;
  if (s->y0 < c->y0) s->y0 = c->y0;
  if (s->x1 > c->x1) s->x1 = c->x1;
  if (s->y1 > c->y1) s->y1 = c->y1;
  return s->x0 < s->x1 && s->y0 < s->y1;
}

void cv_clip(canvas *c, int x, int y, int w, int h)
{
  c->x0 = x < 0 ? 0 : x; c->y0 = y < 0 ? 0 : y;
  c->x1 = x + w > c->w ? c->w : x + w; c->y1 = y + h > c->h ? c->h : y + h;
}

void cv_clear(canvas *c, u32 colour)
{
  u32 a = colour >> 24, n = (u32)c->w * (u32)c->h, i;
  u8 r = (u8)((((colour >> 16) & 255) * a + 127) / 255), g = (u8)((((colour >> 8) & 255) * a + 127) / 255), b = (u8)(((colour & 255) * a + 127) / 255);
  for (i = 0; i < n; i++) { u8 *p = c->px + i * 4; p[0] = r; p[1] = g; p[2] = b; p[3] = (u8)a; }
}

void cv_box(canvas *c, float x, float y, float w, float h, float round, u32 colour)
{
  span s;
  float cx = x + w / 2, cy = y + h / 2, hw = w / 2, hh = h / 2;
  int px, py;
  if (round > hw) round = hw;
  if (round > hh) round = hh;
  if (!inside(c, &s, x, y, x + w, y + h)) return;
  for (py = s.y0; py < s.y1; py++)
    for (px = s.x0; px < s.x1; px++) {
      float dx = m_abs((float)px + 0.5f - cx) - (hw - round), dy = m_abs((float)py + 0.5f - cy) - (hh - round), d;
      if (dx <= 0 && dy <= 0) d = (dx > dy ? dx : dy) - round;
      else if (dx > 0 && dy > 0) d = m_sqrt(dx * dx + dy * dy) - round;
      else d = (dx > dy ? dx : dy) - round;
      d = clamp01(0.5f - d);
      if (d > 0) put(c, px, py, colour, (u32)(d * 255 + 0.5f));
    }
}

void cv_line(canvas *c, float x0, float y0, float x1, float y1, float width, u32 colour)
{
  span s;
  float vx = x1 - x0, vy = y1 - y0, len2 = vx * vx + vy * vy, half = width / 2;
  int px, py;
  if (!inside(c, &s, (x0 < x1 ? x0 : x1) - half, (y0 < y1 ? y0 : y1) - half, (x0 > x1 ? x0 : x1) + half, (y0 > y1 ? y0 : y1) + half)) return;
  for (py = s.y0; py < s.y1; py++)
    for (px = s.x0; px < s.x1; px++) {
      float qx = (float)px + 0.5f - x0, qy = (float)py + 0.5f - y0, t = len2 > 0 ? clamp01((qx * vx + qy * vy) / len2) : 0, dx = qx - t * vx, dy = qy - t * vy;
      float d = clamp01(0.5f - (m_sqrt(dx * dx + dy * dy) - half));
      if (d > 0) put(c, px, py, colour, (u32)(d * 255 + 0.5f));
    }
}

void cv_ring(canvas *c, float x, float y, float r_in, float r_out, float from, float to, u32 colour)
{
  span s;
  float sweep = to - from, sx = m_sin(from), sy = -m_cos(from), ex = m_sin(to), ey = -m_cos(to);
  int px, py, all = sweep >= 360;
  if (sweep <= 0 || !inside(c, &s, x - r_out, y - r_out, x + r_out, y + r_out)) return;
  for (py = s.y0; py < s.y1; py++)
    for (px = s.x0; px < s.x1; px++) {
      float qx = (float)px + 0.5f - x, qy = (float)py + 0.5f - y, d2 = qx * qx + qy * qy, d, cover;
      if (d2 > (r_out + 1) * (r_out + 1) || (r_in > 1 && d2 < (r_in - 1) * (r_in - 1))) continue;
      d = m_sqrt(d2);
      cover = clamp01(0.5f - (d - r_out));
      if (r_in > 0) cover *= clamp01(0.5f - (r_in - d));
      if (!all && cover > 0) {
        float a = sx * qy - sy * qx, b = -(ex * qy - ey * qx), in = sweep <= 180 ? (a < b ? a : b) : (a > b ? a : b);
        cover *= clamp01(0.5f + in);
      }
      if (cover > 0) put(c, px, py, colour, (u32)(cover * 255 + 0.5f));
    }
}
void cv_disc(canvas *c, float x, float y, float r, u32 colour) { cv_ring(c, x, y, 0, r, 0, 360, colour); }

void cv_triangle(canvas *c, float ax, float ay, float bx, float by, float cx, float cy, u32 colour)
{
  span s;
  float area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax), la, lb, lc;
  float x0 = ax < bx ? (ax < cx ? ax : cx) : (bx < cx ? bx : cx), x1 = ax > bx ? (ax > cx ? ax : cx) : (bx > cx ? bx : cx);
  float y0 = ay < by ? (ay < cy ? ay : cy) : (by < cy ? by : cy), y1 = ay > by ? (ay > cy ? ay : cy) : (by > cy ? by : cy);
  int px, py;
  if (area == 0 || !inside(c, &s, x0, y0, x1, y1)) return;
  if (area < 0) { float t = bx; bx = cx; cx = t; t = by; by = cy; cy = t; }
  la = m_sqrt((bx - ax) * (bx - ax) + (by - ay) * (by - ay));
  lb = m_sqrt((cx - bx) * (cx - bx) + (cy - by) * (cy - by));
  lc = m_sqrt((ax - cx) * (ax - cx) + (ay - cy) * (ay - cy));
  if (la == 0 || lb == 0 || lc == 0) return;
  for (py = s.y0; py < s.y1; py++)
    for (px = s.x0; px < s.x1; px++) {
      float qx = (float)px + 0.5f, qy = (float)py + 0.5f;
      float d1 = ((bx - ax) * (qy - ay) - (by - ay) * (qx - ax)) / la, d2 = ((cx - bx) * (qy - by) - (cy - by) * (qx - bx)) / lb,
            d3 = ((ax - cx) * (qy - cy) - (ay - cy) * (qx - cx)) / lc, d = d1 < d2 ? (d1 < d3 ? d1 : d3) : (d2 < d3 ? d2 : d3);
      d = clamp01(0.5f + d);
      if (d > 0) put(c, px, py, colour, (u32)(d * 255 + 0.5f));
    }
}

/* The distance from every edge, the smallest one counts. band 0: all of the shape. */
static void poly(canvas *c, const float *xy, int n, float band, u32 colour)
{
  span s;
  float a[8], b[8], k[8], r[8], x0 = xy[0], y0 = xy[1], x1 = x0, y1 = y0, area = 0;
  int i, px, py, m = 0;
  if (n < 3 || n > 8) return;
  for (i = 0; i < n; i++) {
    const float *p = xy + i * 2, *q = xy + (i + 1) % n * 2;
    area += p[0] * q[1] - q[0] * p[1];
    if (p[0] < x0) x0 = p[0];
    if (p[0] > x1) x1 = p[0];
    if (p[1] < y0) y0 = p[1];
    if (p[1] > y1) y1 = p[1];
  }
  if (area == 0 || !inside(c, &s, x0, y0, x1, y1)) return;
  for (i = 0; i < n; i++) {
    const float *p = xy + i * 2, *q = xy + (i + 1) % n * 2;
    float dx = q[0] - p[0], dy = q[1] - p[1], len = m_sqrt(dx * dx + dy * dy);
    if (len < 0.001f) continue;
    if (area < 0) len = -len;
    a[m] = -dy / len; b[m] = dx / len; k[m] = -(a[m] * p[0] + b[m] * p[1]);
    m++;
  }
  for (py = s.y0; py < s.y1; py++) {
    for (i = 0; i < m; i++) r[i] = a[i] * ((float)s.x0 + 0.5f) + b[i] * ((float)py + 0.5f) + k[i];
    for (px = s.x0; px < s.x1; px++) {
      float d = r[0];
      r[0] += a[0];
      for (i = 1; i < m; i++) { if (r[i] < d) d = r[i]; r[i] += a[i]; }
      if (d <= -0.5f || (band > 0 && d >= band + 0.5f)) continue;
      d = clamp01(d + 0.5f) * (band > 0 ? clamp01(band - d + 0.5f) : 1);
      put(c, px, py, colour, (u32)(d * 255 + 0.5f));
    }
  }
}
void cv_poly(canvas *c, const float *xy, int corners, u32 colour) { poly(c, xy, corners, 0, colour); }
void cv_poly_line(canvas *c, const float *xy, int corners, float width, u32 colour) { if (width > 0) poly(c, xy, corners, width, colour); }

/* ---- text ---- */
static u32 next_code(const char **s)
{
  const u8 *p = (const u8 *)*s;
  u32 c = *p++, more = 0;
  if (c >= 0xf0) { c &= 7; more = 3; } else if (c >= 0xe0) { c &= 15; more = 2; } else if (c >= 0xc0) { c &= 31; more = 1; } else if (c >= 0x80) c = '?';
  while (more-- && (*p & 0xc0) == 0x80) c = (c << 6) | (*p++ & 63);
  *s = (const char *)p;
  return c;
}
static const cv_glyph *glyph_of(const cv_font *f, u32 code)
{
  int lo = 0, hi = (int)f->count - 1;
  while (lo <= hi) {
    int mid = (lo + hi) / 2;
    if (f->glyphs[mid].code == code) return &f->glyphs[mid];
    if (f->glyphs[mid].code < code) lo = mid + 1; else hi = mid - 1;
  }
  return code == '?' ? 0 : glyph_of(f, '?');
}
static int advance_of(const cv_font *f, const cv_glyph *g) { return g->code >= '0' && g->code <= '9' ? f->digit : g->advance; }
static int width_of(const cv_font *f, const char *s, const char *end)
{
  int w = 0;
  while (*s && (!end || s < end)) { const cv_glyph *g = glyph_of(f, next_code(&s)); if (g) w += advance_of(f, g); }
  return w;
}
int cv_text_width(const cv_font *f, const char *utf8) { return width_of(f, utf8, 0); }

static int text_run(canvas *c, const cv_font *f, int x, int y, u32 colour, const char *s, const char *end)
{
  int start = x;
  while (*s && (!end || s < end)) {
    const cv_glyph *g = glyph_of(f, next_code(&s));
    int gx, gy, adv, ox;
    if (!g) continue;
    adv = advance_of(f, g);
    ox = x + g->left + (adv - g->advance) / 2;
    for (gy = 0; gy < g->h; gy++) {
      int py = y + g->top + gy;
      if (py < c->y0 || py >= c->y1) continue;
      for (gx = 0; gx < g->w; gx++) {
        int px = ox + gx;
        u32 cover = f->bits[g->at + (u32)gy * g->w + (u32)gx];
        if (cover && px >= c->x0 && px < c->x1) put(c, px, py, colour, cover);
      }
    }
    x += adv;
  }
  return x - start;
}
int cv_text(canvas *c, const cv_font *f, float x, float y, int align, u32 colour, const char *utf8)
{
  int w = width_of(f, utf8, 0), at = m_round(x) - (align == CV_CENTRE ? w / 2 : align == CV_RIGHT ? w : 0);
  text_run(c, f, at, m_round(y), colour, utf8, 0);
  return w;
}
int cv_text_fit(canvas *c, const cv_font *f, float x, float y, int align, u32 colour, const char *utf8, int most)
{
  static const char DOTS[] = "\xe2\x80\xa6";
  const char *end = utf8, *next;
  int w = width_of(f, utf8, 0), dots, at, used = 0;
  if (w <= most) return cv_text(c, f, x, y, align, colour, utf8);
  dots = width_of(f, DOTS, 0);
  for (;;) {                                           /* as many whole letters as fit before the dots */
    const cv_glyph *g;
    next = end;
    if (!*next) break;
    g = glyph_of(f, next_code(&next));
    if (used + (g ? advance_of(f, g) : 0) + dots > most) break;
    used += g ? advance_of(f, g) : 0;
    end = next;
  }
  while (end > utf8 && end[-1] == ' ') { end--; used -= advance_of(f, glyph_of(f, ' ')); }
  w = used + dots;
  at = m_round(x) - (align == CV_CENTRE ? w / 2 : align == CV_RIGHT ? w : 0);
  at += text_run(c, f, at, m_round(y), colour, utf8, end);
  text_run(c, f, at, m_round(y), colour, DOTS, 0);
  return w;
}
