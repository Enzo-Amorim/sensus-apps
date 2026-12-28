/* SPDX-License-Identifier: MIT
 * Ask the Car - the conversation (core/ask.h) on a thread of its own, and what the screen is told of it.
 * Nothing is asked before the person taps the button, and one tap is one conversation. */
#include "host.h"
#include "ask.h"
#include "door.h"
#include "glue.h"

enum { CMD_ASK = 1, STATE = 1024 };

static ask_state state;                                  /* written by the second thread; the screen may be half a second behind */
static volatile int busy, stop, way, asked;

/* ---- the second thread ---- */
static void env_pause(u32 ms) { Sleep(ms); }
static void env_log(const char *s)
{
  wchar_t w[128];
  unsigned i = 0;
  for (; s[i] && i < 127; i++) w[i] = (unsigned char)s[i] < 128 ? (wchar_t)s[i] : L'?';
  w[i] = 0;
  ihu_log(L"[ask] %s", w);
}
static int env_open(void)
{
  int e = 10004, i;                                      /* stopped before the first try */
  for (i = WAY_AS_IT_IS; i < WAYS && !stop; i++) {       /* first as the unit is; a permit only if its firewall says no */
    way = i;
    e = door_open(i);
    if (e != 10013) break;
  }
  return e;
}
static u32 env_ticks(void) { return GetTickCount(); }
static int env_stop(void) { return stop; }
static DWORD work(void *none)
{
  static const ask_env env = { env_open, door_send, door_recv, door_close, env_ticks, env_log, env_stop,
                               door_why, door_udp_send, door_udp_recv, door_udp_close, env_pause };
  (void)none;
  ask_run(&env, &state);
  __atomic_store_n(&busy, 0, __ATOMIC_RELEASE);
  return 0;
}
static int second_thread(void)                           /* one that gives way to the one that draws */
{
  HANDLE t = CreateThread(0, 0x40000, work, 0, 0x10000 /* STACK_SIZE_PARAM_IS_A_RESERVATION */, 0);
  if (!t) { ihu_log(L"[glue] no thread: error %u", GetLastError()); return 0; }
  CloseHandle(t);
  return 1;
}

/* ---- what the screen is told ---- */
static unsigned text(wchar_t *t, unsigned at, const char *s)
{
  while (*s && at < STATE - 1) {                         /* the only text that is not plain is the degree sign, in two bytes */
    unsigned c = (unsigned char)*s++;
    if (c >= 0xC2 && c < 0xE0 && *s) c = (c & 31) << 6 | ((unsigned char)*s++ & 63);
    t[at++] = (wchar_t)c;
  }
  t[at] = 0;
  return at;
}
static unsigned number(wchar_t *t, unsigned at, int v)
{
  char d[12], o[13];
  int n = 0, k = 0;
  unsigned u = v < 0 ? 0u - (unsigned)v : (unsigned)v;
  do d[n++] = (char)('0' + u % 10); while (u /= 10);
  if (v < 0) o[k++] = '-';
  while (n) o[k++] = d[--n];
  o[k] = 0;
  return text(t, at, o);
}
static unsigned pair(wchar_t *t, unsigned at, const char *name, int v) { return number(t, text(t, text(t, text(t, at, ",\""), name), "\":"), v); }

const wchar_t *glue_state(unsigned *n)
{
  static wchar_t now[STATE], sent[STATE];
  unsigned at, i;
  at = pair(now, text(now, 0, "{\"v\":1"), "asked", asked);
  at = pair(now, at, "busy", busy); at = pair(now, at, "step", state.step); at = pair(now, at, "end", state.end); at = pair(now, at, "code", state.code); at = pair(now, at, "way", way); at = pair(now, at, "wait", state.wait);
  at = pair(now, at, "answers", (int)state.answers); at = pair(now, at, "pace", (int)state.pace_ms); at = pair(now, at, "longest", (int)state.longest_ms);
  at = text(now, at, ",\"rows\":[");
  for (i = 0; i < ASK_VALUES; i++) {
    at = text(now, text(now, text(now, at, i ? ",{\"n\":\"" : "{\"n\":\""), ask_name((int)i)), "\",\"u\":\"");
    at = pair(now, text(now, text(now, at, ask_unit((int)i)), "\""), "has", state.value[i].has);
    at = text(now, pair(now, at, "t", state.value[i].tenths), "}");
  }
  at = text(now, at, "]}");
  for (i = 0; i <= at && now[i] == sent[i]; i++) { }
  if (i > at) return 0;
  for (i = 0; i <= at; i++) sent[i] = now[i];
  *n = at;
  return sent;
}

/* ---- what host.cpp calls ---- */
void glue_start(void) { }
void glue_tick(void) { }
void glue_beat(int shown) { (void)shown; }
void glue_command(int what, int value)
{
  (void)value;
  ihu_log(L"[glue] the screen asks: %d", what);
  if (what != CMD_ASK || __atomic_load_n(&busy, __ATOMIC_ACQUIRE)) return;
  stop = 0; asked = 1; busy = 1;
  if (!second_thread()) busy = 0;
}
void glue_end(void)
{
  int i;
  stop = 1;
  for (i = 0; i < 160 && __atomic_load_n(&busy, __ATOMIC_ACQUIRE); i++) Sleep(25);      /* up to four seconds: a look or a connection may be under way */
  if (busy) ihu_log(L"[glue] closed in the middle of a conversation");
}
