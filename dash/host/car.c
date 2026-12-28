/* SPDX-License-Identifier: MIT
 * Dash - speed, direction and range from QtVictoriaIF.dll, the unit's own library for its apps. The names of its
 * functions are the ones it exports; the layout of the record and of the callback was read in the code of an IHU 3.2.
 * Nothing in this file has been seen working in a car yet. The callback also brings the position: it is not kept. */
#include "host.h"
#include "car.h"

static void *proc(HANDLE dll, const wchar_t *name)
{
  void *p = dll ? GetProcAddressW(dll, name) : 0;
  if (dll && !p) ihu_log(L"[car] no %s", name);
  return p;
}

/* ---- speed and direction: called by the unit from a thread of its own, about twice a second ---- */
static volatile unsigned count, value, at;               /* count: twice the number that came; odd while the others are written */
static void none(void *self) { (void)self; }
static void moved(void *self, int x, int y, unsigned both)
{
  unsigned k = count;
  (void)self; (void)x; (void)y;
  __atomic_store_n(&count, k + 1, __ATOMIC_SEQ_CST);
  __atomic_store_n(&value, both, __ATOMIC_SEQ_CST);
  __atomic_store_n(&at, GetTickCount(), __ATOMIC_SEQ_CST);
  __atomic_store_n(&count, k + 2, __ATOMIC_SEQ_CST);
}
static void *const TABLE[8] = { (void *)none, (void *)none, (void *)none, (void *)moved, (void *)none, (void *)none, (void *)none, (void *)none };
static struct { void *const *table; } listener = { TABLE };

/* ---- the record: two structures in memory that the unit shares ---- */
struct info { int night; unsigned char light, tyre[4], pad[3]; int fuel_unit, speed_unit, dist_unit, fuel_avg, speed_avg, fuel_now, to_empty; };
struct more { unsigned char door[5], window[4], roof; unsigned short climate; unsigned char clean, pad; };
_Static_assert(sizeof(struct info) == 0x28 && sizeof(struct more) == 0xE, "the two records of QVICIFCarSignal");

static struct {
  int looked, on;
  void *(*stat)(void); void (*stat_init)(void *); BOOL (*add)(void *, const void *), (*drop)(void *, const void *); void (*notify)(void *, int);
  void *(*signal)(void); void (*signal_init)(void *); void *(*info)(void *, void *), *(*more)(void *, void *);      /* C++ members that return a structure: this, then where to */
  void *signal_of;
} f;

int car_start(void)
{
  void *o;
  int got = 0;
  if (!f.looked) {
    HANDLE m = LoadLibraryW(L"QtVictoriaIF.dll");
    f.looked = 1;
    if (!m) ihu_log(L"[car] QtVictoriaIF.dll: error %u", GetLastError());
    *(void **)&f.stat = proc(m, L"?GetInstance@QVICIFCarStat@@SAPAV1@XZ");
    *(void **)&f.stat_init = proc(m, L"?Initialize@QVICIFCarStat@@QAAXXZ");
    *(void **)&f.add = proc(m, L"?AddEventCallback@QVICIFCarStat@@QAA_NPBVAbstractQVICIFCarStatCallBack@@@Z");
    *(void **)&f.drop = proc(m, L"?DeleteEventCallback@QVICIFCarStat@@QAA_NPBVAbstractQVICIFCarStatCallBack@@@Z");
    *(void **)&f.notify = proc(m, L"?RequestNotificationSetCarStat@QVICIFCarStat@@QBAXW4QVICIF_NOTIFICATION_SET@1@@Z");
    *(void **)&f.signal = proc(m, L"?GetInstance@QVICIFCarSignal@@SAPAV1@XZ");
    *(void **)&f.signal_init = proc(m, L"?Initialize@QVICIFCarSignal@@QAAXXZ");
    *(void **)&f.info = proc(m, L"?GetInfo@QVICIFCarSignal@@QBA?AUQVICIF_CarSignal_Info@@XZ");
    *(void **)&f.more = proc(m, L"?GetInfoExtension@QVICIFCarSignal@@QBA?AUQVICIF_CarSignal_Info_Extension@@XZ");
  }
  if (f.signal && f.signal_init && f.info && f.more) {
    if (!f.signal_of && (f.signal_of = f.signal()) != 0) f.signal_init(f.signal_of);
    if (f.signal_of) got |= 2;
  }
  if (!f.on && f.stat && f.stat_init && f.add && f.drop && f.notify && (o = f.stat()) != 0) {
    __atomic_store_n(&count, 0, __ATOMIC_SEQ_CST);
    f.stat_init(o);
    if (f.add(o, &listener) & 0xff) { f.on = 1; f.notify(o, 1); }
  }
  if (f.on) got |= 1;
  ihu_log(L"[car] asked: %d", got);
  return got;
}
void car_stop(void)
{
  void *o = f.on ? f.stat() : 0;
  if (!o) return;
  f.notify(o, 0);
  f.drop(o, &listener);
  f.on = 0;
  ihu_log(L"[car] stopped after %u speeds", count / 2);
}
unsigned car_motion(unsigned *ticks, unsigned *speed, unsigned *direction)
{
  for (;;) {
    unsigned a = __atomic_load_n(&count, __ATOMIC_SEQ_CST), v = __atomic_load_n(&value, __ATOMIC_SEQ_CST);
    *ticks = __atomic_load_n(&at, __ATOMIC_SEQ_CST);
    *speed = v >> 16; *direction = v & 0xffff;
    if (!(a & 1) && a == __atomic_load_n(&count, __ATOMIC_SEQ_CST)) return a / 2;
    Sleep(1);
  }
}
int car_read(car_record *to)
{
  struct info i = { 0 };
  struct more m = { { 0 }, { 0 }, 0, 0, 0, 0 };
  int k;
  if (!f.signal_of) return 0;
  f.info(f.signal_of, &i);
  f.more(f.signal_of, &m);
  to->range = i.to_empty; to->range_unit = i.dist_unit;
  to->fuel_unit = i.fuel_unit; to->fuel_avg = i.fuel_avg; to->fuel_now = i.fuel_now;
  for (k = 0; k < 5; k++) to->door[k] = m.door[k];
  for (k = 0; k < 4; k++) to->tyre[k] = i.tyre[k];
  to->roof = m.roof;
  return 1;
}
