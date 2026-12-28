/* SPDX-License-Identifier: MIT
 * Dash - one run on the driver display. See out.h. The order of the steps and the cautions (look at the layer before
 * touching it, never NGFX_Hide, never eglTerminate, wipe both buffers at the end) are adapted from the DIM Test of
 * AYastrebov's sensus-slint, apps/dim-test/host/dim.h, MIT; see THIRD-PARTY.md. */
#include "out.h"

/* ---- a line for the log, without a library ---- */
typedef struct { char t[200]; u32 n; } line;
static void s_(line *l, const char *s) { while (*s && l->n < sizeof l->t - 1) l->t[l->n++] = *s++; l->t[l->n] = 0; }
static void u_(line *l, u32 v)
{
  char d[10];
  int n = 0;
  do d[n++] = (char)('0' + v % 10); while (v /= 10);
  while (n && l->n < sizeof l->t - 1) l->t[l->n++] = d[--n];
  l->t[l->n] = 0;
}
static void x_(line *l, u32 v)
{
  int shift = 28, any = 0;
  for (; shift >= 0; shift -= 4) {
    u32 h = (v >> shift) & 15;
    if (!h && !any && shift) continue;
    any = 1;
    if (l->n < sizeof l->t - 1) l->t[l->n++] = (char)(h < 10 ? '0' + h : 'a' + h - 10);
  }
  l->t[l->n] = 0;
}

static const char *const NAMES[OUT_STEPS] = { "idle", "library", "surface", "watch", "display", "config", "context", "window", "current",
                                               "program", "texture", "show", "draw", "wipe", "release", "watch-after" };
const char *out_step_name(int step) { return step >= 0 && step < OUT_STEPS ? NAMES[step] : "?"; }

typedef struct {
  const out_gfx *g;
  void *u;
  out_ctl *ctl;
} run;

static void say(run *r, const char *a) { r->g->log(r->u, a); }
static void at(run *r, int step)
{
  line l = { { 0 }, 0 };
  r->ctl->step = step;
  s_(&l, "step "); u_(&l, (u32)step); s_(&l, " "); s_(&l, out_step_name(step));
  say(r, l.t);
}
/* what failed, with the unit's number for it */
static void failed(run *r, const char *what, u32 number)
{
  line l = { { 0 }, 0 };
  r->ctl->error = number;
  if (!r->ctl->failed_step) r->ctl->failed_step = r->ctl->step;
  s_(&l, what); s_(&l, ": error "); x_(&l, number);
  say(r, l.t);
}
static int egl_failed(run *r, const char *what) { failed(r, what, r->g->egl_error(r->u)); return 0; }
/* 1 if OpenGL has no complaint about what was asked of it since the last look */
static int gl_ok(run *r, const char *what)
{
  u32 e = r->g->gl_error(r->u);
  if (!e) return 1;
  failed(r, what, e);
  return 0;
}

/* anything else than what was read in the code of the 3.2: hands off */
static int is_ours(const out_info *i)
{
  return i->w == OUT_W && i->h == OUT_H && i->shown && i->back && i->shown != i->back && !((i->shown | i->back) & 15)
         && i->shown != 0xffffffffu && i->back != 0xffffffffu;
}

/* how often the picture on display changes without us */
static int watch(run *r, u32 ms)
{
  out_info i = { 0, 0, 0, 0, 0, 0 };
  u32 begin = r->g->ticks(r->u), was;
  int n = 0;
  r->g->info(r->u, &i);
  was = i.shown;
  while (!r->ctl->stop && r->g->ticks(r->u) - begin < ms) {
    r->g->sleep(r->u, 20);
    r->g->info(r->u, &i);
    if (i.shown != was) n++;
    was = i.shown;
  }
  return n;
}

/* Without a texture: frames of plain colour, one inside the other every 20 points, so that the colour at the edge of
 * what can be seen tells how much is hidden. From the outside: white, red, green, blue, yellow, magenta, cyan, grey. */
static void boxes(run *r)
{
  static const u32 COLOUR[8] = { 0xffffff, 0xff2020, 0x20d040, 0x3060ff, 0xffe020, 0xff30ff, 0x20e0e0, 0x808080 };
  int k;
  for (k = 0; k < 8; k++) r->g->box(r->u, k * 20, k * 20, OUT_W - k * 40, OUT_H - k * 40, COLOUR[k]);
  r->g->box(r->u, 160, 160, OUT_W - 320, OUT_H - 320, 0x05070a);
  r->g->box(r->u, OUT_W / 2 - 1, 180, 2, OUT_H - 360, 0xffffff);         /* the middle, upright and level */
  r->g->box(r->u, 180, OUT_H / 2 - 1, OUT_W - 360, 2, 0xffffff);
}

/* 1: went to its end or was asked to stop; 0: something failed */
static int draw(run *r, void *d, void *s, u32 tex, u32 limit_ms)
{
  const out_gfx *g = r->g;
  out_ctl *c = r->ctl;
  out_info i = { 0, 0, 0, 0, 0, 0 };
  u32 begin = g->ticks(r->u), next = begin, was = 0, serial = 0, last = 0, second = 0, in_second = 0, paint_ms = 0, swap_ms = 0;
  int good = 1, loaded = 0;
  line l;
  while (!c->stop) {
    u32 now = g->ticks(r->u), t = now - begin, a, b;
    const u8 *px;
    if (t >= limit_ms) break;
    c->left_s = (int)((limit_ms - t + 999) / 1000);
    g->info(r->u, &i);
    if (c->frames && i.shown != was) c->seen++;          /* the frame before this one is on display */
    was = i.shown;
    a = g->ticks(r->u);
    if (c->plain) boxes(r);
    else {
      px = g->paint(r->u, now, &serial);
      if (!px) { failed(r, "no picture to show", 0); good = 0; break; }
      if (!loaded || serial != last) { g->upload(r->u, OUT_W, OUT_H, px); loaded = 1; last = serial; }
      g->draw(r->u);
    }
    a = g->ticks(r->u) - a;
    if (!gl_ok(r, c->plain ? "drawing the boxes" : "drawing the picture")) { good = 0; break; }
    b = g->ticks(r->u);
    if (!g->swap(r->u, d, s)) { egl_failed(r, "eglSwapBuffers"); good = 0; break; }
    b = g->ticks(r->u) - b;
    if (a > paint_ms) paint_ms = a;
    if (b > swap_ms) swap_ms = b;
    if (a > c->slowest_paint) c->slowest_paint = a;
    if (b > c->slowest_swap) c->slowest_swap = b;
    in_second++;
    if (++c->frames == 1) { l.n = 0; s_(&l, "first frame given: painting and loading "); u_(&l, a); s_(&l, " ms, swap "); u_(&l, b); s_(&l, " ms"); say(r, l.t); }
    if (t / 1000 != second) {                            /* once a second: how it goes */
      l.n = 0;
      s_(&l, "second "); u_(&l, second + 1); s_(&l, ": "); u_(&l, in_second); s_(&l, " frames, slowest painting "); u_(&l, paint_ms);
      s_(&l, " ms, slowest swap "); u_(&l, swap_ms); s_(&l, " ms, seen on display so far "); u_(&l, (u32)c->seen);
      say(r, l.t);
      second = t / 1000; in_second = 0; paint_ms = swap_ms = 0;
    }
    next += OUT_FRAME_MS;
    now = g->ticks(r->u);
    if ((i32)(next - now) > 0) g->sleep(r->u, next - now); else next = now;
  }
  c->left_s = 0;
  l.n = 0;
  s_(&l, "drew "); u_(&l, (u32)c->frames); s_(&l, " frames in "); u_(&l, g->ticks(r->u) - begin); s_(&l, " ms, "); u_(&l, (u32)c->seen);
  s_(&l, " of them seen on display, slowest painting "); u_(&l, c->slowest_paint); s_(&l, " ms, slowest swap "); u_(&l, c->slowest_swap); s_(&l, " ms");
  say(r, l.t);
  (void)tex;
  return good;
}

int out_run(const out_gfx *g, void *u, out_ctl *ctl, u32 limit_ms)
{
  static const char VERTEX[] = "attribute vec2 p; attribute vec2 t; varying vec2 v; void main() { v = t; gl_Position = vec4(p, 0.0, 1.0); }";
  static const char FRAGMENT[] = "precision mediump float; varying vec2 v; uniform sampler2D s; void main() { gl_FragColor = texture2D(s, v); }";
  /* the picture's top left is the display's top left: x, y of the corner and where in the picture it is */
  static const float CORNERS[16] = { -1, -1, 0, 1,   1, -1, 1, 1,   -1, 1, 0, 0,   1, 1, 1, 0 };
  run r = { g, u, ctl };
  out_info i = { 0, 0, 0, 0, 0, 0 };
  void *d = 0, *cfg = 0, *c = 0, *s = 0;
  u32 vs = 0, fs = 0, prog = 0, tex = 0;
  int good = 0, is_current = 0, drew = 0, gone = 1, k;
  line l = { { 0 }, 0 };

  ctl->busy = 1;
  ctl->result = OUT_RUNNING;
  ctl->released = ctl->plain = ctl->frames = ctl->seen = ctl->left_s = ctl->w = ctl->h = ctl->before = ctl->after = 0;
  ctl->error = ctl->slowest_swap = ctl->slowest_paint = 0;
  ctl->failed_step = 0;
  ctl->unwiped = 0;
  s_(&l, "start, for "); u_(&l, limit_ms / 1000); s_(&l, " s at the most");
  say(&r, l.t);

  do {
    at(&r, OUT_LIBRARY);
    if (!g->library(u)) { failed(&r, "GraphicsLib.dll or one of its two functions is missing", 0); break; }

    at(&r, OUT_SURFACE);
    g->info(u, &i);
    ctl->w = i.w; ctl->h = i.h;
    l.n = 0;
    s_(&l, "surface 1: "); u_(&l, (u32)i.w); s_(&l, " x "); u_(&l, (u32)i.h); s_(&l, ", buffers "); x_(&l, i.shown); s_(&l, " and "); x_(&l, i.back);
    say(&r, l.t);
    if (!is_ours(&i)) { failed(&r, "that is not the layer this app is for; nothing was touched", 0); break; }

    at(&r, OUT_WATCH);
    ctl->before = watch(&r, OUT_BEFORE_MS);
    l.n = 0;
    s_(&l, "before: the picture changed "); u_(&l, (u32)ctl->before); s_(&l, " times in "); u_(&l, OUT_BEFORE_MS); s_(&l, " ms");
    say(&r, l.t);
    if (ctl->stop) { good = 1; break; }                  /* asked to stop before anything was taken */

    at(&r, OUT_DISPLAY);
    if (!(d = g->display(u))) { egl_failed(&r, "eglGetDisplay or eglInitialize"); break; }
    at(&r, OUT_CONFIG);
    if (!(cfg = g->config(u, d))) { egl_failed(&r, "eglChooseConfig"); break; }
    at(&r, OUT_CONTEXT);
    if (!(c = g->context(u, d, cfg))) { egl_failed(&r, "eglCreateContext"); break; }

    at(&r, OUT_WINDOW);
    g->info(u, &i);                                      /* the two buffers may have changed places meanwhile */
    if (!is_ours(&i)) { failed(&r, "the layer changed while it was looked at; nothing was touched", 0); break; }
    if (!(s = g->window(u, d, cfg, &i))) { egl_failed(&r, "eglCreateWindowSurface"); break; }

    at(&r, OUT_CURRENT);
    if (!g->current(u, d, s, c)) { egl_failed(&r, "eglMakeCurrent"); break; }
    is_current = 1;
    if (!g->interval(u, d)) { l.n = 0; s_(&l, "eglSwapInterval was refused, error "); x_(&l, g->egl_error(u)); s_(&l, ": going on without it"); say(&r, l.t); }
    g->gl_error(u);                                      /* what was there before us is not ours to answer for */
    g->viewport(u, OUT_W, OUT_H);
    g->plain(u);
    if (!gl_ok(&r, "setting up OpenGL")) break;

    /* The picture as a texture. If the unit will not have the two small programs or the texture, the run goes on with
     * plain boxes: whether the layer can be seen at all is still learnt. */
    at(&r, OUT_PROGRAM);
    vs = g->shader(u, 0, VERTEX);
    fs = vs ? g->shader(u, 1, FRAGMENT) : 0;
    prog = vs && fs ? g->program(u, vs, fs) : 0;
    if (!prog || !gl_ok(&r, "the two shaders")) { ctl->plain = 1; say(&r, "no shader program: plain boxes instead of the picture"); }
    if (!ctl->plain) {
      at(&r, OUT_TEXTURE);
      tex = g->texture(u, OUT_W, OUT_H);
      if (tex) { g->use(u, prog); g->corners(u, CORNERS); }
      if (!tex || !gl_ok(&r, "the texture")) { ctl->plain = 1; say(&r, "no texture: plain boxes instead of the picture"); }
    }
    if (ctl->plain) { ctl->error = 0; ctl->failed_step = 0; g->gl_error(u); }       /* not a failure of the run: it goes on */

    at(&r, OUT_SHOW);
    g->show(u);                                          /* only noted by the unit; the next swap carries it out */
    at(&r, OUT_DRAW);
    drew = 1;
    good = draw(&r, d, s, tex, limit_ms);
  } while (0);

  /* ---- giving back, always in this order, whatever was reached ---- */
  if (is_current && drew) {
    at(&r, OUT_WIPE);
    for (k = 0; k < OUT_WIPES; k++) {                    /* both buffers, and once more in case a frame was lost */
      g->clear(u);
      if (!gl_ok(&r, "wiping")) { good = 0; break; }
      if (!g->swap(u, d, s)) { egl_failed(&r, "eglSwapBuffers while wiping"); good = 0; break; }
    }
    if (k < OUT_WIPES) { ctl->unwiped = 1; say(&r, "the picture could NOT be wiped: it may still be on the driver display"); }
  }
  if (d) at(&r, OUT_RELEASE);
  if (is_current) {
    g->finish(u);
    if (tex) g->drop_texture(u, tex);
    if (prog) g->drop_program(u, prog);
    if (fs) g->drop_shader(u, fs);
    if (vs) g->drop_shader(u, vs);
    g->gl_error(u);
    if (!g->current(u, d, 0, 0)) { egl_failed(&r, "eglMakeCurrent to none"); gone = 0; }
  }
  if (s && !g->drop_window(u, d, s)) { egl_failed(&r, "eglDestroySurface"); gone = 0; }
  if (c && !g->drop_context(u, d, c)) { egl_failed(&r, "eglDestroyContext"); gone = 0; }
  if (!gone) { good = 0; if (!ctl->failed_step) ctl->failed_step = OUT_RELEASE; }
  ctl->released = gone;
  say(&r, gone ? "all that was taken is given back" : "NOT all that was taken could be given back");

  if (good && drew && !ctl->stop) {
    at(&r, OUT_WATCH_AFTER);
    ctl->after = watch(&r, OUT_AFTER_MS);
    l.n = 0;
    s_(&l, "after: the picture changed "); u_(&l, (u32)ctl->after); s_(&l, " times in "); u_(&l, OUT_AFTER_MS); s_(&l, " ms");
    say(&r, l.t);
  }
  l.n = 0;
  if (!good) { s_(&l, "failed at step "); u_(&l, (u32)ctl->failed_step); s_(&l, " "); s_(&l, out_step_name(ctl->failed_step)); }
  else s_(&l, ctl->stop ? "stopped" : "done");
  ctl->result = !good ? OUT_FAILED : ctl->stop ? OUT_STOPPED : OUT_DONE;
  say(&r, l.t);
  ctl->busy = 0;
  return ctl->result;
}
