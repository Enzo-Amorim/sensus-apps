/* SPDX-License-Identifier: MIT
 * Text, numbers and paths, without a C library. */
#include "lg.h"

u32 lg_len(const char *s) { u32 n = 0; while (s[n]) n++; return n; }
int lg_eq(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return *a == *b; }
void lg_copy(char *to, u32 cap, const char *from)
{
  u32 i = 0;
  if (!cap) return;
  for (; from[i] && i + 1 < cap; i++) to[i] = from[i];
  to[i] = 0;
}

void lg_put_n(lg_text *t, const char *s, u32 n)
{
  u32 i;
  if (t->failed || n >= t->cap || t->len + n + 1 > t->cap) { t->failed = 1; return; }
  for (i = 0; i < n; i++) t->p[t->len + i] = s[i];
  t->len += n;
  t->p[t->len] = 0;
}
void lg_put(lg_text *t, const char *s) { lg_put_n(t, s, lg_len(s)); }
void lg_put_pad(lg_text *t, u32 v, u32 digits)
{
  char d[10];
  u32 n = 0;
  do { d[n++] = (char)('0' + v % 10); v /= 10; } while (v && n < 10);
  while (n < digits && n < 10) d[n++] = '0';
  while (n) lg_put_n(t, &d[--n], 1);
}
void lg_put_u32(lg_text *t, u32 v) { lg_put_pad(t, v, 1); }
void lg_put_size(lg_text *t, u32 bytes)
{
  if (bytes < 1024) { lg_put_u32(t, bytes); lg_put(t, bytes == 1 ? " byte" : " bytes"); }
  else if (bytes < 1024 * 1024) { lg_put_u32(t, bytes / 1024); lg_put(t, " KB"); }
  else {
    lg_put_u32(t, bytes >> 20); lg_put(t, "."); lg_put_u32(t, ((bytes & 0xFFFFF) * 10) >> 20); lg_put(t, " MB");
  }
}

u32 lg_wlen(const u16 *s) { u32 n = 0; while (s[n]) n++; return n; }
int lg_wends(const u16 *s, const char *end)
{
  u32 n = lg_wlen(s), e = lg_len(end), i;
  if (e > n) return 0;
  for (i = 0; i < e; i++) {
    u16 a = s[n - e + i];
    char b = end[i];
    if (a >= 'A' && a <= 'Z') a = (u16)(a + 32);
    if (b >= 'A' && b <= 'Z') b = (char)(b + 32);
    if (a != (u16)(u8)b) return 0;
  }
  return 1;
}

/* One character of UTF-16 at s[*i] as UTF-8 into out (4 bytes at most); a half of a pair that stands alone becomes
 * U+FFFD. Returns the bytes written and moves *i on. */
static u32 utf8_of(const u16 *s, u32 *i, char *out)
{
  u32 c = s[(*i)++];
  if (c >= 0xD800 && c < 0xDC00 && s[*i] >= 0xDC00 && s[*i] < 0xE000) c = 0x10000 + ((c - 0xD800) << 10) + (u32)(s[(*i)++] - 0xDC00);
  else if (c >= 0xD800 && c < 0xE000) c = 0xFFFD;
  if (c < 0x80) { out[0] = (char)c; return 1; }
  if (c < 0x800) { out[0] = (char)(0xC0 | (c >> 6)); out[1] = (char)(0x80 | (c & 0x3F)); return 2; }
  if (c < 0x10000) { out[0] = (char)(0xE0 | (c >> 12)); out[1] = (char)(0x80 | ((c >> 6) & 0x3F)); out[2] = (char)(0x80 | (c & 0x3F)); return 3; }
  out[0] = (char)(0xF0 | (c >> 18)); out[1] = (char)(0x80 | ((c >> 12) & 0x3F)); out[2] = (char)(0x80 | ((c >> 6) & 0x3F)); out[3] = (char)(0x80 | (c & 0x3F));
  return 4;
}
static void put_wide(lg_text *t, const u16 *s, u32 most, int json)
{
  static const char hex[] = "0123456789abcdef";
  u32 i = 0;
  if (json) lg_put(t, "\"");
  while (s[i] && i < most) {
    char c[4];
    u32 n = utf8_of(s, &i, c);
    if (n == 1 && json && (c[0] == '"' || c[0] == '\\')) { lg_put_n(t, "\\", 1); lg_put_n(t, c, 1); }
    else if (n == 1 && (u8)c[0] < 0x20) {
      if (json) { char u[6] = { '\\', 'u', '0', '0', hex[(u8)c[0] >> 4], hex[(u8)c[0] & 15] }; lg_put_n(t, u, 6); }
      else lg_put_n(t, "?", 1);                         /* a line of the index stays one line */
    }
    else lg_put_n(t, c, n);
  }
  if (s[i]) lg_put(t, "...");                           /* cut */
  if (json) lg_put(t, "\"");
}
void lg_put_wide(lg_text *t, const u16 *s, u32 most) { put_wide(t, s, most, 0); }
void lg_put_json_wide(lg_text *t, const u16 *s, u32 most) { put_wide(t, s, most, 1); }
void lg_put_json(lg_text *t, const char *s)
{
  static const char hex[] = "0123456789abcdef";
  lg_put(t, "\"");
  for (; *s; s++) {
    u8 c = (u8)*s;
    if (c == '"' || c == '\\') { lg_put_n(t, "\\", 1); lg_put_n(t, s, 1); }
    else if (c < 0x20) { char u[6] = { '\\', 'u', '0', '0', hex[c >> 4], hex[c & 15] }; lg_put_n(t, u, 6); }
    else lg_put_n(t, s, 1);
  }
  lg_put(t, "\"");
}

int lg_join(u16 *to, const u16 *a, const char *b, const u16 *c, const char *d, const u16 *e)
{
  u32 n = 0, i;
  for (i = 0; a && a[i]; i++) { if (n + 1 >= LG_PATH) goto over; to[n++] = a[i]; }
  for (i = 0; b && b[i]; i++) { if (n + 1 >= LG_PATH) goto over; to[n++] = (u16)(u8)b[i]; }
  for (i = 0; c && c[i]; i++) { if (n + 1 >= LG_PATH) goto over; to[n++] = c[i]; }
  for (i = 0; d && d[i]; i++) { if (n + 1 >= LG_PATH) goto over; to[n++] = (u16)(u8)d[i]; }
  for (i = 0; e && e[i]; i++) { if (n + 1 >= LG_PATH) goto over; to[n++] = e[i]; }
  to[n] = 0;
  return 1;
over:
  to[0] = 0;
  return 0;
}
