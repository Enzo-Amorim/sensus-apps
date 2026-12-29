#!/bin/sh
# SPDX-License-Identifier: MIT
# Breaks the talk with the car (core/sound.c) on purpose, one way at a time, in a scratch copy, and runs its tests on
# each: every line of the output must say that the break was NOTICED. A line that says MISSED is a hole in the tests.
#   sh tests/mutate-core.sh          all of them, four parts side by side
#   sh tests/mutate-core.sh K        only part K, 0 to 3
# Each `run` names a sed expression (GNU sed) that breaks it, and what is broken then. Noticed means: a check of
# tests/test_core.py fails that does not fail on the source as it is, or the tests end badly, or the cars made by
# chance (pc/fuzz.c) end with a finding.
set -u
SRC=$(cd "$(dirname "$0")/.." && pwd)
PARTS=4
ME=${1:-}
if [ -z "$ME" ]; then
  O=$(mktemp -d "${TMPDIR:-/tmp}/sound-mutate-out.XXXXXX") || exit 1
  k=0; pids=""
  while [ $k -lt $PARTS ]; do sh "$0" $k >"$O/$k" 2>&1 & pids="$pids $!"; k=$((k + 1)); done
  worst=0; for p in $pids; do wait "$p" || worst=1; done
  cat "$O"/*
  n=$(grep -c '^NOTICED' "$O"/[0-9] | awk -F: '{ s += $2 } END { print s }')
  rm -rf "$O"
  if [ $worst -eq 0 ]; then echo "all $n breaks were noticed"; else echo "NOT ALL breaks were noticed ($n were), see above"; fi
  exit $worst
fi
T=$(mktemp -d "${TMPDIR:-/tmp}/sound-mutate.XXXXXX") || exit 1
trap 'rm -rf "$T"' EXIT
missed=0; total=0; at=0
mkdir -p "$T/w/core" "$T/w/pc" "$T/w/tests" "$T/w/build/pc"
cp "$SRC/core/sound.h" "$T/w/core/"; cp "$SRC/pc/fuzz.c" "$T/w/pc/"; cp "$SRC/tests/test_core.py" "$SRC/tests/test_boost.py" "$T/w/tests/"
cd "$T/w" || exit 1
CHECKS="-std=c11 -w -O1 -g -fno-sanitize-recover=undefined"
build() {
  rm -f build/pc/libsound.so build/pc/fuzz
  cc $CHECKS -shared -fPIC -fsanitize=undefined -o build/pc/libsound.so core/sound.c &&
  cc $CHECKS -fsanitize=address,undefined -o build/pc/fuzz core/sound.c pc/fuzz.c
}
# what already fails without any break
cp "$SRC/core/sound.c" core/sound.c
build >/dev/null 2>&1 || { echo "the source as it is does not build"; exit 1; }
python3 tests/test_core.py >"$T/base-out" 2>&1
grep "^FAIL" "$T/base-out" | sed 's/   <- .*//' | sort >"$T/base"
grep -q "checks," "$T/base-out" || { echo "the tests of the source as it is do not run to their end"; exit 1; }
build/pc/fuzz 20000 >/dev/null 2>&1 || { echo "the cars made by chance find something in the source as it is"; exit 1; }
[ -s "$T/base" ] && echo "note: $(wc -l <"$T/base" | tr -d ' ') checks fail on the source as it is; they do not count below"

run() {
  [ "${ONLY:-}" = boost ] && return 0           # ONLY=boost: the breaks of the boost alone
  at=$((at + 1))
  [ $((at % PARTS)) -eq "$ME" ] || return 0
  total=$((total + 1))
  cp "$SRC/core/sound.c" core/sound.c; sed -i "$1" core/sound.c
  if cmp -s core/sound.c "$SRC/core/sound.c"; then echo "NOT APPLIED (the source has changed, mend this line): $2"; missed=$((missed + 1)); return; fi
  if ! build >"$T/cc" 2>&1; then echo "NOT BUILT (the break does not compile, mend this line): $2"; missed=$((missed + 1)); return; fi
  python3 tests/test_core.py >"$T/out" 2>&1
  n=$(grep "^FAIL" "$T/out" | sed 's/   <- .*//' | sort | comm -23 - "$T/base" | wc -l | tr -d ' ')
  bad=0; grep -q "checks," "$T/out" || bad=1
  { build/pc/fuzz 20000; } >/dev/null 2>&1; chance=$?
  if [ "$n" -gt 0 ] || [ "$bad" -ne 0 ] || [ "$chance" -ne 0 ]; then
    echo "NOTICED ($n more checks fail$([ "$bad" -ne 0 ] && echo ', the tests end badly')$([ "$chance" -ne 0 ] && echo ', and the cars made by chance find it')): $2"
  else echo "MISSED: $2"; missed=$((missed + 1)); fi
}
# the messages
# a break of the boost, held against its own tests only
boost() {
  at=$((at + 1))
  [ $((at % PARTS)) -eq "$ME" ] || return 0
  total=$((total + 1))
  cp "$SRC/core/sound.c" core/sound.c; sed -i "$1" core/sound.c
  if cmp -s core/sound.c "$SRC/core/sound.c"; then echo "NOT APPLIED (the source has changed, mend this line): $2"; missed=$((missed + 1)); return; fi
  rm -f build/pc/libsound.so
  if ! cc $CHECKS -shared -fPIC -fsanitize=undefined -o build/pc/libsound.so core/sound.c >"$T/cc" 2>&1; then echo "NOT BUILT (the break does not compile, mend this line): $2"; missed=$((missed + 1)); return; fi
  python3 tests/test_boost.py 6000 >"$T/out" 2>&1
  n=$(grep -c "^FAIL" "$T/out")
  if [ "$n" -gt 0 ] || ! grep -q "checks," "$T/out"; then echo "NOTICED ($n checks of the boost fail): $2"; else echo "MISSED: $2"; missed=$((missed + 1)); fi
}

boost 's/SET_BASS = 0x06/SET_BASS = 0x08/' "the middle instead of the bass"
boost 's/SET_SUB = 0x18/SET_SUB = 0x1C/' "another number for the subwoofer"
boost 's/WHOLE = 0x80/WHOLE = 0x81/' "another word before the level"
boost 's/{ SET_BASS, SET_SUB }/{ SET_SUB, SET_BASS }/' "bass and subwoofer changed over"
boost 's/{ 2, 3 }, { 4, 6 }/{ 2, 3 }, { 4, 7 }/' "medium goes further than it says"
boost 's/  if (v > SND_TOP) v = SND_TOP;//' "no top"
boost 's/  return v > first ? v : first;/  return v;/' "a level above the top is brought down"
boost 's/  if (!inside(first)) return first; .*//' "a car without a subwoofer gets one"
boost 's/  if (!was) s->tone_sure = 0;.*//' "what is kept is not waited for"
boost 's/first\[j\] = s->has_tone && was ? s->tone_first\[j\] : s->tone\[j\];/first[j] = s->tone[j];/' "the boosted values are kept as the plain ones"
boost 's/first\[j\] = s->has_tone && was ?/first[j] = s->has_tone ?/' "what the person set by hand is forgotten"
boost 's/  if (!e->keep_tone(first, step)) return SND_E_KEEP;.*//' "nothing is kept before it moves"
boost 's/if (!e->keep_tone(first, step)) return SND_E_KEEP;/e->keep_tone(first, step);/' "it moves though nothing could be kept"
boost 's/if (!e->keep_tone(first, step))/if (!e->keep_tone(first, was))/' "the file does not know that the boost is about to be on"
boost 's/(s->tone_sure || seen++)/1/' "an old answer is believed at once"
boost 's/  back = settle(e, s, before, 1);/  back = 0;/' "nothing is put back"
boost 's/  if (back == 0) { s->boost = was; e->keep_tone(first, was); }/  s->boost = was; e->keep_tone(first, was);/' "put back, it says, and nobody saw it"
boost 's/ == SND_STOPPED) settle(e, s, want, 1);/ == SND_STOPPED) { }/' "closed on the way to off: it stays half way"
boost 's/if (r == 0) s->boost = 0; else e->keep_tone(first, was);/s->boost = 0;/' "off, it says, and nobody saw it"
boost 's/    if (s->deaf >> j \& 1) want\[j\] = first\[j\];//' "it goes on moving what does nothing"
boost 's/if (r == 0) { s->deaf |= not;/if (r == 0) {/' "it does not remember what does nothing"
boost 's/  if (r == SND_E_DIFFERENT) r = move_tone(e, s, s->tone, want, 0);.*//' "a lost message is not said again"
boost 's/  if (step == 0 \&\& !s->has_tone) return SND_DONE;.*//' "off asks the car though it was never on"
boost 's/  if (step < 0 || step >= SND_STEPS) return SND_E_WISH;//' "a step that there is not"

run 's/FROM = 0x2F/FROM = 0x2E/' "another sender"
run 's/TO = 1,/TO = 2,/' "another receiver"
run 's/CALL = 0x24/CALL = 0x25/' "another kind of message"
run 's/CHANNEL = 1 }/CHANNEL = 2 }/' "another channel"
run 's/SET_BAND = 0x1D/SET_BAND = 0x1C/' "another number for moving a band"
run 's/ASK_BANDS = 0x23/ASK_BANDS = 0x24/' "another number for asking the equalizer"
run 's/ASK_SOUND = 0x0C/ASK_SOUND = 0x0D/' "another number for asking the sound settings"
run 's/ n = 14;/ n = 13;/' "a band without its level"
run 's/p\[12\] = (u8)band; p\[13\] = (u8)(level \& 0xFF);/p[12] = (u8)(level \& 0xFF); p[13] = (u8)band;/' "band and level the wrong way round"
run 's/  s->sent++;//' "the running number stands still"
run 's/p\[6\] = (u8)(s->sent >> 8 \& 0xFF);/p[6] = 0;/' "the running number has one byte"
run 's/  if (!e->send(p, n)) return 0;/  e->send(p, n);/' "a message that the unit refuses is not noticed"
run 's/  e->pause(GAP);//' "no pause between two messages"
run 's/int inside(int v) { return v >= SND_LOW \&\& v <= SND_HIGH; }/int inside(int v) { return v >= SND_LOW - 1 \&\& v <= SND_HIGH + 1; }/' "levels up to 13"
run 's/SET_BAND, i + 1, want\[i\]/SET_BAND, i, want[i]/' "the band below is moved"
# what the car shows
run 's/type == 2 || type == 3 ? 5 : type == 1 || type == 4 ? 9 : 0/type == 2 ? 5 : type == 1 || type == 3 || type == 4 ? 9 : 0/' "five bands taken for nine"
run 's/type == 1 || type == 4 ? 9 : 0/9/' "an unknown amplifier is taken for nine bands"
run 's/for (i = 0; i < snd_bands(k->type); i++) if (!inside/for (i = 0; i < SND_BANDS; i++) if (!inside/' "junk above the five bands of the car stops everything"
run 's/for (i = 0; i < snd_bands(k->type); i++) if (!inside(k->level\[i\])) return 0;/i = 0; (void)i;/' "levels that no car has are believed"
run 's/  if (r == SND_OTHER_BUILD) return SND_E_BUILD;$/  ;/' "another build is not noticed at all"
run '/^static int run/,/^}/ s/  if (r == SND_OTHER_BUILD) return SND_E_BUILD;//' "another build is asked before it is noticed"
run '/^static int run/,/^}/ s/  if (r == SND_NO_PLAYER) return SND_E_PLAYER;//' "sent although nobody is there"
run '/^static int fetch/,/^}/ s/    if (r == SND_NO_PLAYER) return SND_E_PLAYER;//' "a Player that ends in the middle is told as silent"
run 's/    if (r != SND_SEEN) continue;//' "a look that saw nothing is believed"
run 's/{ if (snd_bands(k.type) < s->bands) s->bands = snd_bands(k.type); return SND_E_TYPE; }/return SND_E_TYPE;/' "nine bands turn into five, and the way back still moves nine"
run 's/    if (s->bands \&\& s->bands != snd_bands(k.type)) {.*//' "the number of bands may change on the way"
run 's/    if (!snd_bands(k.type)) { seen = -1; continue; }/    if (!snd_bands(k.type)) continue;/' "an unknown amplifier is told as silent"
# asking, waiting, and which answer is believed
run 's/WAITS = 20/WAITS = 4/' "waits 0.4 s for an answer"
run 's/WAITS = 20/WAITS = 200/' "waits 20 s for an answer"
run 's/WAIT = 100/WAIT = 1/' "looks without a pause"
run 's/sure = s->sure;/sure = 1;/' "the first look is believed at once"
run 's/if (right \&\& sure) { s->sure = 1; return 0; }/if (right \&\& sure) { s->sure = 1; return 0; } s->sure = right;/' "an answer that proves nothing counts as proof the next time"
run 's/if (want\[j\] != s->shown\[j\]) sure = 1;/sure = 1;/' "values that stood there before count as a new answer"
run 's/if (want\[j\] != s->shown\[j\]) sure = 1;/;/' "values that were not there before prove nothing"
run '/^static int fetch/,/^}/ s/^  s->sure = 0;//' "sure stays although an answer never came"
run 's/s->level\[j\] = s->shown\[j\] = k.level\[j\]/s->level[j] = k.level[j]/' "what the car has shown is not kept"
run 's/    right = 0;                                 .*//' "one right look counts, whatever comes after it"
run 's/  if (right) return 0;                         .*//' "values that never change are told as different"
run 's/    right = !want || j == s->bands;/    right = 1;/' "whatever the car shows is taken for what was asked"
run 's/  if (!say(e, s, ASK_BANDS, 0, 0)) return SND_E_SEND;/  ;/' "the car is not asked at all"
run 's/  if (r) s->sure = 0;  .*//' "after a set that failed, old values prove that the car is back"
# what must hold before a band moves
run 's/  if (s->preset != 0 && s->preset != SND_NO_PRESET) return SND_E_CUSTOM;//' "a preset of the car itself is changed"
run 's/s->preset != 0 && s->preset != SND_NO_PRESET/s->preset != 0/' "a second change is refused, as in the first car"
run 's/s->preset != 0 && s->preset != SND_NO_PRESET/s->preset != SND_NO_PRESET/' "a car on Custom is refused"
run 's/  if (job == SND_READ) return SND_DONE;/  if (job == SND_READ) { e->keep(s->level, s->bands); return SND_DONE; }/' "reading writes down first values"
run 's/    if (!e->keep(before, s->bands)) return SND_E_KEEP;/    e->keep(before, s->bands);/' "moved although the first values are not safe"
run 's/    if (!e->keep(before, s->bands)) return SND_E_KEEP;//' "the first values are never written down"
run 's/  if (!s->has_first) {/  {/' "the first values are written over"
run 's/s->first\[i\] = before\[i\];/s->first[i] = want[i];/' "the first values are the ones asked for"
run 's/if (!wish || !inside(wish\[i\])) return SND_E_WISH;/if (!wish) return SND_E_WISH;/' "a wish outside the range is taken"
run 's/if (!wish || !inside(wish\[i\])) return SND_E_WISH;/if (!inside(wish[i])) return SND_E_WISH;/' "a set without a wish"
run 's/before\[0\] < SND_HIGH ? before\[0\] + 1 : before\[0\] - 1/before[0] + 1/' "the try goes above the top"
run 's/before\[0\] + 1 : before\[0\] - 1/before[0] + 2 : before[0] - 2/' "the try moves two steps"
run 's/    if (want\[i\] == s->level\[i\]) continue;//' "every band is sent, also those that stay"
# the way back
run 's/  for (i = 0, back = 1; i < HOME .*/  for (i = 0, back = 0; i < 0; i++) {/' "nothing is put back"
run 's/HOME = 3 }/HOME = 1 }/' "one try home"
run 's/HOME = 3 }/HOME = 2 }/' "two tries home"
run 's/HOME = 3 }/HOME = 30 }/' "thirty tries home"
run 's/  if (job == SND_SET \&\& r == 0) return SND_DONE;/  if (job == SND_SET) return r ? r : SND_DONE;/' "a set that failed stays where it is"
run 's/  for (i = 0; i < s->bands; i++) if (want\[i\] != before\[i\]) s->level\[i\] = want\[i\];//' "only the bands that the car showed as moved go back"
run 's/    for (j = 0; back == SND_E_SEND \&\& .*/    (void)j;/' "after a refused message on the way back the band is not said again"
run 's/{ if (!home) return SND_E_SEND; r = SND_E_SEND; }/return SND_E_SEND;/' "the way back ends at the first refused message"
run 's/  return r ? r : i;/  return i;/' "a refused message is forgotten"
run 's/    if (!home \&\& e->stop()) return SND_STOPPED;/    if (e->stop()) return SND_STOPPED;/' "closing stops the way back"
run 's/    if (!home \&\& e->stop()) return SND_STOPPED;//' "goes on moving bands while the app closes"
run '/^static int fetch/,/^}/ { s/  if (home \&\& e->stop()) return SND_STOPPED;.*//; s/    if (e->stop()) return SND_STOPPED;/    if (!home \&\& e->stop()) return SND_STOPPED;/ }' "closing waits for an answer that nobody looks at"
run '/^static int fetch/,/^}/ { /ASK_BANDS/d; s/  if (home \&\& e->stop()) return SND_STOPPED;.*/  if (home \&\& e->stop()) return SND_STOPPED; if (!say(e, s, ASK_BANDS, 0, 0)) return SND_E_SEND;/ }' "closing puts back and does not ask once more"
run '/^static int fetch/,/^}/ s/    if (e->stop()) return SND_STOPPED;//' "a wait does not look at stop"
run 's/  if (back) return back;/  ;/' "a try that did not come home opens the presets"
run 's/  if (r) return r;$/  ;/' "a set that failed is told by how the way back went"
run 's/  s->moved = 1;//' "a good try does not open the presets"
run 's/  s->end = run(e, job, wish, s);/  s->end = run(e, job, wish, s); if (s->end == SND_STOPPED) s->end = SND_DONE;/' "a stopped job is told as done"
echo "part $ME: $((total - missed)) of $total noticed"
[ "$missed" -eq 0 ]
