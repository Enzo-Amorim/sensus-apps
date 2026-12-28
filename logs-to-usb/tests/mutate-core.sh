#!/bin/sh
# SPDX-License-Identifier: MIT
# Breaks the logic on purpose, one way at a time, in a scratch copy, and runs the tests of the logic on each: every
# line of the output must say that the break was NOTICED. A line that says MISSED is a hole in the tests.
#   sh tests/mutate-core.sh
# Each `run` names a file, a sed expression that breaks it, and what is broken then. Noticed means: checks of
# tests/test_core.py fail (or it ends badly), or the units made by chance (pc/fuzz.c) end with a finding.
set -u
SRC=$(cd "$(dirname "$0")/.." && pwd)
T=${TMPDIR:-/tmp}/logs-mutate
missed=0; total=0
run() {
  total=$((total + 1))
  rm -rf "$T" && mkdir -p "$T" && cp -r "$SRC/core" "$SRC/pc" "$SRC/tests" "$SRC/tools" "$SRC/Makefile" "$T/"
  cd "$T" && sed -i "$2" "$1"
  if cmp -s "$1" "$SRC/$1"; then echo "NOT APPLIED (the source has changed, mend this line): $3"; missed=$((missed + 1)); return; fi
  if ! make pc build/pc/fuzz >/dev/null 2>&1; then echo "NOTICED by the compiler: $3"; return; fi
  out=$(python3 tests/test_core.py 2>&1); code=$?
  n=$(printf '%s\n' "$out" | grep -c "^FAIL")
  build/pc/fuzz 250 >/dev/null 2>&1; chance=$?
  if [ "$n" -gt 0 ] || [ "$code" -ne 0 ] || [ "$chance" -ne 0 ]; then
    echo "NOTICED ($n checks fail$([ "$code" -ne 0 ] && [ "$n" -eq 0 ] && echo ', the tests end badly')$([ "$chance" -ne 0 ] && echo ', and the units made by chance find it')): $3"
  else echo "MISSED: $3"; missed=$((missed + 1)); fi
}
run core/logs.c 's/  if (name\[n - 1\] == . . || name\[n - 1\] == .\..) return 0;//' "names that end in a blank or a dot are taken"
run core/logs.c 's/    if (!is_log(g, \&l.f)) continue;/    if (l.f.folder) continue;/' "a save copies every file, not only logs"
run core/logs.c 's/  if (highest < 9999) return highest + 1;/  return highest + 1;/' "after 9999 comes 10000"
run core/logs.c 's/      if (error == 183 || error == 80 || env->is_folder(s.dest)) {/      if (0) {/' "a number that is taken meanwhile ends the save"
run core/logs.c 's/  if (high || size > LG_FILE_MOST) { /  if (0) { /' "a file over 4 MB is copied from its beginning"
run core/logs.c 's/  if (s.copied_bytes >= LG_TOTAL_MOST) { /  if (0) { /' "no limit for one save"
run core/logs.c 's/    if (usable(l.f.name, LG_NAME) \&\& s.held < LG_PER_GROUP) wcopy/    if (usable(l.f.name, LG_NAME)) wcopy/' "more names are kept than there is room for"
run core/logs.c 's/    for (k = n; k > 0 \&\& numbers\[k - 1\] > v; k--)/    for (k = n; k > 0 \&\& numbers[k - 1] < v; k--)/' "the stick with the highest number is used"
run core/logs.c 's/    if (!env->write(s.out, chunk, got, \&error)) { stopped(error ? error : 1); return; }/    env->write(s.out, chunk, got, \&error);/' "a write that fails is not noticed"
run core/logs.c 's/  env->close(s.in); s.in = 0;\n  if (!env->flush/XX/; /^static void file_end/,/^}/ s/  env->close(s.in); s.in = 0;//' "a file that was read is left open"
run core/logs.c 's/  u32 budget = LG_STEP;/  u32 budget = 0xFFFFFFFFu;/' "a whole file is copied in one step"
run core/logs.c 's/  for (i = 0; i < s.n; i++) if (same(groups\[i\].to, g->to)) { s.left_out++; return; }/  for (i = 0; i < s.n; i++) if (0 \&\& same(groups[i].to, g->to)) { s.left_out++; return; }/' "two folders may get the same name on the stick"
run core/util.c "s/    if (c == '\"' || c == '\\\\\\\\') { lg_put_n(t, \"\\\\\\\\\", 1); lg_put_n(t, s, 1); }/    if (0) {}/" "what the screen is told is not escaped"
run core/logs.c 's/  if (++l->n >= most || !env->next(l->h, \&l->f)) {/  if (++l->n >= most * 1000 || !env->next(l->h, \&l->f)) {/' "a folder is listed to its end, however long"
run core/logs.c 's/      if (g->deep \&\& usable(l.f.name, LG_PART)) {/      if (usable(l.f.name, LG_PART)) {/' "folders are looked into at every depth"
run core/logs.c 's/  if (!env->flush(s.out, \&error)) { stopped(error ? error : 1); return; }/  env->flush(s.out, \&error);/' "a copy that the stick did not keep counts as saved"
run core/logs.c 's/  if (!s.in) { s.unread++; note(name, "NOT READ: error ", error ? error : 1, ""); return; }/  if (!s.in) { return; }/' "a file that cannot be read is passed over in silence"
run core/logs.c 's/  if (!n) { say(LG_SAID_PROBLEM, "No USB stick was found. Put one in and tap Save to USB again."); return; }/  if (!n) { return; }/' "without a stick nothing is said"
run core/logs.c 's/  s.saved = s.copied > 0;/  s.saved = 1;/' "a save that could read nothing is called saved"
run core/logs.c 's/  s.saved = 0;//' "a save that fails is called saved when the one before went well"
run core/logs.c 's/when\[k\] > newest\[i\]\[4 + k\]/when[k] < newest[i][4 + k]/' "the oldest records of a restart are taken"
run core/logs.c 's/ return name\[18\] == ._. .. lower(name\[19\]) == .r. .. !name\[20\] ? name + 4 : 0;/ return name + 4;/' "records of a fault code are taken for a restart"
run core/logs.c 's/(g->kind == KIND_RESTART ? record(f->name) : lg_wends(f->name, ".log"))/(g->kind == KIND_RESTART \&\& record(f->name) ? 0 : lg_wends(f->name, ".log"))/' "every log of a record is copied, and not the one that names the program"
run core/logs.c 's/lg_wlen(name) == lg_len(wanted\[i\]) .. lg_wends/lg_wends/' "a file whose name only ends like a record is taken"
echo
if [ "$missed" -eq 0 ]; then echo "all $total breaks were noticed"; else echo "$missed of $total breaks were MISSED or could not be made"; exit 1; fi
