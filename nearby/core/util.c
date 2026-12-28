/* SPDX-License-Identifier: MIT
 * Text and numbers, without a C library. */
#include "nb.h"

u32 nb_len(const char *s) { u32 n = 0; while (s[n]) n++; return n; }
int nb_eq(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return *a == *b; }
void nb_copy(char *to, u32 cap, const char *from)
{
  u32 i = 0;
  if (!cap) return;
  for (; from[i] && i + 1 < cap; i++) to[i] = from[i];
  to[i] = 0;
}
/* the first place of `what` in the n bytes, letters of any case alike; 0: not there */
const char *nb_find_n(const char *in, u32 n, const char *what)
{
  u32 w = nb_len(what), i, k;
  if (!w || w > n) return 0;
  for (i = 0; i + w <= n; i++) {
    for (k = 0; k < w; k++) {
      char a = in[i + k], b = what[k];
      if (a >= 'A' && a <= 'Z') a = (char)(a + 32);
      if (b >= 'A' && b <= 'Z') b = (char)(b + 32);
      if (a != b) break;
    }
    if (k == w) return in + i;
  }
  return 0;
}
int nb_parse_u32(const char *s, u32 n, u32 *out)
{
  u32 v = 0, i;
  if (!n || n > 9) return 0;
  for (i = 0; i < n; i++) { if (s[i] < '0' || s[i] > '9') return 0; v = v * 10 + (u32)(s[i] - '0'); }
  *out = v;
  return 1;
}

void nb_put_n(nb_text *t, const char *s, u32 n)
{
  u32 i;
  if (t->failed || t->len + n + 1 > t->cap) { t->failed = 1; return; }
  for (i = 0; i < n; i++) t->p[t->len + i] = s[i];
  t->len += n;
  t->p[t->len] = 0;
}
void nb_put(nb_text *t, const char *s) { nb_put_n(t, s, nb_len(s)); }
void nb_put_pad(nb_text *t, u32 v, u32 digits)
{
  char d[10];
  u32 n = 0;
  do { d[n++] = (char)('0' + v % 10); v /= 10; } while (v && n < 10);
  while (n < digits && n < 10) d[n++] = '0';
  while (n) nb_put_n(t, &d[--n], 1);
}
void nb_put_u32(nb_text *t, u32 v) { nb_put_pad(t, v, 1); }
void nb_put_fixed(nb_text *t, i32 v, u32 decimals)
{
  u32 a = v < 0 ? 0u - (u32)v : (u32)v, unit = 1, i;
  for (i = 0; i < decimals; i++) unit *= 10;
  if (v < 0) nb_put(t, "-");
  nb_put_u32(t, a / unit);
  nb_put(t, ".");
  nb_put_pad(t, a % unit, decimals);
}
void nb_put_json(nb_text *t, const char *s)
{
  static const char hex[] = "0123456789abcdef";
  nb_put(t, "\"");
  for (; *s; s++) {
    u8 c = (u8)*s;
    if (c == '"' || c == '\\') { nb_put_n(t, "\\", 1); nb_put_n(t, s, 1); }
    else if (c < 0x20) { char u[6] = { '\\', 'u', '0', '0', hex[c >> 4], hex[c & 15] }; nb_put_n(t, u, 6); }
    else nb_put_n(t, s, 1);
  }
  nb_put(t, "\"");
}

/* ---- is it JSON? A walk over one value; what it holds is the screens' business. ---- */

typedef struct { const char *s; u32 n, i; int error_key; } walk;
static void blank(walk *w) { while (w->i < w->n && (w->s[w->i] == ' ' || w->s[w->i] == '\n' || w->s[w->i] == '\r' || w->s[w->i] == '\t')) w->i++; }
static int hex_digit(char c) { return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F'); }
static int string(walk *w, int *is_error)
{
  u32 from = ++w->i;
  for (; w->i < w->n; w->i++) {
    char c = w->s[w->i];
    if ((u8)c < 0x20) return 0;
    if (c == '\\') {                                     /* only what JSON knows: the screens' reader refuses the rest */
      char e;
      if (++w->i >= w->n) return 0;
      e = w->s[w->i];
      if (e == 'u') {
        if (w->n - w->i < 5 || !hex_digit(w->s[w->i + 1]) || !hex_digit(w->s[w->i + 2]) || !hex_digit(w->s[w->i + 3]) || !hex_digit(w->s[w->i + 4])) return 0;
        w->i += 4;
      } else if (e != '"' && e != '\\' && e != '/' && e != 'b' && e != 'f' && e != 'n' && e != 'r' && e != 't') return 0;
      continue;
    }
    if (c == '"') {
      if (is_error) *is_error = w->i - from == 5 && w->s[from] == 'e' && w->s[from + 1] == 'r' && w->s[from + 2] == 'r' && w->s[from + 3] == 'o' && w->s[from + 4] == 'r';
      w->i++;
      return 1;
    }
  }
  return 0;
}
static int digits(walk *w)
{
  u32 from = w->i;
  while (w->i < w->n && w->s[w->i] >= '0' && w->s[w->i] <= '9') w->i++;
  return w->i > from;
}
/* -?(0|[1-9][0-9]*)(.[0-9]+)?([eE][+-]?[0-9]+)? */
static int number(walk *w)
{
  if (w->i < w->n && w->s[w->i] == '-') w->i++;
  if (w->i >= w->n) return 0;
  if (w->s[w->i] == '0') w->i++;
  else if (!digits(w)) return 0;
  if (w->i < w->n && w->s[w->i] == '.') { w->i++; if (!digits(w)) return 0; }
  if (w->i < w->n && (w->s[w->i] == 'e' || w->s[w->i] == 'E')) {
    w->i++;
    if (w->i < w->n && (w->s[w->i] == '+' || w->s[w->i] == '-')) w->i++;
    if (!digits(w)) return 0;
  }
  return 1;
}
static int word(walk *w, const char *name)
{
  u32 k = 0;
  for (; name[k]; k++) if (w->i + k >= w->n || w->s[w->i + k] != name[k]) return 0;
  w->i += k;
  return 1;
}
static int value(walk *w, u32 depth)
{
  char c;
  blank(w);
  if (w->i >= w->n || depth > 48) return 0;
  c = w->s[w->i];
  if (c == '"') return string(w, 0);
  if (c == '{' || c == '[') {
    char end = c == '{' ? '}' : ']';
    w->i++;
    blank(w);
    if (w->i < w->n && w->s[w->i] == end) { w->i++; return 1; }
    for (;;) {
      if (c == '{') {
        int is_error = 0;
        blank(w);
        if (w->i >= w->n || w->s[w->i] != '"' || !string(w, &is_error)) return 0;
        if (is_error && depth == 0) w->error_key = 1;
        blank(w);
        if (w->i >= w->n || w->s[w->i++] != ':') return 0;
      }
      if (!value(w, depth + 1)) return 0;
      blank(w);
      if (w->i >= w->n) return 0;
      if (w->s[w->i] == ',') { w->i++; continue; }
      if (w->s[w->i] == end) { w->i++; return 1; }
      return 0;
    }
  }
  if (c == 't') return word(w, "true");
  if (c == 'f') return word(w, "false");
  if (c == 'n') return word(w, "null");
  return number(w);
}
int nb_json_object(const char *s, u32 n, int *has_error)
{
  walk w = { s, n, 0, 0 };
  blank(&w);
  if (w.i >= n || s[w.i] != '{' || !value(&w, 0)) return 0;
  blank(&w);
  if (has_error) *has_error = w.error_key;
  return w.i == n;
}
