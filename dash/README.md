# Dash 0.2.0-beta: a parked test of drawing on the driver display

**This has never run in a car.** It is an app for a Volvo head unit with Homebrew (Sensus, IHU 3.2) whose only purpose
is one careful test: with the car parked, draw a test picture for 20 seconds in the place of the map on the 12.3-inch
driver display, wipe it, give the display back, and write down exactly what happened. Besides the test pictures it can
draw **Sport**, a look for a dashboard that in this version runs on made-up numbers.

Other people's programs have drawn there. Their authors report that it ran for minutes, that it once restarted the
head unit, and that it can freeze. Nobody has reported it for this car. So the app is built to do little, to stop by
itself, and to leave a trace whatever happens.

PackageID `0x000000A9`, part number `99000169AA`, IHU 3.2 only. No service, nothing that starts with the car.
Licence: MIT. Other people's parts: [THIRD-PARTY.md](THIRD-PARTY.md).

![the control panel and the pictures for the driver display](docs/screens.png)

## What it does

* On the centre screen: a control panel. It explains the test, shows where a run stands, and has the buttons
  **Start test (20 s)**, **Stop**, and the choice of picture: **Frame** (the default), **Compass**, **Trip**, **Sport**.
* Nothing is asked of the driver display before Start is tapped: its library is not even loaded.
* A run: look at the display's layer for a second without touching it; take it; draw 8 frames a second; after
  20 seconds wipe both of its buffers, give everything back in a fixed order, and look at the layer for another second.
* **Stop**, closing the tile, closing the app and the 20-second timer all end a run the same way.
* A longer run of 2 minutes is offered only after a test has ended cleanly in the same start of the app.
* While a run is under way a small mark file lies in the app's data folder. A start that finds the mark knows that the
  last run did not end as it should: it says **Locked**, draws nothing, and offers only **Clear the lock**.
* Every call to the unit's graphics is checked. An error stops the run, gives back what was taken, and is shown on the
  panel with its step and number, and in the log.
* The log (`\HDD3\homebrew\logs\Dash\view.log`, which Logs to USB copies) has each step with what the unit answered,
  the size of the layer, the frames in each second, the slowest painting and swap, and the reason for every stop.
  It never has the car's position: the compass and trip pictures use it, the log does not. Sport does not ask for it.

## Sport

The fourth picture. Its look (hexagons, segment digits, heavy serif letters, warning stripes) is our own drawing.

Chosen on the panel, it plays by itself over a made-up drive that repeats every 44 seconds:

| Time from the start of the drive | What is drawn |
|---|---|
| first 2.6 s | an opening |
| to 21 s | a grip field with the gear, light bars for engine speed, a shift strip and a 0 to 100 km/h clock |
| 21 to 29 s | a countdown of range or of battery time (the made-up drive gives the battery) |
| 29 to 37 s | a status page: time, tyres, doors, range and trip |
| 37 to 44 s | the grip field again; a warning that a door is open comes over it from 38.5 to 43 s |

(The times are from `core/dash.c`, `core/sport.c` and `core/demo.c`.) So a test of 20 seconds shows only the opening and
the grip field. The other two pages need the longer run.

**Every number of the drive is made up**, and the pictures with words or numbers say **DEMO**. The one exception is the
time of day on the status page: it is the unit's clock, in UTC and marked so, because the app is not told a time zone. The code
can take real values from the car, but nothing in this version gives it any. It never makes a number up for a value
that is not known: it leaves the place empty, shows dashes or says so.

## The parked test, step by step

Have **Logs to USB** installed and a USB stick with you. Allow ten minutes in which the car does not need to move.

1. Park. Parking brake on, gear in P. The car stays parked for the whole test.
2. In the car's settings set **Driver Display Information** to **Show map**, and see that the map is on the driver
   display behind the wheel. The test picture uses the place of that map.
3. Open **Dash** from the apps on the centre screen. It should say **Nothing is being drawn**.
   If it says **Locked**: do not clear the lock; go to "If something goes wrong".
4. Leave the picture on **Frame**: it is the one for the first test. Tap **Start test (20 s)** once, and look at the driver display.
5. Take a photo of the driver display while the picture is there, and one of the centre screen after the test.
6. When the panel says **The test ended by itself**, look at the driver display again: is the map back?
   **A black area where the map was is expected** and is no fault: the map comes back when the navigation draws it again.
   Move the map on the centre screen or start a route. Do not restart the unit for it.
7. Open **Logs to USB**, put the stick in, save. Do this whatever happened, and before anything else.
8. Stop there for the first day. The longer run and the other pictures are for after the log of a clean first test
   has been read.

### What the driver should see

About a second after the tap, in the place of the map: a dark picture with a **white line around its edge**, thin
frames inside each other every 20 pixels with the numbers **20 to 140** on them, a small square in each corner
(**red** top left, **green** top right, **blue** bottom left, **yellow** bottom right), a gold cross near the middle
and the words "Which numbers can you see?". It stands still for 20 seconds and then goes away.

Worth writing down, because it tells us how the display uses the picture:

* the smallest number that can be read on each side (how much of the picture the display hides);
* whether a corner colour is in the wrong corner (mirrored or upside down) or red and blue are swapped;
* whether the picture flickers or alternates with the map;
* what is in the place of the map after the test: the map, a black area, or the last picture.

If instead of that picture there are only **plain coloured frames** (from the outside: white, red, green, blue,
yellow, magenta, cyan, grey), the panel says so: note the outermost colour that can be seen.

If nothing appears at all, the panel says at which step it stopped and with which error. That is a result too.

## If something goes wrong

* **The screens freeze, go black, or the unit restarts by itself.** Hold the **home button under the centre screen for
  about 20 seconds** until the unit restarts. **Do not open Dash again.** First thing afterwards: open **Logs to USB**
  and save the logs; the next start of Dash would be locked anyway, and its log file is the record of what happened.
* **The panel says "The run does not answer".** Leave the app. If the driver display stays wrong, restart the unit as
  above. Save the logs.
* **The test picture stays on the driver display after the end.** Restart the unit as above. Save the logs.
* **Dash says Locked.** That is the mark of a run that did not end. Save the logs first. Clear the lock only after the
  log has been read.
* The app has no part that runs by itself. To remove it: Homebrew, Installed, Dash, Uninstall.

## What is proven

All of this on a PC, and on an emulated ARM with a played driver display. Run with `make all`.

* **The pictures.** 114 checks in `tests/test_core.py` cover the painter, the run and the rules. They include every
  frame line, number side, corner colour and the edge line of the calibration frame, pixel by pixel, and for the sport
  pages that nothing known means no made-up number, that the made-up drive says DEMO, the shift strip, the door
  warning and the 0 to 100 km/h clock.
* **The run.** Against a stand-in for the unit's graphics, a run takes and gives back in the meant order; wipes three
  times; stops when asked, when its time is up, and on an error in **each** of the calls that can fail, one at a
  time (40 and more per run): in every case nothing is left behind, or the run says that it could not give it back.
* **The rules.** No run without the mark; the mark stays if a run does not end or cannot give back; a locked start
  starts nothing; the longer run only after a clean test; a closed tile, an overrun, a stall and a run that will not
  end are each handled. Compiled with `-Wall -Wextra -Wconversion -Werror` and the undefined-behaviour sanitizer.
* **The tests notice breaks.** 46 deliberate breaks of the run, the rules, the frame picture and the sport pages
  (`tests/mutate-core.sh`): all 46 are noticed.
* **The control panel.** 56 checks walk through the real QML over the real rules, on Qt 6 and again on Qt 5.15:
  every state has its words, the buttons are there only when they may be, nothing overlaps or leaves the app's area
  in either size. `tools/lint51.py` finds nothing that the unit's Qt 5.1 lacks.
* **The program for the unit.** `build/unit/dash.exe` builds; `ihu-check` and the Cortex-A9 check accept it.
* **The ARM program on a played unit.** 22 scenes in sensus-slint's simulator with its DIM Test's played driver
  display (`tests/sim.py`): a whole 20-second test on both CPU models and beside a navigation that draws on the same
  layer; stop; the longer run after a clean test and its refusal before; the compass, trip and sport pictures; a closed tile; a closed
  app; a crash in the middle followed by a locked start and the clearing of the lock; eight kinds of failure
  (library, function, size, one buffer, context, surface, current, swap); frames that never reach the display; and
  a swap that never returns. The first frame that the played display receives is the calibration frame, the right way
  up and with the right colours.
* **The package.** 36 checks of the folder, zip, repository and stick file; Homebrew's own `repo-tool.py check`
  accepts the repository folder.

## Not proven

None of the above says anything about a car. In particular nobody has seen:

* that a real IHU 3.2 hands the map's layer (surface 1 of `GraphicsLib.dll`, 640 x 480, two buffers) to this app, or
  that it has that size and shape in this car. This is read from the unit's code by the author of the DIM Test; that
  test has not run in a car either;
* that the unit's EGL makes a window surface on those buffers for a second program, or that a swap there shows our
  frame on the 12.3-inch display;
* what the navigation and the unit's own display process do while we draw into the buffers they use: flicker, a
  frozen map, a freeze of the unit and a restart are all possible;
* what is in the place of the map after the wipe. The layer is never switched off by this app, because the navigation
  shares that switch;
* how long painting and a swap take on the real processor; the emulator's times mean nothing. The sport pages paint a
  new picture every time one is asked for, and nobody has seen how they move there;
* which parts of the sport pages the car's own dials and text cover in this car;
* that the picture is the right way up and its colours in the right order on the real display;
* that holding the home button restarts a unit that this has frozen;
* that the mark file can be written where the app expects its data folder.

The simulator cannot show any of these: its driver display answers the way its authors read the unit's code, and
its ARM is emulated.

## Building and testing

    make all SLINT=/path/to/sensus-slint PY_QT5=/path/to/python-with-PySide2

needs `arm-none-eabi-gcc`, Python 3 with pillow, PySide6, unicorn, glfw and cairocffi, `xvfb-run`, a clone of
AYastrebov/sensus-slint (its simulator and A9 check are GPL: run where they lie, never copied) and a clone of
aaayd/SPAppstore beside it for the stick file. `make test` alone needs none of the clones.

| | |
|---|---|
| `core/canvas.c`, `core/dash.c`, `core/font_data.c` | the painter: 640 x 480 RGBA, plain C, no library |
| `core/sport.c`, `core/demo.c`, `core/font_sport.c` | the sport pages, the made-up drive and their letters |
| `core/out.c` | one run on the driver display, over a table of functions |
| `core/run.c` | the rules around a run: mark, lock, timer, what the panel is told |
| `host/gfx_unit.c` | the table's real functions on the unit: `GraphicsLib.dll`, EGL, OpenGL ES 2 |
| `host/glue.c`, `host/gps.c`, `host/host.cpp` | the mark file, the car's position, the tile host |
| `qml/` | the control panel |
| `tests/`, `tools/` | the tests above, the PC host, the packager |

`python3 tools/make-font.py sport <folder>` writes `core/font_sport.c` anew. The folder holds `notoserifdisplay/`,
`notoserifjp/` and `barlowcondensed/` with the font files from github.com/google/fonts, which are not in this repository.

## Licence

MIT, Copyright (c) 2026 Enzo and contributors. Code was taken only from files that their authors marked MIT, with
their notices ([THIRD-PARTY.md](THIRD-PARTY.md), [docs/licence-audit.md](docs/licence-audit.md)). From GPL and
non-commercial projects only documented facts were used, never code. Not affiliated with Volvo Cars.
