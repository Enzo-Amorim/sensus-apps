# Nearby on Wikipedia

An app for the Sensus head unit of Volvo's SPA and CMA cars: Wikipedia articles about the places around the car, nearest
first, with distance and direction. It is meant to stand in for Volvo's own "Wikilocation" app, which no longer works.

**Status: beta 0.2.0, never run in a car.** Everything below was checked on a PC, the program for the unit in an ARM
simulator. Nobody has installed it on a head unit. Software that is not Volvo's can damage a head unit for good; a
head unit is expensive. Read "What is proven" before you put it on yours.

![The screens](docs/screens.png)

*The screens on a PC, with sample texts written for the tests. They are not Wikipedia's texts.*

## What it is written to do

* Asks once, on its first screen, whether it may go online. Before that nothing is sent and the car is not asked where it is.
* Sends the car's position to Wikipedia, rounded to three decimals (about 100 m), and shows up to 20 articles within
  1, 5 or 10 km, in Portuguese, English or Spanish.
* Shows the list in the app's place on the home screen (three nearest) and in full screen (all of them); a tap on a
  place opens the first sentences of its article.
* Keeps articles closed while the car drives. Whether it drives is worked out from the positions the car gives: faster
  than about 9 km/h closes an open article and locks the list. Slower than that, or if the car stops giving positions,
  articles open.
* Has no service: the manifest names none, so nothing starts with the car by itself. The program runs as long as the
  unit keeps its tile, also while the tile is closed; then it asks neither for the position nor for the network.

## What is proven, and what is not

| | Checked how | Result on 2026-12-27 |
|---|---|---|
| The logic (`core/`, C without a library: when to ask, reading the answer, settings) | `tests/test_core.py` on a PC, exact times; `tests/mutate-core.sh` breaks it nine ways and the tests notice each | see "Last run" |
| Damaged answers | `pc/fuzz.c`: 200 000 damaged answers under the address and undefined-behaviour sanitizers | no fault |
| The screens (`qml/`) on the real logic | `tests/shots.py`: a walk through every screen, on Qt 6 and on Qt 5.15 | see "Last run" |
| The program for the unit (`build/unit/nearby.exe`) | builds for the Cortex-A9; `ihu-check`, `ihu-a9-check`; `tests/sim.py` runs it in sensus-slint's ARM simulator. The scenes with an answer run a second build that differs only in its certificate roots (one made-up root), against a TLS server on the PC that plays Wikipedia | see "Last run" |
| The package | `tests/test_package.py`; the manifest writer gives the Stopwatch's manifest byte for byte from the Stopwatch's settings | see "Last run" |

Not proven, and only a car can say:

1. **The program and the screens together.** The simulator stands in for the unit's Qt and loads no QML: it shows
   what the program hands to `main.qml`. The screens ran on a PC's Qt with a host in Python. The two halves meet through
   eight properties and two signals, which both sides' tests check, but they have run together nowhere, and the program
   has never met the unit's real Qt and screen libraries.
2. **That a unit starts it at all.** The tile host comes from sensus-slint; of that family only "Slint Showcase" is
   reported to have run in one car with an IHU 3.2. The plain-QML host used here has not been reported from any car.
3. **That your car installs packages.** Some IHU 3.2 cars refuse every USB package. See "Installing".
4. **The car's position.** The interface was read out of the unit's files by others and has not been seen working in a
   car. If the two numbers come the other way round, Settings has a switch that exchanges them. A unit without the
   interface gets a screen that says so.
5. **The way out to the internet.** The recipe (ask the unit for a stream, add a firewall rule for the time of one
   request) is documented by another app from one IHU 3.2 car, for another host than Wikipedia's. The car must be online
   through its own modem or Wi-Fi.
6. **The real Wikipedia.** The workspace this was built in had no route to wikipedia.org. The request's parameters were
   checked against MediaWiki's documentation; the answer's shape is the documented one; the 13 certificate roots are
   among those a current Linux trusts, and have verified no real certificate yet. On a PC with internet,
   `python3 tools/preview.py --live` tests the request and the answer (with Python's own TLS), and `make sim` there
   tests the unit's TLS and roots: its scene `online-gps-unit` says "A REAL ANSWER" when it got one.
7. **IHU 3.0 and 3.1.** The program is built so that their processor can run it, and that is all. Homebrew's own
   notes report units of those generations restarting again and again with some versions. Do not try this there first.
8. **The screens on the unit's Qt 5.1.** They use QtQuick 2.0 and ES5 only (`tools/lint51.py` checks) and pass on Qt 5.15,
   which is nearer to 5.1 than Qt 6 is, but it is not 5.1.

## Try it on a PC

    pip install PySide6-Essentials
    make pc
    python3 tools/preview.py                 # sample data around Niterói
    python3 tools/preview.py --live          # the real Wikipedia; --lat and --lon for another place
    python3 tools/preview.py --half          # the place on the home screen
    python3 tools/preview.py --drive 50      # the car drives: articles are locked

The window runs the same QML and the same C logic as the unit would; only the host around them is Python instead of
the unit's program.

## Build and test

    make test                                # logic, damaged answers, screens          (cc, python3, PySide6)
    make unit CONTACT='you@example.org'      # build/unit/nearby.exe                    (clang, lld, llvm)
    make sim                                 # that program in the ARM simulator        (see below)
    make package                             # build/package: folder, zip, repository   (python3)
    make all                                 # all of it

`CONTACT` goes into the User-Agent the app sends. Wikimedia's policy asks every program to say how its author can be
reached; without it the program says "contact not set", and `tools/package.py check` reminds you.

`make sim` needs a clone of [sensus-slint](https://github.com/AYastrebov/sensus-slint) beside this folder, or
`SLINT=/path/to/it`: its simulator and its Cortex-A9 check are GPL and are run where they are, never copied here. It also
needs `xvfb-run`, `pip install unicorn glfw` and `openssl`.

`PY_QT5=/path/to/python` (a Python up to 3.10 with PySide2) makes `make test` walk through the screens on Qt 5.15 too.

### Last run

On 2026-12-27, from an empty `build/`, with `SLINT` set and `PY_QT5` given:

    make test       tests/test_core.py   73 checks hold
                    pc/fuzz              200 000 rounds, no fault
                    tools/lint51.py      nothing found; its self-test finds all 207 constructs it knows
                    tests/shots.py       52 checks hold on Qt 6.12.1, and the same 52 on Qt 5.15.2
    make sim        ihu-check OK, ihu-a9-check OK (98 494 bytes of code)
                    tests/sim.py         31 of 31 scenes pass; 0 of them reached the real Wikipedia
    make package    tools/package.py check: in order; tests/test_package.py: 25 tests OK
    sh tests/mutate-core.sh              each of 9 deliberate faults in the logic makes checks fail

What the simulator scenes cover: the start on a Cortex-A9 and a Cortex-A15, the handshake with the unit's screen, a
unit without the handshake, no position service, a blocked and an absent network, the firewall rule for one program and
for all (and that every session opened is closed again when its request ends), a full request over TLS 1.2 to a server on the PC that plays
Wikipedia (a 159 kB answer is handed to `main.qml` as it was sent), an answer cut off, a wrong clock, settings kept over
a restart, the mark on the disk, closing while a request is out, no memory, no disk, no second thread, no QML.

## Installing

Nothing here has been installed on a unit. What the community's documents say, and what this project makes:

* **Homebrew** (aaayd's app store on the unit) installs zips from a repository on GitHub. `make package` writes such a
  repository to `build/package/repo` (`spappstore.json` and `packages/`). Put that folder into a GitHub repository of
  yours and add it in Homebrew. This is the route the Stopwatch of sensus-slint uses. It needs Homebrew on the unit
  first, which is installed from a USB stick; owners on the OpenIHU Discord report cars with an IHU 3.2 that refuse
  every USB package, and others that take Homebrew.
* **USB stick.** `python3 tools/package.py usb build/package/nearby AA out.vbf --split` writes three `.vbf` files, one
  for each folder of the package, because one file of this kind holds one folder. Nobody has tried such a set, and the
  one IHU 3.2 that is documented refused this kind of file. Treat it as an experiment.

Before either: build with your `CONTACT`; find out your unit's generation and software version; read the community's
notes on recovery and on a unit that keeps restarting (SPAppstore's `docs/car-install.md`); and stay away from anything
that flashes the unit's own system. Find out how an app is taken off again before you put one on: Homebrew removes
what it installed; this project has no tested way of its own, and none for a package that came from a USB stick.

The PackageID is `0x000000A7`. It is free among the apps I could see; ask in the community before you publish.

## What the program is written to do on a unit

None of this has been seen on a unit; it is what the code does in the simulator.

* **Network.** Only `pt.wikipedia.org`, `en.wikipedia.org` or `es.wikipedia.org`, port 443, TLS 1.2 by BearSSL with
  13 root certificates built in, and one name lookup before it. One request at a time. By itself it
  asks at most every 20 s, when the car has moved a tenth of the search distance; the refresh button asks after 3 s, a
  new language or distance after 5 s. After failures it waits 20 s, 40, 80, 160, then 5 minutes between its own tries.
* **Firewall.** For the length of one request it adds a rule that lets this program out: TCP 443 and UDP 53, to any
  address, since the rule cannot name a host. If the name lookup or the connection then fails, which is also what
  happens when the car is simply offline, it tries once more with the same rule for all programs, for that request
  only. Every session is closed when its request ends (the simulator scenes check that); if the app is closed while a
  request is out, the session is left to end with the program, as a "dynamic" session should. That last point is
  taken from how Windows documents such sessions; no unit has shown it.
* **Position.** Asked for only while the app is online and on the screen. It is never written to a log; nor is the
  request's address.
* **Files.** In its own folder (`\HDD3\Qt\0x000000A7\data`): `settings.txt` (online, language, distance, exchange),
  `starts` (the start guard's count) and `asking`, a mark that stands for the first 20 seconds in which the unit is
  asked for the position or the way out, each time the app comes onto the screen, until that has gone well once in a
  run. If the program ends while the mark stands, the next start stays offline until you switch it on again. A fault
  that comes later than those 20 seconds is not caught by it.
* **Logs.** As the host from sensus-slint does: in `\HDD3\homebrew\logs\NearbyWiki\`, a folder shared with other
  community apps (the app's own `data` folder if that cannot be made), and every 30 seconds a log that has grown is
  copied to a USB stick that is plugged in (`NearbyWiki.log` and two older ones), so that a tester can read it. The
  logs hold neither the position nor the request's address.
* **Start guard.** From sensus-slint: after repeated early ends right after the unit's start, the program stays out of
  the way until the unit has run for five minutes.

## How it is put together

    qml/            the screens (QtQuick 2.0). main.qml is told where to draw and gets two JSON texts
    core/           the logic, C99 without a library or an operating system: nb.h is its whole interface
    host/           the unit's program: host.cpp (Qt window, the unit's tile handshake), glue.c (time, position,
                    the thread of a request), roots.c (certificates, made by roots.py)
    vendor/         other people's MIT code the program is built from: OpenIHU SDK, BearSSL, sensus-slint's host files
    pc/, tools/pchost.py     the same logic as a PC library, and a host in Python for the preview and the tests
    tools/          package.py, manifest.py (the package), lint51.py (Qt 5.1 check), make-icons.py, preview.py
    tests/          test_core.py, shots.py (with eyes.py), sim.py, test_package.py, mutate-core.sh, similar.py
    dist/           the package as it was last built here: untried, see dist/README.txt
    docs/           screens.png, licence-audit.md

The host pushes `stateJson` (twice a second) and `nearbyJson` (Wikipedia's answer, when one came) into `main.qml`, and
hears `command(what, value)` from it. The logic never touches the network: it says when a request is due and gets the
raw answer back, so the same code runs in the tests with exact times and made-up answers.

## Licence

MIT: see [LICENSE](LICENSE). Other people's parts and their licences: [THIRD-PARTY.md](THIRD-PARTY.md) and
[vendor/README.md](vendor/README.md). The texts the app shows are Wikipedia's, CC BY-SA 4.0, fetched while it runs.
Not affiliated with Volvo Cars or the Wikimedia Foundation.

An audit on 2026-12-27 found files of the first draft that had been adapted from SensusWeather (PolyForm
Noncommercial) and a build file adapted from an unmarked file of sensus-slint. They were removed and written again from
a description of what they do, by a writer who was not shown the old files; [docs/licence-audit.md](docs/licence-audit.md)
says what was found and what was done.
