/* SPDX-License-Identifier: MIT
 * Nearby on Wikipedia - what the app's logic (core/nb.h) gets from the unit: memory, the log, its settings file, the
 * time, the car's position, and Wikipedia's answers. The logic runs on the GUI thread only; so does everything here
 * but work(), the second thread of a request, which touches nothing but its own Job.
 *
 * host_thread, host_write and host_read are adapted from apps/slint-showcase/host/host.cpp, and the order of the
 * network calls from apps/slint-showcase/src/net.rs, both MIT, of AYastrebov's sensus-slint. */
#include "host.h"
#include "net/net.h"
#include "nb.h"
#include "glue.h"

static wchar_t data[280];                                /* "\HDD3\Qt\0x000000A7\data\": the only folder the app writes to, besides its log */

/* ---- what vendor/sensus-slint/host/host.h promises to net.c ---- */

static HANDLE data_file(const wchar_t *name, DWORD access, DWORD how)
{
  wchar_t path[320];
  wsprintfW(path, L"%s%s", data, name);
  return CreateFileW(path, access, 0, 0, how, FILE_ATTRIBUTE_NORMAL, 0);
}
int host_write(const wchar_t *name, const void *bytes, unsigned n)
{
  DWORD put = 0;
  HANDLE f = data_file(name, GENERIC_WRITE, CREATE_ALWAYS);
  if (f == INVALID_HANDLE_VALUE) { ihu_log(L"[host] %s not written: error %u", name, GetLastError()); return 0; }
  int ok = WriteFile(f, bytes, n, &put, 0) && put == n;
  ok = FlushFileBuffers(f) && ok;
  CloseHandle(f);
  return ok;
}
int host_read(const wchar_t *name, void *bytes, unsigned n)
{
  DWORD got = 0;
  HANDLE f = data_file(name, GENERIC_READ, OPEN_EXISTING);
  if (f == INVALID_HANDLE_VALUE) return -1;
  int size = (int)GetFileSize(f, 0);
  if (n && !ReadFile(f, bytes, n, &got, 0)) size = -1;
  CloseHandle(f);
  return size;
}
/* A thread that gives way to the one that draws. */
int host_thread(DWORD (*work)(void *), void *arg)
{
  HANDLE t = CreateThread(0, 0x40000, work, arg, 0x10000 /* STACK_SIZE_PARAM_IS_A_RESERVATION */, 0);
  if (!t) { ihu_log(L"[host] no thread: error %u", GetLastError()); return 0; }
  HANDLE core = LoadLibraryW(L"coredll.dll");
  BOOL (*priority)(HANDLE, int) = core ? (BOOL (*)(HANDLE, int))GetProcAddressW(core, L"SetThreadPriority") : 0;
  if (priority) priority(t, 4 /* THREAD_PRIORITY_BELOW_NORMAL on CE */);
  CloseHandle(t);
  return 1;
}

/* ---- what the logic borrows ---- */

static void *env_alloc(u32 n) { return ihu_alloc(n); }
static void env_free(void *p) { ihu_free(p); }
static void env_log(const char *line)
{
  wchar_t w[200];
  unsigned i = 0;
  for (; line[i] && i < 199; i++) w[i] = (unsigned char)line[i] < 128 ? (wchar_t)line[i] : L'?';
  w[i] = 0;
  ihu_log(L"%s", w);
}
static int env_load(char *text, u32 cap)
{
  int n = host_read(L"settings.txt", text, cap);
  return n > (int)cap ? (int)cap : n;
}
static int env_save(const char *text, u32 n) { return host_write(L"settings.txt", text, n); }

/* ---- a mark on the disk while the unit is asked for something new ----
 * The settings keep "online" over a restart, so the app asks the unit for the position by itself after a start. Should
 * that call, or a request to Wikipedia, ever end the program, the next start would do the same, and nobody could reach
 * the switch. So data\asking is on the disk from each such call on, until calls of its kind are proven in this run:
 * the mark of one has stood for twenty seconds with the app on the screen all the while, and, for a request, the
 * second thread is through with the unit. Until then every call of that kind is marked anew. Leaving the screen or
 * being closed takes the mark away and proves nothing: the next call is marked again. A start that finds the mark
 * goes offline until the user says otherwise. */
enum { MARK_FOR = 20000 };
enum { ASK_POSITION, ASK_WAY_OUT, ASK_KINDS };           /* gps_start; net_ask with all that the second thread then asks */
static struct { int proven, open, left; DWORD at; } asks[ASK_KINDS];      /* left: the app was off the screen while this mark stood */
static int marked;                                       /* the file is there */
static void mark(int kind)
{
  if (asks[kind].proven) return;
  asks[kind].open = 1;
  asks[kind].left = 0;
  asks[kind].at = GetTickCount();
  if (!marked) host_write(L"asking", "1", 1);
  marked = 1;
}
static void unmark(void)
{
  wchar_t path[320];
  for (int k = 0; k < ASK_KINDS; k++) asks[k].open = 0;
  if (!marked) return;
  marked = 0;
  wsprintfW(path, L"%sasking", data);
  DeleteFileW(path);
}
/* Every 20 ms while the app is off the screen, so that no short absence is missed */
static void marks_left(void) { for (int k = 0; k < ASK_KINDS; k++) asks[k].left = 1; }
/* Every beat. out: a request is out, which may still end the program, on the screen or off it: its mark stays. */
static void marks(int shown, int out)
{
  int open = 0;
  if (!shown) marks_left();
  for (int k = 0; k < ASK_KINDS; k++) {
    if (!asks[k].open) continue;
    int busy = k == ASK_WAY_OUT && out;
    if (!busy && asks[k].left) asks[k].open = 0;         /* nothing is proven */
    else if (!busy && GetTickCount() - asks[k].at >= MARK_FOR) { asks[k].open = 0; asks[k].proven = 1; }
    open |= asks[k].open;
  }
  if (!open) unmark();
}

/* ---- the time ---- */

/* Seconds since 1970 of the unit's UTC (year, month, weekday, day, hour, minute, second, ms); 0 if that is no date.
 * In 32 bits, which last until 2106. */
static u32 seconds_of(const unsigned short *t)
{
  static const unsigned short before[12] = { 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334 };
  u32 y = t[0], m = t[1], p = y - 1, leap = (y % 4 == 0 && y % 100) || y % 400 == 0;
  if (y < 1970 || y > 2105 || m < 1 || m > 12 || t[3] < 1 || t[3] > 31 || t[4] > 23 || t[5] > 59 || t[6] > 60) return 0;
  u32 days = (y - 1970) * 365 + (p / 4 - p / 100 + p / 400 - 477) + before[m - 1] + (m > 2 && leap) + t[3] - 1;     /* 477 leap days before 1970 */
  return days * 86400 + t[4] * 3600u + t[5] * 60u + t[6];
}
/* Without a clock the app still has to tell how old a position is: then time counts from the unit's start. */
static void now(u32 *s, u32 *ms)
{
  static int told;
  unsigned short t[8] = { 0 };
  DWORD ticks = GetTickCount();
  *s = net_clock(t) ? seconds_of(t) : 0;
  *ms = t[7] % 1000;
  if (*s) return;
  if (!told++) ihu_log(L"[host] the unit's clock gives no date");
  *s = ticks / 1000;
  *ms = ticks % 1000;
}

/* ---- the position. It is never logged: testers pass their logs on. ---- */

static struct { int asked, running, state; unsigned seen; i32 lat, lon; u32 fix_s, fix_ms; } pos;

/* thousandths of an arcsecond to millionths of a degree: divided by 3.6, to the nearest */
static i32 millionths(int v)
{
  u32 a = v < 0 ? 0u - (u32)v : (u32)v, d = (a * 5 + 9) / 18;
  return v < 0 ? -(i32)d : (i32)d;
}
static int fits(int x, int y) { return (x || y) && x >= -648000000 && x <= 648000000 && y >= -324000000 && y <= 324000000; }

static void position_off(void)
{
  if (pos.running) gps_stop();
  pos.asked = pos.running = 0;
  pos.state = NB_GPS_OFF;
}
void glue_tick(int shown)
{
  static int odd;
  int x = 0, y = 0;
  if (!shown) marks_left();
  if (!shown || !nb_wants_position()) {
    if (pos.asked) position_off();
    return;
  }
  if (!pos.asked) {                                      /* once each time the app is online and on the screen */
    mark(ASK_POSITION);
    pos.asked = 1;
    pos.seen = 0;
    pos.running = gps_start() == 1;
    pos.state = pos.running ? NB_GPS_ASKED : NB_GPS_MISSING;
  }
  if (!pos.running) return;
  unsigned n = gps_read(&x, &y);                         /* longitude first */
  if (n == pos.seen) return;
  pos.seen = n;                                          /* looked at every 20 ms, so the time of a position is good enough to tell a speed */
  if (!fits(x, y)) { if (!odd++) ihu_log(L"[gps] numbers came that are no position"); return; }
  if (pos.state != NB_GPS_FIX) ihu_log(L"[gps] a position came");
  pos.state = NB_GPS_FIX;
  pos.lon = millionths(x);
  pos.lat = millionths(y);
  now(&pos.fix_s, &pos.fix_ms);
}

/* ---- a request to Wikipedia ---- */

enum { REFUSED = 10013, NO_SUCH_HOST = 11001, NO_DATA = 11004, CLOSED = 31 /* BR_ERR_IO */, TIME_UNKNOWN = 53, EXPIRED = 54 /* BR_ERR_X509_... */ };
typedef struct {
  char host[64], path[512], agent[200];                  /* filled by the GUI thread before the second one starts */
  int asked;                                             /* the unit took the wish for a way out */
  char *buf;                                             /* NB_ANSWER_MOST bytes */
  volatile int stop, done;                               /* the GUI thread sets the first, the second thread the other */
  int answer, firewall, all, socket, tls;                /* the second thread's, read once it is done */
  unsigned got;
  NetRoute route;
} Job;
static Job job;
static int job_on;

/* The second thread. The unit has to be asked for the way, then its firewall opened, for this program if it goes by
 * that, else for all of them, for as long as the request takes. */
static DWORD work(void *p)
{
  Job *j = p;
  DWORD start = GetTickCount();
  j->answer = -1;
  /* in the one car that is known the unit opened the way without ever calling back: a refusal or silence is no end */
  while (j->asked && j->answer == -1 && !j->stop && GetTickCount() - start < 2000) { Sleep(20); j->answer = net_answer(); }
  if (!j->stop) {
    j->firewall = net_firewall(0);
    if (j->firewall) { j->all = 1; j->firewall = net_firewall(1); }
    j->socket = net_connect(j->host, &j->route);
    int e = -j->socket;
    if (!j->all && !j->stop && (e == REFUSED || e == NET_NO_NAMES || (e >= NO_SUCH_HOST && e <= NO_DATA))) {
      /* the unit does not go by the rule for this program alone, for the connection or already for the lookup of the name, which another program may do */
      net_firewall_end();
      j->all = 1;
      j->firewall = net_firewall(1);
      j->socket = net_connect(j->host, &j->route);
    }
    if (j->socket >= 0) j->tls = net_fetch(j->socket, j->host, j->path, j->agent, 20, j->buf, NB_ANSWER_MOST, &j->got);     /* closes the socket */
    net_firewall_end();
  }
  __atomic_store_n(&j->done, 1, __ATOMIC_RELEASE);
  return 0;
}

static void put(char **to, const char *s) { while (*s) *(*to)++ = *s++; }
static void put_number(char **to, int v)
{
  char d[12];
  int n = 0;
  u32 a = v < 0 ? 0u - (u32)v : (u32)v;
  do { d[n++] = (char)('0' + a % 10); a /= 10; } while (a);
  if (v < 0) *(*to)++ = '-';
  while (n) *(*to)++ = d[--n];
}
/* 0 when an answer came, else a few words for the logic: main.qml looks for "clock" in them, and takes all that does
 * not begin with "answer" as "no connection" */
static const char *why(const Job *j, char *text)
{
  char *t = text;
  int e = j->socket < 0 ? -j->socket : j->tls;
  if (j->socket >= 0 && (!e || (e == CLOSED && j->got))) return 0;      /* closed without TLS's goodbye: the logic sees whether all of it came */
  if (j->socket >= 0 && e == NET_NO_CLOCK) put(&t, "the unit's clock could not be read (");
  else if (j->socket >= 0 && (e == EXPIRED || e == TIME_UNKNOWN)) put(&t, "the certificate is not valid at the time of the unit's clock (");
  else if (j->socket >= 0 && e == NET_TIMEOUT) put(&t, "no connection: too slow (");
  else if (j->socket >= 0) put(&t, "no connection: the secure line failed (");
  else put(&t, "no connection (");
  put_number(&t, e);
  put(&t, ")");
  *t = 0;
  return text;
}

static void fetched(void)
{
  char text[100];
  const char *w = why(&job, text);
  ihu_log(L"[net] done: permission %d, firewall 0x%x for %s, address %d of %d, socket %d, tls %d, %u bytes", job.answer, job.firewall,
          job.all ? L"all programs" : L"this program", job.route.tried, job.route.found, job.socket < 0 ? job.socket : 0, job.tls, job.got);
  nb_fetched(w, job.buf, job.got);
  net_give_back();
  ihu_free(job.buf);
  job.buf = 0;
  job_on = 0;
}

static void request(void)
{
  if (!nb_request(job.host, sizeof job.host, job.path, sizeof job.path)) return;
  const char *agent = nb_agent();
  unsigned i = 0;
  for (; agent[i] && i < sizeof job.agent - 1; i++) job.agent[i] = agent[i];
  job.agent[i] = 0;
  job.stop = job.done = job.firewall = job.all = job.socket = job.tls = 0;
  job.got = 0;
  job.buf = ihu_alloc(NB_ANSWER_MOST);
  if (!job.buf) { nb_fetched("not enough memory", 0, 0); return; }
  mark(ASK_WAY_OUT);
  job.asked = net_ask(job.host);                         /* the path is not logged: it has the position */
  if (!host_thread(work, &job)) {
    net_give_back();
    ihu_free(job.buf);
    job.buf = 0;
    nb_fetched("no connection: no second thread", 0, 0);
    return;
  }
  job_on = 1;
}

/* ---- what host.cpp calls ---- */

void glue_start(const wchar_t *base)
{
  static const nb_env env = { env_alloc, env_free, env_log, env_load, env_save };
  char c;
  wsprintfW(data, L"%sdata\\", base);
  nb_init(&env, 0);
  if (host_read(L"asking", &c, 1) >= 0) {
    ihu_log(L"[host] the last run ended while the unit was asked for the position or the way out: offline until it is switched on again");
    nb_command(NB_CMD_ONLINE, 0);
    marked = 1;
    unmark();
  }
}

void glue_command(int what, int value) { nb_command(what, value); }

void glue_beat(int shown)
{
  if (job_on && __atomic_load_n(&job.done, __ATOMIC_ACQUIRE)) fetched();       /* also while hidden: the way out is given back */
  marks(shown, job_on);
  if (!shown) return;
  nb_moment m = { 0 };
  now(&m.now_s, &m.now_ms);
  m.ticks = GetTickCount();
  m.gps = pos.state;
  if (pos.state == NB_GPS_FIX) { m.lat = pos.lat; m.lon = pos.lon; m.fix_s = pos.fix_s; m.fix_ms = pos.fix_ms; }
  nb_beat(&m);
  if (!job_on) request();
}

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
  static char sent[800];
  static wchar_t wide[800];
  const char *s = nb_state_json();
  if (nb_eq(s, sent) || nb_len(s) >= sizeof sent) return 0;
  nb_copy(sent, sizeof sent, s);
  *n = widen(s, nb_len(s), wide);
  return wide;
}

wchar_t *glue_nearby(unsigned *n)
{
  static u32 sent;                                       /* the logic begins at 1 */
  u32 serial = 0;
  const char *s = nb_nearby_json(&serial);
  if (serial == sent) return 0;
  unsigned bytes = nb_len(s);
  wchar_t *wide = ihu_alloc(2 * bytes + 2);
  if (!wide) return 0;                                   /* the next beat tries again */
  sent = serial;
  *n = widen(s, bytes, wide);
  return wide;
}

void glue_end(void)
{
  position_off();
  if (job_on) {                                          /* a second thread may be deep in a download */
    __atomic_store_n(&job.stop, 1, __ATOMIC_RELEASE);
    for (int i = 0; i < 100 && !__atomic_load_n(&job.done, __ATOMIC_ACQUIRE); i++) Sleep(20);
    /* Still out after two seconds: its firewall session is left to the unit. net_firewall_end() must not be called
     * from here: net.h allows one caller at a time, and the second thread may be inside net_firewall() or
     * net_firewall_end() at this moment, with the engine's handle that nothing guards. The session is a dynamic one
     * (net.c opens it with the flag 1, FWPM_SESSION_FLAG_DYNAMIC): its rules go when the process ends, which is next. */
    if (!__atomic_load_n(&job.done, __ATOMIC_ACQUIRE)) ihu_log(L"[net] closed while a request was out");
    net_give_back();
    job_on = 0;                                          /* the buffer stays: the second thread may still write to it */
  }
  unmark();                                              /* closed in good order: nothing is proven, and nothing went wrong */
}
