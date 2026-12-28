#!/bin/sh
# SPDX-License-Identifier: MIT
# Breaks the logic on purpose, one way at a time, in a scratch copy: every line of the output must say that checks fail.
# sh tests/mutate-core.sh
# each line: file, sed expression that breaks the logic; the tests must then fail
set -u
SRC=$(cd "$(dirname "$0")/.." && pwd)
run() {
  rm -rf /tmp/mut && mkdir -p /tmp/mut && cp -r $SRC/core $SRC/pc $SRC/tests $SRC/tools $SRC/Makefile /tmp/mut/ 
  cd /tmp/mut && sed -i "$2" "$1" && if cmp -s "$1" "$SRC/$1"; then echo "NOT APPLIED: $3"; return; fi
  if ! make pc >/dev/null 2>&1; then echo "does not compile: $3"; return; fi
  n=$(python3 tests/test_core.py 2>&1 | grep -c "^FAIL")
  echo "$n checks fail: $3"
}
run core/nearby.c 's|  if (!g.job) return;  .*|  /* gone */|' "an answer nobody asked for is taken"
run core/nearby.c 's|g.now.ticks - g.last_try < wait|g.now.ticks < g.last_try + wait|' "the wait is not safe at the end of the tick counter"
run core/nearby.c 's|g.fails ? (g.fails > 4 ? 300000 : 20000u << (g.fails - 1)) : stale|g.error[0] ? 20000 : stale|' "no growing wait"
run core/nearby.c 's|      if (g.online) { g.wanted = 1; g.fails = 0; }|      if (g.online) { g.wanted = 1; }|' "refresh does not begin the waits again"
run core/util.c 's|      } else if (e != .".*return 0;|      }|' "escapes are not checked"
run core/geo.c 's|  if (dl < -180e6) dl += 360e6;||' "the date line from the west"
run core/geo.c 's|  if (dl > 180e6) dl -= 360e6;||' "the date line from the east"
run core/http.c 's#      if (in + 2 > left || body\[in\] != .\\r. || body\[in + 1\] != .\\n.) { \*why = "the answer was cut off"; return 0; }#      if (in + 2 > left) { *why = "the answer was cut off"; return 0; }#' "the line end after a chunk is not looked at"
run core/util.c "s|  if (w->s\[w->i\] == '0') w->i++;|  if (0) w->i++;|" "numbers may begin with zeros"
