/* SPDX-License-Identifier: MIT
 * See door.h. The permit and the sockets are adapted from AYastrebov's sensus-slint, apps/slint-showcase/host/net/net.c,
 * commit 4fe9b8f (MIT). Changed: the permit holds for one address and one port only, there is no name to look up, no
 * TLS, and a goodbye before the socket is closed. */
#include "host.h"
#include "door.h"

enum { MODULE = 0xC6122001 /* 198.18.32.1 */, PORT = 13400, PACKAGE = 0xAB };
typedef unsigned long long u64;

static void *proc(HANDLE dll, const wchar_t *name)
{
  void *p = dll ? GetProcAddressW(dll, name) : 0;
  if (dll && !p) ihu_log(L"[door] no %s", name);
  return p;
}
static HANDLE library(const wchar_t *name)
{
  HANDLE h = LoadLibraryW(name);
  if (!h) ihu_log(L"[door] %s: error %u", name, GetLastError());
  return h;
}

/* ---- the Windows Filtering Platform. The layouts are those of fwpmtypes.h ---- */
typedef struct { unsigned a; unsigned short b, c; BYTE d[8]; } Guid;
typedef struct { const wchar_t *name, *description; } Display;
typedef struct { unsigned size; BYTE *data; } Blob;
typedef struct { int type; union { unsigned char u8; unsigned short u16; unsigned u32; u64 *u64p; Blob *blob; }; } Value;
typedef struct { Guid key; Display display; unsigned flags, wait; DWORD process; void *sid; wchar_t *user; BOOL kernel; } Session;
typedef struct { Guid key; Display display; unsigned short flags; Guid *provider; Blob data; unsigned short weight; } SubLayer;
typedef struct { Guid field; int match; Value value; } Condition;
typedef struct {
  Guid key; Display display; unsigned flags; Guid *provider; Blob data; Guid layer, sublayer; Value weight; unsigned n; Condition *conditions;
  struct { unsigned type; Guid callout; } action; union { u64 context; Guid context_key; }; Guid *reserved; u64 id; Value effective;
} Filter;
_Static_assert(sizeof(Session) == 48 && sizeof(SubLayer) == 44 && sizeof(Condition) == 28 && sizeof(Filter) == 152, "as in fwpmtypes.h");

static HANDLE engine;
static DWORD (*engine_close)(HANDLE);
static void permit_end(void) { if (engine) engine_close(engine); engine = 0; }
static int permit(int any, int kind /* 6 TCP, 17 UDP */)
{
  static const Guid layer = { 0xc38d57d1, 0x05a7, 0x4c33, { 0x90, 0x4f, 0x7f, 0xbc, 0xee, 0xe6, 0x0e, 0x82 } };      /* ALE_AUTH_CONNECT_V4 */
  static const Guid protocol = { 0x3971ef2b, 0x623e, 0x4f9a, { 0x8c, 0xb1, 0x6e, 0x79, 0xb8, 0x06, 0xb9, 0xa7 } };
  static const Guid port = { 0xc35a604d, 0xd22b, 0x4e1a, { 0x91, 0xb4, 0x68, 0xf6, 0x74, 0xee, 0x67, 0x4b } };
  static const Guid address = { 0xb235ae9a, 0x1d64, 0x49b8, { 0xa4, 0x4c, 0x5f, 0xf3, 0xd9, 0x09, 0x50, 0x45 } };    /* IP_REMOTE_ADDRESS */
  static const Guid program = { 0xd78e1e87, 0x8644, 0x4ea5, { 0x94, 0x37, 0xd8, 0x09, 0xec, 0xef, 0xc9, 0x71 } };    /* ALE_APP_ID */
  static const Guid ours = { 0x5e1a7b52, 0x90c4, 0x4d0e, { 0xa3, 0x1f, 0x6b, 0x28, 0xd4, 0x77, 0x0c, PACKAGE } };
  static const Display name = { L"Ask the Car", L"One conversation with the module at 198.18.32.1, port 13400" };
  static u64 most = ~0ull, number;
  DWORD (*open)(const wchar_t *, unsigned, void *, const Session *, HANDLE *), (*sublayer)(HANDLE, const SubLayer *, void *), (*add)(HANDLE, const Filter *, void *, u64 *);
  DWORD (*app_id)(const wchar_t *, Blob **);
  void (*release)(void **);
  Blob *id = 0;
  int e = 0;
  HANDLE m = library(L"fwpuclnt.dll");
  *(void **)&open = proc(m, L"FwpmEngineOpen0");
  *(void **)&engine_close = proc(m, L"FwpmEngineClose0");
  *(void **)&sublayer = proc(m, L"FwpmSubLayerAdd0");
  *(void **)&add = proc(m, L"FwpmFilterAdd0");
  *(void **)&app_id = proc(m, L"FwpmGetAppIdFromFileName0");
  *(void **)&release = proc(m, L"FwpmFreeMemory0");
  if (!open || !engine_close || !sublayer || !add) return -1;
  if (!any) {
    wchar_t path[300];
    if (!app_id || !release || !GetModuleFileNameW(0, path, 300)) return -1;
    e = (int)app_id(path, &id);
    if (e || !id) { ihu_log(L"[door] firewall: no name for this program, 0x%x", e); return e ? e : -1; }
  }
  Session s = { .display = name, .flags = 1 };           /* dynamic: the permit goes with the handle, also after a crash */
  SubLayer l = { .key = ours, .display = name, .weight = 0xffff };
  Condition c[4] = { { protocol, 0, { .type = 1, .u8 = (unsigned char)kind } }, { port, 0, { .type = 2, .u16 = PORT } },
                     { address, 0, { .type = 3, .u32 = MODULE } }, { program, 0, { .type = 12, .blob = id } } };
  Filter f = { .display = name, .flags = 8, .layer = layer, .sublayer = ours, .weight = { .type = 4, .u64p = &most }, .n = any ? 3 : 4, .conditions = c, .action = { .type = 0x1002 } };
  e = (int)open(0, 10, 0, &s, &engine);
  if (e) engine = 0;
  else if (!(e = (int)sublayer(engine, &l, 0))) e = (int)add(engine, &f, 0, &number);
  if (id) release((void **)&id);
  ihu_log(L"[door] a permit for that one address, for %s: 0x%x", any ? L"any program" : L"this program", e);
  if (e) permit_end();
  return e;
}

/* ---- the socket ---- */
typedef struct { short family; unsigned short port; unsigned address; char zero[8]; } Address;
typedef struct { unsigned n; unsigned s[64]; } Set;
typedef struct { int seconds, micro; } Time;
static struct {
  int state;
  int (*startup)(unsigned short, void *), (*error)(void), (*connect)(unsigned, const Address *, int), (*ioctl)(unsigned, int, unsigned *), (*close)(unsigned), (*shutdown)(unsigned, int);
  int (*select)(int, Set *, Set *, Set *, const Time *), (*send)(unsigned, const char *, int, int), (*recv)(unsigned, char *, int, int), (*getopt)(unsigned, int, int, void *, int *);
  unsigned (*socket)(int, int, int);
} ws;
static unsigned line = ~0u, gram = ~0u;
static int fault, gram_way;

static int sockets(void)
{
  static char data[1024];
  if (ws.state) return ws.state == 1;
  HANDLE m = library(L"WS2.dll");
  const struct { void *to; const wchar_t *name; } want[] = {
    { &ws.startup, L"WSAStartup" }, { &ws.error, L"WSAGetLastError" }, { &ws.connect, L"connect" }, { &ws.ioctl, L"ioctlsocket" }, { &ws.close, L"closesocket" }, { &ws.shutdown, L"shutdown" },
    { &ws.select, L"select" }, { &ws.send, L"send" }, { &ws.recv, L"recv" }, { &ws.getopt, L"getsockopt" }, { &ws.socket, L"socket" } };
  ws.state = 1;
  for (unsigned i = 0; i < sizeof want / sizeof *want; i++) if (!(*(void **)want[i].to = proc(m, want[i].name))) ws.state = 2;
  if (ws.state == 1 && ws.startup(0x202, data)) ws.state = 2;
  return ws.state == 1;
}
static int ready(unsigned to, int writing, unsigned ms)   /* 1 ready, 0 not in time, -1 failed */
{
  Set a = { 1, { to } }, bad = { 1, { to } };
  Time t = { (int)(ms / 1000), (int)(ms % 1000) * 1000 };
  int n = ws.select(0, writing ? 0 : &a, writing ? &a : 0, &bad, &t);
  return n <= 0 ? n : bad.n ? -1 : 1;
}
static const Address there = { 2, (unsigned short)(PORT >> 8 | (PORT & 255) << 8), (unsigned)__builtin_bswap32(MODULE), { 0 } };
static int reach(void)
{
  unsigned yes = 1;
  int e;
  line = ws.socket(2, 1, 6);
  if (line == ~0u) return ws.error();
  ws.ioctl(line, (int)0x8004667E /* FIONBIO */, &yes);
  e = ws.connect(line, &there, sizeof there) ? ws.error() : 0;
  if (e == 10035) {
    int n = sizeof e, w = ready(line, 1, 3000);
    if (!w) e = 10060;
    else if (ws.getopt(line, 0xffff, 0x1007 /* SO_ERROR */, &e, &n)) e = 10061;      /* asked in both cases: ready to write alone does not prove a connection */
    else if (w < 0 && !e) e = 10061;
  }
  if (e) { ws.close(line); line = ~0u; }
  return e;
}
int door_open(int way)
{
  int e;
  if (!sockets()) return 1;
  fault = 0;
  if (way != WAY_AS_IT_IS && permit(way == WAY_ANY_PROGRAM, 6)) return 10013;
  e = reach();
  ihu_log(L"[door] way %d: %d", way, e);
  if (e) permit_end();
  return e;
}
int door_send(const unsigned char *p, unsigned n)
{
  while (n) {
    int put;
    if (ready(line, 1, 1000) != 1) { fault = ws.error(); return 0; }
    put = ws.send(line, (const char *)p, (int)n, 0);
    if (put <= 0) { int e = ws.error(); if (e == 10035) continue; fault = e; return 0; }
    p += put; n -= (unsigned)put;
  }
  return 1;
}
int door_recv(unsigned char *p, unsigned room, unsigned ms)
{
  int w = ready(line, 0, ms), got, e;
  if (w < 0) fault = ws.error();
  if (w <= 0) return w;
  got = ws.recv(line, (char *)p, (int)room, 0);
  if (got > 0) return got;
  if (!got) { fault = 0; return -1; }
  e = ws.error();
  if (e == 10035) return 0;
  fault = e;
  return -1;
}
int door_why(void) { return fault; }
void door_close(void)
{
  unsigned char rest[64];
  DWORD from = GetTickCount();
  if (line == ~0u) return;
  ws.shutdown(line, 1 /* nothing more from us */);
  while (GetTickCount() - from < 500 && door_recv(rest, sizeof rest, 100) >= 0) { }
  ws.close(line);
  line = ~0u;
  permit_end();
}

/* ---- the datagrams: the same address and port, and the same firewall ---- */
static void gram_shut(void) { if (gram != ~0u) ws.close(gram); gram = ~0u; permit_end(); }
static int gram_open(void)
{
  unsigned yes = 1;
  if (gram_way != WAY_AS_IT_IS && permit(gram_way == WAY_ANY_PROGRAM, 17)) return 10013;
  gram = ws.socket(2, 2, 17);
  if (gram == ~0u) return ws.error();
  ws.ioctl(gram, (int)0x8004667E /* FIONBIO */, &yes);
  return ws.connect(gram, &there, sizeof there) ? ws.error() : 0;          /* only that one address is heard */
}
/* First as the unit is; a permit only if its firewall says no, for this program, then for any. */
int door_udp_send(const unsigned char *p, unsigned n)
{
  if (!sockets()) return 0;
  for (;;) {
    int e = gram == ~0u ? gram_open() : 0;
    if (!e) {
      if (ws.send(gram, (const char *)p, (int)n, 0) == (int)n) return 1;
      e = ws.error();
    }
    gram_shut();
    if (e != 10013 || gram_way + 1 >= WAYS) { ihu_log(L"[door] a datagram did not go: %d", e); return 0; }
    gram_way++;
  }
}
int door_udp_recv(unsigned char *p, unsigned room, unsigned ms)
{
  int w, got;
  if (gram == ~0u) return -1;
  w = ready(gram, 0, ms);
  if (w <= 0) return w;
  got = ws.recv(gram, (char *)p, (int)room, 0);
  if (got >= 0) return got;
  got = ws.error();
  return got == 10035 || got == 10040 /* longer than any answer of ours */ ? 0 : -1;
}
void door_udp_close(void) { if (ws.state == 1) gram_shut(); }
