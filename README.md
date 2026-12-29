# Enzo's Sensus apps

Apps for the Volvo Sensus head unit (IHU 3.2), installable from [Homebrew](https://github.com/aaayd/SPAppstore).

**Read this first.** These apps are unofficial and experimental. Each one says below whether it has been seen
working in a car. "Not yet" means it has only passed tests on a PC and in an ARM simulator; "yes" means one car, not every car. Install at your own risk,
with the car parked.

## Apps

| App | What it does | Version | Proven in a car |
|---|---|---|---|
| Nearby | Wikipedia articles about places around the car | 0.3.0-beta | This version, with new screens: not yet. 0.2.1 did, on a 2020 S60 T8 (IHU 3.2), 28 Dec 2026: it found the car's position, got places from Wikipedia and showed distances that looked right. 0.2.0 had shown wrong ones; [the cause](nearby/README.md#why-the-distances-were-wrong) is known and avoided |
| Logs to USB | Copies the logs of the unit's homebrew apps, and what the unit wrote down about its last restarts, to a USB stick, so a crash can be read afterwards. Changes nothing on the unit | 0.2.0-beta | This version, with new screens and the unit's own records: not yet. 0.1.0 did, on a 2020 S60 T8 (IHU 3.2), 27 Dec 2026: it listed the logs and saved them to a stick |
| Dash | A dashboard on the 12.3-inch driver display, in the place of the map, from Start until Stop: Sport (G, braking and acceleration, a 0-100 clock), Range, Trip and Compass, from what the unit tells its apps | 0.2.1-beta | This version: not yet. 0.2.0, a 20-second test, did, on a 2020 S60 T8 (IHU 3.2), parked, 28 Dec 2026: its picture was on the driver display and four runs ended cleanly. It is the riskiest app here: read [what to do before and after](dash/README.md) first |
| Apex | CarPlay in full size on the centre screen, by cable, and behind the wheel what you choose: the iPhone's map, or our Sport, Track, Range, Trip and Compass pages | 0.1.2-beta | This version not yet. 0.1.1 did, in one car: the iPhone's map came with little lag, our own pages were far too slow. Close Lysview and Dash before you open it, and read [its README](https://github.com/Enzo-Amorim/apex) first |
| Ask the Car | A ten-second test for a parked car: does it answer when the centre screen asks for engine speed, coolant and hybrid battery? Reads six values, changes nothing | 0.2.0-beta | 0.1.0 ran: the car closed the conversation. 0.2.0: not yet. Read [its README](car-ask/README.md) first: remote start may stay off until the next drive |
| Sound | An equalizer with presets: reads the bands of the car's amplifier, keeps the first values, and moves them as the unit's own Sound menu does; with a bass boost | 0.1.2-beta | In one parked car: the difference between its sounds can be heard. The bass boost, new in 0.1.2, has not run in a car. Read [its README](sound/README.md) first: parked, and pick Custom in the car's equalizer before the first try |

### Listed here, made by someone else

| App | What it does | Version | Whose it is |
|---|---|---|---|
| Lysview | CarPlay and Android Auto in full view, with a dashboard | 2.0.2 | [Zephyre195](https://github.com/Zephyre195/lysviewv2.0), GPL 2.0. The index points at the package in the author's repository; no copy of it is kept here, and problems with it belong there |

An app installed from this repository gets its updates from this index, so a newer Lysview shows up here later than at its
author's. We have not tried this version in our own car yet.

## Install

1. In Homebrew, open **Repositories** and add `Enzo-Amorim/sensus-apps`.
2. Open **Apps**, choose the app and install it. The car needs an internet connection, for example a phone hotspot.

This repository is not listed on Homebrew's Discover page while its apps are unproven.

## What the apps do with the car

* They are ordinary apps. Nothing here changes the car's firmware or operating system.
* Nearby asks Wikipedia for places near the car's position, over HTTPS, and shows them. It sends the position
  rounded to three decimal places (about 100 m) and nothing else about the car. It has no part that starts with the car.
* Logs to USB reads files ending in `.log` from the apps' folders, and four files of each of the unit's own records of a
  restart, and writes copies to a new folder on the stick. It has no network and no part that starts with the car. Logs can hold private things: look before you pass them on.

## Source and licence

Each app's full source, tests and build files are in this repository: [nearby/](nearby/) and [logs-to-usb/](logs-to-usb/).

[dash/](dash/) is the third: a dashboard on the driver display. An earlier version drew there in one parked car, this one
has not run in a car yet, and it is the riskiest of the three. Read its README before installing it.
Each folder's README says what has been proven and what has not.

Apex has a repository of its own, [Enzo-Amorim/apex](https://github.com/Enzo-Amorim/apex), because its licence is another one: GPL 2.

The apps' own code is under the MIT licence: see [LICENSE](LICENSE). What comes from other projects, and their licence
texts, is listed per app: [nearby/THIRD-PARTY.md](nearby/THIRD-PARTY.md),
[logs-to-usb/THIRD-PARTY.md](logs-to-usb/THIRD-PARTY.md) and [dash/THIRD-PARTY.md](dash/THIRD-PARTY.md).

The texts Nearby shows come from Wikipedia while it runs and are their authors', under CC BY-SA 4.0.

Not affiliated with Volvo Cars or the Wikimedia Foundation.

## Problems

Open an issue here and say which car, which IHU and which version of the app.
