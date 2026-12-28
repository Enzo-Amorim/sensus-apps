# Whose code is in Logs to USB, and how that was checked

2026-12-27. The rule of this project: its own code is MIT; code is taken only from files that their authors marked MIT,
with their notice; nothing is copied from GPL, non-commercial or unlicensed code. Documented formats and observed
behaviour are facts and are used. Tools under other licences may be run where they lie.

## Where each file comes from

| Files | Origin |
|---|---|
| `core/lg.h`, `core/logs.c`, `pc/fuzz.c`, `tools/fakeunit.py`, `tests/test_core.py`, `tests/sim.py`, `tests/shots.py`, `tests/test_package.py`, `tests/mutate-core.sh`, `host/glue.c`, `host/glue.h`, `qml/App.qml`, `README.md` | written for this project on 2026-12-27; the screen of `qml/App.qml` anew on 2026-12-28 |
| `qml/Drawing.qml`, `qml/Look.js` | written for this project on 2026-12-28, after its own mockup; `Look.js` and the forms of `qml/Words.qml` and `qml/Tap.qml` are shared with Nearby on Wikipedia |
| `core/util.c`, `qml/main.qml`, `qml/Words.qml`, `qml/Tap.qml`, `tools/pchost.py`, `tools/preview.py`, `tools/lint51.py`, `tools/manifest.py`, `tools/package.py`, `tools/make-icons.py`, `tests/eyes.py`, `tests/similar.py`, `Makefile`, `Makefile.unit`, `host/qt.imports` | this project's own earlier work (Nearby on Wikipedia, MIT, same authors), cut down and changed for this app. Those files had been through an audit of their own: the screens, the preview, the lint, the helpers of `eyes.py` and `Makefile.unit` were written again from descriptions after a first draft had been modelled on non-MIT sources, and the drafts were set aside. Nothing was taken from that set-aside folder here; it was not opened |
| `host/host.cpp` | adapted from `apps/stopwatch-tile/host/host.cpp` of AYastrebov's sensus-slint, MIT, as its head says |
| `vendor/` | MIT files, unchanged: see `vendor/README.md` |

## What was read and not copied

* **SPAppstore (aaayd, PolyForm Noncommercial).** Its documents were read for facts: `docs/logging.md` (where apps write
  logs, how the files are named, that readers open with sharing), `docs/car-install.md` (what Install from USB reads,
  that a file in a folder is not offered by the car's own download), `docs/repositories.md`, `docs/qtarbiter.md`. Of its
  code, three lines of `core/store/logs.c` and about ten of `qml/Diagnostics.qml` were seen in a search for the words
  "Save to USB" and "log", which showed that its own export covers only its own two logs, names its folders
  `SPAppstore-logs\0001`, and ends with "You can take it out now." This app's export was designed after that and apart from it: other sources, another folder
  (`SensusLogs`), an index file, numbering by the highest number, copying in steps. `core/store/logs.c` was not opened.
  Its `tools/deploy-vbf.py` is **run** by `tools/package.py usb` and is not in this project.
* **Lysview (Lystic317, GPL 2.0).** `view/log.c` and `app.conf` were read for two facts: its log is
  `data\out\view-NNNN.log` in its own folder, and it has no service. No code of it is here.
* **sensus-slint (AYastrebov).** Its simulator `sim/` and `tools/ihu-a9-check.py` (GPL 3.0) are run where they lie.
  `sim/ihu-tile-sim.py` and `sim/ihu-sim.py` were read to learn what the simulator's stand-ins for the unit's file calls
  do, so that `tests/sim.py` could lay out a make-believe unit for them. No code of them is here. Its MIT `host/log.c`
  shows how a stick is found (`FindFirstFileW("\UH*")`); the fact is used, in own code.
* **ihu-emmc-dump (elliotnash, MIT)** was read for the same fact and for the shape of its published package, with which
  this app's package is compared in `tests/test_package.py`. No code of it is here. Its `THIRD-PARTY.md` calls its
  copy of `deploy-vbf.py` MIT; SPAppstore's own repository puts that file under PolyForm Noncommercial, so the stricter
  reading was kept and the file is run, not copied.

## The scan

`python3 tests/similar.py` looks up every run of 10 tokens of every own file in the checkouts of SPAppstore,
SPAppstore-Repo, SensusWeather, Lysview, Android Auto+, sensus-slint, sensus-apps, ihu-emmc-dump and Supernova
(2241 files). Result of 2026-12-27:

| Own file | Share found | Most in | Why |
|---|---|---|---|
| `host/host.cpp` | 88 % | sensus-slint `apps/files/host/host.cpp` | adapted from that family's MIT tile host, as its head says |
| `host/qt.imports` | 53 % | sensus-slint `apps/slint-showcase/host/qt.imports` | a list of the Qt names the host leaves open; the same host needs the same names. Written from the compiled object, not from that file |
| `qml/main.qml` | 16 % | sensus-slint `apps/nes/qml/main.qml` | the properties and signals that the MIT host sets and connects by name |
| `tests/eyes.py` | 16 % | SensusWeather `tests/screenkit.py` | names of Qt's own classes and calls in a test helper; the helper's own methods were written anew in the earlier audit |
| `tools/preview.py` | 13 % | SPAppstore `tests/names.py` | the import lines for PySide6 and PySide2 and the `HERE = ...` idiom |
| `core/util.c` | 9 % | SPAppstore `core/util/strings.c` | string length, copy and number printing, as any C program without a library writes them |
| every other own file | under 9 %, `core/logs.c`, `pc/fuzz.c`, `tools/fakeunit.py`, `tests/test_core.py` under 2 % | | chance: includes, loops, lists of names |

In `core/logs.c` the scan finds the date formula (days since 1970 to year, month and day with the constants 719468,
146097, 36524, 1460): the widely published "civil from days" method, written here from the method, which other
projects also use.

## What is left to a reader's judgement

* `tests/eyes.py` and `host/qt.imports` keep the residue named in the table.
* The idea of a numbered folder for each export on the stick is also Homebrew's, and this app's closing words
  ("You can take the stick out.") are near Homebrew's. An idea and five plain words are not code; the names, the
  layout and the code differ.
