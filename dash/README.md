# Dash 0.2.1-beta: a dashboard on the driver display

An app for a Volvo head unit with Homebrew (Sensus, IHU 3.2). It draws its own dashboard in the place of the map on the
12.3-inch driver display, from what the head unit tells its apps. **This version has not run in a car.** Version
0.2.0-beta drew there in one parked car.

**It is for the driver's glance only. The car's own speedometer is what counts. Try it parked first.**

Other people's programs have drawn there too. Their authors report that it ran for minutes, that it once restarted the
head unit, and that it can freeze.

PackageID `0x000000A9`, part number `99000169AA`, IHU 3.2 only. No service, nothing that starts with the car.
Licence: MIT. Other people's parts: [THIRD-PARTY.md](THIRD-PARTY.md).

![the control panel and the pages for the driver display, drawn on a PC](docs/screens.png)

## What it does

* **Start** draws until **Stop**, or until the unit closes the app (another app or CarPlay in its place). It goes on
  when you leave the panel for the home screen. An error ends the run too, and so does three seconds without a frame.
* On the centre screen: a control panel with **Start** or **Stop**, the choice of page (**Sport**, the default,
  **Range**, **Trip**, **Compass**) and where the run stands. The page can be changed while it is shown.
* Nothing is asked of the driver display before Start is tapped: its library is not even loaded.
* About 12 pictures a second are handed to the display. A picture is painted anew only when something on it
  changed.
* The car's own map draws into the same layer when it moves. Dash looks about every 20 ms, gives its picture again and
  counts it. The panel says how often. **This may flicker.**
* At the end Dash tries to put back the picture that was on the layer before. It copies it before it takes the layer,
  and learns the order of the colours and rows from a nearly black picture of its own. If that fails, the layer is
  wiped, as in 0.2.0, and the map's place stays black until the map moves.

## The four pages

| Page | What is on it |
|---|---|
| **Sport** | a G field worked out from speed and heading, the best corner, light bars for acceleration and braking, and a clock for 0 to 100 km/h (0 to 60 mph) |
| **Range** | the distance to empty as the car tells it, the speed of the last ten minutes and its average |
| **Trip** | heading, trip distance, average speed, range, driving time, top speed |
| **Compass** | the direction the car last drove in |

* The clock arms itself when the car stands still. Its result is marked **ABOUT**, because the speed comes about twice
  a second.
* The trip is counted from the car's position, and only while Dash is asking for it.
* Miles and mph are used when the car gives its range in miles.
* The pages play a short opening when they come up.
* **No made-up number is shown.** What the car does not tell stays off or shows dashes. There is no rpm, gear, battery
  percent or temperature: the unit gives these to no app. A made-up demo drive exists only in the preview on a PC and
  in the tests.
* The calibration frame of 0.2.0 is still in the code, but not on the panel.

The look (hexagons, segment digits, heavy serif letters, warning stripes) is our own drawing.

## Where the numbers come from

All from `QtVictoriaIF.dll`, the unit's own library for its apps. Nothing is asked of the car itself, nothing is sent
to it, and there are no diagnostics.

| Number | From | Seen in a car |
|---|---|---|
| position | `QVICIFLocation` | yes: by the sister app Nearby and by Dash 0.2.0 |
| speed and direction | `QVICIFCarStat` | no: read in the unit's code |
| range | `QVICIFCarSignal` | no: read in the unit's code |

If no speed comes, speed and heading are worked out from the positions.

The log (`\HDD3\homebrew\logs\Dash\view.log`, which Logs to USB copies) has each step with what the unit answered,
how the run goes (a line each second for the first ten, then one a minute) and why it ended. It has no position and no
place. It does get the state bytes of the doors and tyres when they change, to learn their codes, which are not known
yet. The same line has the roof byte, the range and the consumption numbers.

## First use, step by step

Do this parked. Have **Logs to USB** installed and a USB stick with you.

1. Park. Parking brake on, gear in P.
2. In the car's settings set **Driver Display Information** to **Show map**.
3. Make sure no route is running in Volvo's navigation.
4. Open **Dash** from the apps on the centre screen. It should say **Ready**. If it says **Locked**, go to "If
   something goes wrong".
5. Tap **Start** and look at the driver display. After a short opening the **Sport** page should be there, in the place
   of the map. Parked, expect little movement, and dashes or an empty place where nothing is known.
6. Change the page on the panel: **Range**, **Trip**, **Compass**.
7. Tap **Stop**. Look at the driver display again: is the map back, or is its place black? If it is black, zoom the map
   once on the centre screen.
8. Open **Logs to USB**, put the stick in, save. Do this whatever happened.

Worth writing down: whether the picture appears, whether it flickers, which parts the car's own dials and text cover,
whether the colours and the way up are right, and what the panel says.

## If something goes wrong

* **The screens freeze, go black, or the unit restarts by itself.** Unplug the phone and wait two minutes. If it is still
  frozen, **lock the car, take the key away and wait five minutes**. (The app itself still says to hold the home button for
  about 20 seconds: that is not proven on the car this was made for.) **Do not open Dash again before the logs are saved.**
  Open **Logs to USB** and save them first.
* **The panel says "The display does not answer".** Leave the app. If the driver display stays wrong, restart the unit
  as above. Save the logs.
* **The picture stays on the driver display after the end.** Restart the unit as above. Save the logs.
* **Dash says Locked.** A run ended badly: it did not end in its first minute, or did not give everything back. Save
  the logs first. Clear the lock only after the log has been read.
* The app has no part that runs by itself. To remove it: Homebrew, Installed, Dash, Uninstall. Save the logs first.

### The marks

* While a run is under way a mark file lies in the app's data folder. A start that finds the mark of a run that had
  only just begun stays locked.
* After 60 seconds of drawing the mark says that the run has gone well. A start that finds that one does **not** lock.
  It only says that the drawing was cut off.
* A second file, `data\car.on`, is there for the 15 seconds in which the car's numbers are first asked for. If the app
  ends in that time, the next start does without them.

## What is proven

One car: a 2020 S60 T8 with the 12.3-inch driver display, IHU 3.2, parked, 28 December 2026, with **0.2.0-beta**.

* The picture was shown on the driver display.
* Four runs ended cleanly, the longest 72 seconds, and everything was given back.
* Painting took 24 to 35 ms, once 131 ms. A swap took 1 to 2 ms.
* The navigation did not draw while the car stood still.
* The map's place stayed black afterwards. That is why 0.2.1 puts the picture back.
* The visible area of the 640 x 480 picture, measured to about 3 points:

| Where | What can be seen |
|---|---|
| up and down | y 60 to 415; the car's warning icons cover the middle down to y 78 |
| near the top and bottom | x 80 to 560 |
| at half height | x 122 to 518 (the round cut-outs of the dials) |

The layout is fitted to this area.

## Not proven

Nothing that is new in 0.2.1 has been seen in a car:

* long runs;
* driving, with the moving map drawing into the same layer;
* putting the map back;
* speed, direction and range from the unit;
* going on from the home screen;
* what happens when the car is turned off while Dash draws.

Also not known: what another car shows of the picture, and whether holding the home button restarts a unit that Dash
has frozen. The tests on a PC and the simulator say nothing about a car: their driver display is a stand-in, and the
simulator's ARM is emulated.

## Building and testing

    make all SLINT=/path/to/sensus-slint PY_QT5=/path/to/python-with-PySide2

needs clang with lld, llvm-ar and llvm-dlltool, Python 3 with pillow, PySide6, unicorn, glfw and cairocffi, `xvfb-run`, a clone of
AYastrebov/sensus-slint (its simulator and A9 check are GPL: run where they lie, never copied) and a clone of
aaayd/SPAppstore beside it for the stick file. `make test` alone needs none of the clones.

`python3 tests/test_core.py rules` runs one part of the core's tests. `JOBS=4 python3 tests/mutate-core.py` runs the
deliberate breaks, four at once.

The simulator as published has no stand-in for the car's speed and range, nor for the copy of the layer. `tests/sim.py`
then says which scenes it did not run. The results below were made with a private copy that has them.

0.2.1-beta, 2026-12-28, macOS 26.2, Python 3.12, Qt 6.12.1 and Qt 5.15.2:

    core            7 parts, 162 checks hold
    panel           62 checks hold on Qt 6.12.1 and on Qt 5.15.2
    breaks          all 67 were noticed
    ihu-check, ihu-a9-check: OK
    simulator       26 of 26 scenes pass (an emulated ARM, a played driver display)
    package         36 checks hold

The tests cover the painter and the pages, a run against a stand-in for the unit's graphics (each call that can fail is
made to fail), the rules around a run, deliberate breaks that the tests should notice, the control panel on Qt, the
program on an emulated ARM with a played driver display, and the package.

| | |
|---|---|
| `core/canvas.c`, `core/dash.c`, `core/font_data.c` | the painter: 640 x 480 RGBA, plain C, no library |
| `core/sport.c`, `core/demo.c`, `core/font_sport.c` | the Sport, Range and Trip pages, the demo drive for the PC and their letters |
| `core/out.c` | one run on the driver display, over a table of functions, and putting the old picture back |
| `core/run.c` | the rules around a run: mark, lock, timer, what the panel is told |
| `host/gfx_unit.c` | the table's real functions on the unit: `GraphicsLib.dll`, EGL, OpenGL ES 2 |
| `host/glue.c`, `host/gps.c`, `host/car.c`, `host/host.cpp` | the mark files, the car's position, its speed, direction and range, the tile host |
| `qml/` | the control panel |
| `tests/`, `tools/` | the tests above, the PC host, the packager |

`python3 tools/make-font.py sport <folder>` writes `core/font_sport.c` anew. The folder holds `notoserifdisplay/`,
`notoserifjp/` and `barlowcondensed/` with the font files from github.com/google/fonts, which are not in this repository.

## Licence

MIT, Copyright (c) 2026 Enzo and contributors. Code was taken only from files that their authors marked MIT, with
their notices ([THIRD-PARTY.md](THIRD-PARTY.md), [docs/licence-audit.md](docs/licence-audit.md)). From GPL and
non-commercial projects only documented facts were used, never code. Not affiliated with Volvo Cars.
