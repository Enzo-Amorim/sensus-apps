# Nearby on Wikipedia

An app for the Sensus head unit of Volvo's SPA and CMA cars: Wikipedia articles about the places around the car, nearest
first, with distance and direction. It is meant to stand in for Volvo's own "Wikilocation" app, which no longer works.

**Status: beta 0.3.0, not yet run in a car.** It is 0.2.1 with new screens. Version 0.2.1 was installed from a Homebrew
repository on a 2020 S60 with an IHU 3.2 on 28 December 2026: it started, found the car, reached Wikipedia, and its
distances looked right to the owner. Version 0.2.0 had shown wrong ones in the same car the evening before. Software
that is not Volvo's can damage a head unit for good; a head unit is expensive. Read "What is proven" before you put it
on yours.

![The screens](docs/screens.png)

*The screens on a PC, with sample texts written for the tests. They are not Wikipedia's texts.*

## What it is written to do

* Asks once, on its first screen, whether it may go online. Before that nothing is sent and the car is not asked where it is.
* Sends the car's position to Wikipedia, rounded to three decimals (about 100 m), and shows up to 20 articles within
  1, 5 or 10 km, in Portuguese, English or Spanish.
* Shows the nearest place large, beside a dial with all of them: the car in the middle, north up, each place at its
  true direction, on a root scale, so that the near ones do not lie on top of each other. The full screen lists the
  other places under it; a tap on a place opens the first sentences of its article.
* Looks like the unit it runs on: a black ground, thin lines, one orange. It asks for the unit's own typeface by its
  name and carries no copy of it; where there is none, the usual one is shown.
* Keeps articles closed while the car drives. Whether it drives is worked out from the positions the car gives: faster
  than about 9 km/h closes an open article and locks the list. Slower than that, or if the car stops giving positions,
  articles open.
* Has no service: the manifest names none, so nothing starts with the car by itself. The program runs as long as the
  unit keeps its tile, also while the tile is closed; then it asks neither for the position nor for the network.

## What is proven, and what is not

### Seen in a car

One car: a 2020 S60 T8 with an IHU 3.2, version 0.2.0-beta on 27 December 2026 and 0.2.1-beta on the 28th.

* **It installs from a Homebrew repository.** Homebrew 1.2.0 read the repository's index, fetched the zip and
  installed it without a restart.
* **A real unit starts it, and the program and the screens work together.** The list, the settings and the choice of
  language were used on the unit's own Qt 5.1.
* **The car's position comes through, latitude and longitude in the documented order.** The settings screen showed
  where the car stood, to five decimal places, and the switch that exchanges the two numbers was not needed.
* **HTTPS to Wikipedia works over a phone's hotspot.** The request went out through the unit's firewall, the answer
  of pt.wikipedia.org was verified against the built-in roots, and the 19 places it listed were the ones a browser got
  for the same request.
* **The distances and directions were wrong.** 13 of the 19 places stood at "10 m" to the north, and a town 8.8 km to
  the north-west stood at "6,6 km N", which is its north-south part alone. Wikipedia's answer held the right
  coordinates for every place, and the position was right, so the fault was in what the screens worked out from the
  two: version 0.2.0 did that with the engine's `Math.sin`, `cos`, `asin`, `sqrt` and `atan2`.

* **With 0.2.1 the list looked right to the owner.** Nobody measured the distances. Its 39 questions to the engine all
  came back right.

### Why the distances were wrong

Found on 28 December 2026 by running the unit's own JavaScript engine (`Qt5V8.dll`, V8 3.15.2) in an ARM emulator on a
PC. **It has not been seen happening inside a car**; the wrong numbers it gives have the same shape as the ones in the
car.

The engine compiles a function to machine code after it has run a few hundred times. That machine code hands numbers
to the unit's `sin`, `cos`, `pow` and the rest of a division (`%`) in one kind of register, and those functions look
for them in another. They work on leftovers. With the formulas of 0.2.0 every pair of positions came out right at
first and wrong after enough runs: 7564 m at 70 degrees became 2613 m at 0 degrees, the north-south part alone. With
the compiler switched off, or with the hand-over corrected, all of them were right.

Wrong in compiled code on this engine: `Math.sin`, `Math.cos`, `Math.tan`, `Math.log`, `Math.pow` with an exponent
that is not whole, and `%` on numbers that are not whole. Right in the same test: `sqrt`, `asin`, `acos`, `atan`,
`atan2`, `exp`, `floor`, `ceil`, `round`, `abs`, `min`, `max`, `+ - * /` and `toFixed`. An app that turns or measures
anything in QML should do as this one does, or keep that arithmetic out of JavaScript.

What this app does about it:

* **Nothing that is shown uses those functions.** `qml/Wiki.js` has its own square root, sine, cosine, arcsine and
  angle, made of `+ - * /` and comparisons only. The arithmetic of 0.2.1, run hot in the same emulator, gave the right
  distance and direction for 400 of 400 new pairs. `tools/lint51.py` refuses those functions, and `%`, in every file
  of `qml/` but `Probe.js`.
* **It still asks the engine.** About two and a half seconds after each start `qml/Probe.js` puts 39 fixed questions to
  it and the log gets one line for each, for example `[maths] 08 Math.cos(-0.4) = 0.921060994 expected 0.921060994 ok`.
  It asks each question once, before anything is compiled, so 39 right answers say nothing about compiled code. For the
  first three lists of a run the log also says, for up to five places, how the 0.2.0 formulas compare with what is
  shown. Those lines hold a percentage, an angle and one of three bands of distance: no position, no distance in metres
  and no name. The log is `\HDD3\homebrew\logs\NearbyWiki\view.log`, which the app Logs to USB copies to a stick.

### Checked on a PC

| | Checked how | Result on 2026-12-28 |
|---|---|---|
| The logic (`core/`, C without a library: when to ask, reading the answer, settings) | `tests/test_core.py` on a PC, exact times | see "Last run" |
| The screens' own arithmetic and the questions to the engine | `tests/test_maths.py`, in the JavaScript engines of Qt 6 and Qt 5.15: 20 000 pairs of positions from 10 cm to 50 km apart and 4 000 anywhere on the globe against Python's own mathematics, the 19 places of Niterói, the date line, positions that are no numbers; the same again with every `Math` function of the engine made to answer 0 | distance within 0.0001 %, direction within 0.00001 degrees; see "Last run" |
| That the tests can fail | `tests/mutate-core.sh` breaks the logic nine ways and the arithmetic and the questions fifteen ways; the tests notice each | 24 of 24 |
| Damaged answers | `pc/fuzz.c`: 200 000 damaged answers under the address and undefined-behaviour sanitizers | no fault |
| The screens (`qml/`) on the real logic | `tests/shots.py`: a walk through every screen, on Qt 6 and on Qt 5.15 | see "Last run" |
| The program for the unit (`build/unit/nearby.exe`) | builds for the Cortex-A9; `ihu-check`, `ihu-a9-check`; `tests/sim.py` runs it in sensus-slint's ARM simulator, one scene of which shows the `[maths]` lines reaching the log. The scenes with an answer run a second build that differs only in its certificate roots | see "Last run" |
| The package | `tests/test_package.py`; the manifest writer gives the Stopwatch's manifest byte for byte from the Stopwatch's settings | see "Last run" |

Not proven, and only a car can say:

1. **Version 0.3.0 itself.** No car has run it. What a car showed was 0.2.0 and 0.2.1.
2. **Measured distances and directions on a unit.** With 0.2.1 they looked right; nobody checked them against a map.
3. **The unit's typeface.** Its name is asked for as Qt reads it from the unit's own files; whether the unit's Qt hands
   it to an app has not been seen.
4. **More than one car, one evening.** The list, the settings and the language were used. An article was not reported
   on, nor the place on the home screen, the lock while driving, a drive, a tunnel, the car's own modem, or a second
   start after the unit slept.
5. **That your car installs packages.** Some IHU 3.2 cars refuse every USB package, which is how Homebrew itself gets
   onto a unit. See "Installing".
6. **The real Wikipedia from the tests.** The workspace this was built in has no route to wikipedia.org, so no test
   here has met it; the car did. On a PC with internet, `python3 tools/preview.py --live` tests the request and the
   answer (with Python's own TLS), and `make sim` there tests the unit's TLS and roots.
7. **IHU 3.0 and 3.1.** The program is built so that their processor can run it, and that is all. Homebrew's own
   notes report units of those generations restarting again and again with some versions. Do not try this there first.
8. **The screens on every unit's Qt 5.1.** They use QtQuick 2.0 and ES5 only (`tools/lint51.py` checks) and showed on
   one unit.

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

On 2026-12-28, from an empty `build/`, with `SLINT` set, `PY_QT5` given and
`CONTACT='https://github.com/Enzo-Amorim/sensus-apps'`:

    make test       tests/test_core.py   73 checks hold
                    tests/test_maths.py  38 checks hold on Qt 6.12.1, and the same 38 on Qt 5.15.2
                    pc/fuzz              200 000 rounds, no fault
                    tools/lint51.py      nothing found; its self-test finds all 219 constructs it knows
                    tests/shots.py       55 checks hold on Qt 6.12.1, and the same 55 on Qt 5.15.2
    make sim        ihu-check OK, ihu-a9-check OK (99 322 bytes of code)
                    tests/sim.py         32 of 32 scenes pass; 0 of them reached the real Wikipedia
    make package    tools/package.py check: in order; tests/test_package.py: 25 tests OK
    sh tests/mutate-core.sh              24 of 24 breakages noticed

## Installing

Versions 0.2.0 and 0.2.1 were installed from a Homebrew repository on one IHU 3.2 (see "Seen in a car"). The USB files below have not been tried. What the community's documents say, and what this project makes:

* **Homebrew** (aaayd's app store on the unit) installs zips from a repository on GitHub. `make package` writes such a
  repository to `build/package/repo` (`spappstore.json` and `packages/`). Put that folder into a GitHub repository of
  yours and add it in Homebrew. This is the route that worked in the car, and the one the Stopwatch of sensus-slint uses. It needs Homebrew on the unit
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

Most of this is what the code does in the simulator; "Seen in a car" says what one unit has shown.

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
