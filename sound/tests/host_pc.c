/* SPDX-License-Identifier: MIT
 * The unit as host/send.c, host/player.c and host/glue.c see it, on a PC: for tests/test_host.py, which builds it
 * together with those three files and the core, and gives it the Player's memory and the controller. Built with
 * -fshort-wchar. Sleep is twenty times shorter than it says. */
#include <fcntl.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <ihu/ihu.h>
#include "unit.h"
#include "log.h"

/* ---- set by the test ---- */
int (*fake_read)(u32 at, void *to, u32 n);               /* how many bytes it gives, or -1 */
int (*fake_send)(const u8 *p, u32 n);                    /* what SendCmd returns */
int fake_player = 1, fake_missing, fake_fail;            /* fail: 1 no write, 2 no delete, 4 no rename, 8 no read, 16 half a write */
int open_calls, open_access = -1, closed, made, dropped, wrong;
char logged[1 << 20];

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static void narrow(char *to, const wchar_t *w) { while ((*to = *w == '\\' ? '/' : (char)*w) != 0) { to++; w++; } }
static void put(char **o, char *end, char c) { if (*o < end) *(*o)++ = c; }
static void format(char *out, unsigned most, const wchar_t *f, va_list a)
{
  char *o = out, *end = out + most - 1, d[16], *p;
  for (; *f; f++) {
    if (*f != '%') { put(&o, end, (char)*f); continue; }
    f++;
    if (*f == 's') { const wchar_t *s = va_arg(a, const wchar_t *); while (*s) put(&o, end, (char)*s++); continue; }
    if (*f != 'd' && *f != 'x' && *f != 'u') { wrong++; continue; }
    snprintf(d, sizeof d, *f == 'd' ? "%d" : *f == 'x' ? "%x" : "%u", va_arg(a, unsigned));
    for (p = d; *p; p++) put(&o, end, *p);
  }
  *o = 0;
}
void app_log(const wchar_t *f, ...)
{
  va_list a;
  size_t n;
  pthread_mutex_lock(&lock);
  n = strlen(logged);
  va_start(a, f);
  if (n < sizeof logged - 1000) { format(logged + n, 900, f, a); strcat(logged, "\n"); }
  va_end(a);
  pthread_mutex_unlock(&lock);
}
int wsprintfW(wchar_t *out, const wchar_t *f, ...)
{
  char t[600];
  va_list a;
  int i;
  va_start(a, f); format(t, sizeof t, f, a); va_end(a);
  for (i = 0; (out[i] = (wchar_t)t[i]) != 0; i++) { }
  return i;
}
void Sleep(DWORD ms) { usleep(ms * 50); }
DWORD GetLastError(void) { return 5; }

/* ---- files ---- */
static HANDLE handle(int fd) { return (HANDLE)(size_t)(fd + 1000); }
static int fd_of(HANDLE h) { return (int)(size_t)h - 1000; }
HANDLE CreateFileW(LPCWSTR name, DWORD access, DWORD share, void *sa, DWORD disp, DWORD flags, HANDLE t)
{
  char p[400];
  int fd;
  (void)share; (void)sa; (void)flags; (void)t;
  narrow(p, name);
  if (fake_fail & (access == GENERIC_READ ? 8 : 1)) return INVALID_HANDLE_VALUE;
  fd = open(p, access == GENERIC_READ ? O_RDONLY : O_WRONLY | O_CREAT | (disp == CREATE_ALWAYS ? O_TRUNC : 0), 0644);
  return fd < 0 ? INVALID_HANDLE_VALUE : handle(fd);
}
BOOL ReadFile(HANDLE h, void *b, DWORD n, DWORD *got, void *o) { ssize_t r = read(fd_of(h), b, n); (void)o; *got = r < 0 ? 0 : (DWORD)r; return r >= 0; }
BOOL WriteFile(HANDLE h, const void *b, DWORD n, DWORD *done, void *o)
{
  ssize_t r = write(fd_of(h), b, fake_fail & 16 ? n / 2 : n);
  (void)o;
  *done = r < 0 ? 0 : fake_fail & 16 ? n : (DWORD)r;     /* half a write says that all of it went well */
  return r >= 0;
}
BOOL FlushFileBuffers(HANDLE h) { (void)h; return 1; }
BOOL CloseHandle(HANDLE h) { if ((size_t)h == 0x99) { closed++; return 1; } return (size_t)h == 0x77 || close(fd_of(h)) == 0; }
BOOL DeleteFileW(LPCWSTR name) { char p[400]; narrow(p, name); return !(fake_fail & 2) && unlink(p) == 0; }
DWORD GetFileAttributesW(LPCWSTR name) { char p[400]; struct stat s; narrow(p, name); return stat(p, &s) ? INVALID_FILE_ATTRIBUTES : FILE_ATTRIBUTE_NORMAL; }
static BOOL move_file(const wchar_t *a, const wchar_t *b)
{
  char p[400], q[400];
  struct stat s;
  narrow(p, a); narrow(q, b);
  return !(fake_fail & 4) && stat(q, &s) && rename(p, q) == 0;       /* as on the unit: not onto a file that is there */
}

/* ---- the second thread ---- */
static DWORD (*thread_work)(void *);
static void *thread_main(void *a) { thread_work(a); return 0; }
HANDLE CreateThread(void *sa, DWORD stack, DWORD (*fn)(void *), void *arg, DWORD flags, DWORD *id)
{
  pthread_t t;
  (void)sa; (void)stack; (void)flags; (void)id;
  thread_work = fn;
  if (pthread_create(&t, 0, thread_main, arg)) return 0;
  pthread_detach(t);
  return (HANDLE)0x77;
}

/* ---- the Player ---- */
static int step;
static HANDLE snapshot(DWORD flags, DWORD id) { step = 0; if (flags != 0x40000002 || id) wrong++; return (HANDLE)0x88; }
static BOOL program(HANDLE h, u8 *e)
{
  static const char *const NAMES[] = { "NK.EXE", "myplayer.exe", "Player.exe2", "pLAYER.eXE" };
  const char *n;
  int i;
  if (h != (HANDLE)0x88 || *(u32 *)(void *)e != 564) wrong++;
  if (step >= 3 + !!fake_player) return 0;
  n = NAMES[step++];
  *(u32 *)(void *)(e + 8) = step == 4 ? 0x4242 : 0x11;
  for (i = 0; (((wchar_t *)(void *)(e + 36))[i] = (wchar_t)n[i]) != 0; i++) { }
  return 1;
}
static BOOL list_done(HANDLE h) { (void)h; return 1; }
static HANDLE open_process(DWORD access, BOOL inherit, DWORD id) { open_calls++; open_access = (int)access; if (inherit || id != 0x4242) wrong++; return (HANDLE)0x99; }
static BOOL read_memory(HANDLE h, const void *at, void *to, DWORD n, DWORD *got)
{
  int r;
  if (h != (HANDLE)0x99) wrong++;
  r = fake_read((u32)(size_t)at, to, n);
  *got = r < 0 ? 0 : (DWORD)r;
  return r >= 0;
}

/* ---- NDeviceLib.dll ---- */
static void *nd_make(u32 *o) { made++; o[0] = 0x0D0D; o[1] = 1; return o; }
static void nd_drop(u32 *o) { dropped++; o[0] = 0; }
static int nd_send(u32 *o, int cpu, DWORD command, const void *p, DWORD n) { if (*o != 0x0D0D || cpu != 1 || command != 0xFF01) wrong++; return fake_send(p, n); }

HANDLE LoadLibraryW(LPCWSTR name) { (void)name; return (HANDLE)0x66; }
void *GetProcAddressW(HANDLE h, LPCWSTR name)
{
  static const struct { const char *name; void *f; } KNOWN[] = {
    { "OpenProcess", (void *)open_process }, { "ReadProcessMemory", (void *)read_memory }, { "MoveFileW", (void *)move_file },
    { "CreateToolhelp32Snapshot", (void *)snapshot }, { "Process32First", (void *)program }, { "Process32Next", (void *)program },
    { "CloseToolhelp32Snapshot", (void *)list_done }, { "??0NSubCpuSystem@@QAA@XZ", (void *)nd_make }, { "??1NSubCpuSystem@@UAA@XZ", (void *)nd_drop },
    { "?SendCmd@NSubCpuSystem@@QAA?AW4NSUBCPU_SEND_RET@@W4NSUB_CPU@@KPAXK@Z", (void *)nd_send } };
  char n[200];
  unsigned i;
  (void)h;
  narrow(n, name);
  for (i = 0; i < sizeof KNOWN / sizeof *KNOWN; i++) if (!strcmp(n, KNOWN[i].name)) return fake_missing == (int)i + 1 ? 0 : KNOWN[i].f;
  wrong++;
  return 0;
}

/* ---- the lock in send.c, with every message of 14 bytes that has the fixed bytes right ---- */
u32 count_fits(void)
{
  u8 p[14] = { 0x2F, 1, 0x24, 0, 0, 7, 9, 1, 0, 0, 0, 1, 0, 0 };
  u32 good = 0, a, b, c;
  for (a = 0; a < 256; a++) for (b = 0; b < 256; b++) for (c = 0; c < 256; c++) { p[8] = (u8)a; p[12] = (u8)b; p[13] = (u8)c; good += (u32)packet_fits(p, 14); }
  return good;
}
