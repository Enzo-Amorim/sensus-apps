# vbf-usb-pack

| File | From | Author | Licence | Changed |
|---|---|---|---|---|
| `vbf_pack.py` | https://github.com/madboydwg/vbf-usb-pack, commit 93f4194754a9af946da75da6a5f015a3c0b09495 of 2026-12-23 | madboydwg | MIT, see `LICENSE` in this folder | no: SHA-256 d3a43244b5d4cbdaca29e3d4d542a33849b68c87f5be4e7532b0023b59f7b47c |
| `LICENSE` | the same commit | madboydwg | | no |

A build tool only: `tools/package.py usb` runs it to make the file for a USB stick. Nothing of it gets into the app.
`tools/package.py` holds the SHA-256 above and will not run another file: to take a newer `vbf_pack.py`, copy it here
unchanged and put its SHA-256 here and in `tools/package.py` (`VBF_PACK_SHA256`).
