/* SPDX-License-Identifier: MIT
 * Dash - the unit's side of core/out.h: each entry of the table is the unit's own function, and a run goes on in a
 * thread of its own with an OpenGL context of its own (Qt has the GUI thread's).
 *
 * Which functions, with which arguments, and the shape of the two records (what NGFX_GetSurfaceInfo fills in, what
 * eglCreateWindowSurface is given) are those of the DIM Test of AYastrebov's sensus-slint, apps/dim-test/host/dim.h,
 * MIT, read there in the code of an IHU 3.2. The texture, the two shaders and the table are new here. NGFX_Hide and
 * eglTerminate are never called: the navigation shares the first, Qt's display in this process the second. */
#include "host.h"
#include <ihu/egl.h>
#include <ihu/gles2.h>
#include "out.h"
#include "dash.h"
#include "gfx_unit.h"

/* ---- the painter is used by two threads: the run paints, the GUI thread tells it the time and the page ---- */
static volatile int painter;
void core_lock(void) { while (__atomic_exchange_n(&painter, 1, __ATOMIC_ACQUIRE)) Sleep(1); }
void core_unlock(void) { __atomic_store_n(&painter, 0, __ATOMIC_RELEASE); }

static void (*ngfx_info)(int, unsigned, out_info *);
static void (*ngfx_show)(unsigned);
struct window { int w, h; DWORD first, second; int spare[8]; };          /* the window layer reads four words; Qt's plugin gives a larger one too */

static u32 u_ticks(void *u) { (void)u; return GetTickCount(); }
static void u_sleep(void *u, u32 ms) { (void)u; Sleep(ms); }
static void u_log(void *u, const char *line)
{
  wchar_t w[220];
  unsigned i = 0;
  (void)u;
  for (; line[i] && i < 219; i++) w[i] = (unsigned char)line[i] < 128 ? (wchar_t)line[i] : L'?';
  w[i] = 0;
  ihu_log(L"[dim] %s", w);
}
static const u8 *u_paint(void *u, u32 ticks, u32 *serial)
{
  const u8 *px;
  (void)u;
  core_lock();
  px = dash_frame(ticks, serial);
  core_unlock();
  return px;                                             /* only this thread paints, so the picture stays as it is until the next call */
}

static int u_library(void *u)
{
  HANDLE dll = LoadLibraryW(L"GraphicsLib.dll");
  (void)u;
  if (!dll) { ihu_log(L"[dim] GraphicsLib.dll: error %u", GetLastError()); return 0; }
  *(void **)&ngfx_info = (void *)GetProcAddressW(dll, L"NGFX_GetSurfaceInfo");
  *(void **)&ngfx_show = (void *)GetProcAddressW(dll, L"NGFX_Show");
  return ngfx_info && ngfx_show;
}
static void u_info(void *u, out_info *i) { (void)u; ngfx_info(0, 1, i); }
static void u_show(void *u) { (void)u; ngfx_show(1); }
/* The unit's own copy that ends with "no" instead of ending the program if the memory cannot be read. */
static int u_read(void *u, u32 from, u8 *to, u32 n)
{
  static int looked;
  static BOOL (*copy)(void *, const void *, DWORD);
  (void)u;
  if (!looked) { HANDLE dll = LoadLibraryW(L"coredll.dll"); looked = 1; if (dll) *(void **)&copy = (void *)GetProcAddressW(dll, L"CeSafeCopyMemory"); }
  if (!copy) { ihu_log(L"[dim] no CeSafeCopyMemory"); return 0; }
  return copy(to, (const void *)from, n) != 0;
}

static void *u_display(void *u)
{
  EGLDisplay d = eglGetDisplay(EGL_DEFAULT_DISPLAY);
  (void)u;
  return d && eglInitialize(d, 0, 0) ? (void *)d : 0;
}
static void *u_config(void *u, void *d)
{
  static const EGLint WANT[] = { EGL_BUFFER_SIZE, 32, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_SURFACE_TYPE, EGL_WINDOW_BIT,
                                 EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT, EGL_NONE };
  EGLConfig config = 0;
  EGLint n = 0;
  (void)u;
  return eglChooseConfig((EGLDisplay)d, WANT, &config, 1, &n) && n >= 1 ? (void *)config : 0;
}
static void *u_context(void *u, void *d, void *cfg)
{
  static const EGLint ES2[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
  (void)u;
  return (void *)eglCreateContext((EGLDisplay)d, (EGLConfig)cfg, EGL_NO_CONTEXT, ES2);
}
static void *u_window(void *u, void *d, void *cfg, const out_info *i)
{
  static struct window w;                                /* EGL keeps the address */
  (void)u;
  w.w = i->w; w.h = i->h; w.first = i->shown; w.second = i->back;
  return (void *)eglCreateWindowSurface((EGLDisplay)d, (EGLConfig)cfg, (EGLNativeWindowType)&w, 0);
}
static int u_current(void *u, void *d, void *s, void *c)
{
  (void)u;
  return eglMakeCurrent((EGLDisplay)d, s ? (EGLSurface)s : EGL_NO_SURFACE, s ? (EGLSurface)s : EGL_NO_SURFACE, c ? (EGLContext)c : EGL_NO_CONTEXT) != 0;
}
static int u_interval(void *u, void *d) { (void)u; return eglSwapInterval((EGLDisplay)d, 1) != 0; }
static int u_swap(void *u, void *d, void *s) { (void)u; return eglSwapBuffers((EGLDisplay)d, (EGLSurface)s) != 0; }
static int u_drop_window(void *u, void *d, void *s) { (void)u; return eglDestroySurface((EGLDisplay)d, (EGLSurface)s) != 0; }
static int u_drop_context(void *u, void *d, void *c) { (void)u; return eglDestroyContext((EGLDisplay)d, (EGLContext)c) != 0; }
static u32 u_egl_error(void *u) { (void)u; return (u32)eglGetError(); }

static u32 u_gl_error(void *u) { (void)u; return (u32)glGetError(); }
static void u_viewport(void *u, int w, int h) { (void)u; glViewport(0, 0, w, h); }
static void u_plain(void *u)
{
  (void)u;
  glDisable(GL_SCISSOR_TEST); glDisable(GL_BLEND); glDisable(GL_DEPTH_TEST); glDisable(GL_STENCIL_TEST); glDisable(GL_CULL_FACE);
}
static void complaint(const wchar_t *what, const char *text)
{
  wchar_t w[160];
  unsigned i = 0;
  for (; text[i] && i < 159; i++) w[i] = (unsigned char)text[i] >= 32 && (unsigned char)text[i] < 127 ? (wchar_t)text[i] : L' ';
  w[i] = 0;
  ihu_log(L"[dim] %s: %s", what, w);
}
static u32 u_shader(void *u, int fragment, const char *text)
{
  GLuint s = glCreateShader(fragment ? GL_FRAGMENT_SHADER : GL_VERTEX_SHADER);
  GLint good = 0;
  char said[160] = { 0 };
  (void)u;
  if (!s) return 0;
  glShaderSource(s, 1, &text, 0);
  glCompileShader(s);
  glGetShaderiv(s, GL_COMPILE_STATUS, &good);
  if (good) return s;
  glGetShaderInfoLog(s, sizeof said - 1, 0, said);
  complaint(fragment ? L"the fragment shader did not compile" : L"the vertex shader did not compile", said);
  glDeleteShader(s);
  return 0;
}
static u32 u_program(void *u, u32 vertex, u32 fragment)
{
  GLuint p = glCreateProgram();
  GLint good = 0;
  char said[160] = { 0 };
  (void)u;
  if (!p) return 0;
  glAttachShader(p, vertex);
  glAttachShader(p, fragment);
  glBindAttribLocation(p, 0, "p");
  glBindAttribLocation(p, 1, "t");
  glLinkProgram(p);
  glGetProgramiv(p, GL_LINK_STATUS, &good);
  if (good) return p;
  glGetProgramInfoLog(p, sizeof said - 1, 0, said);
  complaint(L"the shader program did not link", said);
  glDeleteProgram(p);
  return 0;
}
static void u_use(void *u, u32 program)
{
  (void)u;
  glUseProgram(program);
  glUniform1i(glGetUniformLocation(program, "s"), 0);
}
static u32 u_texture(void *u, int w, int h)
{
  GLuint t = 0;
  (void)u;
  glGenTextures(1, &t);
  if (!t) return 0;
  glActiveTexture(GL_TEXTURE0);
  glBindTexture(GL_TEXTURE_2D, t);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);     /* point for point: 640 x 480 into 640 x 480 */
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);   /* a size that is no power of two allows nothing else */
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
  glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
  glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, 0);
  return t;
}
static void u_upload(void *u, int w, int h, const u8 *rgba) { (void)u; glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, rgba); }
static void u_corners(void *u, const float *xyuv)
{
  (void)u;
  glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 16, xyuv);
  glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 16, xyuv + 2);
  glEnableVertexAttribArray(0);
  glEnableVertexAttribArray(1);
}
static void u_draw(void *u) { (void)u; glDrawArrays(GL_TRIANGLE_STRIP, 0, 4); }
static void u_box(void *u, int x, int y, int w, int h, u32 rgb)
{
  (void)u;
  glEnable(GL_SCISSOR_TEST);
  glScissor(x, OUT_H - y - h, w, h);                     /* from the top left */
  glClearColor((float)((rgb >> 16) & 255) / 255, (float)((rgb >> 8) & 255) / 255, (float)(rgb & 255) / 255, 1);
  glClear(GL_COLOR_BUFFER_BIT);
}
static void u_clear(void *u)
{
  (void)u;
  glDisable(GL_SCISSOR_TEST);
  glClearColor(0, 0, 0, 0);
  glClear(GL_COLOR_BUFFER_BIT);
}
static void u_finish(void *u) { (void)u; glFinish(); }
static void u_drop_texture(void *u, u32 t) { GLuint n = t; (void)u; glDeleteTextures(1, &n); }
static void u_drop_program(void *u, u32 p) { (void)u; glDeleteProgram(p); }
static void u_drop_shader(void *u, u32 s) { (void)u; glDeleteShader(s); }

static const out_gfx UNIT = {
  u_ticks, u_sleep, u_log, u_paint, u_library, u_info, u_show, u_read,
  u_display, u_config, u_context, u_window, u_current, u_interval, u_swap, u_drop_window, u_drop_context, u_egl_error,
  u_gl_error, u_viewport, u_plain, u_shader, u_program, u_use, u_texture, u_upload, u_corners, u_draw, u_box, u_clear, u_finish,
  u_drop_texture, u_drop_program, u_drop_shader
};

/* ---- one run at a time, in its thread ---- */
static out_ctl ctl;
static u32 limit;
static DWORD thread(void *arg) { (void)arg; out_run(&UNIT, 0, &ctl, limit); return 0; }

int gfx_start(u32 limit_ms)
{
  HANDLE t;
  if (ctl.busy) return 0;
  limit = limit_ms;
  ctl.stop = 0;
  ctl.busy = 1;                                          /* before the thread runs: whoever asks next must see it */
  ctl.result = OUT_RUNNING;
  ctl.step = OUT_IDLE;
  t = CreateThread(0, 0, thread, 0, 0, 0);
  if (!t) { ihu_log(L"[dim] no thread: error %u", GetLastError()); ctl.busy = 0; ctl.result = OUT_FAILED; return 0; }
  CloseHandle(t);
  return 1;
}
void gfx_stop(void) { if (ctl.busy) ctl.stop = 1; }
int gfx_busy(void) { return ctl.busy; }
void gfx_status(out_ctl *to)
{
  to->stop = ctl.stop; to->busy = ctl.busy; to->step = ctl.step; to->result = ctl.result; to->released = ctl.released; to->plain = ctl.plain;
  to->frames = ctl.frames; to->seen = ctl.seen; to->drawn_s = ctl.drawn_s; to->others = ctl.others; to->w = ctl.w; to->h = ctl.h; to->error = ctl.error;
  to->failed_step = ctl.failed_step; to->before = ctl.before; to->after = ctl.after; to->slowest_swap = ctl.slowest_swap; to->slowest_paint = ctl.slowest_paint;
  to->unwiped = ctl.unwiped; to->restored = ctl.restored;
}
