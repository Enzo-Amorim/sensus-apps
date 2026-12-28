/* SPDX-License-Identifier: MIT
 * What the app does: keeps the settings, decides when Wikipedia is asked, takes its answer, and says all of it to the
 * screens as JSON. See nb.h for who calls what. One thread only. */
#include "nb.h"

#ifndef NB_CONTACT                         /* Wikipedia asks every program to say how its author can be reached */
#define NB_CONTACT "contact not set"
#endif

static const char *const LANGS[] = { "pt", "en", "es" };
static const u32 RADII[] = { 1000, 5000, 10000 };     /* 10 km is the most Wikipedia's search around a point allows */
enum { LANG_COUNT = 3, RADIUS_COUNT = 3, LANG_FIRST_DAY = 1 };

static struct {
  nb_env env;
  int miles;
  int online, swap;
  u32 lang, radius;
  nb_moment now;                           /* the last beat, the position already as the settings want it */
  int job;                                 /* 1 while a request is out */
  u32 job_lang, job_radius;
  i32 job_lat, job_lon;                    /* thousandths of a degree, as they were sent */
  int wanted;                              /* the refresh button */
  int tried;                               /* 1 once a request has ended */
  u32 fails;                               /* failures in a row since the user last asked for something */
  u32 last_try;                            /* ticks */
  char error[100];
  u32 stamp, tries;
  int has;                                 /* 1: an answer is kept */
  u32 has_lang, has_radius;
  i32 has_lat, has_lon;                    /* thousandths of a degree */
  char *nearby;                            /* the JSON for the screens, made when the answer came */
  u32 serial;
  char none[160];                          /* the same without an answer */
  char state[768];                         /* (with 720, the size of all this gave a constant that sensus-slint's A9 check reads as a divide: see Makefile.unit) */
} g;

static void log_line(const char *s) { if (g.env.log) g.env.log(s); }
static void *room(u32 n) { return g.env.alloc ? g.env.alloc(n) : 0; }
static void give(void *p) { if (p && g.env.free) g.env.free(p); }
static i32 thousandths(i32 micro) { return (micro >= 0 ? micro + 500 : micro - 500) / 1000; }

/* ---- the settings: a few lines of name=number ---- */

static void save(void)
{
  char buf[96];
  nb_text t = { buf, 0, sizeof buf, 0 };
  nb_put(&t, "online="); nb_put_u32(&t, (u32)g.online);
  nb_put(&t, "\nlang="); nb_put_u32(&t, g.lang);
  nb_put(&t, "\nradius="); nb_put_u32(&t, g.radius);
  nb_put(&t, "\nswap="); nb_put_u32(&t, (u32)g.swap);
  nb_put(&t, "\n");
  if (!g.env.save || !g.env.save(buf, t.len)) log_line("[nearby] the settings could not be saved");
}

static int number_of(const char *text, u32 n, const char *name, u32 *out)
{
  u32 w = nb_len(name), i, k;
  for (i = 0; i + w < n; i++) {
    if (i && text[i - 1] != '\n') continue;
    for (k = 0; k < w && text[i + k] == name[k]; k++) {}
    if (k == w && text[i + w] == '=') {
      u32 from = i + w + 1, len = 0;
      while (from + len < n && text[from + len] >= '0' && text[from + len] <= '9') len++;
      return nb_parse_u32(text + from, len, out);
    }
  }
  return 0;
}

static void load(void)
{
  char buf[200];
  u32 v;
  int n = g.env.load ? g.env.load(buf, sizeof buf) : -1;
  if (n <= 0) return;
  if (number_of(buf, (u32)n, "online", &v)) g.online = v == 1;
  if (number_of(buf, (u32)n, "lang", &v) && v < LANG_COUNT) g.lang = v;
  if (number_of(buf, (u32)n, "radius", &v)) for (u32 i = 0; i < RADIUS_COUNT; i++) if (RADII[i] == v) g.radius = v;
  if (number_of(buf, (u32)n, "swap", &v)) g.swap = v == 1;
}

/* ---- what the screens read ---- */

static void put_head(nb_text *t, u32 at_s, u32 at_ms, i32 lat, i32 lon, u32 lang, u32 radius)
{
  nb_put(t, "{\"stamp\":"); nb_put_u32(t, g.stamp);
  nb_put(t, ",\"at\":"); nb_put_u32(t, at_s); nb_put(t, "."); nb_put_pad(t, at_ms, 3);
  nb_put(t, ",\"lat\":"); nb_put_fixed(t, lat, 3);
  nb_put(t, ",\"lon\":"); nb_put_fixed(t, lon, 3);
  nb_put(t, ",\"lang\":\""); nb_put(t, LANGS[lang]);
  nb_put(t, "\",\"radius\":"); nb_put_u32(t, radius);
  nb_put(t, ",\"data\":");
}

static void forget(void)
{
  nb_text t = { g.none, 0, sizeof g.none, 0 };
  give(g.nearby);
  g.nearby = 0;
  g.has = 0;
  g.stamp++;
  put_head(&t, 0, 0, 0, 0, g.lang, g.radius);
  nb_put(&t, "null}");
  g.serial++;
}

static const char *gps_name(int state)
{
  return state == NB_GPS_FIX ? "fix" : state == NB_GPS_ASKED ? "asked" : state == NB_GPS_MISSING ? "missing" : "off";
}

static void say_state(void)
{
  nb_text t = { g.state, 0, sizeof g.state, 0 };
  int fix = g.now.gps == NB_GPS_FIX;
  nb_put(&t, "{\"now\":"); nb_put_u32(&t, g.now.now_s); nb_put(&t, "."); nb_put_pad(&t, g.now.now_ms % 1000, 3);
  nb_put(&t, ",\"online\":"); nb_put(&t, g.online ? "true" : "false");
  nb_put(&t, ",\"lang\":\""); nb_put(&t, LANGS[g.lang]);
  nb_put(&t, "\",\"radius\":"); nb_put_u32(&t, g.radius);
  nb_put(&t, ",\"miles\":"); nb_put(&t, g.miles ? "true" : "false");
  nb_put(&t, ",\"swap\":"); nb_put(&t, g.swap ? "true" : "false");
  nb_put(&t, ",\"pos\":{\"state\":\""); nb_put(&t, gps_name(g.now.gps));
  nb_put(&t, "\",\"lat\":"); nb_put_fixed(&t, fix ? g.now.lat : 0, 6);
  nb_put(&t, ",\"lon\":"); nb_put_fixed(&t, fix ? g.now.lon : 0, 6);
  nb_put(&t, ",\"at\":"); nb_put_u32(&t, fix ? g.now.fix_s : 0); nb_put(&t, "."); nb_put_pad(&t, fix ? g.now.fix_ms % 1000 : 0, 3);
  nb_put(&t, "},\"busy\":\""); nb_put(&t, g.job ? "nearby" : "");
  nb_put(&t, "\",\"error\":"); nb_put_json(&t, g.error);
  nb_put(&t, ",\"stamp\":"); nb_put_u32(&t, g.stamp);
  nb_put(&t, ",\"tries\":"); nb_put_u32(&t, g.tries);
  nb_put(&t, ",\"version\":\"" NB_VERSION "\"}");
  if (t.failed) nb_copy(g.state, sizeof g.state, "{}");   /* cannot happen with these sizes; never a cut-off text */
}

const char *nb_state_json(void) { return g.state; }
const char *nb_nearby_json(u32 *serial) { if (serial) *serial = g.serial; return g.nearby ? g.nearby : g.none; }
const char *nb_agent(void) { return "SensusNearby/" NB_VERSION " (Volvo Sensus head unit app; " NB_CONTACT ")"; }
int nb_wants_position(void) { return g.online; }

/* ---- start, commands, beats ---- */

void nb_init(const nb_env *env, int miles)
{
  give(g.nearby);
  for (u32 i = 0; i < sizeof g; i++) ((char *)&g)[i] = 0;
  if (env) g.env = *env;
  g.miles = miles != 0;
  g.lang = LANG_FIRST_DAY;
  g.radius = 10000;
  load();
  forget();
  say_state();
  log_line("[nearby] " NB_VERSION " started");
}

void nb_command(int what, int value)
{
  u32 i;
  switch (what) {
    case NB_CMD_ONLINE:
      g.online = value == 1;
      g.fails = 0;
      if (!g.online) { g.error[0] = 0; g.wanted = 0; g.now.gps = NB_GPS_OFF; forget(); }
      break;
    case NB_CMD_LANG:
      if (value < 0 || value >= LANG_COUNT) return;
      g.lang = (u32)value;
      g.fails = 0;
      break;
    case NB_CMD_RADIUS:
      for (i = 0; i < RADIUS_COUNT && RADII[i] != (u32)value; i++) {}
      if (i == RADIUS_COUNT) return;
      g.radius = (u32)value;
      g.fails = 0;
      break;
    case NB_CMD_REFRESH:
      if (g.online) { g.wanted = 1; g.fails = 0; }
      return;
    case NB_CMD_SWAP:
      g.swap = value == 1;
      g.now.gps = g.now.gps == NB_GPS_FIX ? NB_GPS_ASKED : g.now.gps;     /* until the next beat brings it the other way round */
      break;
    default: {                             /* what the screens found out about their engine: said in the log, changes nothing */
      char line[200];
      if (nb_probe_line(what, value, line, sizeof line)) log_line(line);
      if (nb_probe_sum(what, line, sizeof line)) log_line(line);
      return;
    }
  }
  save();
  say_state();
}

void nb_beat(const nb_moment *m)
{
  g.now = *m;
  if (g.swap) { i32 lat = g.now.lat; g.now.lat = g.now.lon; g.now.lon = lat; }
  if (!g.online) g.now.gps = NB_GPS_OFF;
  say_state();
}

/* ---- Wikipedia ---- */

int nb_request(char *host, u32 hostcap, char *path, u32 pathcap)
{
  nb_text h = { host, 0, hostcap, 0 }, p = { path, 0, pathcap, 0 };
  i32 lat, lon;
  u32 wait, far;
  int stale, moved;
  if (!g.online || g.now.gps != NB_GPS_FIX || g.job) return 0;
  lat = thousandths(g.now.lat);
  lon = thousandths(g.now.lon);
  far = g.radius / 10 > 300 ? g.radius / 10 : 300;       /* a tenth of the distance looked at, at least 300 m */
  stale = !g.has || g.has_lang != g.lang || g.has_radius != g.radius;
  moved = g.has && nb_further(g.has_lat * 1000, g.has_lon * 1000, g.now.lat, g.now.lon, far);
  if (!g.wanted && !stale && !moved) return 0;
  /* After a failure it tries again by itself, but ever more rarely: 20 s, 40, 80, 160, then every 5 minutes. Without a
   * network each try makes the unit open its firewall, and Wikipedia's "wait" and "no" are to be respected. */
  wait = g.wanted ? 3000 : g.fails ? (g.fails > 4 ? 300000 : 20000u << (g.fails - 1)) : stale ? 5000 : 20000;
  if (g.tried && g.now.ticks - g.last_try < wait) return 0;

  nb_put(&h, LANGS[g.lang]); nb_put(&h, ".wikipedia.org");
  nb_put(&p, "/w/api.php?action=query&format=json&formatversion=2&generator=geosearch&ggscoord=");
  nb_put_fixed(&p, lat, 3); nb_put(&p, "%7C"); nb_put_fixed(&p, lon, 3);
  nb_put(&p, "&ggsradius="); nb_put_u32(&p, g.radius);
  nb_put(&p, "&ggslimit="); nb_put_u32(&p, NB_LIMIT);
  nb_put(&p, "&prop=coordinates%7Cdescription%7Cextracts&colimit="); nb_put_u32(&p, NB_LIMIT);
  nb_put(&p, "&exintro=1&explaintext=1&exsentences=4&exlimit="); nb_put_u32(&p, NB_LIMIT);
  if (h.failed || p.failed) return 0;
  g.job = 1; g.wanted = 0;
  g.job_lang = g.lang; g.job_radius = g.radius; g.job_lat = lat; g.job_lon = lon;
  say_state();
  return 1;
}

void nb_fetched(const char *why, const char *answer, u32 n)
{
  char *copy = 0, *body = 0, *json = 0;
  u32 len = n;
  int refused = 0;
  if (!g.job) return;                                    /* nobody asked: an answer to nothing */
  g.job = 0;
  g.tries++;
  g.tried = 1;
  g.last_try = g.now.ticks;
  if (!g.online) { say_state(); return; }                /* the user went offline meanwhile: nothing of it is kept */
  if (!why && (!answer || !n)) why = "no answer";
  if (!why && n >= NB_ANSWER_MOST) why = "answer: too long";
  if (!why && !(copy = room(n + 1))) why = "not enough memory";
  if (!why) {
    for (u32 i = 0; i < n; i++) copy[i] = answer[i];
    copy[n] = 0;
    body = nb_http_body(copy, &len, &why);
    if (body) {
      why = 0;
      if (!nb_json_object(body, len, &refused)) why = "answer: not what was asked for";
      else if (refused) why = "answer: Wikipedia refused the request";
    }
  }
  if (!why && !(json = room(len + 200))) why = "not enough memory";
  if (why) {
    nb_copy(g.error, sizeof g.error, why);
    if (g.fails < 100) g.fails++;
    give(copy);
    say_state();
    return;
  }
  {
    nb_text t = { json, 0, len + 200, 0 };
    g.stamp++;
    put_head(&t, g.now.now_s, g.now.now_ms % 1000, g.job_lat, g.job_lon, g.job_lang, g.job_radius);
    nb_put_n(&t, body, len);
    nb_put(&t, "}");
    give(copy);
    if (t.failed) { g.stamp--; give(json); nb_copy(g.error, sizeof g.error, "not enough memory"); g.fails++; say_state(); return; }
  }
  give(g.nearby);
  g.nearby = json;
  g.has = 1;
  g.has_lang = g.job_lang; g.has_radius = g.job_radius; g.has_lat = g.job_lat; g.has_lon = g.job_lon;
  g.error[0] = 0;
  g.fails = 0;
  g.serial++;
  say_state();
}
