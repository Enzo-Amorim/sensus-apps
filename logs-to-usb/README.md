# Logs to USB

An app for the Sensus head unit of Volvo SPA/CMA cars (IHU 3.2) that copies the logs of the unit's homebrew apps to a
USB stick. It was written to answer one question: after an app has crashed, what did it write before?

> **Beta, and this version, 0.2.0-beta, has never run in a car.** The version before it, 0.1.0-beta, ran in one (a 2020
> S60 T8, IHU 3.2) and saved that unit's logs twice. The screens of 0.2.0-beta are new and were tried on a PC only.
> Software that is not Volvo's can leave a head unit in a state that only a dealer mends. See
> [What is proven](#what-is-proven) and [Not proven](#not-proven).

![the screens](docs/screens.png)

The pictures were made on a PC, in its own typeface; the car shows the texts in Volvo's.

## What changed

**0.2.0-beta** (not yet run in a car)

* A new screen. It answers one question in large: are the logs on the stick yet? It says how many log files there are,
  then `3 of 13` while it copies, then `Saved`; or `No stick`, `No logs`, `Stick full`, `Not saved`. The logic's own
  sentence stands under it, as before.
* The way from the unit to the stick is drawn, and fills while files are copied. The stick is grey while none is in.
* Black ground, one orange, and the unit's own typeface by its name. Files and sizes of the folders stand in columns.
* Without a stick the button is grey and deaf. In 0.1.0-beta it could be tapped, and then said that there is none.
* The logic tells the screen one thing more: whether the last save came to its end (`saved`). So a save that had to
  leave a file out is called `Saved`, with the reason under it.
* It also saves what the unit itself wrote down about its last four restarts. After a crash an app's own log is often
  cut short or gone with the app; the unit's record names the program that failed.

**0.1.0-beta** (ran in one car)

* The first version.

## What it does

When the app is on the screen it looks for the logs of apps, which are files whose names end in `.log`, in three
places, and for what the unit itself wrote down about its last restarts in a fourth:

| Where on the unit | What is there | Folder in the save |
|---|---|---|
| `\HDD3\homebrew\logs\<App>\` | the folder that homebrew apps share for their logs (aaayd's convention) | `<App>` |
| `\HDD3\Qt\<app's folder>\data\` and one level of folders in it | logs that an app keeps in its own folder: Homebrew's `store.log` and `view.log`, Lysview's `data\out\view-NNNN.log` | `Qt-<app's folder>-data`, `Qt-<app's folder>-data-<folder>` |
| `\Temp\` | logs that programs leave there | `Temp` |
| `\HDD6\ScreenShots_log\NNN_<date and time>_R\`, the newest four | the unit's own record of a restart. Taken from it: `HL.TXT` (which program failed, and its registers), `Exception.log`, `Error.log`, `SER_MSG.LOG`. Left alone: pictures of the screen, the list of the unit's numbers, and all else | `Restart-<date>-<time>` |

The screen says in large how many files it found and lists their folders, each with its number of files and their size.
**Save to USB** copies them to the stick:

```
\UH<n>\SensusLogs\0001\index.txt                          what was copied, from where, and what was not
\UH<n>\SensusLogs\0001\Weather\view.log
\UH<n>\SensusLogs\0001\Qt-0x000000B9-data-out\view-0003.log      (0x000000B9 is Lysview)
...
```

Every save gets a new folder: one number above the highest that is there (`0002`, `0003`, ... up to `9999`).

## What it never does

* It changes nothing on the unit. The logic has no call that could: the only things it can make are folders and new
  files, and `host/glue.c` refuses both anywhere but under a root folder `\UH<digits>`, which is how the unit shows a
  stick. The one thing written on the unit is the app's own log, by the log code taken from sensus-slint.
* It replaces nothing on the stick. Files are made with "only if there is none of that name"; a save folder is always new.
* It opens no file whose name does not end in `.log`, but for `HL.TXT` in the unit's record of a restart, and reads at
  most the last 4 MB of one.
* It has no network, asks the car for nothing (no position, no vehicle data), and has no part that runs by itself: no
  service, nothing that starts with the car. It works only while its tile is open, or until a save that was begun is done.

Limits, so that a folder gone wrong cannot fill the stick or freeze the screen: 96 folders, 64 files of a folder, names
of up to 100 characters, 4 MB of a file (its end), 96 MB a save, 4000 names looked at in a folder. What a limit left
out is counted on the screen and named in `index.txt`. The work is done in steps of at most 64 KB between which the
screen is drawn.

Logs can hold private things (names of networks, places). They stay on your stick; look before you pass them on. The
`Restart-` folders are the unit's own words, not an app's: look at those twice, and never post them whole.

## Installing it in a car

You need Homebrew (aaayd's SPAppstore) on the unit and a FAT32 stick.

1. On the stick, make a folder, for example `apps`, and put `dist/LogsToUSB_v0.2.0-beta.vbf` **into that folder**.
   Not into the root of the stick: there the car's own software download would offer the file as a "Gracenote
   update", and that route is the one that disturbs Gracenote's record. On a Mac, delete the hidden `._LogsToUSB...`
   file that the copy leaves beside it.
2. Park. Put the stick in. If the car offers a Gracenote update for some other file on the stick, answer **No**.
3. Open Homebrew, **Repositories**, **Install from USB**, go into the folder, choose **Logs to USB**.
4. Homebrew hands the app to the unit's own app manager; the tile should appear without a restart.

Homebrew's documents say of Install from USB: *tested on a PC only, not tried in a car yet*. If it refuses the file,
note the words it gives and stop there.

## Using it

1. Leave the stick in and open **Logs to USB**. It shows how many log files it found. In the small place on the home
   screen there is no list: **List** asks for the full screen.
2. Tap **Save to USB**; the button is grey until a stick is in. It counts the files that are on the stick, `3 of 23`,
   and then says **Saved** and, for example, `23 files, 1.4 MB saved to SensusLogs\0001. You can take the stick out.`
3. On a computer, open `SensusLogs\0001\index.txt` first.

What the screen can say instead, and what it means:

| In large | Under it | Meaning |
|---|---|---|
| No stick | `Put a USB stick in to save 13 log files.` | the unit shows no root folder `\UH<number>`. |
| No stick | `No USB stick was found...` | the same, seen when a save was to begin. Nothing was written. |
| No logs | `No app has written a log...`, `No logs were found on the unit...` | none of the places holds a file that is taken. |
| Stick full | `The stick is full: 5 of 13 files are in SensusLogs\0001.` | those five are whole; one more may be there in part. |
| Not saved | `Writing to the stick failed (error N): 5 of 13 files are in...` | the same, for another reason: `N` is the unit's error number. If the stick is gone, the large words are "No stick". |
| Not saved | `The stick cannot be written to (error N): nothing was saved.` | not even the folder could be made. |
| Saved | `... 1 could not be read. index.txt there says which.` | a file was in use or unreadable; the others are saved. |

## If the unit misbehaves

The app has no part that runs by itself: not opening it is enough. Remove it in Homebrew (**Installed**, Logs to USB,
**Uninstall**). Its PackageID is `0x000000A8`, its folder `\HDD3\Qt\0x000000A8`. If the app's start ends early three
times right after the unit's own start, the start guard taken from sensus-slint holds it back for five minutes.
After a crash the same vendored code copies the app's own log to the root of a stick as `LogsToUSB.log`.

## Building and testing

```
make pc          the logic as a library for the PC
make test        the logic against make-believe units, 1000 units made by chance, the screens on Qt 6
                 (PY_QT5=/path/to/python with PySide2: on Qt 5.15 too)
make mutate      breaks the logic in 20 ways and sees that the tests notice each
make unit        build/unit/logstousb.exe, checked for the IHU and for the Cortex-A9
make sim         that program in sensus-slint's ARM simulator        (SLINT=/path/to/sensus-slint)
make package     dist/: the file for the stick, the zip, a repository  (SPAPPSTORE=/path/to/SPAppstore)
make all         all of it
python3 tools/preview.py [--half] [--no-stick] [--no-logs] [--full] [--many]     the app in a window
python3 tools/sheet.py                                                            docs/screens.png from build/shots
```

Needs clang with lld, llvm-ar and llvm-dlltool, GNU make 4.3, python3; for the screens PySide6 (or PySide2); for the
simulator a clone of AYastrebov/sensus-slint (GPL, used where it lies), xvfb, and the Python packages unicorn and glfw;
for the file for the stick a clone of aaayd/SPAppstore (PolyForm Noncommercial, its `tools/deploy-vbf.py` is run where
it lies).

How it is put together: `core/` is the logic in plain C without a C library, the same code on the PC and on the unit;
it sees the unit only through the fourteen calls of `lg_env` in `core/lg.h`. `host/glue.c` gives it those calls on
Windows CE, `tools/fakeunit.py` gives them on a PC, with folders in memory and faults to order. `host/host.cpp` is the
tile host adapted from sensus-slint's Stopwatch (MIT). `qml/` is one screen in two sizes, QtQuick 2.0 for the
unit's Qt 5.1; its picture is drawn with rectangles.

## What is proven

On a PC and in the simulator, all run with 0.2.0-beta on 2026-12-28, but for the comparison with another package at the
end of point 7, which is of 0.1.0-beta (see [Last run](#last-run)):

1. The logic finds, counts and copies what the table above says, byte for byte, and says what the screen shows:
   `tests/test_core.py`, 89 checks against make-believe units, built with the compiler's checks for undefined behaviour.
   Among them: no stick, two sticks, a stick that refuses, numbering to 9999 and beyond, a file in use, a read that
   fails in the middle, a stick that runs full or is pulled out, names of a hundred characters and in other scripts,
   each limit reached.
2. Over 1000 units made by chance, with broken names and failing sticks, nothing is ever made outside
   `\UH<n>\SensusLogs`, nothing but `.log` files (and `HL.TXT`) is opened, nothing stays open, every step is bounded: `pc/fuzz.c`,
   with the compiler's checks for memory and undefined behaviour.
3. The tests can fail: each of 24 deliberate breaks of the logic is noticed (`tests/mutate-core.sh`).
4. The screens show each state without a warning, in both sizes, on Qt 6.12 and on Qt 5.15, with nothing outside the
   app's area, cut off, or touching something else, also with the longest sentences and largest numbers the logic can
   say: `tests/shots.py`, 76 checks each. `tools/lint51.py` finds nothing in them that Qt 5.1 lacks.
5. The program for the unit links against what the OpenIHU SDK says a unit has, and holds no instruction that the
   IHU 3.0's Cortex-A9 lacks (`ihu-check`, `ihu-a9-check`).
6. That program, the real ARM code, run in sensus-slint's simulator as a Cortex-A9 and as a Cortex-A15: starts, is
   placed, lists the logs of a make-believe unit, saves them to its stick with the same bytes, numbers a second save,
   copies the end of a 5 MB log, keeps names in other scripts, says so without a stick, on a disk that takes nothing,
   and on a stick of 256 KB that runs full in the middle; saves the unit's records of its last four restarts and nothing else
   of them; goes on without the HMI's DLL, without its screens, without
   memory; and is held back by the start guard. `tests/sim.py`, 18 scenes and the check of `main.qml` against the host.
7. The package: folder, manifest, zip and repository pass `tests/test_package.py` (38 checks, 36 without that other package). The file for the stick
   is made by Homebrew's own `deploy-vbf.py` and read back by it: every checksum agrees and every file comes out with
   its bytes. Its manifest has the same 80 settings in the same form, and its header the same settings, as elliotnash's
   IHU eMMC Dump package, which a Homebrew 1.2.0 on a 2020 S60 T8 installed from its repository on 2026-12-27.

In one car, a 2020 S60 T8 with an IHU 3.2, **with 0.1.0-beta only**, on 27 and 28 December 2026 (its own logs and the
`index.txt` of both saves tell it):

8. Homebrew installed it from a repository under the PackageID `0x000000A8`. The unit started it, gave it its place and
   showed its screen, and the button reached the logic.
9. It listed `\HDD3\homebrew\logs` and the `data` folders of two apps in `\HDD3\Qt`, and saved 16 files (156 KB) and
   later 21 files (200 KB) to the stick, which that unit calls `\UH10`. The first save took about a second. No file was
   unreadable, its own log, open at that moment, among them.

## Not proven

**0.2.0-beta was not seen in a car.** In particular:

1. **That a unit shows the new screens as a PC does.** The host and the way files are read and written are those of
   0.1.0-beta, which a unit ran. The screens are new, and Qt 5.1 itself was never at hand: the PC has 5.15 and 6. The
   program and the screens have run together on that unit only, and in the older version: the simulator loads no QML,
   and the PC tests use the logic as a library.
2. **That Homebrew's Install from USB takes the file.** Its own documents call that route untried in a car. Its PC
   test needs its service built as a Windows program, which was not possible here, so Homebrew itself never read this
   file. What is known: the same kind of file from the same tool was installed by Homebrew from a repository.
3. **That PackageID `0x000000A8` is free** on every unit and in the community's use. It was on one. Homebrew is
   documented to refuse an ID that another app holds.
4. **That a stick is `\UH<digits>` on every unit**, and that `FindFirstFileW("\UH*")` shows it. It did on one.
5. **That `\Temp` can be read.** Neither save in the car had a file from there: there may have been none.
6. **That a log which another running program holds open can be read.** The app opens with sharing for readers and
   writers, as the convention asks of readers. A file that cannot be opened is counted and named, and the save goes on.
7. **How long a large save takes**, and that the unit's HMI is content while it runs. One step copies 64 KB and the
   program gives the screen its turn every hundredth of a second; a slow stick makes steps longer.
8. **What the unit's error numbers are** when a stick is full or pulled out. The app knows 112 and 39 as "full" and
   shows every other number as it is.
9. **Lysview's log itself.** That it lies in `\HDD3\Qt\0x000000B9\data\out` was read from Lysview's source; if the
   unit moved or removed that folder when it took Lysview off its list, there is nothing to copy.
10. **The unit's records of a restart.** Where they lie, how their folders are named and what is in them was read from the
   unit's own programs and from another owner's published notes. That `_R` stands for a restart is likely and not
   proven, and no unit has yet shown them to this app.

Not played anywhere, not even on a PC: the unit closing the app in the middle of a save (the files written so far
stay, `index.txt` lacks its end).

## Last run

0.2.0-beta, 2026-12-28, macOS 26.2, Apple clang for the PC's library, Python 3.12, Qt 6.12.1 and Qt 5.15.2:

```
tests/test_core.py        all 89 hold
build/pc/fuzz 1000        1000 units made by chance ... nothing that must not happen happened
tools/lint51.py           self-test: 207 of 207 constructs found; nothing the unit's Qt 5.1 lacks was found in qml/
tests/shots.py            all 76 hold on Qt 6.12.1;  all 76 hold on Qt 5.15.2
tests/mutate-core.sh      all 24 breaks were noticed
Makefile.unit             ihu-check: OK;  ihu-a9-check: OK        (Homebrew's clang 23.1)
tests/test_package.py     all 36 hold; its 2 comparisons with the IHU eMMC Dump package were left out, that was not at hand
```

Added to that list: `tests/sim.py`, 19 of 19 passed, in the ARM simulator on a Mac.

## Licence

MIT, see [LICENSE](LICENSE). Other people's work in it, all MIT, is listed in [THIRD-PARTY.md](THIRD-PARTY.md) and
`vendor/README.md`; what was looked at and not copied, and how that was checked, is in
[docs/licence-audit.md](docs/licence-audit.md). Not affiliated with Volvo Cars.
