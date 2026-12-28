/* SPDX-License-Identifier: MIT */
/* The car's position and the unit's clock, taken from AYastrebov's sensus-slint, apps/slint-showcase/host/net/net.c,
 * commit 4fe9b8f (MIT): only these parts of that file, unchanged but for the log's "[gps]" where it said "[net]".
 * Nothing of its network code is here: Dash has no network. The position interface was seen working in a car with
 * Nearby on Wikipedia (2020 S60 T8, IHU 3.2, 27 Dec 2026). The position is never logged. */
#include "host.h"
#include "gps.h"

static void *proc(HANDLE dll, const wchar_t *name)
{
  void *p = dll ? GetProcAddressW(dll, name) : 0;
  if (dll && !p) ihu_log(L"[gps] no %s", name);
  return p;
}
static HANDLE library(const wchar_t *name)
{
  HANDLE h = LoadLibraryW(name);
  if (!h) ihu_log(L"[gps] %s: error %u", name, GetLastError());
  return h;
}

static void nothing(void *self) { (void)self; }
#define N (void *)nothing

static HANDLE coredll(void) { static HANDLE h; if (!h) h = library(L"coredll.dll"); return h; }
int net_clock(unsigned short *t)
{
  void (*get)(unsigned short *);
  *(void **)&get = proc(coredll(), L"GetSystemTime");
  if (get) get(t);
  return get != 0;
}

static struct { int state; void *(*instance)(void); void (*init)(void *); BOOL (*on)(void *, void *), (*off)(void *), (*request)(void *, int); } loc;
static volatile int fix_x, fix_y;
static volatile unsigned fix_n;                          /* twice the count; odd while the two are written */
/* 24 bytes by value, longitude and latitude first; the unit calls from a thread of its own */
static void fix(void *self, int x, int y, unsigned a, unsigned b, unsigned c, unsigned d, const void *satellites, int n)
{
  (void)self; (void)a; (void)b; (void)c; (void)d; (void)satellites; (void)n;
  unsigned k = fix_n;
  __atomic_store_n(&fix_n, k + 1, __ATOMIC_SEQ_CST);
  __atomic_store_n(&fix_x, x, __ATOMIC_SEQ_CST);
  __atomic_store_n(&fix_y, y, __ATOMIC_SEQ_CST);
  __atomic_store_n(&fix_n, k + 2, __ATOMIC_SEQ_CST);
}
static void *const loc_table[24] = { N, (void *)fix, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N };
static struct { void *const *table; } loc_callback = { loc_table };

int gps_start(void)
{
  if (!loc.state) {
    HANDLE m = library(L"QtVictoriaIF.dll");
    *(void **)&loc.instance = proc(m, L"?GetInstance@QVICIFLocation@@SAPAV1@XZ");
    *(void **)&loc.init = proc(m, L"?Initialize@QVICIFLocation@@QAAXXZ");
    *(void **)&loc.on = proc(m, L"?SetOnEventCallback@QVICIFLocation@@QAA_NPAVAbstractQVICIFLocationCallback@@@Z");
    *(void **)&loc.off = proc(m, L"?SetOffEventCallback@QVICIFLocation@@QAA_NXZ");
    *(void **)&loc.request = proc(m, L"?RequestGNSSData@QVICIFLocation@@QBA_N_N@Z");
    loc.state = loc.instance && loc.init && loc.on && loc.off && loc.request ? 1 : 2;
  }
  void *o = loc.state == 1 ? loc.instance() : 0;
  if (!o) return 0;
  __atomic_store_n(&fix_n, 0, __ATOMIC_SEQ_CST);
  loc.init(o);
  int on = loc.on(o, &loc_callback) & 0xff, asked = loc.request(o, 1) & 0xff;
  ihu_log(L"[gps] asked: %d %d", on, asked);
  if (on && asked) return 1;
  loc.request(o, 0);                                     /* half of it may be running */
  loc.off(o);
  return 0;
}
void gps_stop(void)
{
  void *o = loc.state == 1 ? loc.instance() : 0;
  if (o) { loc.request(o, 0); loc.off(o); ihu_log(L"[gps] stopped after %u positions", fix_n / 2); }
}
unsigned gps_read(int *x, int *y)
{
  for (;;) {
    unsigned a = __atomic_load_n(&fix_n, __ATOMIC_SEQ_CST);
    *x = __atomic_load_n(&fix_x, __ATOMIC_SEQ_CST); *y = __atomic_load_n(&fix_y, __ATOMIC_SEQ_CST);
    if (!(a & 1) && a == __atomic_load_n(&fix_n, __ATOMIC_SEQ_CST)) return a / 2;
    Sleep(1);
  }
}
