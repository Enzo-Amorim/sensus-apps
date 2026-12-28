# Licence audit, 2026-12-27

The rule of this project: its own code is MIT; code is taken only from MIT sources, with their notice; nothing is
copied from GPL, non-commercial or unlicensed code. Facts, documented formats and interfaces may be used, and GPL
tools may be run where they are.

Before the first package was built, an independent audit compared every file with the checkouts of the community's
projects (line runs, token runs, hashes). This is what it found, what was done, and what is left. These are facts, not
legal advice.

## Found

1. **Screens and test helpers adapted from SensusWeather** (aaayd, PolyForm Noncommercial). The first draft of this
   app, written before the licence route was decided, had been modelled on that app. Three building blocks of the
   screens were its files with small changes; `main.qml`, `App.qml`, the preview tool, the screen test's helper class and
   the Qt 5.1 lint had stretches of it. Short stretches of its layout were also in the seven screens.
2. **`Makefile.unit` adapted from sensus-slint's `apps/slint-showcase/Makefile`**, which has no MIT mark; that
   repository's README puts unmarked files under the GPL.
3. Statements in `THIRD-PARTY.md` that did not hold because of 1 and 2, and a wrong sentence about how `host/roots.c`
   is laid out.
4. Own files without a licence line.

## Done

* Every file named in 1 and 2 was **removed and written again from a description of what it does**, by writers who
  were not shown the old files and were told not to open the other projects: all of `qml/*.qml`, `tools/preview.py`,
  `tools/lint51.py`, the helper class in `tests/eyes.py`, `Makefile.unit`. The three building blocks have new names and
  interfaces (`Words`, `Glyph`, `Tap`).
* The git history of the first draft, which held closer copies, is not part of this folder. **Publish from a new
  history**, never from a copy of the first draft; the zip of the first draft that was handed over earlier
  (`sensus-nearby.zip`) should be thrown away.
* `THIRD-PARTY.md` and `vendor/README.md` were corrected. Own files carry `SPDX-License-Identifier: MIT`.
* `tests/similar.py` repeats the comparison: `python3 tests/similar.py <folders with the other projects>`.

## What a comparison still shows, and why

`tests/similar.py` counts runs of 10 tokens of an own file that stand in any file of the other projects. Run on
2026-12-27 after the rewrite (see the last section for the numbers):

* `host/host.cpp` and parts of `host/glue.c`: adapted from sensus-slint's MIT-marked host files, and they say so.
* `host/roots.c`: the same certificates give the same bytes in every project that builds them in. Data, made by
  `host/roots.py` from a PC's certificate store.
* `host/qt.imports`: the names of Qt's functions that `host.cpp` calls, read from the compiled object.
* `host/libc/string.h`: five declarations of standard C functions.
* `qml/main.qml`: the property and signal names are the interface of the MIT tile host (`placeX`, `placeY`, …).
* `tests/eyes.py`: its helper class was written again, but it keeps the names of its methods from the first draft
  (`wait`, `until`, `says`, `tap`, `tap_text`, `picture`), because `tests/shots.py` calls them, and such a helper has
  few ways to say "run the event loop for a while" with PySide. Its bodies are new.
* Small Python tools with PySide: imports and the usual first lines. For scale, `tests/similar.py` itself, written
  with nothing else open, scores about 6 %, and the new `tools/preview.py` about 14 % against a file it has nothing to
  do with.
* `core/util.c` (about 8 %): string length, compare, copy, printing a number. Elementary loops that look alike
  everywhere. The audit found no run of six lines in `core/`; it noted that the text-builder structure has the same four
  fields as one in aaayd's code. It was left as it is.

## Things to know that are not in this project's hands

* The position reading is in the vendored, MIT-marked `net.c` of sensus-slint. Its own comment says the interface was
  read out of the unit's DLL by aaayd's SensusWeather. The names of a DLL's functions are facts; whether more than
  facts went from one project to the other is between those two projects.
* `tests/similar.py` leaves `vendor/` out. A scan of the vendored files shows that sensus-slint's MIT-marked
  `qt51.h` shares about 40 % of its token runs with a header of aaayd's: both declare the same Qt classes for the
  same compiler. That this app holds no code of aaayd's therefore rests, for the vendored files, on their author's MIT
  marks.
* `tests/sim.py` and `Makefile.unit` run sensus-slint's GPL simulator and its Cortex-A9 check from a checkout beside
  this project. Nothing of them is in `nearby.exe` or in a package, so the MIT label of this project's files does not
  rest on them; but the simulator tests need that GPL checkout. One scene path loads the simulator into the test's own
  Python process.
* Wikipedia's texts are shown, not shipped: CC BY-SA 4.0, named beside the text.

## The numbers

`python3 tests/similar.py` over the checkouts of 16 community projects, after the rewrite:

    43 own files against 2419 files of others; runs of 10 tokens
     96.8 %  host/roots.c                 most in sakramentas_supernova/src/host/net/roots.c
     89.9 %  host/libc/string.h           most in AYastrebov_sensus-slint/apps/nes/libc/string.h
     87.4 %  host/host.cpp                most in AYastrebov_sensus-slint/apps/files/host/host.cpp
     53.4 %  host/qt.imports              most in AYastrebov_sensus-slint/apps/slint-showcase/host/qt.imports
     16.2 %  tests/eyes.py                most in aaayd/sensusweather/tests/screenkit.py
     15.2 %  qml/main.qml                 most in AYastrebov_sensus-slint/apps/nes/qml/main.qml
     13.6 %  tools/preview.py             most in aaayd_SPAppstore/tests/names.py
     13.0 %  host/glue.c                  most in AYastrebov_sensus-slint/apps/slint-showcase/host/host.cpp
      8.4 %  core/util.c                  most in aaayd_SPAppstore/core/util/strings.c
      6.6 %  Makefile.unit                most in AYastrebov_sensus-slint/apps/slint-showcase/Makefile
      6.1 %  app.conf                     most in x119/openihu/sdk/samples/hello-qml/app.conf
      6.1 %  host/glue.h                  most in sakramentas_supernova/src/host/system/log.h
      6.0 %  pc/fuzz.c                    most in aaayd_SensusAndroidAutoPlus/tests/cluster_main.c
      5.6 %  tests/similar.py             most in aaayd_SPAppstore/tests/names.py
      4.7 %  qml/Full.qml                 most in AYastrebov_sensus-slint/apps/nes/qml/main.qml
      4.6 %  qml/Article.qml              most in AYastrebov_sensus-slint/apps/nes/qml/main.qml
      4.5 %  pc/shim.c                    most in sls13n_sensus-ihu/certce/stdafx.h
      4.2 %  core/http.c                  most in aaayd/sensusweather/core/util/num.c
      3.8 %  tests/shots.py               most in aaayd_SensusAndroidAutoPlus/tests/core_test.py
      3.6 %  qml/Settings.qml             most in AYastrebov_sensus-slint/apps/nes/qml/main.qml
      3.4 %  qml/Place.qml                most in aaayd_SPAppstore/qml/Banner.qml
      3.4 %  core/nb.h                    most in aaayd_SPAppstore/core/util/util.h
      3.3 %  tools/make-icons.py          most in aaayd_SensusAndroidAutoPlus/tools/make-icons.py
      3.3 %  qml/Half.qml                 most in elliotnash_ihu-emmc-dump/qml/main.qml
      3.3 %  tests/test_package.py        most in aaayd_SPAppstore/tools/repo-tool.py
      3.1 %  tools/package.py             most in aaayd_SPAppstore/tools/repo-tool.py
      2.2 %  qml/App.qml                  most in aaayd/sensusweather/qml/App.qml
    the other 16 own files: under 2 %

## 0.2.1 (2026-12-28)

New in this version and written here, from the mathematics and from what one car showed, with no other project's
file open: `qml/Probe.js`, `core/probe.c`, `tests/test_maths.py`, the arithmetic in `qml/Wiki.js` (square root by
Newton's steps, the series of the sine, the arcsine and the arctangent), the rule against the engine's own functions
in `tools/lint51.py`, the scene `maths` in `tests/sim.py`, and `tests/sample/niteroi-19.json` (19 titles and
coordinates as Wikipedia gave them: facts; no text of Wikipedia). `tests/similar.py` over the same checkouts as
before finds each of them under 3 %; the files it finds above that are the ones named above, unchanged in standing.

## 0.3.0 (2026-12-28)

New screens, drawn for this app from a mockup of our own: `qml/Look.js`, `Dial.qml`, `Metres.qml`, `Nearest.qml`,
`Switch.qml`, and rewritten `Words.qml`, `Tap.qml`, `Place.qml`, `Full.qml`, `Half.qml`, `Welcome.qml`, `Status.qml`,
`Article.qml`, `Settings.qml`. All pictures are drawn by `tools/make-icons.py` from lines and circles. The app names two
typefaces of the unit and holds none; `docs/screens.png` was made without them.
`tests/similar.py` over 7396 files of other projects finds none of the new screens above 8.1 %, most of them under 5 %.
