#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Turns the built program and the screens into the things a Sensus unit, or Homebrew on it, could install.

    python3 tools/package.py folder EXE OUT            the package folder, as it would sit on the unit
    python3 tools/package.py check  FOLDER             everything about it that a PC can verify
    python3 tools/package.py zip    FOLDER OUT.zip     the folder as a zip for a Homebrew repository
    python3 tools/package.py repo   FOLDER REPO_DIR    adds it to a repository: REPO_DIR/spappstore.json and packages/
    python3 tools/package.py usb    FOLDER XX OUT.vbf [--split]   for a USB stick, with the version letters XX

NOTHING THIS TOOL MAKES HAS BEEN INSTALLED ON A UNIT OR TRIED IN A CAR. It lays out files the way the documents and
packages of other people show; whether a unit takes them is for a unit to say. `check` says what a PC can say.

The folder (`folder`)

    nearby.exe               EXE, under the name app.conf gives as ViewProcess
    ManifestFile.ini         written by tools/manifest.py from app.conf
    app_pane.png icon.png mini.png      assets/, under the names the manifest uses (84x84, 84x84, 80x80)
    tile.png                 assets/tile_icon.png (176x176): the manifest's AppIcon, and the picture the tile host
                             taken from sensus-slint shows on the closed tile ("tile.png" beside the program)
    qml/...                  all of qml/, as it is
    LICENSE THIRD-PARTY.md   the licences
    store.json               version text, summary, author and IHU versions for a repository tool; the unit does not
                             read it

The zip (`zip`)

    The folder's contents (not the folder itself), names sorted, every file dated 2026-01-01 00:00, no folder
    entries, pictures stored and the rest deflated: the same files give the same bytes on the same Python and zlib.
    Homebrew refuses, and so does this tool: no ManifestFile.ini at the top, a name with \\ : * ? " < > | or a ".."
    part or a part ending in a dot or a blank, names over 180 bytes, zip64, packages over 400 MB
    (SPAppstore, docs/repositories.md).

The repository (`repo`)

    The format is that of Homebrew (SPAppstore by aaayd), described in its docs/repositories.md and seen in
    aaayd/SPAppstore-Repo and AYastrebov/sensus-apps. A repository is a folder on an HTTPS host:

        spappstore.json                  the index
        packages/<id>-<version>.zip      one package for each version, here packages/0x000000A7-0.3.0-beta.zip

        { "format": 1, "name": "<the repository's name>",          ("discoverable": false keeps it off Discover)
          "apps": [ { "id": "0x000000A7",            the manifest's PackageID
                      "name": "Nearby",              cut by Homebrew at 63 bytes
                      "version": "0.3.0-beta",       the text people see, 23 bytes
                      "versionCode": 1,              the manifest's ApplicationVersion; an update is offered only
                                                     when this number is higher
                      "summary": "...", "author": "...",          199 and 47 bytes
                      "url": "packages/0x000000A7-0.3.0-beta.zip",    relative to the index, or https://...
                      "size": 123456, "sha256": "<64 hex digits>",    of the package, exactly
                      "ihu": ["3.2"],                left out: every unit
                      "versions": [ { "version", "versionCode", "url", "size", "sha256", "ihu" } ] } ] }

    "versions" are older ones, newest first, each with a versionCode below the app's. This command keeps every
    other app of the index as it is, puts the listed version of this app into "versions" when the new one has a
    higher number, replaces it when the number is the same, and refuses a lower number or another app under the
    same ID. The index is written with two blanks of indent and the apps in the order of their names, as the two
    example repositories have it. It does not put anything online and does not delete old packages.

The USB package (`usb`) - read this before using it

    Made by the unchanged vbf_pack.py of madboydwg (vendor/vbf-usb-pack, MIT): a "DATA" container, part number
    32218469, that the unit's own software download is said to copy to \\HDD3\\Qt\\0x000000A7\\app\\ (destination
    "HDD4\\z\\..\\..\\HDD3\\Qt\\0x000000A7\\app\\", see its docs/FORMAT.md). After building, its `inspect` reads
    every file again and this tool compares the answer with what it put in; any difference fails the command.

    * MORE THAN 8 FILES. One community member said packages with more than about 8 files are refused. This app
      needs 29 on the unit as it is written now: 8 in the app's own folder (manifest, program, four pictures, two
      licence files), 13 in qml, 8 in qml/icons. store.json stays out, the unit does not read it. Against that
      remark: Sensus Capture's package in aaayd/SPAppstore-Repo, made with the same tool, holds 9. Nobody in the
      documents at hand says where the limit is, or that there is one. `usb` counts the files and says so.
    * NO FOLDERS IN ONE FILE. vbf_pack.py writes all files of a .vbf into one folder and takes plain names only,
      and this app has its screens in qml and qml/icons. So ONE .vbf CANNOT HOLD THIS APP, and `usb` stops there
      and says so. With --split it writes one .vbf for each folder instead: OUT.vbf (the app's own folder,
      letters XX), then OUT.qml.vbf and OUT.qml-icons.vbf with the letters that follow. That is a set nobody has
      tried: whether the unit makes the folders qml and qml\\icons, and whether it takes three files of the same
      part number one after another, is not known. Until all three are in, the app has no screens.
    * THE VERSION LETTERS. The unit skips a package whose letters it already has for this part (vbf-usb-pack,
      README), and aaayd's notes say they must be higher than any used before. Never use letters twice.
    * REFUSED ON THE ONE IHU 3.2 THAT IS DOCUMENTED. SPAppstore's docs/car-install.md: this container was "refused on
      the test car"; what that car took was another shape (part 31667039, packed, with folders in one file).
    * Homebrew's "Install from USB" takes one .vbf as one app: with it only OUT.vbf would arrive, without the
      screens. For a unit with Homebrew use the zip.

    What could be done instead; none of it is implemented here, each needs a decision or work elsewhere:
      1. Screens inside the program: qml and its pictures as data in nearby.exe that the host gives to Qt or writes
         to the app's data folder at the first start. Leaves 7 or 8 files in one folder and one .vbf.
      2. A flat folder: the host looks for main.qml beside the program and the screens name their pictures without
         a folder. One .vbf, but still 29 files.
      3. No USB package at all, as the Stopwatch does: the zip in a Homebrew repository.
      4. Another container: the "deployment" shape that aaayd's test car accepted (their tool is under PolyForm
         Noncommercial and cannot be copied here; the layout is documented), or the OpenIHU SDK's APP container
         with one zip inside (ihu-vbf.py, MIT; the references at hand do not say that a unit installs one from a
         stick).

`check` verifies: the manifest and the files it names (tools/manifest.py); only expected files, with names every route
accepts; every file of the source qml/ there with the same bytes and nothing else; the screens' own references;
each icon's size from its PNG header; no empty file and none over a sane size; the program a PE for ARM or Thumb with
subsystem 9, Windows CE GUI; store.json; the total size. `zip`, `repo` and `usb` run it first and stop if it fails.

Python 3 standard library only."""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manifest  # noqa: E402  (tools/manifest.py)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF = os.path.join(HERE, "app.conf")
QML = os.path.join(HERE, "qml")
ASSETS = os.path.join(HERE, "assets")
VBF_PACK = os.path.join(HERE, "vendor", "vbf-usb-pack", "vbf_pack.py")
VBF_PACK_SHA256 = "d3a43244b5d4cbdaca29e3d4d542a33849b68c87f5be4e7532b0023b59f7b47c"   # commit 93f4194, 2026-12-23

UNTRIED = "Not tried on a unit: this says only what a PC can check."
HOST_TILE = "tile.png"            # what the tile host from sensus-slint shows on the closed tile
NOTICES = ("LICENSE", "THIRD-PARTY.md")
STORE = "store.json"
# asset in assets/ -> the app.conf setting that names it in the package
ASSET_ROLES = (("app_pane.png", "IconPath"), ("icon.png", "IconPathOTA"), ("mini.png", "IconPathMinimized"), ("tile_icon.png", "AppIcon"))
# manifest key -> pixels (vbf-usb-pack docs/FORMAT.md 4.5, "from OEM app packages"; the community packages agree)
ICON_SIZES = {"IconPath": (84, 84), "IconPathOTA": (84, 84), "IconPathMinimized": (80, 80), "AppIcon": (176, 176)}

MAX_PROGRAM = 4 * 1024 * 1024     # "sane": the Stopwatch's program is 53 kB, a program with TLS a few hundred
MAX_OTHER = 512 * 1024
MAX_TOTAL = 8 * 1024 * 1024
STORE_MAX_NAME = 180              # bytes, Homebrew
STORE_MAX_PACKAGE = 400 * 1024 * 1024
INDEX_MAX = 512 * 1024
USB_MAX_NAME = 64                 # characters of F= in the descriptor (FORMAT.md 3.2)
USB_MAX_FILES = 99                # M= has two digits
USB_REMARK = 8                    # "more than about 8 files are refused", one community member
ZIP_TIME = (2026, 1, 1, 0, 0, 0)
ZIP_STORED = (".png", ".jpg", ".jpeg", ".zip")


class Stop(Exception):
    """The command cannot go on; the text says why."""


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def tree(folder):
    """Every file under folder as a sorted list of names with "/", and what is neither file nor folder."""
    names, odd = [], []
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for name in dirs + files:
            path = os.path.join(root, name)
            if os.path.islink(path) or not (os.path.isdir(path) or os.path.isfile(path)):
                odd.append(os.path.relpath(path, folder).replace(os.sep, "/"))
        for name in files:
            path = os.path.join(root, name)
            if os.path.isfile(path) and not os.path.islink(path):
                names.append(os.path.relpath(path, folder).replace(os.sep, "/"))
    return sorted(names), sorted(odd)


def source_files(qml):
    """The files of the source qml/ that belong in a package: all but hidden ones and Python's leftovers."""
    names, odd = tree(qml)
    keep = [n for n in names if not any(part.startswith(".") or part == "__pycache__" for part in n.split("/"))]
    return keep, odd


# ------------------------------------------------------------------------------------------------- reading file heads

def png_size(data):
    """(width, height) from a PNG's header, or None if it is not a PNG."""
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR" or struct.unpack(">I", data[8:12])[0] != 13:
        return None
    return struct.unpack(">II", data[16:24])


MACHINES = {0x014C: "x86", 0x8664: "x86-64", 0x01C0: "ARM", 0x01C2: "Thumb", 0x01C4: "ARMNT (Thumb-2, Windows on ARM)", 0xAA64: "ARM64"}
SUBSYSTEMS = {1: "native", 2: "Windows GUI", 3: "Windows console", 9: "Windows CE GUI"}


def pe_check(data):
    """(problems, notes, facts) for a program that should run on the unit: Windows CE 7 on ARM."""
    notes = []
    if len(data) < 0x40 or data[:2] != b"MZ":
        return ["not a Windows program: it does not begin with MZ"], notes, {}
    at = struct.unpack_from("<I", data, 0x3C)[0]
    if at + 24 > len(data) or data[at:at + 4] != b"PE\0\0":
        return ["not a Windows program: no PE header where the MZ header points"], notes, {}
    machine, sections, _, _, _, opt_size, flags = struct.unpack_from("<HHIIIHH", data, at + 4)
    opt = at + 24
    if opt_size < 72 or opt + opt_size + 40 * sections > len(data):
        return ["the PE header is cut short"], notes, {}
    problems = []
    magic = struct.unpack_from("<H", data, opt)[0]
    entry = struct.unpack_from("<I", data, opt + 16)[0]
    os_version = struct.unpack_from("<HH", data, opt + 40)
    sub_version = struct.unpack_from("<HH", data, opt + 48)
    subsystem, dll_flags = struct.unpack_from("<HH", data, opt + 68)
    facts = {"machine": machine, "subsystem": subsystem, "sections": sections}
    if magic != 0x10B:
        problems.append("optional header 0x%04X: not a 32-bit program (PE32, 0x010B)" % magic)
    if machine not in (0x01C0, 0x01C2):
        why = MACHINES.get(machine, "unknown")
        if machine == 0x01C4:
            why += "; the linker writes this, and the OpenIHU SDK's ihu-cefix.py turns it into what CE 7 loads: it has not been run"
        problems.append("machine 0x%04X (%s): not ARM (0x01C0) or Thumb (0x01C2)" % (machine, why))
    if subsystem != 9:
        problems.append("subsystem %d (%s): not 9, Windows CE GUI" % (subsystem, SUBSYSTEMS.get(subsystem, "unknown")))
    if flags & 0x2000:
        problems.append("it is a DLL, not a program")
    if not flags & 0x0002:
        problems.append("not marked as executable")
    if sections == 0:
        problems.append("no sections")
    if entry == 0:
        problems.append("no entry point")
    table = opt + opt_size
    for i in range(sections):
        name = data[table + 40 * i:table + 40 * i + 8].rstrip(b"\0").decode("latin-1")
        raw_size, raw_at = struct.unpack_from("<II", data, table + 40 * i + 16)
        if raw_size and raw_at + raw_size > len(data):
            problems.append("section %s ends at byte %d, the file at %d: it is cut short" % (name, raw_at + raw_size, len(data)))
    if os_version != (7, 0) or sub_version != (7, 0):
        notes.append("system version %d.%d, subsystem version %d.%d; the SDK's ihu-cefix.py sets both to 7.0" % (os_version + sub_version))
    if dll_flags & 0x0140:
        notes.append("DLL characteristics 0x%04X have DYNAMIC_BASE or NX_COMPAT set; the SDK's ihu-cefix.py clears them" % dll_flags)
    return problems, notes, facts


# -------------------------------------------------------------------------------------------------------------- names

def name_problems(name):
    """Why Homebrew would refuse this name in a zip (docs/repositories.md), plus: plain ASCII, as every package seen."""
    out = []
    if re.search(r'[\\:*?"<>|]', name):
        out.append('has one of \\ : * ? " < > |')
    if not re.fullmatch(r"[\x20-\x7e]+", name):
        out.append("has characters outside plain ASCII")
    for part in name.split("/"):
        if part in ("", ".", "..") or part.endswith((".", " ")):
            out.append('has a part that is empty, ".", "..", or ends in a dot or a blank')
            break
    if len(name.encode("utf-8")) > STORE_MAX_NAME:
        out.append("is longer than %d bytes" % STORE_MAX_NAME)
    return out


def quoted(text):
    """The texts in quotes of a QML or JavaScript file, without those in comments."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            i = text.find("\n", i)
            i = n if i < 0 else i
        elif text.startswith("/*", i):
            i = text.find("*/", i + 2)
            i = n if i < 0 else i + 2
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.append(text[i + 1:j])
            i = j + 1
        else:
            i += 1
    return out


# --------------------------------------------------------------------------------------------------------------- check

def check(folder, qml=QML):
    """Everything verifiable offline. Returns (problems, notes, facts); facts has what the other commands need."""
    problems, notes, facts = [], [], {}
    if not os.path.isdir(folder):
        return ["%s is not a folder" % folder], notes, facts
    names, odd = tree(folder)
    for name in odd:
        problems.append("%s is a link or a special file" % name)
    for name in names:
        for why in name_problems(name):
            problems.append("%s: the name %s" % (name, why))
    lowered = {}
    for name in names:
        lowered.setdefault(name.lower(), []).append(name)
    for same in lowered.values():
        if len(same) > 1:
            problems.append("%s differ only in capitals: one file on the unit" % " and ".join(same))

    # 1. the manifest and the files it names
    manifest_problems, sections = manifest.check_folder(folder)
    problems += ["manifest: " + p for p in manifest_problems]
    values = manifest.as_dict(sections)
    program = manifest.unquote(values.get(("Common", "ViewProcessName"), ""))
    icons = {key: manifest.unquote(values[(section, key)]) for section, key in manifest.FILE_KEYS[1:] if (section, key) in values}
    facts.update(names=names, values=values, program=program)

    # 2. only what belongs there
    expected = set([manifest.FILE_NAME, program, HOST_TILE, STORE]) | set(NOTICES) | set(icons.values())
    for name in sorted(expected - set(names) - set(manifest.named_files(sections))):
        if name:
            problems.append("%s is missing" % name)
    for name in names:
        if "/" not in name and name not in expected:
            problems.append("%s is not a file this packager puts into a package" % name)
        elif "/" in name and not name.startswith("qml/"):
            problems.append("%s: the only folder of a package is qml" % name)

    # 3. the screens: all of the source qml/, the same bytes, nothing else
    packed = [n[4:] for n in names if n.startswith("qml/")]
    if "main.qml" not in packed:
        problems.append("qml/main.qml, the file the host loads, is missing")
    if not os.path.isdir(qml):
        problems.append("the source screens %s are not there, so the package's qml cannot be compared with them" % qml)
    else:
        source, _ = source_files(qml)
        for name in source:
            if name not in packed:
                problems.append("qml/%s is missing (it is in %s)" % (name, qml))
            elif read_bytes(os.path.join(qml, name)) != read_bytes(os.path.join(folder, "qml", name)):
                problems.append("qml/%s is not the same as %s" % (name, os.path.join(qml, name)))
        for name in packed:
            if name not in source:
                problems.append("qml/%s is not in %s: a leftover?" % (name, qml))
        facts["qml_files"] = len(source)
    for name in packed:
        if not name.endswith((".qml", ".js")):
            continue
        for ref in sorted(set(r for r in quoted(read_bytes(os.path.join(folder, "qml", name)).decode("utf-8", "replace"))
                              if re.fullmatch(r".*\.(?:qml|js|png|jpg|svg)", r))):
            if "://" in ref or ref.startswith((".", "/")) or " " in ref:
                continue                                  # an address, or a piece of a name that is put together
            if os.path.normpath(os.path.join(os.path.dirname(name), ref)).replace(os.sep, "/") not in packed:
                problems.append('qml/%s refers to "%s", which is not in the package' % (name, ref))

    # 4. pictures
    for key, name in sorted(icons.items()):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            size = png_size(read_bytes(path))
            if size is None:
                problems.append("%s (%s) is not a PNG" % (name, key))
            elif size != ICON_SIZES[key]:
                problems.append("%s (%s) is %d x %d, the unit expects %d x %d" % ((name, key) + size + ICON_SIZES[key]))
    for name in names:
        if name.lower().endswith(".png") and name not in icons.values() and png_size(read_bytes(os.path.join(folder, name))) is None:
            problems.append("%s is not a PNG" % name)

    # 5. sizes
    total = 0
    for name in names:
        size = os.path.getsize(os.path.join(folder, name))
        total += size
        most = MAX_PROGRAM if name == program else MAX_OTHER
        if size == 0:
            problems.append("%s is empty" % name)
        elif size > most:
            problems.append("%s has %d bytes, more than the %d that look sane here" % (name, size, most))
    if total > MAX_TOTAL:
        problems.append("the package has %d bytes, more than the %d that look sane here" % (total, MAX_TOTAL))
    facts.update(total=total, files=len(names))

    # 6. the program
    path = os.path.join(folder, program)
    if program and os.path.isfile(path):
        pe_problems, pe_notes, pe_facts = pe_check(read_bytes(path))
        problems += ["%s: %s" % (program, p) for p in pe_problems]
        notes += ["%s: %s" % (program, n) for n in pe_notes]
        facts["pe"] = pe_facts

    # 7. store.json, which must say what the manifest says
    path = os.path.join(folder, STORE)
    if os.path.isfile(path):
        try:
            store = json.loads(read_bytes(path).decode("utf-8"))
            if not isinstance(store, dict):
                raise ValueError("not an object")
        except (ValueError, UnicodeDecodeError) as e:
            problems.append("%s: %s" % (STORE, e))
        else:
            for key, limit in (("version", 23), ("summary", 199), ("author", 47)):
                if not isinstance(store.get(key), str) or not store[key]:
                    problems.append("%s: no %s" % (STORE, key))
                elif len(store[key].encode("utf-8")) > limit:
                    problems.append("%s: %s is longer than the %d bytes Homebrew shows" % (STORE, key, limit))
            units = store.get("ihu", [])
            if not isinstance(units, list) or any(u not in manifest.IHU_KNOWN for u in units):
                problems.append("%s: ihu must be a list of %s" % (STORE, ", ".join(manifest.IHU_KNOWN)))
            built = manifest.unquote(values.get(("Framework", "BuildVersion"), ""))
            if isinstance(store.get("version"), str) and built and built != "v" + store["version"]:
                problems.append("%s says version %s, the manifest's BuildVersion %s" % (STORE, store["version"], built))
            facts["store"] = store
    if not manifest_problems and not 0x50 <= int(values[("Common", "PackageID")], 16) <= 0xFF:
        notes.append("PackageID %s is outside 0x50 to 0xFF, the range SPAppstore's the-unit.md recommends" % values[("Common", "PackageID")])
    return problems, notes, facts


def checked(folder, qml):
    """check() for the commands that hand a package on: prints, and stops if anything is wrong."""
    problems, notes, facts = check(folder, qml)
    for note in notes:
        print("note: " + note)
    if problems:
        for problem in problems:
            print("check: " + problem, file=sys.stderr)
        raise Stop("%s does not pass the check (%d problem%s): nothing written" % (folder, len(problems), "" if len(problems) == 1 else "s"))
    return facts


def cmd_check(args):
    problems, notes, facts = check(args.folder, args.qml)
    for note in notes:
        print("note: " + note)
    for problem in problems:
        print("check: " + problem)
    if problems:
        print("check: %d problem%s in %s" % (len(problems), "" if len(problems) == 1 else "s", args.folder))
        return 1
    values = facts["values"]
    print("check: %s is in order: package %s %s, version %s (%s), %d files, %d bytes; %s is a PE for %s, subsystem %d"
          % (args.folder, values[("Common", "PackageID")], values[("Common", "ApplicationName")],
             values[("Common", "ApplicationVersion")], facts["store"]["version"], facts["files"], facts["total"],
             facts["program"], MACHINES[facts["pe"]["machine"]], facts["pe"]["subsystem"]))
    print("check: " + UNTRIED)
    with open(os.path.join(args.folder, facts["program"]), "rb") as f:
        if b"(Volvo Sensus head unit app; contact not set)" in f.read():
            print("check: NO CONTACT: the program tells Wikipedia 'contact not set'. Wikimedia's User-Agent policy asks for a way to "
                  "reach the author: before this package goes to anyone else, build with  make unit CONTACT='you@example.org'")
    return 0


# -------------------------------------------------------------------------------------------------------------- folder

def store_json(conf):
    store = {"version": conf["VersionName"], "summary": conf["Summary"], "author": conf["Author"]}
    if conf["IHU"]:
        store["ihu"] = conf["IHU"].split()
    return (json.dumps(store, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def cmd_folder(args):
    conf = manifest.read_conf(args.conf)
    if not os.path.isfile(args.exe):
        raise Stop("the program %s is not there. It has to be built first (build/unit/nearby.exe); "
                   "this tool only packs it." % args.exe)
    for path, what in ((args.qml, "the screens"), (args.assets, "the app's pictures")):
        if not os.path.isdir(path):
            raise Stop("%s, %s, is not there" % (path, what))
    for name in NOTICES:
        if not os.path.isfile(os.path.join(HERE, name)):
            raise Stop("%s is not in %s" % (name, HERE))
    plan = []                                              # (name in the package, source path)
    plan.append((conf["ViewProcess"], args.exe))
    for asset, role in ASSET_ROLES:
        plan.append((conf[role], os.path.join(args.assets, asset)))
    if conf["AppIcon"] != HOST_TILE:
        plan.append((HOST_TILE, os.path.join(args.assets, "tile_icon.png")))
    plan += [(name, os.path.join(HERE, name)) for name in NOTICES]
    screens, odd = source_files(args.qml)
    if odd:
        raise Stop("%s has links or special files: %s" % (args.qml, ", ".join(odd)))
    if "main.qml" not in screens:
        raise Stop("%s has no main.qml" % args.qml)
    plan += [("qml/" + name, os.path.join(args.qml, name)) for name in screens]
    taken = {}
    for name, source in plan:
        if not os.path.isfile(source):
            raise Stop("%s is not there (it would be %s in the package)" % (source, name))
        if name.lower() in taken and taken[name.lower()] != source:
            raise Stop("%s and %s would both be %s in the package" % (taken[name.lower()], source, name))
        taken[name.lower()] = source

    out = args.out
    if os.path.lexists(out):
        if not os.path.isdir(out) or os.path.islink(out):
            raise Stop("%s is there and is not a folder" % out)
        inside = os.listdir(out)
        mine = manifest.FILE_NAME in inside and not any(n in inside for n in ("app.conf", ".git", "tools", "vendor"))
        if inside and not mine:
            raise Stop("%s is not empty and does not look like a package folder (no %s): not touched" % (out, manifest.FILE_NAME))
        if os.path.realpath(HERE).startswith(os.path.realpath(out) + os.sep) or os.path.realpath(out) == os.path.realpath(HERE):
            raise Stop("%s holds this project: not touched" % out)
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, "qml"))
    for name, source in plan:
        target = os.path.join(out, *name.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(source, target)
    with open(os.path.join(out, manifest.FILE_NAME), "wb") as f:
        f.write(manifest.render(manifest.build(conf)))
    with open(os.path.join(out, STORE), "wb") as f:
        f.write(store_json(conf))

    problems, _ = manifest.check_folder(out)
    if problems:
        for problem in problems:
            print("manifest: " + problem, file=sys.stderr)
        raise Stop("the folder was written, but its manifest does not pass its check")
    names, _ = tree(out)
    total = sum(os.path.getsize(os.path.join(out, n)) for n in names)
    print("folder: wrote %s: %s %s, version %s (%s), %d files, %d bytes"
          % (out, conf["PackageID"], conf["ApplicationName"], conf["Version"], conf["VersionName"], len(names), total))
    print("folder: %d in the app's own folder, %d in qml. Next: python3 tools/package.py check %s"
          % (sum(1 for n in names if "/" not in n), sum(1 for n in names if "/" in n), out))
    if not manifest.small_id(conf):
        print("note: PackageID %s is outside 0x50 to 0xFF, the range SPAppstore's the-unit.md recommends" % conf["PackageID"])
    return 0


# ----------------------------------------------------------------------------------------------------------------- zip

def zip_bytes(folder):
    """The folder's contents as a zip, the same bytes for the same files (on the same Python and zlib)."""
    names, _ = tree(folder)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", allowZip64=False) as archive:
        for name in names:
            info = zipfile.ZipInfo(name, date_time=ZIP_TIME)
            info.create_system = 0                         # not the system this happens to run on
            info.external_attr = 0o600 << 16
            info.compress_type = zipfile.ZIP_STORED if name.lower().endswith(ZIP_STORED) else zipfile.ZIP_DEFLATED
            archive.writestr(info, read_bytes(os.path.join(folder, *name.split("/"))), compresslevel=9)
    data = buffer.getvalue()
    if len(data) > STORE_MAX_PACKAGE:
        raise Stop("the zip has %d bytes; Homebrew refuses packages over 400 MB" % len(data))
    return data


def cmd_zip(args):
    checked(args.folder, args.qml)
    data = zip_bytes(args.folder)
    with open(args.out, "wb") as f:
        f.write(data)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        count = len(archive.namelist())
        bad = archive.testzip()
    if bad:
        raise Stop("the zip does not read back: %s" % bad)
    print("zip: wrote %s: %d files, %d bytes, sha256 %s" % (args.out, count, len(data), hashlib.sha256(data).hexdigest()))
    print("zip: " + UNTRIED)
    return 0


# ---------------------------------------------------------------------------------------------------------------- repo

APP_KEYS = ("id", "name", "version", "versionCode", "summary", "author", "url", "size", "sha256", "icon", "ihu", "versions")
OLD_KEYS = ("version", "versionCode", "url", "size", "sha256", "ihu")


def app_id(entry):
    value = entry.get("id")
    try:
        return int(value, 16) if isinstance(value, str) else int(value)
    except (TypeError, ValueError):
        return None


def ordered(entry, keys):
    out = {key: entry[key] for key in keys if key in entry}
    out.update((key, value) for key, value in entry.items() if key not in out)
    return out


def cmd_repo(args):
    facts = checked(args.folder, args.qml)
    values, store = facts["values"], facts["store"]
    package = int(values[("Common", "PackageID")], 16)
    name = manifest.unquote(values[("Common", "ApplicationName")])
    code = int(values[("Common", "ApplicationVersion")])
    data = zip_bytes(args.folder)
    url = "packages/0x%08X-%s.zip" % (package, store["version"])
    if name_problems(url):
        raise Stop("the version text %s does not make a file name: %s" % (store["version"], "; ".join(name_problems(url))))
    entry = {"id": "0x%08X" % package, "name": name, "version": store["version"], "versionCode": code,
             "summary": store["summary"], "author": store["author"], "url": url,
             "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if store.get("ihu"):
        entry["ihu"] = list(store["ihu"])

    index_path = os.path.join(args.repo, "spappstore.json")
    if os.path.isfile(index_path):
        try:
            index = json.loads(read_bytes(index_path).decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as e:
            raise Stop("%s cannot be read: %s" % (index_path, e))
        if not isinstance(index, dict) or index.get("format") != 1 or not isinstance(index.get("apps"), list):
            raise Stop('%s is not an index of format 1 with a list "apps": not touched' % index_path)
        if args.name:
            index["name"] = args.name
    else:
        index = {"format": 1, "name": args.name or "Nearby on Wikipedia", "apps": []}
    said = []
    apps = []
    for old in index["apps"]:
        if not isinstance(old, dict) or app_id(old) != package:
            apps.append(old)
            continue
        if str(old.get("name", "")).lower() != name.lower():
            raise Stop("the index lists another app, %s, under the ID 0x%08X: not touched" % (old.get("name"), package))
        old_code = old.get("versionCode")
        if not isinstance(old_code, int):
            raise Stop("the index lists %s without a versionCode: not touched" % name)
        if old_code > code:
            raise Stop("the index lists version %s (number %d), this package has the lower number %d: raise Version "
                       "in app.conf" % (old.get("version"), old_code, code))
        older = list(old.get("versions", []))
        if old_code < code:
            older.insert(0, ordered({key: old[key] for key in OLD_KEYS if key in old}, OLD_KEYS))
            said.append("version %s (number %d) is now among the older versions" % (old.get("version"), old_code))
        else:
            if old.get("sha256") != entry["sha256"]:
                said.append("the same number %d as listed before, with other bytes: a unit that has it is not offered this one. "
                            "Raise Version in app.conf for a release" % code)
            if old.get("url") != url:
                said.append("%s is no longer listed; the file is left where it is" % old.get("url"))
        if older:
            entry["versions"] = older
            if len(older) > 12:
                said.append("%d older versions; Homebrew reads 12 of an app" % len(older))
        if "icon" in old:
            entry["icon"] = old["icon"]
    apps.append(ordered(entry, APP_KEYS))
    index["apps"] = sorted(apps, key=lambda a: str(a.get("name", "")).lower() if isinstance(a, dict) else "")
    text = (json.dumps(index, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if len(text) > INDEX_MAX:
        raise Stop("the index would have %d bytes; Homebrew reads 512 kB at most" % len(text))

    os.makedirs(os.path.join(args.repo, "packages"), exist_ok=True)
    for path, content in ((os.path.join(args.repo, *url.split("/")), data), (index_path, text)):
        with open(path + ".new", "wb") as f:
            f.write(content)
        os.replace(path + ".new", path)
    print("repo: wrote %s (%d bytes, sha256 %s)" % (os.path.join(args.repo, url), len(data), entry["sha256"]))
    print("repo: %s lists %s %s, number %d, among %d app%s" % (index_path, name, store["version"], code, len(apps), "" if len(apps) == 1 else "s"))
    for line in said:
        print("repo: " + line)
    print("repo: nothing was put online. " + UNTRIED)
    return 0


# ----------------------------------------------------------------------------------------------------------------- usb

def next_letters(letters):
    number = (ord(letters[0]) - 65) * 26 + ord(letters[1]) - 65 + 1
    if number >= 26 * 26:
        raise Stop("there are no version letters after ZZ: start the set at lower ones")
    return chr(65 + number // 26) + chr(65 + number % 26)


def usb_plan(folder, facts):
    """[(folder inside the package, "" for the top, [file names])]: what goes on the unit, one entry for each .vbf."""
    values = facts["values"]
    first = [manifest.FILE_NAME, facts["program"]]          # vbf-usb-pack: "put your manifest first"
    first += [manifest.unquote(values[(s, k)]) for s, k in manifest.FILE_KEYS[1:]]
    groups = {}
    for name in facts["names"]:
        if name == STORE:                                   # for repository tools; the unit does not read it
            continue
        where, _, plain = name.rpartition("/")
        groups.setdefault(where, []).append(plain)
    plan = []
    for where in sorted(groups):
        names = groups[where]
        if where == "":
            head = [n for i, n in enumerate(first) if n in names and n not in first[:i]]
            names = head + [n for n in names if n not in head]
        plan.append((where, names))
    return plan


def run_vbf_pack(arguments):
    return subprocess.run([sys.executable, VBF_PACK] + arguments, capture_output=True, text=True)


def cmd_usb(args):
    if not re.fullmatch(r"[A-Z]{2}", args.letters):
        raise Stop("the version letters must be two capitals, AA to ZZ; got %s" % args.letters)
    if not args.out.endswith(".vbf"):
        raise Stop("the output must be named something.vbf; got %s" % args.out)
    if not os.path.isfile(VBF_PACK):
        raise Stop("%s is not there: the USB package is made by the vendored vbf_pack.py" % VBF_PACK)
    if hashlib.sha256(read_bytes(VBF_PACK)).hexdigest() != VBF_PACK_SHA256:
        raise Stop("%s is not the file this tool was written for (see vendor/vbf-usb-pack/README.md): not run" % VBF_PACK)
    facts = checked(args.folder, args.qml)
    package = int(facts["values"][("Common", "PackageID")], 16)
    plan = usb_plan(args.folder, facts)
    for where, names in plan:
        if len(names) > USB_MAX_FILES:
            raise Stop("%d files in %s; one .vbf holds %d at most" % (len(names), where or "the top folder", USB_MAX_FILES))
        for name in names:
            if not re.fullmatch(r"[0-9A-Za-z._-]{1,%d}" % USB_MAX_NAME, name):
                raise Stop("%s: a name in a .vbf may have letters, digits and . _ - and %d characters at most" % (name, USB_MAX_NAME))

    files = sum(len(names) for _, names in plan)
    if len(plan) > 1 and not args.split:
        usb_banner(files, [(where, len(names)) for where, names in plan], None)
        raise Stop("one .vbf cannot hold this package, which has %d folders: nothing written. --split writes one .vbf for "
                   "each folder, a set nobody has tried; read the lines above first" % len(plan))

    stem = args.out[:-4]
    letters = args.letters
    written, rows = [], []
    try:
        for where, names in plan:
            out = args.out if where == "" else "%s.%s.vbf" % (stem, where.replace("/", "-"))
            tail = "".join(part + "\\" for part in where.split("/") if part)
            dest = "HDD4\\z\\..\\..\\HDD3\\Qt\\0x%08X\\app\\%s" % (package, tail)
            landing = "\\HDD3\\Qt\\0x%08X\\app%s" % (package, "".join("\\" + part for part in where.split("/") if part))
            command = ["pack", "-o", out, "-d", dest, "--version", letters]
            for name in names:
                command += ["-f", "%s=%s" % (name, os.path.join(args.folder, *(where.split("/") if where else []), name))]
            written.append(out)
            done = run_vbf_pack(command)
            if done.returncode != 0:
                raise Stop("vbf_pack.py pack failed for %s: %s" % (out, (done.stderr or done.stdout).strip()))
            seen = run_vbf_pack(["inspect", out])
            if seen.returncode != 0:
                raise Stop("vbf_pack.py inspect refuses %s: %s" % (out, (seen.stderr or seen.stdout).strip()))
            try:
                info = json.loads(seen.stdout)
            except ValueError:
                raise Stop("vbf_pack.py inspect gave no JSON for %s" % out)
            wrong = []
            for key, want in (("part_type", "DATA"), ("version", letters), ("total_bytes", os.path.getsize(out))):
                if info.get(key) != want:
                    wrong.append("%s is %s, expected %s" % (key, info.get(key), want))
            listed = info.get("files", [])
            if [f.get("name") for f in listed] != names:
                wrong.append("the files are %s, expected %s" % ([f.get("name") for f in listed], names))
            else:
                for name, f in zip(names, listed):
                    data = read_bytes(os.path.join(args.folder, *(where.split("/") if where else []), name))
                    if f.get("bytes") != len(data) or f.get("crc32") != zlib.crc32(data) & 0xFFFFFFFF:
                        wrong.append("%s is not the %d bytes that were put in" % (name, len(data)))
                    if f.get("resolved_dir") != landing or f.get("dest") != dest:
                        wrong.append("%s would go to %s, expected %s" % (name, f.get("resolved_dir"), landing))
            if wrong:
                raise Stop("vbf_pack.py inspect of %s: %s" % (out, "; ".join(wrong)))
            rows.append((out, letters, len(names), os.path.getsize(out), landing, info.get("part_number")))
            if len(rows) < len(plan):
                letters = next_letters(letters)
    except Stop:
        for path in written:
            if os.path.isfile(path):
                os.remove(path)
        raise

    usb_banner(files, [(where, len(names)) for where, names in plan], (rows[0][1], rows[-1][1]))
    for out, used, count, size, landing, part in rows:
        print("usb: %s  letters %s  part %s  %2d files  %7d bytes  -> %s" % (out, used, part, count, size, landing))
    print("usb: vbf_pack.py inspect read every file back, and the names, sizes, checksums and folders are the ones put in.")
    return 0


def usb_banner(files, folders, letters):
    """What everybody who makes a USB package has to read. folders: [(folder, number of files)]; letters: (first,
    last) of what was written, or None when nothing was."""
    line = "=" * 100
    print(line)
    print("USB PACKAGE, NOT TRIED ON ANY UNIT: %d FILES IN %d FOLDER%s" % (files, len(folders), "" if len(folders) == 1 else "S"))
    if files > USB_REMARK:
        print("MORE THAN %d FILES. One community member said packages with more than about %d files are refused." % (USB_REMARK, USB_REMARK))
        print("  " + ", ".join("%d in %s" % (count, where or "the app's own folder") for where, count in folders) + ".")
        print("  Against the remark: Sensus Capture's package, made with the same tool, holds 9. Where the limit is, nobody wrote down.")
    if len(folders) > 1:
        print("ONE .vbf CANNOT HOLD IT: vbf_pack.py puts all files of a .vbf into one folder, and the package has %d." % len(folders))
        print("  --split writes one .vbf for each folder. All of them must arrive, in the order listed, each with letters of")
        print("  its own; until the last is in, the app has no screens.")
        print("  Unknown: whether the unit makes the folders, and whether it takes several files of one part number in a row.")
        print("  Not for Homebrew's Install from USB, which takes one .vbf as one app: use the zip there.")
    print("The one IHU 3.2 documented (SPAppstore, docs/car-install.md) refused this kind of container.")
    print("Never use version letters twice: the unit skips letters it has."
          + (" This run used %s to %s." % letters if letters and letters[0] != letters[1] else " This run used %s." % letters[0] if letters else ""))
    print("What could be done instead is in this tool's text: python3 tools/package.py --help")
    print(line)


# ----------------------------------------------------------------------------------------------------------------- CLI

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name, function, *positional):
        sub = commands.add_parser(name)
        for argument in positional:
            sub.add_argument(argument)
        sub.add_argument("--qml", default=QML, help="the source screens (default: qml/ of this project)")
        sub.set_defaults(function=function)
        return sub

    sub = add("folder", cmd_folder, "exe", "out")
    sub.add_argument("--conf", default=CONF, help="the app's settings (default: app.conf of this project)")
    sub.add_argument("--assets", default=ASSETS, help="the app's pictures (default: assets/ of this project)")
    add("check", cmd_check, "folder")
    add("zip", cmd_zip, "folder", "out")
    sub = add("repo", cmd_repo, "folder", "repo")
    sub.add_argument("--name", help="the repository's name on Homebrew's Repositories tab")
    sub = add("usb", cmd_usb, "folder", "letters", "out")
    sub.add_argument("--split", action="store_true", help="one .vbf for each folder of the package: a set nobody has tried")
    args = parser.parse_args(argv)
    try:
        return args.function(args)
    except (Stop, manifest.ManifestError) as e:
        print("%s: %s" % (args.command, e), file=sys.stderr)
        return 2
    except OSError as e:
        print("%s: %s: %s" % (args.command, e.filename or "", e.strerror), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
