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

/* ---- the picture that was there before us, put back at the end ----
 * The navigation draws its map only when the map moves: a layer that is wiped while the car stands stays black. So the
 * buffer on display is copied before anything is taken. In which order the unit keeps the colours of a point, and
 * whether its rows go down or up, is not assumed: at the end a nearly black picture with three known fields is shown
 * first and looked up in the same memory. If it is not found there just as it was drawn, nothing is put back. */
enum { BYTES = OUT_W * OUT_H * 4, FIELD = 80, FIELD_Y = 80, FAINT = 16 };
static u8 kept[BYTES], work[BYTES];
static const int FIELD_X[3] = { 80, 240, 400 };           /* red, green, blue */

static void fields(u8 *px)
{
  int i, k, x, y;
  for (i = 0; i < BYTES; i++) px[i] = (i & 3) == 3 ? 255 : 0;
  for (k = 0; k < 3; k++) for (y = FIELD_Y; y < FIELD_Y + FIELD; y++) for (x = FIELD_X[k]; x < FIELD_X[k] + FIELD; x++) px[(y * OUT_W + x) * 4 + k] = FAINT;
}
/* is the memory the picture of fields(), with its bytes in this order and its rows this way round? */
static int fits(const u8 *mem, const int *order, int up)
{
  int x, y, k;
  for (y = 4; y < OUT_H; y += 8) for (x = 4; x < OUT_W; x += 8) {
    const u8 *p = mem + ((up ? OUT_H - 1 - y : y) * OUT_W + x) * 4;
    for (k = 0; k < 3; k++) {
      int lit = y >= FIELD_Y && y < FIELD_Y + FIELD && x >= FIELD_X[k] && x < FIELD_X[k] + FIELD, v = p[order[k]];
      if (lit ? v < FAINT - 4 || v > FAINT + 4 : v > 4) return 0;
    }
    if (p[order[3]] < 251) return 0;
  }
  return 1;
}
static int learn(const u8 *mem, int *order, int *up)
{
  static const u8 ORDERS[4][4] = { { 0, 1, 2, 3 }, { 2, 1, 0, 3 }, { 1, 2, 3, 0 }, { 3, 2, 1, 0 } };      /* where red, green, blue and alpha lie */
  int o, k;
  for (o = 0; o < 4; o++) for (*up = 0; *up < 2; ++*up) {
    for (k = 0; k < 4; k++) order[k] = ORDERS[o][k];
    if (fits(mem, order, *up)) return 1;
  }
  return 0;
}
static int give(run *r, void *d, void *s, const u8 *px)      /* into both buffers, and once more in case a frame was lost */
{
  int k;
  r->g->upload(r->u, OUT_W, OUT_H, px);
  for (k = 0; k < OUT_WIPES; k++) { r->g->draw(r->u); if (!gl_ok(r, "putting the picture back") || !r->g->swap(r->u, d, s)) return 0; }
  return 1;
}
/* 1: what was there before is on the layer again */
static int put_back(run *r, void *d, void *s)
{
  const out_gfx *g = r->g;
  out_info i = { 0, 0, 0, 0, 0, 0 };
  int order[4], up = 0, k, x, y;
  fields(work);
  if (!give(r, d, s, work)) return 0;
  g->finish(r->u);
  g->sleep(r->u, OUT_SETTLE_MS);
  g->info(r->u, &i);
  if (!is_ours(&i)) return 0;
  if (!(g->read(r->u, i.shown, work, BYTES) && learn(work, order, &up)) && !(g->read(r->u, i.back, work, BYTES) && learn(work, order, &up))) {
    say(r, "our own picture was not found in the layer's memory: the map is not put back");
    return 0;
  }
  for (y = 0; y < OUT_H; y++) for (x = 0; x < OUT_W; x++) {
    const u8 *from = kept + ((up ? OUT_H - 1 - y : y) * OUT_W + x) * 4;
    u8 *to = work + (y * OUT_W + x) * 4;
    for (k = 0; k < 4; k++) to[k] = from[order[k]];
  }
  return give(r, d, s, work);
}

/* 1: went to its end or was asked to stop; 0: something failed */
static int draw(run *r, void *d, void *s, u32 tex, u32 limit_ms)
{
  const out_gfx *g = r->g;
  out_ctl *c = r->ctl;
  out_info i = { 0, 0, 0, 0, 0, 0 };
  u32 begin = g->ticks(r->u), next = begin, was = 0, ours = 0, serial = 0, last = 0, told = 0, told_at = 0, since = 0, paint_ms = 0, swap_ms = 0;
  int good = 1, loaded = 0, others = 0, again = 0, looks;
  line l;
  while (!c->stop) {
    u32 now = g->ticks(r->u), t = now - begin, a, b;
    const u8 *px;
    if (limit_ms && t >= limit_ms) break;
    c->drawn_s = (int)(t / 1000);
    g->info(r->u, &i);
    if (c->frames && i.shown != was) c->seen++;          /* the frame before this one is on display */
    if (ours && !again && i.shown != ours) c->others++;  /* somebody drew since the last look; the frame that comes now is over it */
    ours = 0;
    was = i.shown;
    a = g->ticks(r->u);
    if (c->plain) boxes(r);
    else {
      if (!again || !loaded) {                           /* again: only given once more, the picture is still loaded */
        px = g->paint(r->u, now, &serial);
        if (!px) { failed(r, "no picture to show", 0); good = 0; break; }
        if (!loaded || serial != last) { g->upload(r->u, OUT_W, OUT_H, px); loaded = 1; last = serial; }
      }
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
    since++;
    if (++c->frames == 1) { l.n = 0; s_(&l, "first frame given: painting and loading "); u_(&l, a); s_(&l, " ms, swap "); u_(&l, b); s_(&l, " ms"); say(r, l.t); }
    if (t - told_at >= (told < OUT_REPORTS ? 1000 : OUT_REPORT_MS)) {     /* how it goes: often at first, then rarely, for this can take hours */
      l.n = 0;
      s_(&l, "second "); u_(&l, t / 1000); s_(&l, ": "); u_(&l, since); s_(&l, " frames, slowest painting "); u_(&l, paint_ms);
      s_(&l, " ms, slowest swap "); u_(&l, swap_ms); s_(&l, " ms, seen on display so far "); u_(&l, (u32)c->seen);
      s_(&l, ", drawn over by others "); u_(&l, (u32)(c->others - others));
      say(r, l.t);
      told++; told_at = t; since = 0; paint_ms = swap_ms = 0; others = c->others;
    }
    /* Until the next frame is due: is it still our picture that is shown? The navigation draws into the same two
     * buffers when its map moves. Then ours is given again at once, and it is counted. The first look comes a little
     * after the swap, when the unit has carried it out. */
    next += OUT_FRAME_MS;
    again = 0;
    for (looks = 0; !c->stop; looks++) {
      now = g->ticks(r->u);
      if ((i32)(next - now) <= 0) break;
      g->sleep(r->u, next - now < OUT_LOOK_MS ? next - now : OUT_LOOK_MS);
      g->info(r->u, &i);
      if (!looks) ours = i.shown;
      else if (i.shown != ours) { c->others++; again = 1; next = g->ticks(r->u); break; }
    }
    now = g->ticks(r->u);
    if ((i32)(next - now) < 0) next = now;               /* late: from here on, and not several at once */
  }
  l.n = 0;
  s_(&l, "drew "); u_(&l, (u32)c->frames); s_(&l, " frames in "); u_(&l, g->ticks(r->u) - begin); s_(&l, " ms, "); u_(&l, (u32)c->seen);
  s_(&l, " of them seen on display, drawn over by others "); u_(&l, (u32)c->others); s_(&l, " times, slowest painting "); u_(&l, c->slowest_paint); s_(&l, " ms, slowest swap "); u_(&l, c->slowest_swap); s_(&l, " ms");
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
  int good = 0, is_current = 0, drew = 0, gone = 1, have = 0, k;
  line l = { { 0 }, 0 };

  ctl->busy = 1;
  ctl->result = OUT_RUNNING;
  ctl->released = ctl->plain = ctl->frames = ctl->seen = ctl->drawn_s = ctl->others = ctl->restored = ctl->w = ctl->h = ctl->before = ctl->after = 0;
  ctl->error = ctl->slowest_swap = ctl->slowest_paint = 0;
  ctl->failed_step = 0;
  ctl->unwiped = 0;
  if (limit_ms) { s_(&l, "start, for "); u_(&l, limit_ms / 1000); s_(&l, " s at the most"); }
  else s_(&l, "start, until it is asked to stop");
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
    have = g->read(u, i.shown, kept, BYTES);             /* taking the two buffers clears them */
    if (!have) say(&r, "the picture on display could not be copied: it will not be put back");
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
    if (good && have && !ctl->plain) {
      ctl->restored = put_back(&r, d, s);
      if (ctl->restored) say(&r, "what was there before is put back");
      else { ctl->error = 0; ctl->failed_step = 0; g->gl_error(u); }                 /* then it is wiped, as without a copy; the wipe says if that fails */
    }
    for (k = ctl->restored ? OUT_WIPES : 0; k < OUT_WIPES; k++) {        /* both buffers, and once more in case a frame was lost */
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
