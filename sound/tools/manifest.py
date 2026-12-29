#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Writes and checks ManifestFile.ini, the file from which the unit's app manager (QtArbiter) registers an app.

    python3 tools/manifest.py app.conf OUT            writes OUT/ManifestFile.ini (OUT may also be the file's own path)
    python3 tools/manifest.py --check FOLDER          reads FOLDER/ManifestFile.ini again and checks it and the files it names
    python3 tools/manifest.py app.conf --compare REFERENCE.ini     key by key against another manifest; exit 1 if they differ

Nothing here has run on a unit. The rules are the ones other people found and wrote down:

* SPAppstore's docs/the-unit.md (aaayd), "The manifest": UTF-16 with a byte-order mark and plain line feeds;
  AppStatus = "Debug"; IhuGenerations = "ALL"; a LegacyName; the long lists of [ApplicationName<LANG>] and
  [TTSName<LANG>] blocks spelled as the unit's own packages spell them, typos included (CHINESE_SIMPLIED, FLEMMISH);
  QtVersionRequirement = 511 and FormatVersion = 4; ViewProcessName, IconPath, IconPathOTA, IconPathMinimized and
  AppIcon must name files that are in the package; a small PackageID, 0x50 to 0xFF, that is never changed. That
  document says an earlier, "cleaner" layout gave a tile that would not open, so this writer adds nothing and drops
  nothing.
* The layout, key for key and line for line, is that of the Stopwatch package of AYastrebov's sensus-slint
  (apps/stopwatch-tile/build/pkg/ManifestFile.ini), read as data. For the Stopwatch's own app.conf this writer gives
  the same bytes as that file (tests/test_package.py compares them when the reference is at hand), so no difference
  is left to explain against that package. The program that wrote that file is under the GPL and was not used: this
  one was written from the file it produced.
* The meaning of the [Common] keys and the sizes of the icons are in docs/FORMAT.md of vbf-usb-pack (madboydwg), and
  the list of display languages is also in the OpenIHU SDK's ihu-manifest.py (X119, MIT).

Where the sources disagree, and what this writer does:

* Line ends. the-unit.md: plain line feeds, and every package in the two example repositories has them. FORMAT.md of
  vbf-usb-pack: CR LF (the Sensus Capture package has them). OpenIHU's ihu-manifest.py: CR CR LF, "as the factory
  packages do". Written here: line feeds, as the task and the Stopwatch package have it. Which of the three a unit
  insists on, if any, is not known to this project.
* AppStatus. OpenIHU's writer says "Release"; the-unit.md says Release "behaved differently" and every community
  package says "Debug". Written here: "Debug".
* AppIcon. Homebrew's own apps call the file tile_icon.png, the Stopwatch and Sensus Capture tile.png. Written here:
  tile.png, because the tile host this app takes from sensus-slint shows "tile.png" from beside the program on the
  closed tile, so one file serves both. `AppIcon = name.png` in app.conf changes it.
* Some community manifests also have ProjectName, and service programs (ServiceProcessName1). The Stopwatch has
  neither, this app has no service, so this writer has no key for them and refuses an app.conf that asks.

app.conf: PackageID, PartNumber, ApplicationName, ViewProcess, Version, VersionName, Author, Summary are needed;
Category (3), MemoryKB (10240), AudioPriority (1), IHU (none = every unit) and the icon names IconPath
(app_pane.png), IconPathOTA (icon.png), IconPathMinimized (mini.png), AppIcon (tile.png) have defaults. Author, Summary
and IHU do not go into the manifest, which has no place for them: tools/package.py writes them to store.json.

Python 3 standard library only."""
import os
import re
import sys

FILE_NAME = "ManifestFile.ini"
BOM = b"\xff\xfe"

# The languages the unit has names for, in the unit's order and spelling. The second list really differs from the
# first: SIMPLIED and FLEMMISH are how the unit's own packages spell the two (the-unit.md).
NAME_LANGS = (
    "ARABIC BULGARIAN CHINESE_SIMPLIFIED CHINESE_TRADITIONAL CHINESE_MANDARIN CZECH DANISH DUTCH ENG_AU ENG_UK ENG_US "
    "ESTONIAN FINNISH FLEMISH FRENCH_CA FRENCH_EU GERMAN GREEK HUNGARIAN ITALIAN JAPANESE KOREAN LATVIAN LITHUANIAN "
    "NORWEGIAN POLISH PORT_BR PORT_EU ROMANIAN RUSSIAN SLOVAK SLOVENE SPANISH_EU SPANISH_US SWEDISH THAI TURKISH"
).split()
TTS_LANGS = (
    "ARABIC CHINESE_SIMPLIED CHINESE_TRADITIONAL DANISH DUTCH ENG_AU ENG_UK ENG_US FINNISH FLEMMISH FRENCH_CA "
    "FRENCH_EU GERMAN ITALIAN JAPANESE KOREAN PORT_BR PORT_EU RUSSIAN SPANISH_EU SPANISH_US SWEDISH"
).split()

NEEDED = ("PackageID", "PartNumber", "ApplicationName", "ViewProcess", "Version", "VersionName", "Author", "Summary")
DEFAULTS = {
    "Category": "3", "MemoryKB": "10240", "AudioPriority": "1", "IHU": "",
    "IconPath": "app_pane.png", "IconPathOTA": "icon.png", "IconPathMinimized": "mini.png", "AppIcon": "tile.png",
}
IHU_KNOWN = ("3.0", "3.1", "3.2")
# What Homebrew's index cuts the texts to, in bytes (SPAppstore, docs/repositories.md). A longer one is refused here,
# so that nobody finds half a sentence on the screen.
LIMITS = {"ApplicationName": 63, "VersionName": 23, "Summary": 199, "Author": 47}
# The file-naming keys of the manifest: section, key.
FILE_KEYS = (("Common", "ViewProcessName"), ("Common", "IconPath"), ("Common", "IconPathOTA"),
             ("Common", "IconPathMinimized"), ("Framework", "AppIcon"))


class ManifestError(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------- app.conf

def read_conf(path):
    """app.conf as a dict of texts, defaults filled in, every value checked. Raises ManifestError."""
    conf = {}
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError as e:
        raise ManifestError("cannot read %s: %s" % (path, e.strerror))
    for number, line in enumerate(lines, 1):
        line = re.sub(r"(^|\s);.*$", "", line).strip()          # a comment begins at a ";" that starts a word
        if not line:
            continue
        if "=" not in line:
            raise ManifestError("%s line %d: expected Key = value" % (path, number))
        key, value = (part.strip() for part in line.split("=", 1))
        if key in conf:
            raise ManifestError("%s line %d: %s is there twice" % (path, number, key))
        if key not in NEEDED and key not in DEFAULTS:
            raise ManifestError("%s line %d: %s is not a setting this writer knows" % (path, number, key))
        conf[key] = value
    return check_conf(conf, path)


def check_conf(conf, where="app.conf"):
    conf = dict(conf)
    for key in NEEDED:
        if not conf.get(key):
            raise ManifestError("%s: %s is missing" % (where, key))
    for key, value in DEFAULTS.items():
        conf.setdefault(key, value)

    def bad(key, why):
        raise ManifestError("%s: %s = %s: %s" % (where, key, conf[key], why))

    try:
        package = int(conf["PackageID"], 16) if conf["PackageID"].lower().startswith("0x") else int(conf["PackageID"])
    except ValueError:
        bad("PackageID", "not a number")
    if not 0 < package <= 0xFFFFFFFF:
        bad("PackageID", "must be a 32-bit number above 0")
    conf["PackageID"] = "0x%08X" % package
    if not re.fullmatch(r"[0-9]{8}[A-Z]{2}", conf["PartNumber"]):
        bad("PartNumber", "must be 8 digits and 2 capital letters")
    for key, least, most in (("Category", 0, 3), ("AudioPriority", 0, 3), ("Version", 1, 0x7FFFFFFF), ("MemoryKB", 1, 0x7FFFFFFF)):
        if not re.fullmatch(r"[0-9]+", conf[key]) or not least <= int(conf[key]) <= most:
            bad(key, "must be a whole number from %d to %d" % (least, most))
        conf[key] = str(int(conf[key]))
    for key in ("ApplicationName", "VersionName", "Author", "Summary"):
        if re.search(r'["\x00-\x1f\x7f]', conf[key]):
            bad(key, 'no " and no control characters')
        if len(conf[key].encode("utf-8")) > LIMITS[key]:
            bad(key, "longer than %d bytes, where Homebrew cuts it" % LIMITS[key])
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.+_-]*", conf["VersionName"]):
        bad("VersionName", "letters, digits and . + _ - only: it becomes part of a file name")
    if not re.fullmatch(r"[0-9A-Za-z_-]+\.exe", conf["ViewProcess"]):
        bad("ViewProcess", "a plain file name that ends in .exe")
    for key in ("IconPath", "IconPathOTA", "IconPathMinimized", "AppIcon"):
        if not re.fullmatch(r"[0-9A-Za-z_-]+\.png", conf[key]):
            bad(key, "a plain file name that ends in .png")
    units = [u for u in re.split(r"[\s,]+", conf["IHU"]) if u]
    for unit in units:
        if unit not in IHU_KNOWN:
            bad("IHU", "known are " + ", ".join(IHU_KNOWN))
    conf["IHU"] = " ".join(sorted(set(units)))
    return conf


def small_id(conf):
    """the-unit.md: use a small ID, 0x50 to 0xFF; large ones "behaved differently in testing"."""
    return 0x50 <= int(conf["PackageID"], 16) <= 0xFF


# ----------------------------------------------------------------------------------------------- the manifest's text

def build(conf):
    """The manifest as a list of (section, [(key, value as written)]). Texts are in quotes, numbers are not."""
    def text(value):
        return '"%s"' % value

    name = text(conf["ApplicationName"])
    sections = [("Common", [
        ("FormatVersion", "4"),
        ("PackageID", conf["PackageID"]),
        ("PartNumber", text(conf["PartNumber"])),
        ("ApplicationName", name),
        ("LegacyName", name),
        ("QtVersionRequirement", "511"),
        ("ApplicationCategory", conf["Category"]),
        ("EnableMaximizedTile", "1"),
        ("AudioOutputPriority", conf["AudioPriority"]),
        ("ApplicationVersion", conf["Version"]),
        ("UseApplicationMemory", conf["MemoryKB"]),
        ("ViewProcessName", text(conf["ViewProcess"])),
        ("IconPath", text(conf["IconPath"])),
        ("IconPathOTA", text(conf["IconPathOTA"])),
        ("IconPathMinimized", text(conf["IconPathMinimized"])),
    ])]
    sections += [("ApplicationName" + lang, [("ApplicationName", name)]) for lang in NAME_LANGS]
    sections += [("TTSName" + lang, [("ApplicationNameTTS", name)]) for lang in TTS_LANGS]
    sections.append(("Framework", [
        ("BuildVersion", text("v" + conf["VersionName"])),
        ("IhuGenerations", text("ALL")),
        ("AppStatus", text("Debug")),
        ("AppIcon", text(conf["AppIcon"])),
        ("EnableAnalytics", "false"),
        ("ProjectApplicationName", name),
    ]))
    return sections


def render(sections):
    """The file's bytes: byte-order mark, UTF-16 little endian, line feeds, one empty line between sections."""
    blocks = ["[%s]\n" % name + "".join("%s = %s\n" % pair for pair in pairs) for name, pairs in sections]
    return BOM + "\n".join(blocks).encode("utf-16-le")


def parse(data):
    """The opposite of render: bytes to [(section, [(key, value)])]. Raises ManifestError on what render never writes
    in a way that would be lost, so that render(parse(x)) == x for every file this module wrote."""
    if data[:2] != BOM:
        raise ManifestError("no UTF-16 byte-order mark (FF FE) at the start")
    try:
        text = data[2:].decode("utf-16-le")
    except UnicodeDecodeError:
        raise ManifestError("not UTF-16")
    sections = []
    for number, line in enumerate(text.split("\n"), 1):
        line = line.rstrip("\r").strip()
        if not line or line.startswith(";"):
            continue
        head = re.fullmatch(r"\[([^\]]+)\]", line)
        if head:
            sections.append((head.group(1), []))
        elif "=" in line and sections:
            key, value = (part.strip() for part in line.split("=", 1))
            sections[-1][1].append((key, value))
        else:
            raise ManifestError("line %d is neither [Section] nor Key = value" % number)
    return sections


def as_dict(sections):
    return {(section, key): value for section, pairs in sections for key, value in pairs}


def unquote(value):
    return value[1:-1] if len(value) >= 2 and value[0] == value[-1] == '"' else value


def read(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError as e:
        raise ManifestError("cannot read %s: %s" % (path, e.strerror))


def named_files(sections):
    """{file name: [the keys that name it]} for the five keys that must name a file in the package."""
    values = as_dict(sections)
    out = {}
    for section, key in FILE_KEYS:
        if (section, key) in values:
            out.setdefault(unquote(values[(section, key)]), []).append(key)
    return out


# ------------------------------------------------------------------------------------------------------------ checks

def check_bytes(data):
    """Problems of a manifest's bytes against the rules at the top; an empty list if there are none."""
    try:
        sections = parse(data)
    except ManifestError as e:
        return [str(e)], []
    problems = []
    text = data[2:].decode("utf-16-le")
    if "\r" in text:
        problems.append("carriage returns in the line ends: the rule followed here is plain line feeds")
    if not text.endswith("\n"):
        problems.append("the last line has no line feed")
    names = [name for name, _ in sections]
    for name in sorted(set(n for n in names if names.count(n) > 1)):
        problems.append("section [%s] is there more than once" % name)
    for name, pairs in sections:
        keys = [key for key, _ in pairs]
        for key in sorted(set(k for k in keys if keys.count(k) > 1)):
            problems.append("[%s] %s is there more than once" % (name, key))
    values = as_dict(sections)

    def want(section, key, pattern, what):
        value = values.get((section, key))
        if value is None:
            problems.append("[%s] %s is missing" % (section, key))
        elif not re.fullmatch(pattern, value):
            problems.append("[%s] %s = %s: %s" % (section, key, value, what))
        return value

    want("Common", "FormatVersion", r"4", "must be 4")
    want("Common", "PackageID", r"0x[0-9A-F]{8}", "must be 0x and 8 hex digits")
    want("Common", "PartNumber", r'"[0-9]{8}[A-Z]{2}"', "must be 8 digits and 2 letters, in quotes")
    name = want("Common", "ApplicationName", r'"[^"]+"', "must be a text in quotes")
    want("Common", "LegacyName", r'"[^"]+"', "must be a text in quotes")
    want("Common", "QtVersionRequirement", r"511", "must be 511")
    want("Common", "ApplicationCategory", r"[0-3]", "must be 0 to 3")
    want("Common", "EnableMaximizedTile", r"[01]", "must be 0 or 1")
    want("Common", "AudioOutputPriority", r"[0-3]", "must be 0 to 3")
    want("Common", "ApplicationVersion", r"[1-9][0-9]*", "must be a whole number above 0")
    want("Common", "UseApplicationMemory", r"[1-9][0-9]*", "must be a number of KB")
    want("Common", "ViewProcessName", r'"[^"\\/]+\.exe"', "must be a file name that ends in .exe, in quotes")
    for key in ("IconPath", "IconPathOTA", "IconPathMinimized"):
        want("Common", key, r'"[^"\\/]+\.png"', "must be a file name that ends in .png, in quotes")
    want("Framework", "IhuGenerations", r'"ALL"', 'must be "ALL"')
    want("Framework", "AppStatus", r'"Debug"', 'must be "Debug"')
    want("Framework", "AppIcon", r'"[^"\\/]+\.png"', "must be a file name that ends in .png, in quotes")
    if name is not None and values.get(("Common", "LegacyName")) not in (None, name):
        problems.append("[Common] LegacyName differs from ApplicationName")
    for prefix, key, langs in (("ApplicationName", "ApplicationName", NAME_LANGS), ("TTSName", "ApplicationNameTTS", TTS_LANGS)):
        for lang in langs:
            if (prefix + lang, key) not in values:
                problems.append("[%s%s] %s is missing" % (prefix, lang, key))
        known = set(prefix + lang for lang in langs)
        for section in names:
            if section.startswith(prefix) and section not in known:
                problems.append("[%s] is not a language block the unit's packages have" % section)
    return problems, sections


def check_folder(folder):
    """Problems of FOLDER/ManifestFile.ini, and of the files it names not being in FOLDER. Returns (problems, sections)."""
    path = os.path.join(folder, FILE_NAME)
    if not os.path.isfile(path):
        return ["%s is not in %s" % (FILE_NAME, folder)], []
    try:
        problems, sections = check_bytes(read(path))
    except ManifestError as e:
        return [str(e)], []
    try:
        present = set(os.listdir(folder))
    except OSError as e:
        return problems + ["cannot list %s: %s" % (folder, e.strerror)], sections
    for name, keys in sorted(named_files(sections).items()):
        if name not in present or not os.path.isfile(os.path.join(folder, name)):
            other = [p for p in present if p.lower() == name.lower()]
            hint = " (there is %s: the spelling must be the same)" % other[0] if other else ""
            problems.append("%s, named by %s, is not in the folder%s" % (name, " and ".join(keys), hint))
    return problems, sections


def compare(ours, theirs):
    """Key by key: a list of lines, one for each difference between two parsed manifests. Order counts too."""
    out = []
    a, b = as_dict(ours), as_dict(theirs)
    for where in sorted(set(a) | set(b)):
        if a.get(where) != b.get(where):
            out.append("[%s] %s: here %s, there %s" % (where[0], where[1], a.get(where, "(not there)"), b.get(where, "(not there)")))
    if not out and ours != theirs:
        out.append("the same keys and values, in another order")
    return out


# --------------------------------------------------------------------------------------------------------------- CLI

def main(argv):
    args = argv[1:]
    try:
        if len(args) == 2 and args[0] == "--check":
            problems, sections = check_folder(args[1])
            for problem in problems:
                print("manifest: " + problem)
            if problems:
                return 1
            values = as_dict(sections)
            print("manifest: %s is in order: package %s, %s, version %s; the %d files it names are there"
                  % (os.path.join(args[1], FILE_NAME), values[("Common", "PackageID")],
                     values[("Common", "ApplicationName")], values[("Common", "ApplicationVersion")], len(named_files(sections))))
            return 0
        if len(args) == 3 and args[1] == "--compare":
            ours = render(build(read_conf(args[0])))
            theirs = read(args[2])
            lines = compare(parse(ours), parse(theirs))
            for line in lines:
                print("manifest: " + line)
            if ours == theirs:
                print("manifest: the same bytes as %s" % args[2])
                return 0
            if not lines:
                print("manifest: the same keys and values as %s, but not the same bytes (line ends, spaces or comments)" % args[2])
            return 1
        if len(args) == 2 and not args[0].startswith("-"):
            conf = read_conf(args[0])
            out = os.path.join(args[1], FILE_NAME) if os.path.isdir(args[1]) else args[1]
            with open(out, "wb") as f:
                f.write(render(build(conf)))
            if not small_id(conf):
                print("manifest: note: PackageID %s is outside 0x50 to 0xFF, the range the-unit.md recommends" % conf["PackageID"], file=sys.stderr)
            print("manifest: wrote %s (package %s, part %s, version %s)" % (out, conf["PackageID"], conf["PartNumber"], conf["Version"]))
            return 0
    except ManifestError as e:
        print("manifest: " + str(e), file=sys.stderr)
        return 2
    print(__doc__.split("\n\n")[0] + "\n\n" + __doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
