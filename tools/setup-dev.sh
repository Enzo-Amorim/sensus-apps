#!/bin/sh
# SPDX-License-Identifier: MIT
# Fetches the reference projects the builds and checks use, beside this clone, and says which tools are missing.
# Written for the hand-off to a developer machine. NOT yet run on a Mac: read it first.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
refs=${1:-"$here/../refs"}
mkdir -p "$refs"
get() { [ -d "$refs/$2/.git" ] || git clone --depth 1 "https://github.com/$1" "$refs/$2"; }
get AYastrebov/sensus-slint sensus-slint          # GPL 3.0: the ARM simulator and ihu-a9-check; run in place only
get aaayd/SPAppstore SPAppstore                   # PolyForm Noncommercial: repo-tool.py check; run in place only
get x119/OpenIHU OpenIHU                          # MIT: the SDK (a copy is vendored in each app)
echo "reference projects are in $refs"
echo "for the simulator:  export SLINT=$refs/sensus-slint"
echo "for the checker:    python3 $refs/SPAppstore/tools/repo-tool.py check $here"
for t in cc clang lld-link python3 make git; do command -v "$t" >/dev/null 2>&1 || echo "missing tool: $t"; done
python3 - <<'PY' || true
import importlib
for m in ("PySide6", "unicorn", "glfw"):
    try: importlib.import_module(m)
    except Exception: print("missing Python package:", m, "(pip install PySide6-Essentials unicorn glfw)")
PY
echo "Qt 5.15 screen tests need a Python up to 3.10 with PySide2; that may not install on Apple Silicon."
