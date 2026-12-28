#!/bin/sh
# SPDX-License-Identifier: MIT
# Breaks the conversation (core/ask.c) on purpose, one way at a time, in a scratch copy, and runs its tests on each:
# every line of the output must say that the break was NOTICED. A line that says MISSED is a hole in the tests.
#   sh tests/mutate-core.sh
# Each `run` names a sed expression (GNU sed) that breaks it, and what is broken then. Noticed means: a check of
# tests/test_core.py fails that does not fail on the source as it is, or the tests end badly, or the modules made by
# chance (pc/fuzz.c) end with a finding.
set -u
SRC=$(cd "$(dirname "$0")/.." && pwd)
T=${TMPDIR:-/tmp}/ask-mutate
missed=0; total=0
fresh() { rm -rf "$T" && mkdir -p "$T" && cp -r "$SRC/core" "$SRC/pc" "$SRC/tests" "$SRC/Makefile" "$T/" && cd "$T"; }

# what already fails without any break
fresh
make pc build/pc/fuzz >/dev/null 2>&1 || { echo "the source as it is does not build"; exit 1; }
python3 tests/test_core.py >"$T.base-out" 2>&1
grep "^FAIL" "$T.base-out" | sed 's/   <- .*//' | sort >"$T.base"
grep -q "checks," "$T.base-out" || { echo "the tests of the source as it is do not run to their end"; exit 1; }
build/pc/fuzz 2000 >/dev/null 2>&1 || { echo "the modules made by chance find something in the source as it is"; exit 1; }
[ -s "$T.base" ] && echo "note: $(wc -l <"$T.base" | tr -d ' ') checks fail on the source as it is; they do not count below"

run() {
  total=$((total + 1))
  fresh && sed -i "$1" core/ask.c
  if cmp -s core/ask.c "$SRC/core/ask.c"; then echo "NOT APPLIED (the source has changed, mend this line): $2"; missed=$((missed + 1)); return; fi
  if ! make pc build/pc/fuzz >/dev/null 2>&1; then echo "NOT BUILT (the break does not compile, mend this line): $2"; missed=$((missed + 1)); return; fi
  python3 tests/test_core.py >"$T.out" 2>&1; code=$?
  n=$(grep "^FAIL" "$T.out" | sed 's/   <- .*//' | sort | comm -23 - "$T.base" | wc -l | tr -d ' ')
  bad=0; grep -q "checks," "$T.out" || bad=1
  { build/pc/fuzz 2000; } >/dev/null 2>&1; chance=$?
  if [ "$n" -gt 0 ] || [ "$bad" -ne 0 ] || [ "$chance" -ne 0 ]; then
    echo "NOTICED ($n more checks fail$([ "$bad" -ne 0 ] && echo ', the tests end badly')$([ "$chance" -ne 0 ] && echo ', and the modules made by chance find it')): $2"
  else echo "MISSED: $2"; missed=$((missed + 1)); fi
}
run 's/ENGINE \& 255, 0x22,/ENGINE \& 255, 0x2E,/' "another service than reading"
run 's/ENGINE = 0x1630/ENGINE = 0x1631/' "another target"
run 's/TESTER = 0x0E80/TESTER = 0x0E00/' "another tester address"
run 's/  a.env->close();  .*/  ;/' "the connection is never closed"
run 's/  if ((e = a.env->open()) != 0) { say("no connection: ", e); over(ASK_NO_DOOR, e); return 0; }/  if ((e = a.env->open()) != 0) { a.env->close(); say("no connection: ", e); over(ASK_NO_DOOR, e); return 0; }/' "close after an open that failed"
run 's/  if (!one(0, \&took) || !parked()) return;/  if (!one(0, \&took)) return;/' "no parked check before the other values"
run 's/    if (!i \&\& !parked()) return;//' "no parked check in the pace part"
run 's/ || since(a.began) >= MOST_MS//' "no limit for the whole conversation"
run 's/went >= wait || since/since/' "no limit for one answer"
run 's/ wait = PENDING_MS;//' "wait-it-is-coming does not give more time"
run 's/        if (why == 0x78) {.*/        ;/' "wait-it-is-coming is taken for a refusal"
run 's/        if (n != 7u + LIST\[i\].bytes) return over(ASK_GARBLED, (int)n);//' "the length of a value is not looked at"
run 's/p\[4\] == 0x62 \&\& p\[5\] == q\[5\] \&\& p\[6\] == q\[6\]/p[4] == 0x62/' "the id in the answer is not looked at"
run 's/ \&\& p\[0\] == ENGINE >> 8 \&\& p\[1\] == (ENGINE \& 255)//' "the sender of an answer is not looked at"
run 's/a.in\[0\] != (u8)~a.in\[1\] || //' "the inverse version is not looked at"
run 's/ || a.in\[4\] || a.in\[5\]//' "the upper bytes of the length are not looked at"
run 's/  if (size > ROOM - HEAD) {.*/  ;/' "a message that does not fit is waited for"
run 's/return post(M_ALIVE_ANSWER, me, 2);/(void)me; return 1;/' "an alive check is not answered"
run 's/    if (kind == M_ALIVE \&\& !alive()) return 0;\n  }\n}/XX/; /^static int one/,/^}/ s/    if (kind == M_ALIVE \&\& !alive()) return 0;//' "an alive check in the middle of a question is not answered"
run 's/    if (a.env->stop()) { over(ASK_STOPPED, 0); return -1; }//' "stop is not looked at"
run 's/return a.env->send(m, HEAD + n) ? 1 : over(ASK_CLOSED, 0);/a.env->send(m, HEAD + n); return 1;/' "a send that fails is not noticed"
run 's/    if (got < 0 || (u32)got > ROOM - a.have) {.*/    if (got < 0) got = 0;/' "a closed connection is not noticed while waiting"
run '/^static int rest/,/^}/ s/    if (got < 0 || .*/    if (got < 0) got = 0;/' "a closed connection is not noticed in the pause"
run 's/return code == 0x10 ? 1 : over(ASK_NOT_LET_IN, code);/return code <= 0x11 ? 1 : over(ASK_NOT_LET_IN, code);/' "a routing code that says no is taken for yes"
run 's/  if (kind == M_LET_IN_ANSWER \&\& n < 9) return.*/ ;/' "a short routing answer is taken"
run 's/    if (kind == M_NOT_TAKEN) return.*//' "a diagnostic NACK is passed over"
run 's/    if (kind == M_REFUSED) return over(ASK_NOT_PASSED.*//' "a generic NACK to a question is passed over"
run 's/    if (a.s->end != ASK_REFUSED) return;/    return;/' "one value that is refused ends everything"
run 's/        a.s->value\[i\].has = 1;/        a.s->value[i].has = raw != 0 || i == 0;\n        a.s->value[i].has \&= i < 5;/' "a value that came is not told"
run 's/{ 0xF405, 1, 10,   1, -400,/{ 0xF405, 1, 10,   1, -40,/' "coolant counted wrong"
run 's/{ 0xF45B, 1, 1000, 255,/{ 0xF45B, 1, 1000, 256,/' "battery counted wrong"
run 's/REST_MS = 50 }/REST_MS = 1 }/' "almost no pause between two questions"
run '/^static int rest/,/^}/ s/    a.have += (u32)got;//' "what comes in during the pause is thrown away"
run 's/    if (took > a.s->longest_ms) a.s->longest_ms = took;/    a.s->longest_ms = took > 1000 ? 0 : 1;/' "the slowest answer is told wrong"
run '/^static int next/,/^}/ s/u32 went = since(from);/u32 went = a.env->ticks() > from + wait ? wait : 0;/' "the wait does not survive a clock that wraps"
run 's/ \&\& mine(p + 2)) {/) {/' "an answer for another tester is taken"
run 's/ \&\& mine(a.in + HEAD)) {/) {/' "a routing answer for another tester is taken"
run 's/i = i ? 0 : other)/i ^= 1)/' "a value that was refused is asked again in the pace part"
run 's/  if (a.env->stop()) return over(ASK_STOPPED, 0);//' "one more question goes out after stop"
# the gateway's state and the second try
run 's/TRIES = 2 }/TRIES = 3 }/' "a third connection"
run 's/TRIES = 2 }/TRIES = 1 }/' "no second try"
run 's/BUSY_MS = 10000/BUSY_MS = 600000/' "waits ten minutes for a busy line"
run 's/AGAIN_MS = 10000/AGAIN_MS = 100/' "no real wait before the second try"
run 's/LOOK_AGAIN_MS = 2000/LOOK_AGAIN_MS = 100/' "looks far too often while busy"
run 's/  if (g.further == BUSY) {/  if (0) {/' "a busy line is not waited for"
run 's/spare = g.further >= 0 \&\& g.further != BUSY ?/spare = g.further != BUSY ?/' "silence while waiting is taken for free"
run 's/if (spare == 2) break;/if (spare == 1) break;/' "the line is snatched at the first free look"
run 's/ ? spare + 1 : 0;$/ ? spare + 1 : spare;/' "two free looks need not be in a row"
run 's/return over(ASK_BUSY, 0);/return 1;/' "asks anyway after a minute of busy"
run 's/FREE = 0x00, BUSY = 0x12/FREE = 0x00, BUSY = 0x11/' "another busy byte"
run 's/(size == 32 || size == 33)/size >= 32/' "an announcement of any length is believed"
run 's/  if (size != n - HEAD) return;/  if (n < HEAD + 32 \&\& kind == M_WHO_ANSWER) return;/' "the length in a datagram is not looked at"
run 's/p\[1\] != (u8)~p\[0\] || //' "the inverse version of a datagram is not looked at"
run 's/p\[i\] = 0; }/p[i] = p[i]; }/' "the chassis number stays in memory"
run 's/many < LOOK_MOST/many < 1000000/' "a flood of datagrams is heard to its end"
run 's/e = a.s->step == ASK_LET_IN \&\& a.s->end == ASK_CLOSED;/e = a.s->end == ASK_CLOSED;/' "a close after the answer is tried again"
run 's/|| full(g)) busy = 1;/|| (full(g) \&\& 0)) busy = 1;/' "all lines taken is not busy"
run 's/    if (g.further == BUSY) busy = 1;                  .*/    ;/' "busy right after the close is not noticed"
run 's/a.s->end = busy ? ASK_BUSY : ASK_NOT_WANTED;/a.s->end = ASK_NOT_WANTED;/' "a busy line is told as not wanted"
run 's/if (busy || spare) /if (busy || spare || 1) /' "not wanted without a word from the gateway"
run 's/  return a.env->stop() ? over(ASK_STOPPED, 0) : 1;\n}/XX/; /^static int room/,/^}/ s/  return a.env->stop() ? over(ASK_STOPPED, 0) : 1;/  return 1;/' "connects after stop"
run '/^static int stay/,/^}/ s/    if (a.env->stop()) return over(ASK_STOPPED, 0);//; /^static int stay/,/^}/ s/  return a.env->stop() ? over(ASK_STOPPED, 0) : 1;/  return 1;/' "a wait does not look at stop"
echo
rm -rf "$T" "$T.base" "$T.base-out" "$T.out"
if [ "$missed" -eq 0 ]; then echo "all $total breaks were noticed"; else echo "$missed of $total breaks were MISSED or could not be made"; exit 1; fi
