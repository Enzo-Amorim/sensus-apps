/* SPDX-License-Identifier: MIT
 * A small painter: shapes with smooth edges and text, into a picture in memory. Plain C without a library, so the
 * dashboard's picture is the same, point for point, on a PC and in the car. */
#pragma once

typedef unsigned char u8;
typedef signed char i8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int i32;

typedef struct {
  u8 *px;                    /* w * h * 4 bytes: red, green, blue, alpha; the colours already multiplied by alpha */
  int w, h;
  int x0, y0, x1, y1;        /* only here may be painted: cv_clip. cv_clear does not ask */
} canvas;

typedef struct { u16 code; u8 w, h; i8 left, top; u8 advance; u32 at; } cv_glyph;
typedef struct { const cv_glyph *glyphs; u16 count; const u8 *bits; u8 size, ascent, descent, digit; } cv_font;
extern const cv_font FONT_S, FONT_M, FONT_L, FONT_XL;
extern const cv_font SPORT_SANS, SPORT_SANS_M, SPORT_SERIF, SPORT_SERIF_M, SPORT_GEAR, SPORT_KANJI, SPORT_KANJI_L;     /* each has only the letters that sport.c needs */

/* Colours are 0xAARRGGBB. Angles are degrees, clockwise, 0 at the top, as on a compass. */
enum { CV_LEFT, CV_CENTRE, CV_RIGHT };

void cv_clear(canvas *c, u32 colour);
void cv_box(canvas *c, float x, float y, float w, float h, float round, u32 colour);
void cv_line(canvas *c, float x0, float y0, float x1, float y1, float width, u32 colour);
void cv_disc(canvas *c, float x, float y, float r, u32 colour);
void cv_ring(canvas *c, float x, float y, float r_in, float r_out, float from, float to, u32 colour);   /* to - from >= 360: all round */
void cv_triangle(canvas *c, float ax, float ay, float bx, float by, float cx, float cy, u32 colour);
/* A shape with 3 to 8 corners that bulges outwards everywhere: x, y, x, y ... either way round. cv_poly_line paints a
 * band of that width along its inner edge. */
void cv_poly(canvas *c, const float *xy, int corners, u32 colour);
void cv_poly_line(canvas *c, const float *xy, int corners, float width, u32 colour);
void cv_clip(canvas *c, int x, int y, int w, int h);       /* cv_clip(c, 0, 0, c->w, c->h): everywhere again */
/* y is the baseline. Digits all take the width of the widest, so that a number does not jump as it changes. Returns the width. */
int cv_text(canvas *c, const cv_font *f, float x, float y, int align, u32 colour, const char *utf8);
int cv_text_width(const cv_font *f, const char *utf8);
/* the same, cut with "…" if wider than most */
int cv_text_fit(canvas *c, const cv_font *f, float x, float y, int align, u32 colour, const char *utf8, int most);

/* the little mathematics the painter and the dashboard need; no library on the unit */
float m_sin(float degrees);
float m_cos(float degrees);
float m_sqrt(float v);
float m_atan2(float y, float x);          /* degrees, -180..180 */
float m_abs(float v);
/* How long ago it was. What the car tells is stamped on another thread than the one that paints, so a stamp can lie a
 * moment after the picture's own: that is 0, and not the 49 days that the difference of two u32 would give. */
static inline u32 since(u32 now, u32 then) { i32 d = (i32)(now - then); return d > 0 ? (u32)d : 0; }
int m_round(float v);
