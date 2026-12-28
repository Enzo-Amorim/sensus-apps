# Where the code of Ask the Car comes from

| Files | Origin |
|---|---|
| `core/` | Written for this app, from the open standards ISO 13400-2 and ISO 14229. The addresses, the six values and their scale are facts the owner found in his own car with his own reader. |
| `host/door.c` | The permit and the sockets are adapted from sensus-slint's `apps/slint-showcase/host/net/net.c`, commit 4fe9b8f, marked MIT there. The top of the file says what was changed. |
| `host/host.cpp`, `host/qt.imports`, `vendor/`, `tools/`, `tests/eyes.py`, `tests/similar.py`, `Makefile.unit` | From Logs to USB in this repository, whose own audit covers them. |
| `host/glue.c`, `qml/App.qml`, `tests/sim.py`, `tests/shots.py`, `tools/pchost.py` | Written for this app. |

`tests/similar.py` was run against the community's projects before publishing; its result belongs in the commit message.
