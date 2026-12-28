# Other people's work in Dash

The app's own code, screens and pictures are under the MIT licence: see [LICENSE](LICENSE), Copyright (c) 2026 Enzo and
contributors. This file lists what comes from others, in the package and in the build, and holds their licence texts.

| Part | Author | Licence | Where it is | Where the notice is |
|---|---|---|---|---|
| OpenIHU SDK: the start-up code and system library of `dash.exe`, the headers and import lists for EGL and OpenGL ES 2, and the build's tools | X119 and OpenIHU contributors, https://github.com/x119/OpenIHU | MIT | inside `dash.exe`; the tools are used in the build only | `vendor/openihu-sdk/LICENSE`; text 1 below |
| The tile host, the log, the crash report and the start guard, from sensus-slint | AYastrebov, https://github.com/AYastrebov/sensus-slint | MIT. That project as a whole is under the GPL 3.0; its README says which parts are MIT, every file taken has `SPDX-License-Identifier: MIT` at its top, and only those are here | inside `dash.exe`: `vendor/sensus-slint/host/` unchanged, and `host/host.cpp` adapted from its `apps/stopwatch-tile/host/host.cpp` | `vendor/sensus-slint/LICENSE`; text 2 below |
| The way onto the driver display, from sensus-slint's DIM Test | AYastrebov, `apps/dim-test/host/dim.h` at commit `4fe9b8f` | MIT (`SPDX-License-Identifier: MIT` at its top) | inside `dash.exe`: `host/gfx_unit.c` (which functions of `GraphicsLib.dll` and EGL are called, with which arguments, and the two records) and `core/out.c` (the order of the steps and its cautions) are adapted from it. The texture, the shaders, the function table, the rules around a run and all the tests are new here | the heads of those two files; text 2 below |
| Reading the car's position and clock, from sensus-slint | AYastrebov, `apps/slint-showcase/host/net/net.c` at commit `4fe9b8f` | MIT | inside `dash.exe`: `host/gps.c`, those parts of that file unchanged but for the log's prefix | the head of `host/gps.c`; text 2 below |
| The letters: Inter | The Inter Project Authors, https://github.com/rsms/inter | SIL Open Font License 1.1 | inside `dash.exe`, as pictures of the letters in three sizes (`core/font_data.c`, written by `tools/make-font.py`). The font file itself is not in the package or the source | text 3 below |
| The letters of the sport pages: Noto Serif Display | Google, https://github.com/google/fonts | SIL Open Font License 1.1 | inside `dash.exe`, as pictures of the letters in three sizes (`core/font_sport.c`, written by `tools/make-font.py`). The font file itself is not in the package or the source | text 3 below |
| The kanji of the sport pages: Noto Serif JP | Adobe and Google, https://github.com/google/fonts | SIL Open Font License 1.1 | inside `dash.exe`, as pictures of 15 different characters in two sizes (`core/font_sport.c`). The font file itself is not in the package or the source | text 3 below |
| The small letters of the sport pages: Barlow Condensed SemiBold | The Barlow Project Authors, https://github.com/jpt/barlow, taken from https://github.com/google/fonts | SIL Open Font License 1.1 | inside `dash.exe`, as pictures of the letters in two sizes (`core/font_sport.c`). The font file itself is not in the package or the source | text 3 below |

`vendor/README.md` says file by file what was taken and what was changed.

## Written here, from facts

* `host/car.c` and `host/car.h` (speed, direction and range) are this project's own, MIT. They were written from the
  exported names and the layouts read in the unit's own library. Lysview (GPL 2.0) uses two of the same functions and
  was read for facts only. Nothing of it was copied.
* `put_back` in `core/out.c`, which puts the old picture back on the driver display, is this project's own.

## Used, not included

* **Homebrew's `tools/deploy-vbf.py` and `tools/repo-tool.py`** (aaayd, https://github.com/aaayd/SPAppstore, PolyForm
  Noncommercial 1.0.0): the first packs the file for a USB stick (`tools/package.py usb` runs it in a clone of that
  repository), the second checks the repository folder. No line of either is in this project.
* **The simulator, its played driver display and the Cortex-A9 check of sensus-slint** (`sim/`,
  `apps/dim-test/tests/dim_sim.py`, `tools/ihu-a9-check.py`, GPL 3.0) are run by `tests/sim.py` and `Makefile.unit`
  where they lie, from the path in `SLINT`. Nothing of them is here.

## Thanks, for knowledge and not for code

* **AYastrebov**, whose DIM Test found in the code of an IHU 3.2 what this app relies on: that the driver display's map
  is surface 1 of `GraphicsLib.dll`, 640 x 480, with two buffers, and that an EGL window surface can be made on it.
* **The authors of Android Auto+ and of Lysview** (GPL), for what their documents and messages report of drawing on
  that display in cars: that it has run for minutes, that it once restarted the head unit, and that it can freeze.
  Those reports are why this app has a lock. No code of either is here, and none was copied.
* **aaayd**, for the documentation of SPAppstore (Homebrew): the manifest, the repository format, Install from USB.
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

### 3. SIL Open Font License 1.1: the four typefaces

The copyright lines. For the two Noto typefaces the `OFL.txt` that comes with the font and the name table inside the
font file say different things, so both are given. None of these files declares a Reserved Font Name.

| Typeface | Copyright line | Where it is from |
|---|---|---|
| Inter | Copyright 2016-2023 The Inter Project Authors (https://github.com/rsms/inter) | |
| Noto Serif Display | Copyright 2012 Google Inc. All Rights Reserved. | `OFL.txt` |
| Noto Serif Display | Copyright 2016 Google Inc. All Rights Reserved. | name table of `NotoSerifDisplay.ttf` |
| Noto Serif JP | Copyright 2012 Google Inc. All Rights Reserved. | `OFL.txt` |
| Noto Serif JP | (c) 2017-2024 Adobe (http://www.adobe.com/). | name table of `NotoSerifJP.ttf` |
| Barlow Condensed | Copyright 2017 The Barlow Project Authors (https://github.com/jpt/barlow) | `OFL.txt` and name table |

The licence:

```

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font
creation efforts of academic and linguistic communities, and to
provide a free and open framework in which fonts may be shared and
improved in partnership with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded,
redistributed and/or sold with any software provided that any
reserved names are not used by derivative works. The fonts and
derivatives, however, cannot be released under any other type of
license. The requirement for fonts to remain under this license
does not apply to any document created using the fonts or their
derivatives.

DEFINITIONS
Font Software refers to the set of files released by the
Copyright Holder(s) under this license and clearly marked as such.
This may include source files, build scripts and documentation.

Reserved Font Name refers to any names specified as such after
the copyright statement(s).

Original Version refers to the collection of Font Software
components as distributed by the Copyright Holder(s).

Modified Version refers to any derivative made by adding to,
deleting, or substituting in part or in whole any of the components
of the Original Version, by changing formats or by porting the Font
Software to a new environment.

Author refers to any designer, engineer, programmer, technical
writer or other person who contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person
obtaining a copy of the Font Software, to use, study, copy, merge,
embed, modify, redistribute, and sell modified and unmodified copies
of the Font Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
   in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
   redistributed and/or sold with any software, provided that each
   copy contains the above copyright notice and this license. These
   can be included either as stand-alone text files, human-readable
   headers or in the appropriate machine-readable metadata fields
   within text or binary files as long as those fields can be easily
   viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
   Name(s) unless explicit written permission is granted by the
   corresponding Copyright Holder. This restriction only applies to
   the primary font name as presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the
   Font Software shall not be used to promote, endorse or advertise
   any Modified Version, except to acknowledge the contribution(s)
   of the Copyright Holder(s) and the Author(s) or with their
   explicit written permission.

5) The Font Software, modified or unmodified, in part or in whole,
   must be distributed entirely under this license, and must not be
   distributed under any other license. The requirement for fonts to
   remain under this license does not apply to any document created
   using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions
are not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED AS IS, WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL
THE COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR
CONSEQUENTIAL DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF THE USE OR INABILITY TO USE THE FONT
SOFTWARE OR FROM OTHER DEALINGS IN THE FONT SOFTWARE.
```
