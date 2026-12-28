/* SPDX-License-Identifier: MIT
 * Logs to USB - what the app's logic (core/lg.h) gets from the unit: the names in folders, files to read, and new
 * folders and files on a USB stick. The logic runs on the GUI thread only, and so does everything here.
 *
 * The logic can ask for nothing that changes the unit, and this file makes sure of it a second time: a file or a
 * folder is made only under a root folder \UH<digits>, which is how the unit shows a USB stick. Nothing is ever
 * opened for writing anywhere else, and nothing is deleted, moved or replaced anywhere. */
#include "host.h"
#include "lg.h"
#include "glue.h"

/* ---- only on a stick ---- */

static int on_stick(const u16 *p)
{
  unsigned i = 3;
  if (p[0] != '\\' || (p[1] != 'U' && p[1] != 'u') || (p[2] != 'H' && p[2] != 'h') || p[3] < '0' || p[3] > '9') return 0;
  while (p[i] >= '0' && p[i] <= '9') i++;
  if (p[i] != '\\' || !p[i + 1]) return 0;               /* a name in the stick, not the stick itself */
  for (; p[i]; i++) if (p[i] == '.' && p[i + 1] == '.') return 0;
  return 1;
}

/* ---- what the logic borrows ---- */

static void env_log(const char *line)
{
  wchar_t w[420];
  unsigned i = 0;
  for (; line[i] && i < 419; i++) w[i] = (unsigned char)line[i] < 128 ? (wchar_t)line[i] : L'?';
  w[i] = 0;
  ihu_log(L"[logic] %s", w);
}

static void found(lg_found *to, const WIN32_FIND_DATAW *fd)
{
  unsigned i = 0;
  for (; fd->cFileName[i] && i < 259; i++) to->name[i] = (u16)fd->cFileName[i];
  to->name[i] = 0;
  to->size = fd->nFileSizeLow;
  to->size_high = fd->nFileSizeHigh;
  to->folder = (fd->dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
}
static void *env_find(const u16 *pattern, lg_found *first)
{
  WIN32_FIND_DATAW fd;
  HANDLE h = FindFirstFileW((const wchar_t *)pattern, &fd);
  if (h == INVALID_HANDLE_VALUE || !h) return 0;
  found(first, &fd);
  return h;
}
static int env_next(void *finding, lg_found *f)
{
  WIN32_FIND_DATAW fd;
  if (!FindNextFileW((HANDLE)finding, &fd)) return 0;
  found(f, &fd);
  return 1;
}
static void env_find_end(void *finding) { FindClose((HANDLE)finding); }
static int env_is_folder(const u16 *path)
{
  DWORD a = GetFileAttributesW((const wchar_t *)path);
  return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY);
}

static u32 last_error(void) { u32 e = GetLastError(); return e ? e : 1; }
static void *env_open(const u16 *path, u32 *size, u32 *size_high, u32 *error)
{
  DWORD high = 0;
  /* others may read it and write to it meanwhile: a log that a running program has open is read all the same */
  HANDLE h = CreateFileW((const wchar_t *)path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE || !h) { *error = last_error(); return 0; }
  *size = GetFileSize(h, &high);
  *size_high = high;
  if (*size == 0xFFFFFFFFu && GetLastError()) { *size = 0; *size_high = 0; }     /* unknown: read to its end */
  return h;
}
static int env_seek(void *file, u32 from_start)
{
  LONG high = 0;
  return SetFilePointer((HANDLE)file, (LONG)from_start, &high, FILE_BEGIN) == from_start && high == 0;
}
static int env_read(void *file, void *to, u32 cap, u32 *got, u32 *error)
{
  DWORD n = 0;
  if (!ReadFile((HANDLE)file, to, cap, &n, 0)) { *error = last_error(); return 0; }
  *got = n;
  return 1;
}
static void *env_create(const u16 *path, u32 *error)
{
  HANDLE h;
  if (!on_stick(path)) { ihu_log(L"[glue] REFUSED to make a file that is not on a stick: %s", (const wchar_t *)path); *error = 5; return 0; }
  h = CreateFileW((const wchar_t *)path, GENERIC_WRITE, FILE_SHARE_READ, 0, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, 0);      /* never over a file that is there */
  if (h == INVALID_HANDLE_VALUE || !h) { *error = last_error(); return 0; }
  return h;
}
static int env_write(void *file, const void *from, u32 n, u32 *error)
{
  DWORD put = 0;
  if (!WriteFile((HANDLE)file, from, n, &put, 0)) { *error = last_error(); return 0; }
  if (put != n) { *error = 112; return 0; }              /* it took a part only: there is no more room */
  return 1;
}
static int env_flush(void *file, u32 *error)
{
  if (FlushFileBuffers((HANDLE)file)) return 1;
  *error = last_error();
  return 0;
}
static void env_close(void *file) { CloseHandle((HANDLE)file); }
static int env_folder(const u16 *path, u32 *error)
{
  if (!on_stick(path)) { ihu_log(L"[glue] REFUSED to make a folder that is not on a stick: %s", (const wchar_t *)path); *error = 5; return 0; }
  if (CreateDirectoryW((const wchar_t *)path, 0)) return 1;
  *error = last_error();
  return 0;
}

/* Seconds since 1970 of the unit's UTC (year, month, weekday, day, hour, minute, second, ms); 0 if that is no date.
 * In 32 bits, which last until 2106. The SDK's list of imports has no GetSystemTime: it is asked for while running. */
static u32 env_clock(void)
{
  static const unsigned short before[12] = { 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334 };
  static void (*get)(unsigned short *);
  static int asked;
  unsigned short t[8] = { 0 };
  if (!asked) {
    HANDLE dll = LoadLibraryW(L"coredll.dll");
    asked = 1;
    if (dll) *(void **)&get = (void *)GetProcAddressW(dll, L"GetSystemTime");
  }
  if (!get) return 0;
  get(t);
  {
    u32 y = t[0], m = t[1], p = y - 1, leap = (y % 4 == 0 && y % 100) || y % 400 == 0;
    if (y < 1970 || y > 2105 || m < 1 || m > 12 || t[3] < 1 || t[3] > 31 || t[4] > 23 || t[5] > 59 || t[6] > 60) return 0;
    return ((y - 1970) * 365 + (p / 4 - p / 100 + p / 400 - 477) + before[m - 1] + (m > 2 && leap) + t[3] - 1) * 86400 + t[4] * 3600u + t[5] * 60u + t[6];
  }
}

/* ---- what host.cpp calls ---- */

void glue_start(void)
{
  static const lg_env env = { env_log, env_find, env_next, env_find_end, env_is_folder, env_open, env_seek, env_read,
                              env_create, env_write, env_flush, env_close, env_folder, env_clock };
  lg_init(&env);
}

/* A look or a save goes on in steps, for about a hundredth of a second at a time, so that the screen is drawn and
 * touched in between. One step copies 64 KB at the most; a slow stick makes a step long, never endless. */
void glue_tick(void)
{
  DWORD from = GetTickCount();
  while (lg_busy()) {
    lg_step();
    if (GetTickCount() - from >= 10) break;
  }
}

void glue_command(int what, int value)
{
  ihu_log(L"[glue] the screen asks: %d, %d", what, value);
  lg_command(what, value);
}
void glue_beat(int shown) { lg_beat(shown); }

/* UTF-8 to UTF-16, by hand: the same on every unit, whatever code pages it has. What is no UTF-8 becomes U+FFFD.
 * Never more units than bytes. */
static unsigned widen(const char *s, unsigned n, wchar_t *out)
{
  static const unsigned least[4] = { 0, 0x80, 0x800, 0x10000 };
  unsigned o = 0, i = 0;
  while (i < n) {
    unsigned c = (unsigned char)s[i++], more = c < 0x80 ? 0 : c < 0xC2 ? 4 : c < 0xE0 ? 1 : c < 0xF0 ? 2 : c < 0xF5 ? 3 : 4, k = 0;
    if (more == 4) { out[o++] = 0xFFFD; continue; }
    if (more) c &= 0x3Fu >> more;
    for (; k < more && i < n && ((unsigned char)s[i] & 0xC0) == 0x80; k++) c = c << 6 | ((unsigned char)s[i++] & 0x3F);
    if (k < more || c < least[more] || c > 0x10FFFF || (c >= 0xD800 && c < 0xE000)) out[o++] = 0xFFFD;
    else if (c < 0x10000) out[o++] = (wchar_t)c;
    else { c -= 0x10000; out[o++] = (wchar_t)(0xD800 + (c >> 10)); out[o++] = (wchar_t)(0xDC00 + (c & 0x3FF)); }
  }
  return o;
}

const wchar_t *glue_state(unsigned *n)
{
  static char sent[LG_STATE];
  static wchar_t wide[LG_STATE];
  const char *s = lg_state_json();
  if (lg_eq(s, sent) || lg_len(s) >= sizeof sent) return 0;
  lg_copy(sent, sizeof sent, s);
  *n = widen(s, lg_len(s), wide);
  return wide;
}

void glue_end(void)
{
  if (lg_busy()) ihu_log(L"[glue] closed while a look or a save was under way: what is on the stick so far stays, its index.txt may lack its end");
}
