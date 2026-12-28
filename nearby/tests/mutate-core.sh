#!/bin/sh
# SPDX-License-Identifier: MIT
# Breaks the logic on purpose, one way at a time, in a scratch copy: every line of the output must say that checks fail.
# sh tests/mutate-core.sh
# each line: file, sed expression that breaks the logic; the tests must then fail
set -u
SRC=$(cd "$(dirname "$0")/.." && pwd)
run() {
  rm -rf /tmp/mut && mkdir -p /tmp/mut && cp -r $SRC/core $SRC/pc $SRC/tests $SRC/tools $SRC/qml $SRC/Makefile /tmp/mut/ 
  cd /tmp/mut && sed -i "$2" "$1" && if cmp -s "$1" "$SRC/$1"; then echo "NOT APPLIED: $3"; return; fi
  if ! make pc >/dev/null 2>&1; then echo "does not compile: $3"; return; fi
  n=$(python3 tests/${4:-test_core.py} 2>&1 | grep -c "^FAIL")
  echo "$n checks fail: $3"
}
# the same for the screens' own arithmetic and the questions to the engine: tests/test_maths.py must notice
maths() { run "$1" "$2" "$3" test_maths.py; }
run core/nearby.c 's|  if (!g.job) return;  .*|  /* gone */|' "an answer nobody asked for is taken"
run core/nearby.c 's|g.now.ticks - g.last_try < wait|g.now.ticks < g.last_try + wait|' "the wait is not safe at the end of the tick counter"
run core/nearby.c 's|g.fails ? (g.fails > 4 ? 300000 : 20000u << (g.fails - 1)) : stale|g.error[0] ? 20000 : stale|' "no growing wait"
run core/nearby.c 's|      if (g.online) { g.wanted = 1; g.fails = 0; }|      if (g.online) { g.wanted = 1; }|' "refresh does not begin the waits again"
run core/util.c 's|      } else if (e != .".*return 0;|      }|' "escapes are not checked"
run core/geo.c 's|  if (dl < -180e6) dl += 360e6;||' "the date line from the west"
run core/geo.c 's|  if (dl > 180e6) dl -= 360e6;||' "the date line from the east"
run core/http.c 's#      if (in + 2 > left || body\[in\] != .\\r. || body\[in + 1\] != .\\n.) { \*why = "the answer was cut off"; return 0; }#      if (in + 2 > left) { *why = "the answer was cut off"; return 0; }#' "the line end after a chunk is not looked at"
run core/util.c "s|  if (w->s\[w->i\] == '0') w->i++;|  if (0) w->i++;|" "numbers may begin with zeros"
maths qml/Wiki.js 's|    for (i = 0; i < 6; i++) r = (r + v / r) / 2|    for (i = 0; i < 1; i++) r = (r + v / r) / 2|' "the square root stops after one step"
maths qml/Wiki.js 's|    if (x > PI / 2) x = PI - x|    if (x > PI) x = PI - x|' "the sine is not brought under a quarter turn"
maths qml/Wiki.js 's|    if (x > 0.5) return PI / 2 - 2 \* arcsine(root((1 - x) / 2))|    if (x > 2) return 0|' "the arcsine uses its series beyond a half"
maths qml/Wiki.js 's|    if (x < 0) r = PI - r|    if (x < 0) r = r|' "the angle forgets the west half"
maths qml/Wiki.js 's|    if (ay > ax) r = PI / 2 - r|    if (ay > ax) r = r|' "the angle forgets the steep half"
maths qml/Wiki.js 's|    var h = a \* a + cosine(rad(lat1)) \* cosine(rad(lat2)) \* b \* b|    var h = a * a|' "the distance counts north and south only, as the car showed for one place"
maths qml/Wiki.js 's|    var x = sine(rad(lat2 - lat1)) + sine(rad(lat1)) \* cosine(rad(lat2)) \* 2 \* half \* half|    var x = sine(rad(lat2 - lat1))|' "the direction forgets how meridians close in"
maths qml/Wiki.js 's|    return d < 0 ? d + 360 : d|    return d|' "directions west of north are negative"
maths qml/Wiki.js 's|function rad(d) { return d \* PI / 180 }|function rad(d) { return d * Math.PI / 180 }|' "Wiki.js asks the engine for pi again"
maths qml/Wiki.js 's|    if (!(real(lat1) \&\& real(lon1) \&\& real(lat2) \&\& real(lon2))) return 0|    if (0) return 0|' "positions that are no numbers are worked with"
maths qml/Probe.js 's|    if (v !== v) return NOT_A_NUMBER|    if (0) return NOT_A_NUMBER|' "an answer that is no number is sent as a number"
maths qml/Probe.js 's|    function () { return Math.sqrt(2) },|    function () { return 1.414213562 },|' "a question is answered without asking the engine"
maths core/probe.c 's|      ok = value >= good ? (u32)value - (u32)good <= NEAR : (u32)good - (u32)value <= NEAR;|      ok = 1;|' "every answer of the engine is called ok"
maths core/probe.c 's|    if (!ok) wrong++;|    ;|' "wrong answers are not counted"
maths core/probe.c 's|    else if (percent == 998) nb_put(\&t, "not a number");|    else if (percent == 998) nb_put(\&t, "100 % of the shown one");|' "a distance that is no number is passed off as right"
