# sensus-apps: notes for Claude Code

Apps for the Volvo Sensus head unit (IHU 3.2) and the Homebrew repository the car installs them from. Read the README
first. If a private notes folder sits beside this clone, its CLAUDE.md carries the project's state and must be read too.

## Layout

- `spappstore.json`, `packages/`: the Homebrew repository. The car reads `main` of this repository on GitHub.
- `nearby/`: Nearby on Wikipedia. `logs-to-usb/`: Logs to USB. `dash/`: Dash, a parked test of drawing on the driver
  display (PackageID 0xA9; source only, deliberately NOT in `spappstore.json` or `packages/` until Enzo decides to run it). Each is a complete project with its own README
  ("What is proven" / "Not proven"), THIRD-PARTY.md and docs/licence-audit.md.

Every app has the same shape: a freestanding-C core (`core/`, no libc, testable on a PC), a tile host adapted from
MIT-marked sensus-slint files (`host/`), QML screens for Qt 5.1 / QtQuick 2.0 / ES5 only (`qml/`), tools and tests.

## Build and test (in an app's folder)

    make test                      # core tests, fuzz, QML lint, screen tests on Qt 6 (PySide6)
    make test PY_QT5=/path/python  # also walks the screens on Qt 5.15 (a Python up to 3.10 with PySide2)
    make unit CONTACT='https://github.com/Enzo-Amorim/sensus-apps'    # the ARM program (clang, lld); Nearby needs CONTACT
    make sim                       # that program in the ARM simulator; needs a clone of AYastrebov/sensus-slint:
                                   #   export SLINT=/path/to/sensus-slint   (GPL: run it in place, never copy from it)
    make package                   # folder, zip and repo files under build/package
    make all                       # everything above

`make all` must end with ihu-check OK, ihu-a9-check OK, every simulator scene passing and the package checks passing.
Never silence a check to get there. `tools/setup-dev.sh` fetches the reference projects; it was written for this
hand-off and has NOT been run on a Mac yet, so read it before running it.

## Publishing an app version

1. `make all` in the app's folder, with a raised `Version` and `VersionName` in `app.conf`.
2. Copy `build/package/repo/packages/<id>-<version>.zip` to `packages/` here and merge the app's entry from
   `build/package/repo/spappstore.json` into `spappstore.json` (keep `"discoverable": false` until the apps are proven).
3. `python3 <clone of aaayd/SPAppstore>/tools/repo-tool.py check .` must say "all good" (PolyForm-NC tool: run in
   place, never copy from it). After the push, run it again as `check Enzo-Amorim/sensus-apps` (GitHub's cache can take
   a few minutes).
4. Update the README table and the `summary` in the index so they say honestly whether the version has run in a car.
5. Commit and push to `main`. Publishing is public and under Enzo's name: do it only when he asks.

## Rules

- MIT only. Reuse only MIT-marked code, with notices in THIRD-PARTY.md. Never copy from GPL or PolyForm-Noncommercial
  projects; facts and documented formats are fine. Run `tests/similar.py` before publishing.
- Nothing is called working until it has been seen in a car. One car is one car.
- No firmware or operating-system changes. Apps have no service unless there is a strong reason: nothing starts with the car.
- QML that runs on the unit: QtQuick 2.0 and ES5 only (`tools/lint51.py`).
- Open bug hunt: Nearby 0.2.0 once showed wrong distances in a car (most rows "10 m N") with a correct position and a
  correct answer from Wikipedia. The first theory, that the unit's JavaScript engine gets trigonometry wrong, is
  DISPROVEN: the 0.2.1 self-test in the car's log shows 39 of 39 built-in results correct, and the 0.2.0 formulas agree
  with the new ones there. 0.2.1 looked right in the car, but nobody knows why 0.2.0 failed, so treat it as not fixed.
- Logs follow the shared-log rule: nothing private (no position, no names of networks or places).
- Never commit anything from a car: no dumps, no extracted Volvo files, no chassis number, no position, no phone numbers.
