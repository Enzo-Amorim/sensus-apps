/* SPDX-License-Identifier: MIT
 * THE ONLY FILE THAT SENDS. One message at a time to the controller that owns the car's sound, through the unit's own
 * NDeviceLib.dll, which every Qt program of the unit has loaded already.
 *
 * What a study of that DLL showed, not seen in a car: NSubCpuSystem is an object of two words (a table and a channel).
 * Its constructor makes the channel itself, under a lock, if the program has none yet; the unit's own code makes the
 * object on its stack, sends and drops it, for every message. So does this. NDeviceLibInitializer is NOT called: it
 * makes the same channel and some forty others ahead of time, tells the unit that a program of its own has started,
 * and waits without end for the unit's start. SendCmd copies the bytes, and it waits for the answer of the unit's
 * watcher program without a limit: that is why it runs on the second thread. */
#include "host.h"
#include "unit.h"

enum { CONTROLLER = 1, TO_THE_SOUND = 0xFF01, ROOM = 64 };       /* words for an object of two */

/* The second lock: core/sound.c makes nothing else, and if it ever did, it would end here. */
int packet_fits(const u8 *p, u32 n)
{
  int level;
  if (n != 12 && n != 14) return 0;
  if (p[0] != 0x2F || p[1] != 1 || p[2] != 0x24 || p[3] || p[4]) return 0;        /* 5 and 6 are the running number */
  if (p[7] != 1 || p[9] || p[10] || p[11] != 1) return 0;
  if (n == 12) return p[8] == 0x0C || p[8] == 0x23;
  level = p[13] < 128 ? p[13] : p[13] - 256;
  if (level < SND_LOW || level > SND_HIGH) return 0;
  if (p[8] == 0x06 || p[8] == 0x18) return p[12] == 0x80;                       /* bass, subwoofer */
  return p[8] == 0x1D && p[12] >= 1 && p[12] <= SND_BANDS;
}

static void *(*make)(void *self);
static int (*send_cmd)(void *self, int cpu, DWORD command, const void *bytes, DWORD n);
static void (*drop)(void *self);

static int ready(void)
{
  static int tried;
  HANDLE dll;
  if (tried) return make && send_cmd && drop;
  tried = 1;
  dll = LoadLibraryW(L"NDeviceLib.dll");
  if (!dll) { ihu_log(L"[send] NDeviceLib.dll cannot be loaded: error %u", GetLastError()); return 0; }
  *(void **)&make = (void *)GetProcAddressW(dll, L"??0NSubCpuSystem@@QAA@XZ");
  *(void **)&send_cmd = (void *)GetProcAddressW(dll, L"?SendCmd@NSubCpuSystem@@QAA?AW4NSUBCPU_SEND_RET@@W4NSUB_CPU@@KPAXK@Z");
  *(void **)&drop = (void *)GetProcAddressW(dll, L"??1NSubCpuSystem@@UAA@XZ");
  ihu_log(L"[send] NDeviceLib.dll: constructor %d, SendCmd %d, destructor %d", make != 0, send_cmd != 0, drop != 0);
  return make && send_cmd && drop;
}

int packet_send(const u8 *p, u32 n)
{
  static DWORD object[ROOM];
  static const char digit[] = "0123456789abcdef";
  wchar_t hex[3 * SND_PACKET + 1];
  u32 i;
  int answer;
  if (!packet_fits(p, n)) { ihu_log(L"[send] REFUSED here: %u bytes that are none of the five messages", n); return 0; }
  if (!ready()) return 0;
  for (i = 0; i < n; i++) {
    hex[3 * i] = (wchar_t)digit[p[i] >> 4];
    hex[3 * i + 1] = (wchar_t)digit[p[i] & 15];
    hex[3 * i + 2] = L' ';
  }
  hex[3 * n - 1] = 0;
  ihu_log(L"[send] %s", hex);                            /* before the call: if it never comes back, the log says so */
  memset(object, 0, sizeof object);
  make(object);
  answer = send_cmd(object, CONTROLLER, TO_THE_SOUND, p, n);
  drop(object);
  ihu_log(answer ? L"[send] not taken: %d" : L"[send] taken", answer);
  return answer == 0;
}
