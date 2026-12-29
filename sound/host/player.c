/* SPDX-License-Identifier: MIT
 * Reads what the unit's Player program holds of the car's sound: the preset, the nine levels, the kind of amplifier.
 * THE ONLY FILE THAT LOOKS INTO ANOTHER PROGRAM, AND IT ONLY LOOKS: the process is asked for with the right to read,
 * the one function used on it is ReadProcessMemory, and nothing here can change a byte of it.
 *
 * The places below are facts of one program. Before any of them is used the program in memory is compared with the
 * one they were found in, at every look, and with the smallest difference the answer is "another version". What is
 * compared:
 *   - the header of the program file, if the system keeps it in memory: size of image, entry point, time stamp. The
 *     unit's system does not seem to: its paging code brings in the parts of a program and nothing before the first
 *     part. Then this one comparison is left out, and only this one;
 *   - the linker's own record of the build, which lies among the program's constants: time stamp and the number that
 *     the linker gives to one build only. This says the same as the header, and more;
 *   - 6 KB of code: every function that makes, fills, asks for and hands out these values, and in it the address of
 *     the pointer and of the object's table;
 *   - the code at the entry point.
 * Two builds are known: 15 July 2021 and 19 August 2020. The two files differ in their dates and in the linker's
 * number, in 64 bytes, and in nothing else. */
#include "host.h"
#include "unit.h"

enum {
  BASE = 0x10000, IMAGE = 0xC84000, ENTRY = 0x48EA94,
  RECORD = 0x4B7070, RECORD_SIZE = 28, NAME = 0x5F57DC, NAME_SIZE = 24,      /* the linker's record, and what it points to */
  CODE = 0x74E00, CODE_SIZE = 0x1800, START_SIZE = 64,
  POINTER = 0x68BD48, TABLE = 0x4D1684,
  OBJECT = 0xAC, ON = 0x68, PRESET = 0x6C, LEVELS = 0x70, TYPE = 0xA5, BASS = 0x2C, SUB = 0x54,        /* the object's size, and places in it */
  NONE = 0xFF,
  LOWEST = 0x20000, HIGHEST = 0x40000000                                      /* where a program's own memory can be */
};
#define CODE_CRC 0x0D6850E5u
#define START_CRC 0x5AC022D9u
static const struct { u32 stamp, crc; } BUILDS[] = { { 0x60F06F05u, 0xC271503Au }, { 0x5F3D685Bu, 0xDFC6E0BDu } };

typedef struct {                               /* PROCESSENTRY32 of Windows CE */
  DWORD size, usage, id, heap, module, threads, parent;
  LONG priority;
  DWORD flags;
  wchar_t name[260];
  DWORD memory, key;
} entry;

static HANDLE (*snapshot)(DWORD flags, DWORD id);
static BOOL (*first)(HANDLE h, entry *e), (*next)(HANDLE h, entry *e), (*done)(HANDLE h);
static HANDLE (*open_to_read)(DWORD access, BOOL inherit, DWORD id);
static BOOL (*copy)(HANDLE process, const void *from, void *to, DWORD n, DWORD *got);

static int ready(void)
{
  static int tried, good;
  HANDLE core, tool;
  if (tried) return good;
  tried = 1;
  core = LoadLibraryW(L"coredll.dll");
  tool = LoadLibraryW(L"toolhelp.dll");
  if (core) {
    *(void **)&open_to_read = (void *)GetProcAddressW(core, L"OpenProcess");
    *(void **)&copy = (void *)GetProcAddressW(core, L"ReadProcessMemory");
  }
  if (tool) {
    *(void **)&snapshot = (void *)GetProcAddressW(tool, L"CreateToolhelp32Snapshot");
    *(void **)&first = (void *)GetProcAddressW(tool, L"Process32First");
    *(void **)&next = (void *)GetProcAddressW(tool, L"Process32Next");
    *(void **)&done = (void *)GetProcAddressW(tool, L"CloseToolhelp32Snapshot");
  }
  good = open_to_read && copy && snapshot && first && next && done;
  if (!good) ihu_log(L"[player] the unit lacks a function to look with");
  return good;
}

/* a line only when it is another one than the last: a look comes every tenth of a second */
static void say(int what, const wchar_t *line, unsigned a, unsigned b)
{
  static int last;
  if (what == last) return;
  last = what;
  ihu_log(line, a, b);
}

static int is_player(const wchar_t *name)
{
  static const char want[] = "player.exe";
  unsigned i;
  for (i = 0; want[i]; i++) if ((name[i] >= L'A' && name[i] <= L'Z' ? name[i] + 32 : name[i]) != (wchar_t)want[i]) return 0;
  return !name[i];
}

static HANDLE player(void)
{
  static entry e;
  DWORD id = 0;
  HANDLE h, process;
  BOOL more;
  h = snapshot(0x40000002 /* the programs, without their heaps */, 0);
  if (!h || h == INVALID_HANDLE_VALUE) { say(1, L"[player] no list of programs: error %u", GetLastError(), 0); return 0; }
  memset(&e, 0, sizeof e);
  e.size = sizeof e;
  for (more = first(h, &e); more && !id; more = next(h, &e)) {
    if (is_player(e.name)) id = e.id;
    e.size = sizeof e;
  }
  done(h);
  if (!id) { say(2, L"[player] Player.exe is not running", 0, 0); return 0; }
  process = open_to_read(0x0010 /* PROCESS_VM_READ */, 0, id);
  if (!process) say(3, L"[player] Player.exe cannot be opened: error %u", GetLastError(), 0);
  return process;
}

static int get(HANDLE process, u32 from, void *to, u32 n)
{
  DWORD got = 0;
  return copy(process, (const void *)(size_t)from, to, n, &got) && got == n;
}
static u32 word(const u8 *p) { return (u32)p[0] | (u32)p[1] << 8 | (u32)p[2] << 16 | (u32)p[3] << 24; }

/* CRC-32 as in ZIP files, over a stretch of the program; 0 in *good if a byte of it could not be read */
static u32 crc(HANDLE process, u32 from, u32 n, u32 c, int *good)
{
  static u8 part[1024];
  u32 k, i;
  int bit;
  for (c = ~c; n; n -= k, from += k) {
    k = n < sizeof part ? n : (u32)sizeof part;
    if (!get(process, from, part, k)) { *good = 0; return 0; }
    for (i = 0; i < k; i++) for (c ^= part[i], bit = 0; bit < 8; bit++) c = c >> 1 ^ (c & 1 ? 0xEDB88320u : 0);
  }
  return ~c;
}

/* 1 if the program in memory is one of the builds the places above were found in */
static int known(HANDLE process)
{
  static u8 head[512];
  static int told;
  u32 at, stamp, record, i;
  int good = 1, header = get(process, BASE, head, sizeof head);
  u8 r[8];
  if (!get(process, RECORD, r, sizeof r)) { say(4, L"[player] the program's constants cannot be read: error %u", GetLastError(), 0); return 0; }
  stamp = word(r + 4);
  for (i = 0; i < sizeof BUILDS / sizeof *BUILDS && BUILDS[i].stamp != stamp; i++) { }
  if (i == sizeof BUILDS / sizeof *BUILDS) { say(5, L"[player] another version: time stamp %x", stamp, 0); return 0; }
  if (header) {
    at = word(head + 0x3C);
    if (head[0] != 'M' || head[1] != 'Z' || at > sizeof head - 96 || word(head + at) != 0x4550 || word(head + at + 8) != stamp ||
        word(head + at + 40) != ENTRY || word(head + at + 80) != IMAGE) { say(6, L"[player] another version: the header", 0, 0); return 0; }
  }
  record = crc(process, NAME, NAME_SIZE, crc(process, RECORD, RECORD_SIZE, 0, &good), &good);
  if (!good || record != BUILDS[i].crc) { say(7, L"[player] another version: the linker's record is %x", record, 0); return 0; }
  record = crc(process, CODE, CODE_SIZE, 0, &good);
  if (!good || record != CODE_CRC) { say(8, L"[player] another version: the code is %x", record, 0); return 0; }
  record = crc(process, BASE + ENTRY, START_SIZE, 0, &good);
  if (!good || record != START_CRC) { say(9, L"[player] another version: the start is %x", record, 0); return 0; }
  if (!told) ihu_log(L"[player] Player.exe is a build we know: %x, header in memory: %d", stamp, header);
  told = 1;
  return 1;
}

static void tell(const snd_seen *s, int on)
{
  static snd_seen last;
  static int last_on = -1;
  int i, new = on != last_on || s->type != last.type || s->preset != last.preset ||
               s->tone[0] != last.tone[0] || s->tone[1] != last.tone[1];
  for (i = 0; i < SND_BANDS; i++) new |= s->level[i] != last.level[i];
  if (!new) return;
  last = *s;
  last_on = on;
  ihu_log(L"[player] type %d, preset %d, on %d, levels %d %d %d %d %d %d %d %d %d, bass %d, sub %d", s->type, s->preset, on, s->level[0], s->level[1],
          s->level[2], s->level[3], s->level[4], s->level[5], s->level[6], s->level[7], s->level[8], s->tone[0], s->tone[1]);
}

/* the object that has held an answer: from then on all flat and no preset are values too (that is how the car stands on
 * our "Flat"). The object lives as long as the Player does, and the Player as long as the unit. */
static u32 player_answered;

static int read_values(HANDLE process, snd_seen *s)
{
  static u8 o[OBJECT];
  u32 at;
  int i, something;
  if (!get(process, POINTER, o, 4)) { say(10, L"[player] the pointer cannot be read: error %u", GetLastError(), 0); return SND_NOT_YET; }
  at = word(o);
  if (!at) { say(11, L"[player] it has no values yet", 0, 0); return SND_NOT_YET; }
  if (at < LOWEST || at >= HIGHEST - OBJECT || at & 3) { say(12, L"[player] a pointer to nowhere: %x", at, 0); return SND_NOT_YET; }
  if (!get(process, at, o, OBJECT)) { say(13, L"[player] the values cannot be read: error %u", GetLastError(), 0); return SND_NOT_YET; }
  if (word(o) != TABLE) { say(14, L"[player] the pointer leads to something else: %x", word(o), 0); return SND_NOT_YET; }
  s->type = o[TYPE];
  s->preset = (int)word(o + PRESET);
  s->tone[SND_BASS] = (int)word(o + BASS);
  s->tone[SND_SUB] = (int)word(o + SUB);
  something = s->preset != NONE || word(o + ON);
  for (i = 0; i < SND_BANDS; i++) {
    s->level[i] = (int)word(o + LEVELS + 4 * i);
    if (i < 5 || snd_bands(s->type) == 9) something |= s->level[i];          /* with five bands nobody knows what stands in the other four */
  }
  /* This is how the program makes the object: no preset, all flat, off. No answer has come yet, so these are no values. */
  if (something) player_answered = at;
  if (!something && player_answered != at) { say(15, L"[player] no answer has come yet, type %u", (unsigned)s->type, 0); return SND_NOT_YET; }
  say(16, L"[player] values are there", 0, 0);
  tell(s, (int)word(o + ON));
  return SND_SEEN;
}

int player_look(snd_seen *s)
{
  HANDLE process;
  int r;
  if (!ready() || !(process = player())) return SND_NO_PLAYER;
  r = known(process) ? read_values(process, s) : SND_OTHER_BUILD;
  CloseHandle(process);
  return r;
}
