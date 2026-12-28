/* SPDX-License-Identifier: MIT
 * Nearby on Wikipedia - the app's logic, shared by the head unit and the PC.
 *
 * Plain C without a C library and without any call to a system: the host around it (host/ on the unit, pc/ on a PC)
 * gives it the time, the car's position and the answers of the network, and shows what it says. Everything here runs
 * on one thread. So the code that is tested on a PC is the same code that is built for the unit. */
#pragma once

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int i32;

#define NB_VERSION "0.3.0-beta"
#define NB_LIMIT 20                        /* places asked for: as many as come with a summary in one request */
#define NB_ANSWER_MOST (400u * 1024u)      /* the longest answer of Wikipedia that is taken, with its head */

/* what the host lends the logic */
typedef struct {
  void *(*alloc)(u32 n);                   /* 0: none left */
  void (*free)(void *p);
  void (*log)(const char *line);
  int (*load)(char *text, u32 cap);        /* the saved settings: their length, or -1 */
  int (*save)(const char *text, u32 n);    /* 1: saved */
} nb_env;

enum { NB_CMD_ONLINE = 1, NB_CMD_LANG, NB_CMD_RADIUS, NB_CMD_REFRESH, NB_CMD_SWAP };    /* what the screens ask for, with one number */
enum { NB_CMD_MATHS = 100, NB_CMD_PLACES = 200 };      /* what the screens found out about their engine: lines for the log only (probe.c) */
enum { NB_GPS_OFF, NB_GPS_ASKED, NB_GPS_FIX, NB_GPS_MISSING };

typedef struct {
  u32 now_s, now_ms;                       /* the date and time, seconds since 1970 UTC and the milliseconds after them */
  u32 ticks;                               /* milliseconds that only grow (they may wrap) */
  int gps;                                 /* NB_GPS_... */
  i32 lat, lon;                            /* millionths of a degree, as the unit names them */
  u32 fix_s, fix_ms;                       /* when that position came */
} nb_moment;

void nb_init(const nb_env *env, int miles);
void nb_command(int what, int value);
void nb_beat(const nb_moment *m);          /* about twice a second while the app is on the screen */
int nb_wants_position(void);               /* 1 while the app is online: only then may the car be asked where it is */

/* 1: a request is due, to https://<host><path>. The host makes it and answers with nb_fetched, exactly once. */
int nb_request(char *host, u32 hostcap, char *path, u32 pathcap);
/* why: 0 when the answer came, else a few words. answer: all that the server sent, head included. */
void nb_fetched(const char *why, const char *answer, u32 n);

const char *nb_state_json(void);           /* as of the last beat; ends with a 0 byte */
const char *nb_nearby_json(u32 *serial);   /* Wikipedia's answer with where and when it was asked; new when *serial is */
const char *nb_agent(void);                /* how the app names itself to Wikipedia */

/* ---- util.c ---- */
u32 nb_len(const char *s);
int nb_eq(const char *a, const char *b);
void nb_copy(char *to, u32 cap, const char *from);
const char *nb_find_n(const char *in, u32 n, const char *what);
int nb_parse_u32(const char *s, u32 n, u32 *out);            /* 1: all n characters are digits */
typedef struct { char *p; u32 len, cap; int failed; } nb_text;      /* a text in a room of fixed size */
void nb_put(nb_text *t, const char *s);
void nb_put_n(nb_text *t, const char *s, u32 n);
void nb_put_u32(nb_text *t, u32 v);
void nb_put_pad(nb_text *t, u32 v, u32 digits);
void nb_put_fixed(nb_text *t, i32 v, u32 decimals);          /* -22895900 with 6 -> -22.895900 */
void nb_put_json(nb_text *t, const char *s);
int nb_json_object(const char *s, u32 n, int *has_error);    /* 1: one JSON object and nothing else */
/* ---- geo.c ---- */
int nb_further(i32 lat1, i32 lon1, i32 lat2, i32 lon2, u32 metres);
/* ---- probe.c ---- */
int nb_probe_count(void);                                     /* how many questions the screens put to their engine */
int nb_probe_line(int what, int value, char *line, u32 cap); /* 1: a line for the log about this command */
int nb_probe_sum(int what, char *line, u32 cap);             /* 1: after the last question, how it went */
/* ---- http.c ---- */
/* The body of an answer with status 200, cut out of it in place: where it starts, and its length in *n. 0 with a few
 * words in *why when the answer is not a whole one. */
char *nb_http_body(char *answer, u32 *n, const char **why);
