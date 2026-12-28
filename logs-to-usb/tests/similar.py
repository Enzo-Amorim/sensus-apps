#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""How much of this project's own files stands, token for token, in other people's projects?

    python3 tests/similar.py DIR [DIR ...]         DIR: checkouts of other projects, or folders of them
    python3 tests/similar.py --show FILE DIR ...   also prints the lines of the own FILE that the found runs cover

A watch on the rule this project keeps: code is taken only from MIT sources, with their notice (vendor/, and the files
in host/ that say what they were adapted from); nothing is copied from GPL, non-commercial or unlicensed code. Comments
and blanks are dropped; every run of 10 tokens of an own file is looked up in every file under the DIRs. For each own
file it prints the share of its runs that were found, and the file that has most of them. Short runs match by chance
(includes, loops, lists of names): a few per cent mean nothing; a file above 20 % was written with the other one open.
vendor/ and build/ are left out: vendor/README.md says how to compare those byte for byte."""
import collections
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = 10
KINDS = (".c", ".h", ".cpp", ".py", ".qml", ".js", ".rs", ".mk", ".sh", ".conf", ".imports", ".s")
TOKEN = re.compile(r'[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?|"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'|[^\sA-Za-z0-9_]')


def tokens(path, lines=None):
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError:
        return []
    if len(raw) > 2000000 or b"\0" in raw[:4096]:
        return []
    text = raw.decode("utf-8", "replace")
    name = os.path.basename(path)
    if name.endswith((".py", ".mk", ".sh", ".conf", ".imports")) or name.startswith("Makefile"):
        text = re.sub(r'"""[\s\S]*?"""', lambda m: "\n" * m.group().count("\n"), text)
        text = re.sub(r"(?m)#.*$", " ", text)
    else:
        text = re.sub(r"/\*[\s\S]*?\*/", lambda m: "\n" * m.group().count("\n"), text)
        text = re.sub(r"(?m)//.*$", " ", text)
    if lines is not None:                               # the line of each token; comments were blanked, their line ends kept
        for m in TOKEN.finditer(text):
            lines.append(text.count("\n", 0, m.start()) + 1)
    return TOKEN.findall(text)


def files(top, skip=()):
    for folder, dirs, names in os.walk(top):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "target", "__pycache__") and os.path.join(folder, d) not in skip]
        for n in names:
            if n.endswith(KINDS) or n.startswith("Makefile"):
                yield os.path.join(folder, n)


def main():
    refs, show = sys.argv[1:], None
    if refs[:1] == ["--show"] and len(refs) > 2:
        show, refs = os.path.abspath(refs[1]), refs[2:]
    if not refs or refs[0].startswith("-"):
        sys.exit(__doc__)
    own = {}
    for p in files(HERE, skip=(os.path.join(HERE, "vendor"), os.path.join(HERE, "build"))):
        t = tokens(p)
        if len(t) >= 3 * K:
            own[p] = t
    wanted = collections.defaultdict(list)                  # a run of K tokens -> the own files that have it
    for p, t in own.items():
        for i in set(hash(tuple(t[i:i + K])) for i in range(len(t) - K + 1)):
            wanted[i].append(p)
    found = collections.defaultdict(lambda: collections.Counter())      # own file -> other file -> runs
    seen = collections.defaultdict(set)
    count = 0
    for top in refs:
        for r in files(top):
            if os.path.abspath(r).startswith(HERE + os.sep):
                continue
            t = tokens(r)
            count += 1
            for h in set(hash(tuple(t[i:i + K])) for i in range(len(t) - K + 1)):
                for p in wanted.get(h, ()):
                    found[p][r] += 1
                    seen[p].add(h)
    rows = []
    for p, t in own.items():
        runs = len(set(hash(tuple(t[i:i + K])) for i in range(len(t) - K + 1)))
        share = 100.0 * len(seen[p]) / runs
        most = found[p].most_common(1)
        rows.append((share, os.path.relpath(p, HERE), most[0][0] if most else ""))
    rows.sort(reverse=True)
    print("%d own files against %d files of others; runs of %d tokens" % (len(own), count, K))
    for share, p, most in rows:
        if share >= 2:
            print("%5.1f %%  %-28s most in %s" % (share, p, most))
    print("the other %d own files: under 2 %%" % sum(1 for r in rows if r[0] < 2))
    if show in own:
        at, t, covered = [], own[show], set()
        tokens(show, at)
        for i in range(len(t) - K + 1):
            if hash(tuple(t[i:i + K])) in seen[show]:
                covered.update(at[i:i + K])
        text = open(show, encoding="utf-8", errors="replace").read().split("\n")
        print("\n%s: %d lines have tokens of a found run" % (os.path.relpath(show, HERE), len(covered)))
        for n in sorted(covered):
            print("%5d  %s" % (n, text[n - 1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
