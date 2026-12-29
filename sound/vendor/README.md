# vendor: other people's files that the program for the unit is built from

All of it is under the MIT licence. Both folders came from one checkout: https://github.com/AYastrebov/sensus-slint at
commit `4fe9b8f` (4fe9b8f9b7b892c59caf1b0e3f5e14eaf5ba5f18, 2026-12-26). That repository as a whole is under the GPL 3.0;
its README says which parts are MIT, and only those are here. Its simulator and its tools (`sim/`, `tools/`) are GPL and
are **not** here: `tests/sim.py` and `Makefile.unit` run them where they lie, from the path in `SLINT`.

`Makefile.unit` builds `build/unit/sound.exe` from `host/`, `core/` and these two folders, without that checkout.

## openihu-sdk: the OpenIHU SDK

| | |
|---|---|
| What | the tracked files of `OpenIHU/sdk`: 29 files (`crt`, `include`, `spec`, `tools`, `runtime`, `Makefile`, `sdk.mk`, `LICENSE`) |
| Whose | X119 and OpenIHU contributors, https://github.com/x119/OpenIHU, as sensus-slint carries it |
| Licence | MIT, `openihu-sdk/LICENSE` |
| Changed | nothing. Its `lib/` is not copied: the build makes those import libraries anew in `build/unit/lib` |

Used: `crt/crt0.c`, `crt/ihulib.c`, `crt/entry.s`, `include/ihu/*.h`, `spec/coredll.spec`, `sdk.mk` (the compiler flags), and
of `tools/` `ihu-genimports.py`, `ihu-cxximports.py`, `ihu-cefix.py`, `ihu-check.py`. The rest is there because the copy is whole.

## sensus-slint: the host files that its apps share

AYastrebov, MIT. Every file has `SPDX-License-Identifier: MIT` at its top; `sensus-slint/LICENSE` is the MIT text of that
repository's `apps/stopwatch-tile/LICENSE`. The paths are those under `apps/slint-showcase/` there.

| File here | From | Changed |
|---|---|---|
| `host/qt51.h` | `apps/slint-showcase/host/qt51.h` | no |
| `host/guard.h` | `apps/slint-showcase/host/guard.h` | no |
| `host/log.h` | `apps/slint-showcase/host/log.h` | no |
| `host/log.c` | `apps/slint-showcase/host/log.c` | no |
| `host/crash.c` | `apps/slint-showcase/host/crash.c` | no |
| `host/rt64.c` | `apps/slint-showcase/host/rt64.c` | no |
| `host/host.h` | `apps/slint-showcase/host/host.h` | no. Of what it declares the program uses only what it includes: the SDK's header and `log.h` |

Its `host/net/` (the network code) is not here: this app has no network.

What these files do on a unit that this app's own code does not: `log.c` writes the app's log to
`\HDD3\homebrew\logs\Sound\view.log` (or, failing that, to the app's own data folder), and after a crash, or when
`guard.h` holds the app back, it copies that log to the root of a stick as `Sound.log`, `Sound-before.log` and
`Sound-held.log`, replacing its own earlier copies of those three names. The app does not call its `log_news`, which
would do the same every half minute.

To see that nothing differs: `diff -r <checkout>/apps/slint-showcase/host vendor/sensus-slint/host` (only there: `car`,
`host.cpp`, `net`, `qt.imports`, `screen.c`, `start.c`), `diff -r <checkout>/OpenIHU/sdk vendor/openihu-sdk` (only `lib` there).

## Adapted, and so not here but in `host/`

* `host/host.cpp` is adapted from `apps/stopwatch-tile/host/host.cpp` (MIT) and says so at its top.

## Written for this project

* `host/glue.c`, `host/glue.h`, `host/player.c`, `host/send.c`, `host/unit.h`: this project's own, MIT.
* `host/qt.imports`: the names that `host/host.cpp` leaves open, read from the compiled object. sensus-slint's file of that
  name has no SPDX line, which puts it under that repository's GPL; this one was written anew.
