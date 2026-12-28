/* SPDX-License-Identifier: MIT
 * Throws damaged answers at the logic, built with the address and undefined-behaviour sanitizers: any read or write
 * outside a buffer, any leak, any overflow stops it.   make fuzz   (pc/fuzz <sample.json> [rounds]) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../core/nb.h"

static u32 seed = 0x9E3779B9u;
static u32 rnd(void) { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; }
static void *f_alloc(u32 n) { return malloc(n); }
static void f_free(void *p) { free(p); }
static void f_log(const char *s) { (void)s; }
static int f_load(char *t, u32 cap) { (void)t; (void)cap; return -1; }
static int f_save(const char *t, u32 n) { (void)t; (void)n; return 1; }

int main(int argc, char **argv)
{
  static const nb_env env = { f_alloc, f_free, f_log, f_load, f_save };
  static char body[200000], seeds[3][210000];
  u32 lens[3], rounds = argc > 2 ? (u32)atoi(argv[2]) : 200000, taken = 0, refused = 0, ticks = 1000;
  FILE *f = argc > 1 ? fopen(argv[1], "rb") : 0;
  if (!f) { fprintf(stderr, "usage: fuzz sample.json [rounds]\n"); return 2; }
  u32 n = (u32)fread(body, 1, sizeof body, f);
  fclose(f);
  lens[0] = (u32)snprintf(seeds[0], sizeof seeds[0], "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %u\r\n\r\n", n);
  memcpy(seeds[0] + lens[0], body, n); lens[0] += n;
  lens[1] = (u32)snprintf(seeds[1], sizeof seeds[1], "HTTP/1.1 200 OK\r\ntransfer-encoding: chunked\r\n\r\n%x\r\n", n / 2);
  memcpy(seeds[1] + lens[1], body, n / 2); lens[1] += n / 2;
  lens[1] += (u32)snprintf(seeds[1] + lens[1], 32, "\r\n%x\r\n", n - n / 2);
  memcpy(seeds[1] + lens[1], body + n / 2, n - n / 2); lens[1] += n - n / 2;
  memcpy(seeds[1] + lens[1], "\r\n0\r\n\r\n", 7); lens[1] += 7;
  lens[2] = (u32)snprintf(seeds[2], sizeof seeds[2], "HTTP/1.1 200 OK\r\nServer: x\r\n\r\n");
  memcpy(seeds[2] + lens[2], body, n); lens[2] += n;

  nb_init(&env, 0);
  nb_command(NB_CMD_ONLINE, 1);
  for (u32 r = 0; r < rounds; r++) {
    u32 which = rnd() % 3, len = lens[which], edits = rnd() % 6;
    /* a heap block of exactly the answer's size: one byte read past it is caught */
    char *a = malloc(len ? len : 1), host[80], path[400];
    const char *why = 0;
    memcpy(a, seeds[which], len);
    for (u32 e = 0; e < edits && len; e++) {
      u32 at = rnd() % len, kind = rnd() % 5;
      if (kind == 0) a[at] = (char)rnd();                                  /* any byte */
      else if (kind == 1) a[at] = "\r\n:{}[]\",0123456789abcdefx \\"[rnd() % 27];  /* a byte that means something */
      else if (kind == 2) len = at;                                        /* cut off */
      else if (kind == 3 && at < 400) len = at;                            /* cut off in the head */
      else if (kind == 4) { u32 m = rnd() % 64; if (at + m < len) memmove(a + at, a + at + m, len - at - m), len -= m; }
    }
    ticks += 30000;
    nb_moment m = { 1798345000u + ticks / 1000, ticks % 1000, ticks, NB_GPS_FIX, -22895900 + (i32)(rnd() % 2000), -43124000, 1798345000u, 0 };
    nb_beat(&m);
    nb_command(NB_CMD_REFRESH, 0);
    ticks += 4000; m.ticks = ticks;
    nb_beat(&m);
    if (nb_request(host, sizeof host, path, sizeof path)) {
      nb_fetched(0, a, len);
      const char *s = nb_state_json();
      if (strstr(s, "\"error\":\"\"")) taken++; else refused++;
    }
    /* and the two readers by themselves, on the exact block */
    { u32 l2 = len; int e = 0; char *b = nb_http_body(a, &l2, &why); if (b) nb_json_object(b, l2, &e); }
    free(a);
    if (r % 97 == 0) { nb_command(NB_CMD_LANG, (int)(rnd() % 4)); nb_command(NB_CMD_RADIUS, (int)(rnd() % 3 == 0 ? 5000 : 10000)); nb_command(NB_CMD_SWAP, (int)(rnd() % 2)); }
  }
  nb_command(NB_CMD_ONLINE, 0);                          /* gives the last answer back: the leak check sees a clean end */
  printf("fuzz: %u rounds, %u answers taken, %u refused, no fault\n", rounds, taken, refused);
  return taken && refused ? 0 : 1;
}
