# Whose code is in Dash, and how that was checked

2026-12-28. The rule of this project: its own code is MIT; code is taken only from files that their authors marked MIT,
with their notice; nothing is copied from GPL, non-commercial or unlicensed code. Documented formats and observed
behaviour are facts and are used. Tools under other licences may be run where they lie.

## Where each file comes from

| Files | Origin |
|---|---|
| `core/canvas.c`, `core/canvas.h`, `core/dash.c`, `core/dash.h`, `core/sport.c`, `core/sport.h`, `core/demo.c`, `core/run.c`, `core/run.h`, `core/out.h`, `pc/shim.c`, `host/glue.c`, `host/glue.h`, `host/car.c`, `host/car.h`, `host/gfx_unit.h`, `qml/App.qml`, `tools/dash.py`, `tools/make-font.py`, `tools/pchost.py`, `tests/test_core.py`, `tests/shots.py`, `tests/sim.py`, `tests/mutate-core.py`, `README.md` | written for this project |
| `core/font_data.c` | written by `tools/make-font.py`: pictures of the letters of Inter (SIL OFL 1.1) |
| `core/font_sport.c` | written by `tools/make-font.py`: pictures of the letters of Noto Serif Display, Noto Serif JP and Barlow Condensed SemiBold (all SIL OFL 1.1, see `THIRD-PARTY.md`) |
| `qml/main.qml`, `qml/Words.qml`, `qml/Tap.qml`, `tools/lint51.py`, `tools/manifest.py`, `tools/package.py`, `tools/make-icons.py`, `tools/sheet.py`, `tests/eyes.py`, `tests/similar.py`, `tests/test_package.py`, `Makefile`, `Makefile.unit`, `host/qt.imports` | this project's own, carried over from its sister apps Logs to USB and Nearby (same authors, MIT) and renamed |
| `core/out.c`, `host/gfx_unit.c` | adapted from `apps/dim-test/host/dim.h` of AYastrebov's sensus-slint, MIT, as their heads say: the calls onto the driver display, their arguments, the two records and the order. The function table, the texture and shaders, the fallback to plain frames, the checks after every call, the log and the status record were written here. Putting the old picture back (`put_back` in `core/out.c`) is our own |
| `host/gps.c`, `host/gps.h` | parts of `apps/slint-showcase/host/net/net.c` and four declarations of its `net.h`, sensus-slint, MIT, unchanged but for a log prefix |
| `host/host.cpp` | adapted from `apps/stopwatch-tile/host/host.cpp` of sensus-slint, MIT, as its head says |
| `vendor/` | MIT files, unchanged: see `vendor/README.md` |

`host/car.c` and `host/car.h` were written from the exported names and the layouts read in the unit's own library,
`QtVictoriaIF.dll`.

## What was read and not copied

* **Android Auto+ (GPL).** Its documents were read for facts about the driver display: that an earlier version shared
  the navigation's two buffers and a later one uses buffers of its own, and that the live map on an IHU 3.2 has run for
  minutes in a car but once restarted the head unit. Dash does the simpler, shared thing and uses none of that
  project's code or method of getting own buffers.
* **Lysview (GPL 2.0).** Its author's report that drawing on the driver display froze after minutes and once
  restarted the unit is a reason for the lock. Lysview also uses two of the functions that `host/car.c` uses. It was
  read for those facts only. Nothing of it was copied.
* **sensus-slint (AYastrebov).** Its simulator `sim/`, its played driver display `apps/dim-test/tests/dim_sim.py` and
  `tools/ihu-a9-check.py` are run where they lie. `dim_sim.py` was read to learn what its stand-in checks and prints
  and which failures it can play, so that `tests/sim.py` could ask for them. No code of them is here.
* **SPAppstore (aaayd, PolyForm Noncommercial).** Its documents were read for the manifest, the repository format and
  Install from USB. `tools/deploy-vbf.py` and `tools/repo-tool.py` are run and are not in this project.

## The check

`python3 tests/similar.py <the reference checkouts>` looks up every run of 10 tokens of each own file in every file of
the other projects. A file above 20 % was written with the other one open: that is expected of the
files taken or adapted from MIT sources and of nothing else.

Run on 2026-12-28 for 0.2.1-beta against 17 checkouts (3886 files), among them sensus-slint, SPAppstore, SensusWeather's
and Android Auto+'s repositories, Lysview, CarPlay Core, SensusCarPlay and sensus-sdk:

| Own file | Share | Most in | Why |
|---|---|---|---|
| `host/gps.c`, `host/gps.h` | 93 %, 89 % | sensus-slint `apps/slint-showcase/host/net/net.c`, `net.h` (MIT) | taken from there, as their heads and `vendor/README.md` say |
| `host/host.cpp` | 87 % | sensus-slint `apps/files/host/host.cpp` (MIT; a sibling of the stopwatch host it was adapted from) | adapted, as its head says |
| `host/qt.imports` | 54 % | sensus-slint `apps/slint-showcase/host/qt.imports` | a list of the Qt names the host leaves open; the same host needs the same names. Written from the compiled object, not from that file |
| `qml/main.qml` | 16 % | sensus-slint `apps/nes/qml/main.qml`, and as much in other apps on the same host | the properties and signals that the MIT host sets and connects by name; 13 lines such as `import QtQuick 2.0` and `id: root` |
| `host/glue.c`, `host/glue.h` | 8 % | sensus-slint `net.c` (MIT) | the calls of `gps_start`, `gps_read` and `net_clock` |
| `host/car.c` | 9 % | sensus-slint `net.c` (MIT) | written for this project; `host/car.h` is under 2 % |
| `host/gfx_unit.c` | 5 % | sensus-slint `apps/dim-test/host/dim.h` (MIT) | the adapted calls; the rest of the file is new |
| every other own file | under 10 % | various | short runs that match by chance: lists of names, loops, includes |

SensusCarPlay (GPL 3) is built on the same MIT host of sensus-slint, so `host/host.cpp` (76 %), `host/qt.imports` and the
names of the properties in `qml/main.qml` (15 %) are found there too. Dash has them from sensus-slint. Against the other
GPL and non-commercial projects (Android Auto+, Lysview, CarPlay Core, CarPlay Full, SPAppstore) only that host and the
list of Qt names stand out (15 % and 53 %, the same names of the same library); no other own file is above 10 %.
`core/out.c`, `core/run.c`, `core/dash.c`, `core/sport.c` and `core/demo.c`, the heart of this app, are under 2 % against
everything, `core/font_sport.c` 3 % (another table of letter pictures).

The files set aside from an earlier draft of Nearby were not opened for this app.
