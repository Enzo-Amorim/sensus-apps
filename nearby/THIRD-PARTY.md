# Other people's work in Nearby on Wikipedia

The app's own code, screens and pictures are under the MIT licence: see [LICENSE](LICENSE), Copyright (c) 2026 Enzo and
contributors. This file lists what comes from others, in the package and in the build, and holds their licence texts.

| Part | Author | Licence | Where it is | Where the notice is |
|---|---|---|---|---|
| OpenIHU SDK: the start-up code and system library of `nearby.exe`, and the build's tools | X119 and OpenIHU contributors, https://github.com/x119/OpenIHU | MIT | inside `nearby.exe`; the tools are used in the build only | `vendor/openihu-sdk/LICENSE`; text 1 below |
| The tile host, the log, the crash report, the network code and the reading of the car's position, adapted from sensus-slint | AYastrebov, https://github.com/AYastrebov/sensus-slint | MIT. That project as a whole is under the GPL 3.0; only its files marked `SPDX-License-Identifier: MIT` were taken | inside `nearby.exe` | the SPDX mark at the top of each file (`vendor/sensus-slint/`, and the files in `host/` that say what they were adapted from); `vendor/sensus-slint/LICENSE`; text 2 below |
| BearSSL: TLS for the connection to Wikipedia | Thomas Pornin, https://www.bearssl.org | MIT | inside `nearby.exe` | `vendor/bearssl/LICENSE.txt`; text 3 below |
| The trust anchors, `host/roots.c`: the names and public keys of the root certificates the app trusts, listed at the top of that file | the certificates are their owners', the certificate authorities named there; they were taken from Mozilla's list of certificate authorities, as a PC's `ca-certificates` holds it | not software and not a work of this project: facts cut out of the certificates by `host/roots.py`, as the kind of C table BearSSL reads (with the names its `brssl ta` tool uses for such tables) | inside `nearby.exe` | the head of `host/roots.c` and of `host/roots.py`; this line |
| vbf-usb-pack: makes the file for a USB stick | madboydwg, https://github.com/madboydwg/vbf-usb-pack | MIT | a build tool only: nothing of it is in the app or in a package | `vendor/vbf-usb-pack/LICENSE`; text 4 below |

## Thanks, for knowledge and not for code

* **aaayd**, for the documentation of SPAppstore (Homebrew), https://github.com/aaayd/SPAppstore: how the unit lets a
  program reach the internet, what the unit's app manager wants in a manifest, and the format of a Homebrew
  repository. That project, and aaayd's SensusWeather, are under the PolyForm Noncommercial licence; no code of them is in this
  app or its tools. A first draft of the screens had been modelled on SensusWeather; an audit found it, and those files
  were removed and written again from a description: see [docs/licence-audit.md](docs/licence-audit.md).
* **sls13n**, for sensus-sdk, https://github.com/sls13n/sensus-sdk: the handshake between a tile and the unit's
  screen. No code of it is in this app.

## What the app shows

The texts about places come from Wikipedia while the app runs: they are fetched, not shipped in the package. They
are their authors', under the Creative Commons Attribution-ShareAlike 4.0 licence (CC BY-SA 4.0),
https://creativecommons.org/licenses/by-sa/4.0/, and the app names source and licence beside them. The app is not
affiliated with the Wikimedia Foundation or with Volvo Cars.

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

### 3. BearSSL

```
Copyright (c) 2016 Thomas Pornin <pornin@bolet.org>

Permission is hereby granted, free of charge, to any person obtaining 
a copy of this software and associated documentation files (the
"Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to
the following conditions:

The above copyright notice and this permission notice shall be 
included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, 
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND 
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS
BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN
ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### 4. vbf-usb-pack

```
MIT License

Copyright (c) 2026 madboydwg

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
