# vendor: other people's files that the program for the unit is built from

All of it is under the MIT licence. The three folders the program is built from came from one checkout: https://github.com/AYastrebov/sensus-slint at commit
`4fe9b8f` (4fe9b8f9b7b892c59caf1b0e3f5e14eaf5ba5f18, 2026-12-26). That repository as a whole is under the GPL 3.0; its
README says which parts are MIT, and only those are here. Its simulator and its tools (`sim/`, `tools/`) are GPL and are
**not** here: `tests/sim.py` and `Makefile.unit` run them where they lie, from the path in `SLINT`.

`Makefile.unit` builds `build/unit/nearby.exe` from `host/`, `core/` and these three folders, without that checkout.
`vbf-usb-pack` beside them belongs to the packaging and has a README of its own.

## openihu-sdk: the OpenIHU SDK

| | |
|---|---|
| What | the tracked files of `OpenIHU/sdk`: 29 files (`crt`, `include`, `spec`, `tools`, `runtime`, `Makefile`, `sdk.mk`, `LICENSE`) |
| Whose | X119 and OpenIHU contributors, https://github.com/x119/OpenIHU, as sensus-slint carries it |
| Licence | MIT, `openihu-sdk/LICENSE` |
| Changed | nothing. Its `lib/` is not copied: the build makes those import libraries anew in `build/unit/lib` |

Used: `crt/crt0.c`, `crt/ihulib.c`, `crt/entry.s`, `include/ihu/*.h`, `spec/coredll.spec`, `sdk.mk` (the compiler flags), and
of `tools/` `ihu-genimports.py`, `ihu-cxximports.py`, `ihu-cefix.py`, `ihu-check.py`. The rest is there because the copy is whole.

## bearssl: BearSSL

| | |
|---|---|
| What | all of `third_party/bearssl`: 320 files (`src`, `inc`, `LICENSE.txt`, `README.txt`, `ORIGIN.txt`) |
| Whose | Thomas Pornin, https://www.bearssl.org; commit 7bea48e of its repository, says `ORIGIN.txt` |
| Licence | MIT, `bearssl/LICENSE.txt` |
| Changed | nothing |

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
| `host/host.h` | `apps/slint-showcase/host/host.h` | no. Of what it declares, the program has `host_thread`, `host_write`, `host_read` (in `host/glue.c`) |
| `host/net/net.h` | `apps/slint-showcase/host/net/net.h` | **yes**: `net_fetch` has one more argument, `agent`; a comment above it says so |
| `host/net/net.c` | `apps/slint-showcase/host/net/net.c` | **yes**, at three places marked `Nearby:`, and a note at the top |

The changes to `net.c`:

1. `PACKAGE` is `0x000000A7`, this app's PackageID (was `0x000000B5`). It is the last byte of the name of the firewall rules: two apps must not share it.
2. The firewall rules are shown as `L"Nearby on Wikipedia"`, `L"Wikipedia articles about places nearby"` (was `L"Slint Showcase"`, `L"Internet test"`).
3. `net_fetch` sends the User-Agent it is given in its new argument `agent` (was the fixed `slint-showcase`). `host/glue.c`
   passes what `nb_agent()` of `core/` returns, copied on the GUI thread, since the logic must not be called from the second thread.

To see that nothing else differs: `diff -r <checkout>/apps/slint-showcase/host vendor/sensus-slint/host`,
`diff -r <checkout>/OpenIHU/sdk vendor/openihu-sdk` (only `lib` there), `diff -r <checkout>/third_party/bearssl vendor/bearssl`.

## Adapted, and so not here but in `host/`

* `host/host.cpp` is adapted from `apps/stopwatch-tile/host/host.cpp` (MIT) and says so at its top.
* `host/glue.c`: `host_thread`, `host_write`, `host_read` are adapted from `apps/slint-showcase/host/host.cpp` (MIT), and the
  order of the network calls from `apps/slint-showcase/src/net.rs` (MIT).

## Looked at, not copied

Three files of `apps/slint-showcase/host` have no SPDX line, and that repository's README puts what has none under the
GPL. So they were written anew for this project, all three MIT:

* `host/roots.c`, the roots of trust: written by `host/roots.py` from a PC's own list of certificates (there: `net/roots.c`, made with BearSSL's `brssl ta`).
* `host/libc/string.h`, five declarations for BearSSL (there: `net/libc/string.h`).
* `host/qt.imports`: the names that `host/host.cpp` leaves open, read from the compiled object (there: `qt.imports`).
