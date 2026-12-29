# Where the code of Sound comes from

| Files | Origin |
|---|---|
| `core/` | Written for this app. The form of the messages is a set of facts the owner read in the programs of his own car. |
| `host/player.c`, `host/send.c`, `host/unit.h` | Written for this app. They hold numbers found in the unit's programs: addresses, time stamps, check numbers over stretches of code, and the names of three functions, which a program needs to call them. No code, table or text of those programs is here. |
| `host/glue.c`, `host/glue.h` | Written for this app. The way a run gets its own thread and the way text is put together are those of Ask the Car in this repository. |
| `host/host.cpp`, `host/qt.imports`, `vendor/`, `Makefile.unit`, `Makefile`, `tools/manifest.py`, `tools/package.py`, `tests/test_package.py` | From Ask the Car and Logs to USB in this repository, whose own audits cover them. |
| `tests/sim.py`, `tests/test_host.py` | Written for this app; the frame that runs the scenes is that of Ask the Car. The memory of the make-believe Player is filled with bytes of our own. |
| `qml/`, `assets/`, `tools/make-presets.py`, `tests/shots.py`, `tests/test_core.py` | Written for this app, on the screens and tools of the other apps in this repository. The presets are our own numbers. |

Not used, and nothing taken from: the community's programs under the GPL or PolyForm licences. The simulator of
sensus-slint (GPL 3.0) is run where it lies by `tests/sim.py`.

`tests/similar.py` is to be run against the community's projects before publishing; its result belongs in the commit message.
