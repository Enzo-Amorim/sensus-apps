# Other people's work in Logs to USB

The app's own code, screens and pictures are under the MIT licence: see [LICENSE](LICENSE), Copyright (c) 2026 Enzo and
contributors. This file lists what comes from others, in the package and in the build, and holds their licence texts.

| Part | Author | Licence | Where it is | Where the notice is |
|---|---|---|---|---|
| OpenIHU SDK: the start-up code and system library of `logstousb.exe`, and the build's tools | X119 and OpenIHU contributors, https://github.com/x119/OpenIHU | MIT | inside `logstousb.exe`; the tools are used in the build only | `vendor/openihu-sdk/LICENSE`; text 1 below |
| The tile host, the log, the crash report and the start guard, from sensus-slint | AYastrebov, https://github.com/AYastrebov/sensus-slint | MIT. That project as a whole is under the GPL 3.0; its README says which parts are MIT, every file taken has `SPDX-License-Identifier: MIT` at its top, and only those are here | inside `logstousb.exe`: `vendor/sensus-slint/host/` unchanged, and `host/host.cpp` adapted from its `apps/stopwatch-tile/host/host.cpp` | `vendor/sensus-slint/LICENSE`; text 2 below |

`vendor/README.md` says file by file what was taken and what was changed.

## Used, not included

* **Homebrew's `tools/deploy-vbf.py`** (aaayd, https://github.com/aaayd/SPAppstore, PolyForm Noncommercial 1.0.0) packs the
  file for a USB stick. `tools/package.py usb` runs it in a clone of that repository; no line of it is in this project.
  The file it writes holds this app's own files in a container whose layout SPAppstore's documents describe.
* **The simulator and the Cortex-A9 check of sensus-slint** (`sim/`, `tools/ihu-a9-check.py`, GPL 3.0) are run by
  `tests/sim.py` and `Makefile.unit` where they lie, from the path in `SLINT`. Nothing of them is here.

## Thanks, for knowledge and not for code

* **aaayd**, for the documentation of SPAppstore (Homebrew): the folder that homebrew apps share for their logs
  (`docs/logging.md`), what the unit's app manager wants in a manifest, the format of a repository, and what
  "Install from USB" reads (`docs/car-install.md`). No code of SPAppstore, of its `core/store/logs.c` in particular, or of
  SensusWeather is in this app or its tools: see [docs/licence-audit.md](docs/licence-audit.md).
* **AYastrebov** and **elliotnash** (https://github.com/elliotnash/ihu-emmc-dump, MIT), whose programs show that a unit
  names a USB stick `\UH<number>`; elliotnash's wrote to `\UH10` in a car. That fact is used; their code for it is not.
* **Lystic317**, whose Lysview (GPL 2.0) writes its log to `data\out\view-NNNN.log` in its own folder. That is why this
  app also looks into the data folders of the apps under `\HDD3\Qt`. A fact read from its source; no code of it is here.
* **sls13n**, for sensus-sdk, https://github.com/sls13n/sensus-sdk: the handshake between a tile and the unit's
  screen, as the adapted host says at its top. No code of it is in this app.

The app is not affiliated with Volvo Cars.

## The licence texts

### 1. OpenIHU SDK

```
MIT License

Copyright (c) 2026 X119 and OpenIHU contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### 2. sensus-slint, the files marked MIT

```
MIT License

Copyright (c) 2026 AYastrebov

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
