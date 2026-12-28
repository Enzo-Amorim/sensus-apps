/* SPDX-License-Identifier: MIT
 * Dash - the way to the driver display, one run of it from taking the layer to giving it back.
 *
 * The order of the steps, what is asked of the unit and what is never asked (NGFX_Hide, eglTerminate) are those of
 * the DIM Test of AYastrebov's sensus-slint (apps/dim-test/host/dim.h, MIT), which read them in the code of an IHU 3.2:
 * "surface 1" of GraphicsLib.dll, 640 x 480, the layer on which the navigation draws its map for the 12.3-inch driver
 * display. New here: the picture is our own, handed over as one texture, and every call goes through a table, so that
 * a test on a PC can make each of them fail and see that all that was taken is given back, in the same order.
 *
 * out_run() is the whole of it and returns when it is over. On the unit it runs in a thread of its own, with an OpenGL
 * context of its own; nothing here knows of threads, the table's sleep and clock are all it has of time. */
#pragma once
#include "canvas.h"

enum { OUT_W = 640, OUT_H = 480, OUT_BEFORE_MS = 1000, OUT_AFTER_MS = 1000, OUT_FRAME_MS = 80, OUT_LOOK_MS = 20, OUT_WIPES = 3, OUT_SETTLE_MS = 60,
       OUT_REPORTS = 10, OUT_REPORT_MS = 60000 };     /* the log: a line a second for the first ten, then one a minute */

/* where a run is; a failed one says at which of these it failed */
enum { OUT_IDLE, OUT_LIBRARY, OUT_SURFACE, OUT_WATCH, OUT_DISPLAY, OUT_CONFIG, OUT_CONTEXT, OUT_WINDOW, OUT_CURRENT,
       OUT_PROGRAM, OUT_TEXTURE, OUT_SHOW, OUT_DRAW, OUT_WIPE, OUT_RELEASE, OUT_WATCH_AFTER, OUT_STEPS };
enum { OUT_NONE, OUT_RUNNING, OUT_DONE, OUT_STOPPED, OUT_FAILED };

/* what NGFX_GetSurfaceInfo(0, 1, ...) fills in: the third word after the size is the buffer on display */
typedef struct { int w, h, zero; u32 shown, back, more; } out_info;

/* Every call the run makes. Those that give an int give 0 for "failed"; those that give a pointer give 0. The words
 * in the comments are the unit's functions behind them (host/gfx_unit.c); a test has its own (pc/shim.c). */
typedef struct {
  u32 (*ticks)(void *u);                                 /* milliseconds that only go forward */
  void (*sleep)(void *u, u32 ms);
  void (*log)(void *u, const char *line);
  /* the picture to show: OUT_W * OUT_H * 4 bytes, red green blue alpha from the top left; *serial changes with it */
  const u8 *(*paint)(void *u, u32 ticks, u32 *serial);

  int (*library)(void *u);                               /* GraphicsLib.dll with NGFX_GetSurfaceInfo and NGFX_Show */
  void (*info)(void *u, out_info *i);                    /* NGFX_GetSurfaceInfo(0, 1, i) */
  void (*show)(void *u);                                 /* NGFX_Show(1) */
  /* CeSafeCopyMemory: n bytes of a buffer of the layer, at the address that info gave; 0 if they cannot be read */
  int (*read)(void *u, u32 from, u8 *to, u32 n);

  void *(*display)(void *u);                             /* eglGetDisplay, eglInitialize */
  void *(*config)(void *u, void *d);                     /* eglChooseConfig: 8 bits each of red, green, blue, alpha; a window; OpenGL ES 2 */
  void *(*context)(void *u, void *d, void *cfg);         /* eglCreateContext */
  void *(*window)(void *u, void *d, void *cfg, const out_info *i);       /* eglCreateWindowSurface on the layer's two buffers */
  int (*current)(void *u, void *d, void *s, void *c);    /* eglMakeCurrent; s and c 0: none */
  int (*interval)(void *u, void *d);                     /* eglSwapInterval(d, 1) */
  int (*swap)(void *u, void *d, void *s);                /* eglSwapBuffers */
  int (*drop_window)(void *u, void *d, void *s);         /* eglDestroySurface */
  int (*drop_context)(void *u, void *d, void *c);        /* eglDestroyContext */
  u32 (*egl_error)(void *u);                             /* eglGetError */

  u32 (*gl_error)(void *u);                              /* glGetError: 0 if none */
  void (*viewport)(void *u, int w, int h);               /* glViewport(0, 0, w, h) */
  void (*plain)(void *u);                                /* glDisable of scissor, blend, depth, stencil, cull, dither */
  u32 (*shader)(void *u, int fragment, const char *text);/* glCreateShader, glShaderSource, glCompileShader; 0: it did not compile */
  u32 (*program)(void *u, u32 vertex, u32 fragment);     /* glCreateProgram, attach both, bind "p" to 0 and "t" to 1, link; 0: no */
  void (*use)(void *u, u32 program);                     /* glUseProgram, and the sampler "s" set to unit 0 */
  u32 (*texture)(void *u, int w, int h);                 /* glGenTextures, bind, no repeat, no mipmap, glTexImage2D without a picture */
  void (*upload)(void *u, int w, int h, const u8 *rgba); /* glTexSubImage2D of all of it */
  void (*corners)(void *u, const float *xyuv);           /* glVertexAttribPointer and glEnableVertexAttribArray for 0 and 1: four corners, x y u v each */
  void (*draw)(void *u);                                 /* glDrawArrays(GL_TRIANGLE_STRIP, 0, 4) */
  void (*box)(void *u, int x, int y, int w, int h, u32 rgb);     /* scissor from the top left, glClearColor, glClear */
  void (*clear)(void *u);                                /* scissor off, glClearColor(0, 0, 0, 0), glClear */
  void (*finish)(void *u);                               /* glFinish */
  void (*drop_texture)(void *u, u32 t);
  void (*drop_program)(void *u, u32 p);
  void (*drop_shader)(void *u, u32 s);
} out_gfx;

/* What the two sides share while a run goes on. The run writes all but `stop`, which the other side sets to ask for
 * the end; all are single words, read and written whole. */
typedef struct {
  volatile int stop;
  volatile int busy;           /* 1 from out_run's first line to its last */
  volatile int step, result;   /* OUT_ of both kinds */
  volatile int released;       /* 1: all that was taken was given back; 0 after a run only if giving back failed too */
  volatile int plain;          /* 1: no texture could be had, the frame of boxes is shown instead */
  volatile int frames, seen;   /* frames given, and how many of them were found on display afterwards */
  volatile int drawn_s;        /* seconds of drawing so far */
  volatile int others;         /* how often somebody else's picture was found on display while we drew: the navigation, when its map moves */
  volatile int w, h;           /* the layer's size as the unit gave it */
  volatile u32 error;          /* the unit's number for what failed, 0 if it gave none */
  volatile int failed_step;    /* the OUT_ step at which it failed; 0 if it did not */
  volatile int before, after;  /* how often the picture changed without us, before and after */
  volatile u32 slowest_swap, slowest_paint;
  volatile int unwiped;        /* 1: frames were given and the wiping failed: our picture may still be on the layer */
  volatile int restored;       /* 1: what was on the layer before us is there again; 0: it was left see-through, as before 0.2.1 */
} out_ctl;

/* limit_ms: after that long of drawing it ends by itself; 0: only when it is asked to. Gives the OUT_ result, which is in ctl->result too. */
int out_run(const out_gfx *g, void *u, out_ctl *ctl, u32 limit_ms);
const char *out_step_name(int step);
