/* SPDX-License-Identifier: MIT
 * Reads the answer of a web server that was told "Connection: close": its first line, its head, and its body, which
 * comes whole, with a length, or in chunks. */
#include "nb.h"

static int hex(char c) { return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1; }

/* the value of a field of the head, without the blanks around it; 0: not there */
static const char *field(const char *head, u32 n, const char *name, u32 *len)
{
  const char *at = head;
  u32 left = n, w = nb_len(name);
  for (;;) {
    const char *f = nb_find_n(at, left, name);
    if (!f) return 0;
    if ((f == head || f[-1] == '\n') && f[w] == ':') {
      const char *v = f + w + 1, *end = head + n, *e;
      while (v < end && (*v == ' ' || *v == '\t')) v++;
      for (e = v; e < end && *e != '\r' && *e != '\n'; e++) {}
      while (e > v && (e[-1] == ' ' || e[-1] == '\t')) e--;
      *len = (u32)(e - v);
      return v;
    }
    left -= (u32)(f + 1 - at);
    at = f + 1;
  }
}

char *nb_http_body(char *answer, u32 *n, const char **why)
{
  const char *end_of_head, *v;
  char *body;
  u32 all = *n, head, left, len, status = 0;
  *why = "the answer is not from a web server";
  if (all < 12 || answer[0] != 'H' || answer[1] != 'T' || answer[2] != 'T' || answer[3] != 'P' || answer[4] != '/') return 0;
  end_of_head = nb_find_n(answer, all, "\r\n\r\n");
  if (!end_of_head) { *why = "the answer was cut off in its head"; return 0; }
  if (!nb_parse_u32(answer + 9, 3, &status)) return 0;
  if (status != 200) {
    *why = status == 429 ? "answer: Wikipedia asks to wait" : status >= 500 ? "answer: Wikipedia has a problem" : status == 403 ? "answer: Wikipedia refused the request" : "answer: not what was asked for";
    return 0;
  }
  head = (u32)(end_of_head - answer);
  body = answer + head + 4;
  left = all - head - 4;
  v = field(answer, head, "Transfer-Encoding", &len);
  if (v && nb_find_n(v, len, "chunked")) {                   /* size in hex, a line break, that many bytes, a line break; 0 ends */
    u32 in = 0, out = 0;
    for (;;) {
      u32 size = 0, digits = 0;
      while (in < left && hex(body[in]) >= 0 && digits < 8) { size = size * 16 + (u32)hex(body[in++]); digits++; }
      if (!digits) { *why = "the answer was cut off"; return 0; }
      while (in < left && body[in] != '\n') in++;           /* what may follow the size, and the line break */
      if (in >= left) { *why = "the answer was cut off"; return 0; }
      in++;
      if (!size) break;
      if (size > left - in) { *why = "the answer was cut off"; return 0; }
      for (u32 i = 0; i < size; i++) body[out + i] = body[in + i];      /* always towards the front */
      out += size; in += size;
      if (in + 2 > left || body[in] != '\r' || body[in + 1] != '\n') { *why = "the answer was cut off"; return 0; }
      in += 2;
    }
    *n = out;
    return body;
  }
  v = field(answer, head, "Content-Length", &len);
  if (v) {
    u32 want = 0;
    if (!nb_parse_u32(v, len, &want) || want > left) { *why = "the answer was cut off"; return 0; }
    *n = want;
    return body;
  }
  *n = left;                                                 /* neither: all that came before the line was closed */
  return body;
}
