# Logs to USB

An app for the Sensus head unit of Volvo SPA/CMA cars (IHU 3.2) that copies the logs of the unit's homebrew apps to a
USB stick. It was written to answer one question: after an app has crashed, what did it write before?

> **Beta, and it has never run in a car.** Everything below was tried on a PC and in an ARM simulator. Software that
> is not Volvo's can leave a head unit in a state that only a dealer mends. This app is as careful as its authors could
> make it, and nobody has yet seen what a real unit does with it. See [What is proven](#what-is-proven) and
> [Not proven](#not-proven).

![the screens](docs/screens.png)

## What it does

When the app is on the screen it looks for files whose names end in `.log`, in three places:

| Where on the unit | What is there | Folder in the save |
|---|---|---|
| `\HDD3\homebrew\logs\<App>\` | the folder that homebrew apps share for their logs (aaayd's convention) | `<App>` |
| `\HDD3\Qt\<app's folder>\data\` and one level of folders in it | logs that an app keeps in its own folder: Homebrew's `store.log` and `view.log`, Lysview's `data\out\view-NNNN.log` | `Qt-<app's folder>-data`, `Qt-<app's folder>-data-<folder>` |
| `\Temp\` | logs that programs leave there | `Temp` |

The screen lists the folders it found, with the number of files and their size. **Save to USB** copies them to the stick:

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
* It opens no file whose name does not end in `.log`, and reads at most the last 4 MB of one.
* It has no network, asks the car for nothing (no position, no vehicle data), and has no part that runs by itself: no
  service, nothing that starts with the car. It works only while its tile is open, or until a save that was begun is done.

Limits, so that a folder gone wrong cannot fill the stick or freeze the screen: 96 folders, 64 files of a folder, names
of up to 100 characters, 4 MB of a file (its end), 96 MB a save, 4000 names looked at in a folder. What a limit left
out is counted on the screen and named in `index.txt`. The work is done in steps of at most 64 KB between which the
screen is drawn.

Logs can hold private things (names of networks, places). They stay on your stick; look before you pass them on.

## Installing it in a car

You need Homebrew (aaayd's SPAppstore) on the unit and a FAT32 stick.

1. On the stick, make a folder, for example `apps`, and put `dist/LogsToUSB_v0.1.0-beta.vbf` **into that folder**.
   Not into the root of the stick: there the car's own software download would offer the file as a "Gracenote
   update", and that route is the one that disturbs Gracenote's record. On a Mac, delete the hidden `._LogsToUSB...`
   file that the copy leaves beside it.
2. Park. Put the stick in. If the car offers a Gracenote update for some other file on the stick, answer **No**.
3. Open Homebrew, **Repositories**, **Install from USB**, go into the folder, choose **Logs to USB**.
4. Homebrew hands the app to the unit's own app manager; the tile should appear without a restart.

Homebrew's documents say of Install from USB: *tested on a PC only, not tried in a car yet*. If it refuses the file,
note the words it gives and stop there.

## Using it

1. Leave the stick in and open **Logs to USB**. It shows what it found. In the small place on the home screen there
   is no list: **List** asks for the full screen.
2. Tap **Save to USB**. It says `Copying file 3 of 23` and then, for example,
   `23 files, 1.4 MB saved to SensusLogs\0001. You can take the stick out.`
3. On a computer, open `SensusLogs\0001\index.txt` first.

What the screen can say instead, and what it means:

| It says | Meaning |
|---|---|
| `No USB stick was found...` | the unit shows no root folder `\UH<number>`. Nothing was written. |
| `The stick is full: 5 of 13 files are in SensusLogs\0001.` | those five are whole; one more may be there in part. |
| `Writing to the stick failed (error N): ...` | the same, for another reason: `N` is the unit's error number. |
| `The stick cannot be written to (error N): nothing was saved.` | not even the folder could be made. |
| `... 1 could not be read. index.txt there says which.` | a file was in use or unreadable; the others are saved. |
| `No logs were found on the unit...` | none of the three places holds a `.log` file. |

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
make mutate      breaks the logic in 18 ways and sees that the tests notice each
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
tile host adapted from sensus-slint's Stopwatch (MIT). `qml/` is one screen in two sizes, QtQuick 2.0 for the unit's Qt 5.1.

## What is proven

On a PC and in the simulator, on 2026-12-27 (see [Last run](#last-run)):

1. The logic finds, counts and copies what the table above says, byte for byte, and says what the screen shows:
   `tests/test_core.py`, 77 checks against make-believe units, built with the compiler's checks for undefined behaviour.
   Among them: no stick, two sticks, a stick that refuses, numbering to 9999 and beyond, a file in use, a read that
   fails in the middle, a stick that runs full or is pulled out, names of a hundred characters and in other scripts,
   each limit reached.
2. Over 1000 units made by chance, with broken names and failing sticks, nothing is ever made outside
   `\UH<n>\SensusLogs`, nothing but `.log` files is opened, nothing stays open, every step is bounded: `pc/fuzz.c`,
   with the compiler's checks for memory and undefined behaviour.
3. The tests can fail: each of 18 deliberate breaks of the logic is noticed (`tests/mutate-core.sh`).
4. The screens show each state without a warning, in both sizes, on Qt 6.12 and on Qt 5.15, with nothing outside the
   app's area: `tests/shots.py`, 42 checks each. `tools/lint51.py` finds nothing in them that Qt 5.1 lacks.
5. The program for the unit links against what the OpenIHU SDK says a unit has, and holds no instruction that the
   IHU 3.0's Cortex-A9 lacks (`ihu-check`, `ihu-a9-check`).
6. That program, the real ARM code, run in sensus-slint's simulator as a Cortex-A9 and as a Cortex-A15: starts, is
   placed, lists the logs of a make-believe unit, saves them to its stick with the same bytes, numbers a second save,
   copies the end of a 5 MB log, keeps names in other scripts, says so without a stick, on a disk that takes nothing,
   and on a stick of 256 KB that runs full in the middle; goes on without the HMI's DLL, without its screens, without
   memory; and is held back by the start guard. `tests/sim.py`, 17 scenes and the check of `main.qml` against the host.
7. The package: folder, manifest, zip and repository pass `tests/test_package.py` (38 checks). The file for the stick
   is made by Homebrew's own `deploy-vbf.py` and read back by it: every checksum agrees and every file comes out with
   its bytes. Its manifest has the same 80 settings in the same form, and its header the same settings, as elliotnash's
   IHU eMMC Dump package, which a Homebrew 1.2.0 on a 2020 S60 T8 installed from its repository on 2026-12-27.

## Not proven

Nothing here was seen in a car. In particular:

1. **That a unit starts the program and shows its screen.** The host is the MIT tile host that sensus-slint's and
   elliotnash's apps use, with small changes; this build of it has not run on a unit. The program and the screens have
   never run together anywhere: the simulator loads no QML, and the PC tests use the logic as a library.
2. **That Homebrew's Install from USB takes the file.** Its own documents call that route untried in a car. Its PC
   test needs its service built as a Windows program, which was not possible here, so Homebrew itself never read this
   file. What is known: the same kind of file from the same tool was installed by Homebrew from a repository.
3. **That PackageID `0x000000A8` is free** on a given unit and in the community's use. Homebrew is documented to refuse
   an ID that another app holds.
4. **That a stick is `\UH<digits>` on every unit**, and that `FindFirstFileW("\UH*")` shows it. Two MIT programs do it
   this way and one of them wrote to `\UH10` in a car.
5. **That the unit lets this program list `\HDD3\Qt`, another app's `data` folder, `\HDD3\homebrew\logs` and `\Temp`,
   and read files there.** Nothing known says it would not; nobody has tried from an app like this one.
6. **That a log which a running program holds open can be read.** The app opens with sharing for readers and writers,
   as the convention asks of readers; whether the unit's file system honours it is not known. A file that cannot be
   opened is counted and named, and the save goes on.
7. **How long a save takes on a real stick**, and that the unit's HMI is content while it runs. One step copies 64 KB
   and the program gives the screen its turn every hundredth of a second; a slow stick makes steps longer.
8. **What the unit's error numbers are** when a stick is full or pulled out. The app knows 112 and 39 as "full" and
   shows every other number as it is.
9. **Lysview's log itself.** That it lies in `\HDD3\Qt\0x000000B9\data\out` was read from Lysview's source; if the
   unit moved or removed that folder when it took Lysview off its list, there is nothing to copy.

Not played anywhere, not even on a PC: the unit closing the app in the middle of a save (the files written so far
stay, `index.txt` lacks its end).

## Last run

2026-12-27, Linux x86-64, clang 18.1, Python 3.13, Qt 6.12.1 and Qt 5.15.2 (PySide2 on Python 3.9):

```
tests/test_core.py        all 77 hold
build/pc/fuzz 1000        1000 units made by chance ... nothing that must not happen happened
tools/lint51.py           self-test: 207 of 207 constructs found; nothing the unit's Qt 5.1 lacks was found in qml/
tests/shots.py            all 42 hold on Qt 6.12.1;  all 42 hold on Qt 5.15.2
tests/mutate-core.sh      all 18 breaks were noticed
Makefile.unit             ihu-check: OK;  ihu-a9-check: OK
tests/sim.py              18 of 18 passed
tests/test_package.py     all 38 hold
```

## Licence

MIT, see [LICENSE](LICENSE). Other people's work in it, all MIT, is listed in [THIRD-PARTY.md](THIRD-PARTY.md) and
`vendor/README.md`; what was looked at and not copied, and how that was checked, is in
[docs/licence-audit.md](docs/licence-audit.md). Not affiliated with Volvo Cars.
