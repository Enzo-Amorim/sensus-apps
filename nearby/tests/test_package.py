#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Tries tools/manifest.py and tools/package.py on a PC: builds a package folder from a stand-in program in a
temporary folder and runs every subcommand on it.

    python3 tests/test_package.py          exit code 1 when a check fails

The stand-in is 1.5 kB with the header of a Windows CE program for Thumb and nothing that could run. None of this
says anything about a unit: it shows that the tools do what their text says, on a PC.

Two comparisons need the Stopwatch package of AYastrebov's sensus-slint, which is not part of this project. They
look for it in $SLINT (default: ../sensus-slint beside this project) and are skipped, with a line saying so, when it is not there."""
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(HERE, "tools")
sys.path.insert(0, TOOLS)
import manifest  # noqa: E402
import package  # noqa: E402

# a clone of AYastrebov/sensus-slint, for one comparison with the package of its Stopwatch: SLINT=/path, or beside this project
SLINT = os.environ.get("SLINT") or os.path.join(os.path.dirname(HERE), "sensus-slint")
STOPWATCH = os.path.join(SLINT, "apps", "stopwatch-tile")
VBF_PACK = os.path.join(HERE, "vendor", "vbf-usb-pack", "vbf_pack.py")


def stand_in(machine=0x01C2, subsystem=9, flags=0x0102):
    """The smallest file that has the header of a 32-bit Windows program with one section."""
    dos = bytearray(0x80)
    dos[:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x80)
    coff = struct.pack("<HHIIIHH", machine, 1, 0, 0, 0, 224, flags)
    opt = bytearray(224)
    struct.pack_into("<H", opt, 0, 0x10B)
    struct.pack_into("<I", opt, 16, 0x1000)                 # entry point
    struct.pack_into("<I", opt, 28, 0x10000)                # image base
    struct.pack_into("<HH", opt, 40, 7, 0)
    struct.pack_into("<HH", opt, 48, 7, 0)
    struct.pack_into("<H", opt, 68, subsystem)
    section = b".text\0\0\0" + struct.pack("<IIIIIIHHI", 0x200, 0x1000, 0x200, 0x400, 0, 0, 0, 0, 0x60000020)
    head = bytes(dos) + b"PE\0\0" + coff + bytes(opt) + section
    return head + bytes(0x400 - len(head)) + bytes(0x200)


def run(tool, *args):
    """(exit code, everything it printed)"""
    done = subprocess.run([sys.executable, os.path.join(TOOLS, tool)] + list(args), capture_output=True, text=True, cwd=HERE)
    return done.returncode, done.stdout + done.stderr


def files_of(folder):
    out = {}
    for root, _, names in os.walk(folder):
        for name in names:
            path = os.path.join(root, name)
            with open(path, "rb") as f:
                out[os.path.relpath(path, folder).replace(os.sep, "/")] = f.read()
    return out


class Package(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="nearby-package-")
        cls.exe = os.path.join(cls.tmp, "stand-in.exe")
        with open(cls.exe, "wb") as f:
            f.write(stand_in())
        cls.pkg = os.path.join(cls.tmp, "pkg")
        cls.conf = manifest.read_conf(os.path.join(HERE, "app.conf"))
        code, said = run("package.py", "folder", cls.exe, cls.pkg)
        assert code == 0, said
        cls.folder_said = said

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def copy(self, name):
        """a copy of the package folder to break"""
        target = os.path.join(self.tmp, name)
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(self.pkg, target)
        return target

    def check_fails(self, folder, *words):
        code, said = run("package.py", "check", folder)
        self.assertEqual(code, 1, said)
        for word in words:
            self.assertIn(word, said)
        return said

    # ------------------------------------------------------------------------------------------------------ app.conf

    def test_conf_is_what_was_asked(self):
        c = self.conf
        self.assertEqual((c["PackageID"], c["ApplicationName"], c["ViewProcess"], c["Category"], c["Version"], c["VersionName"]),
                         ("0x000000A7", "Nearby", "nearby.exe", "3", "2", "0.2.1-beta"))
        self.assertEqual((c["MemoryKB"], c["AudioPriority"], c["IHU"], c["PartNumber"]), ("16384", "1", "3.2", "99000167AA"))
        self.assertEqual(c["Summary"], "Beta. Ran in one car, where its distances were wrong; this version works them out anew and is not yet tried. Wikipedia articles about places around the car.")
        self.assertTrue(c["Author"])

    def test_conf_mistakes_are_refused(self):
        good = {k: self.conf[k] for k in manifest.NEEDED}
        manifest.check_conf(good)
        for key, value in (("PartNumber", "99000167A"), ("PackageID", "zero"), ("Category", "4"), ("Version", "0"),
                           ("ViewProcess", "sub/nearby.exe"), ("ApplicationName", 'Near"by'), ("Summary", "x" * 200),
                           ("VersionName", "0.2 beta"), ("IHU", "4.0"), ("AppIcon", "tile.jpg")):
            with self.assertRaises(manifest.ManifestError, msg="%s = %s" % (key, value)):
                manifest.check_conf(dict(good, **{key: value}))
        path = os.path.join(self.tmp, "typo.conf")
        with open(path, "w") as f:
            f.write("PackageID = 0xA7\nServiceProcess1 = svc.exe\n")
        with self.assertRaises(manifest.ManifestError):
            manifest.read_conf(path)

    # ------------------------------------------------------------------------------------------------------ manifest

    def test_manifest_round_trips(self):
        data = manifest.read(os.path.join(self.pkg, "ManifestFile.ini"))
        sections = manifest.parse(data)
        self.assertEqual(manifest.render(sections), data)                      # bytes -> keys -> the same bytes
        self.assertEqual(sections, manifest.build(self.conf))                  # and they are what app.conf says
        self.assertEqual(manifest.render(manifest.build(self.conf)), data)
        self.assertEqual(data[:2], b"\xff\xfe")
        text = data[2:].decode("utf-16-le")
        self.assertNotIn("\r", text)
        self.assertTrue(text.endswith("\n"))
        v = manifest.as_dict(sections)
        want = {("Common", "FormatVersion"): "4", ("Common", "PackageID"): "0x000000A7", ("Common", "PartNumber"): '"99000167AA"',
                ("Common", "ApplicationName"): '"Nearby"', ("Common", "LegacyName"): '"Nearby"', ("Common", "QtVersionRequirement"): "511",
                ("Common", "ApplicationCategory"): "3", ("Common", "AudioOutputPriority"): "1", ("Common", "ApplicationVersion"): "2",
                ("Common", "UseApplicationMemory"): "16384", ("Common", "ViewProcessName"): '"nearby.exe"',
                ("Common", "IconPath"): '"app_pane.png"', ("Common", "IconPathOTA"): '"icon.png"', ("Common", "IconPathMinimized"): '"mini.png"',
                ("Framework", "AppStatus"): '"Debug"', ("Framework", "IhuGenerations"): '"ALL"', ("Framework", "AppIcon"): '"tile.png"',
                ("Framework", "BuildVersion"): '"v0.2.1-beta"', ("ApplicationNamePORT_BR", "ApplicationName"): '"Nearby"',
                ("TTSNameCHINESE_SIMPLIED", "ApplicationNameTTS"): '"Nearby"', ("TTSNameFLEMMISH", "ApplicationNameTTS"): '"Nearby"',
                ("ApplicationNameCHINESE_SIMPLIFIED", "ApplicationName"): '"Nearby"', ("ApplicationNameFLEMISH", "ApplicationName"): '"Nearby"'}
        for where, value in want.items():
            self.assertEqual(v.get(where), value, where)
        self.assertEqual(len(sections), 1 + 37 + 22 + 1)
        self.assertFalse(any("Service" in key for _, key in v))               # no service process
        code, said = run("manifest.py", "--check", self.pkg)
        self.assertEqual(code, 0, said)

    def test_manifest_is_the_stopwatchs_for_the_stopwatchs_settings(self):
        reference = os.path.join(STOPWATCH, "build", "pkg", "ManifestFile.ini")
        if not os.path.isfile(reference):
            self.skipTest("the Stopwatch package is not at %s" % STOPWATCH)
        conf = manifest.read_conf(os.path.join(STOPWATCH, "app.conf"))
        ours, theirs = manifest.render(manifest.build(conf)), manifest.read(reference)
        self.assertEqual(manifest.compare(manifest.parse(ours), manifest.parse(theirs)), [])
        self.assertEqual(ours, theirs)                                         # not only key by key: byte by byte
        with open(os.path.join(STOPWATCH, "build", "pkg", "store.json"), "rb") as f:
            self.assertEqual(package.store_json(conf), f.read())
        code, said = run("manifest.py", os.path.join(STOPWATCH, "app.conf"), "--compare", reference)
        self.assertEqual(code, 0, said)
        code, said = run("manifest.py", os.path.join(HERE, "app.conf"), "--compare", reference)
        self.assertEqual(code, 1, said)
        self.assertIn("[Common] PackageID: here 0x000000A7, there 0x000000B6", said)

    def test_manifest_check_finds_what_is_wrong(self):
        broken = self.copy("m-icon")
        os.remove(os.path.join(broken, "mini.png"))
        code, said = run("manifest.py", "--check", broken)
        self.assertEqual(code, 1, said)
        self.assertIn("mini.png, named by IconPathMinimized, is not in the folder", said)

        broken = self.copy("m-exe")
        os.rename(os.path.join(broken, "nearby.exe"), os.path.join(broken, "Nearby.exe"))
        code, said = run("manifest.py", "--check", broken)
        self.assertEqual(code, 1, said)
        self.assertIn("nearby.exe, named by ViewProcessName", said)

        good = manifest.read(os.path.join(self.pkg, "ManifestFile.ini"))
        text = good[2:].decode("utf-16-le")
        for what, bad in (("release", text.replace('AppStatus = "Debug"', 'AppStatus = "Release"')),
                          ("cr lf", text.replace("\n", "\r\n")),
                          ("no legacy name", text.replace('LegacyName = "Nearby"\n', "")),
                          ("tts spelled right", text.replace("[TTSNameFLEMMISH]", "[TTSNameFLEMISH]")),
                          ("a language less", text.replace('[ApplicationNameTHAI]\nApplicationName = "Nearby"\n\n', "")),
                          ("generations", text.replace('IhuGenerations = "ALL"\n', "")),
                          ("qt", text.replace("QtVersionRequirement = 511", "QtVersionRequirement = 550"))):
            problems, _ = manifest.check_bytes(b"\xff\xfe" + bad.encode("utf-16-le"))
            self.assertTrue(problems, what)
        self.assertTrue(manifest.check_bytes(text.encode("utf-8"))[0])         # UTF-8 is refused
        self.assertEqual(manifest.check_bytes(good)[0], [])

    # -------------------------------------------------------------------------------------------------------- folder

    def test_folder_holds_what_it_should(self):
        have = files_of(self.pkg)
        screens, _ = package.source_files(os.path.join(HERE, "qml"))
        self.assertIn("main.qml", screens)
        want = set(["nearby.exe", "ManifestFile.ini", "app_pane.png", "icon.png", "mini.png", "tile.png", "LICENSE",
                    "THIRD-PARTY.md", "store.json"]) | set("qml/" + name for name in screens)
        self.assertEqual(set(have), want)
        self.assertEqual(have["nearby.exe"], stand_in())
        for name in screens:
            with open(os.path.join(HERE, "qml", name), "rb") as f:
                self.assertEqual(have["qml/" + name], f.read(), name)
        for name, asset in (("app_pane.png", "app_pane.png"), ("icon.png", "icon.png"), ("mini.png", "mini.png"), ("tile.png", "tile_icon.png")):
            with open(os.path.join(HERE, "assets", asset), "rb") as f:
                self.assertEqual(have[name], f.read(), name)
        for name in ("LICENSE", "THIRD-PARTY.md"):
            with open(os.path.join(HERE, name), "rb") as f:
                self.assertEqual(have[name], f.read())
        self.assertEqual(json.loads(have["store.json"]),
                         {"version": "0.2.1-beta", "summary": self.conf["Summary"], "author": self.conf["Author"], "ihu": ["3.2"]})

    def test_folder_needs_the_program(self):
        code, said = run("package.py", "folder", os.path.join(self.tmp, "no-such", "nearby.exe"), os.path.join(self.tmp, "never"))
        self.assertEqual(code, 2, said)
        self.assertIn("is not there", said)
        self.assertIn("has to be built first", said)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "never")))

    def test_folder_leaves_other_folders_alone(self):
        other = os.path.join(self.tmp, "mine")
        os.makedirs(other)
        with open(os.path.join(other, "notes.txt"), "w") as f:
            f.write("keep")
        code, said = run("package.py", "folder", self.exe, other)
        self.assertEqual(code, 2, said)
        self.assertTrue(os.path.isfile(os.path.join(other, "notes.txt")))
        again = self.copy("again")                                             # an old package folder is replaced, leftovers gone
        with open(os.path.join(again, "qml", "Old.qml"), "w") as f:
            f.write("import QtQuick 2.0\nItem {}\n")
        code, said = run("package.py", "folder", self.exe, again)
        self.assertEqual(code, 0, said)
        self.assertEqual(files_of(again), files_of(self.pkg))

    # --------------------------------------------------------------------------------------------------------- check

    def test_check_passes(self):
        code, said = run("package.py", "check", self.pkg)
        self.assertEqual(code, 0, said)
        self.assertIn("is in order", said)
        self.assertIn("Not tried on a unit", said)
        self.assertIn("PE for Thumb, subsystem 9", said)

    def test_check_fails_without_a_qml_file(self):
        for name in ("main.qml", "Tap.qml", "Wiki.js"):
            broken = self.copy("q-" + name)
            os.remove(os.path.join(broken, "qml", name))
            self.check_fails(broken, "qml/%s is missing" % name)

    def test_check_fails_without_an_icon(self):
        for name in ("app_pane.png", "icon.png", "mini.png", "tile.png"):
            broken = self.copy("i-" + name)
            os.remove(os.path.join(broken, name))
            self.check_fails(broken, name)
        broken = self.copy("i-qml")
        os.remove(os.path.join(broken, "qml", "icons", "pin.png"))
        self.check_fails(broken, "qml/icons/pin.png is missing")

    def test_check_reads_the_icons_sizes(self):
        broken = self.copy("size")
        shutil.copyfile(os.path.join(broken, "icon.png"), os.path.join(broken, "mini.png"))
        self.check_fails(broken, "mini.png (IconPathMinimized) is 84 x 84, the unit expects 80 x 80")
        broken = self.copy("size2")
        shutil.copyfile(os.path.join(broken, "icon.png"), os.path.join(broken, "tile.png"))
        self.check_fails(broken, "tile.png (AppIcon) is 84 x 84, the unit expects 176 x 176")
        broken = self.copy("notpng")
        with open(os.path.join(broken, "icon.png"), "wb") as f:
            f.write(b"GIF89a" + bytes(100))
        self.check_fails(broken, "icon.png (IconPathOTA) is not a PNG")
        self.assertEqual(package.png_size(files_of(self.pkg)["app_pane.png"]), (84, 84))

    def test_check_reads_the_program(self):
        for what, data, word in (("text", b"#!/bin/sh\necho no\n" * 40, "does not begin with MZ"),
                                 ("x86", stand_in(machine=0x014C), "machine 0x014C (x86)"),
                                 ("armnt", stand_in(machine=0x01C4), "ihu-cefix.py"),
                                 ("arm64", stand_in(machine=0xAA64), "machine 0xAA64"),
                                 ("desktop", stand_in(subsystem=2), "subsystem 2 (Windows GUI): not 9"),
                                 ("console", stand_in(subsystem=3), "subsystem 3"),
                                 ("dll", stand_in(flags=0x2102), "it is a DLL"),
                                 ("cut", stand_in()[:0x500], "cut short"),
                                 ("empty", b"", "is empty")):
            broken = self.copy("pe-" + what)
            with open(os.path.join(broken, "nearby.exe"), "wb") as f:
                f.write(data)
            self.check_fails(broken, word)
        self.assertEqual(package.pe_check(stand_in(machine=0x01C0))[0], [])    # plain ARM is fine too
        real = os.path.join(STOPWATCH, "build", "pkg", "stopwatch.exe")        # a program a working build made
        if os.path.isfile(real):
            with open(real, "rb") as f:
                problems, notes, facts = package.pe_check(f.read())
            self.assertEqual((problems, notes, facts["machine"], facts["subsystem"]), ([], [], 0x01C2, 9))

    def test_check_finds_the_rest(self):
        broken = self.copy("changed")
        with open(os.path.join(broken, "qml", "Words.qml"), "a") as f:
            f.write("// changed\n")
        self.check_fails(broken, "qml/Words.qml is not the same as")
        broken = self.copy("leftover")
        with open(os.path.join(broken, "qml", "Old.qml"), "w") as f:
            f.write("import QtQuick 2.0\nItem {}\n")
        self.check_fails(broken, "qml/Old.qml is not in")
        broken = self.copy("extra")
        with open(os.path.join(broken, "notes.txt"), "w") as f:
            f.write("x")
        self.check_fails(broken, "notes.txt is not a file this packager puts into a package")
        broken = self.copy("big")
        with open(os.path.join(broken, "LICENSE"), "ab") as f:
            f.write(b" " * package.MAX_OTHER)
        self.check_fails(broken, "LICENSE has", "more than the")
        broken = self.copy("store")
        with open(os.path.join(broken, "store.json"), "w") as f:
            json.dump({"version": "9.9.9", "summary": "s", "author": "a"}, f)
        self.check_fails(broken, "store.json says version 9.9.9")
        broken = self.copy("nolicence")
        os.remove(os.path.join(broken, "THIRD-PARTY.md"))
        self.check_fails(broken, "THIRD-PARTY.md is missing")
        broken = self.copy("nomanifest")
        os.remove(os.path.join(broken, "ManifestFile.ini"))
        self.check_fails(broken, "ManifestFile.ini is not in")
        # a screen that names a file that is not there, in a set of screens of its own
        screens = os.path.join(self.tmp, "screens")
        shutil.copytree(os.path.join(self.pkg, "qml"), screens)
        with open(os.path.join(screens, "main.qml"), encoding="utf-8") as f:
            text = f.read().rstrip()
        self.assertTrue(text.endswith("}"))
        with open(os.path.join(screens, "main.qml"), "w", encoding="utf-8") as f:
            f.write(text[:-1] + '    Loader { source: "Gone.qml" }   // not "Comment.qml" /* nor "Other.qml" */\n}\n')
        broken = self.copy("reference")
        shutil.copyfile(os.path.join(screens, "main.qml"), os.path.join(broken, "qml", "main.qml"))
        code, said = run("package.py", "check", broken, "--qml", screens)
        self.assertEqual(code, 1, said)
        self.assertIn('qml/main.qml refers to "Gone.qml", which is not in the package', said)
        self.assertNotIn("Comment.qml", said)
        self.assertNotIn("Other.qml", said)
        self.assertEqual(package.quoted('a: "x.png" // "y.png"\nb: \'z.js\' /* "w.qml" */ + "http://h/p.png" + "q\\"r.png"'),
                         ["x.png", "z.js", "http://h/p.png", 'q\\"r.png'])
        code, said = run("package.py", "check", self.pkg, "--qml", os.path.join(self.tmp, "no-screens"))
        self.assertEqual(code, 1, said)                                        # nothing to compare with is not a pass

    # ----------------------------------------------------------------------------------------------------------- zip

    def test_zip_is_the_folder_and_the_same_twice(self):
        a, b = os.path.join(self.tmp, "a.zip"), os.path.join(self.tmp, "b.zip")
        code, said = run("package.py", "zip", self.pkg, a)
        self.assertEqual(code, 0, said)
        os.utime(os.path.join(self.pkg, "icon.png"), (1, 1))                   # the files' own dates must not matter
        again = self.copy("zip-again")
        code, said = run("package.py", "zip", again, b)
        self.assertEqual(code, 0, said)
        with open(a, "rb") as f:
            first = f.read()
        with open(b, "rb") as f:
            self.assertEqual(first, f.read())
        self.assertIn(hashlib.sha256(first).hexdigest(), said)
        with zipfile.ZipFile(io.BytesIO(first)) as z:
            names = z.namelist()
            self.assertEqual(names, sorted(names))
            self.assertIn("ManifestFile.ini", names)                           # at the top, not in a folder
            self.assertEqual({n: z.read(n) for n in names}, files_of(self.pkg))
            for info in z.infolist():
                self.assertEqual(info.date_time, (2026, 1, 1, 0, 0, 0))
                self.assertIn(info.compress_type, (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED))
                self.assertEqual(info.flag_bits & 1, 0)
                self.assertFalse(info.filename.endswith("/"))

    def test_zip_refuses_a_broken_folder(self):
        broken = self.copy("zip-broken")
        os.remove(os.path.join(broken, "qml", "App.qml"))
        out = os.path.join(self.tmp, "broken.zip")
        code, said = run("package.py", "zip", broken, out)
        self.assertEqual(code, 2, said)
        self.assertFalse(os.path.exists(out))

    # ---------------------------------------------------------------------------------------------------------- repo

    def other_version(self, name, version, version_name):
        conf = os.path.join(self.tmp, name + ".conf")
        with open(os.path.join(HERE, "app.conf"), encoding="utf-8") as f:
            text = f.read()
        text = text.replace("Version         = 2 ", "Version         = %d " % version).replace("0.2.1-beta", version_name)
        with open(conf, "w", encoding="utf-8") as f:
            f.write(text)
        folder = os.path.join(self.tmp, name)
        code, said = run("package.py", "folder", self.exe, folder, "--conf", conf)
        self.assertEqual(code, 0, said)
        return folder

    def test_repo(self):
        repo = os.path.join(self.tmp, "repo")
        index_path = os.path.join(repo, "spappstore.json")
        code, said = run("package.py", "repo", self.pkg, repo, "--name", "Test apps")
        self.assertEqual(code, 0, said)
        with open(index_path, "rb") as f:
            first = f.read()
        index = json.loads(first)
        self.assertEqual((index["format"], index["name"], len(index["apps"])), (1, "Test apps", 1))
        app = index["apps"][0]
        self.assertEqual(list(app), ["id", "name", "version", "versionCode", "summary", "author", "url", "size", "sha256", "ihu"])
        self.assertEqual((app["id"], app["name"], app["version"], app["versionCode"], app["ihu"]),
                         ("0x000000A7", "Nearby", "0.2.1-beta", 2, ["3.2"]))
        self.assertEqual(app["url"], "packages/0x000000A7-0.2.1-beta.zip")
        with open(os.path.join(repo, app["url"]), "rb") as f:
            data = f.read()
        self.assertEqual((app["size"], app["sha256"]), (len(data), hashlib.sha256(data).hexdigest()))
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual({n: z.read(n) for n in z.namelist()}, files_of(self.pkg))
        self.assertTrue(first.endswith(b"]\n}\n"))
        self.assertNotIn(b"\r", first)

        code, said = run("package.py", "repo", self.pkg, repo)                 # again: nothing changes
        self.assertEqual(code, 0, said)
        with open(index_path, "rb") as f:
            self.assertEqual(f.read(), first)

        # somebody else's app in the same index stays as it is
        index["apps"].append({"id": "0x000000B6", "name": "Stopwatch", "version": "0.1.4-beta", "versionCode": 5, "summary": "s",
                              "author": "a", "url": "packages/0x000000B6-0.1.4-beta.zip", "size": 1, "sha256": "0" * 64, "extra": True})
        with open(index_path, "w") as f:
            json.dump(index, f)

        newer = self.other_version("v2", 3, "0.2.2-beta")
        code, said = run("package.py", "repo", newer, repo)
        self.assertEqual(code, 0, said)
        self.assertIn("is now among the older versions", said)
        with open(index_path) as f:
            index = json.load(f)
        self.assertEqual([a["name"] for a in index["apps"]], ["Nearby", "Stopwatch"])
        self.assertEqual(index["apps"][1]["extra"], True)
        app2 = index["apps"][0]
        self.assertEqual((app2["version"], app2["versionCode"], app2["url"]), ("0.2.2-beta", 3, "packages/0x000000A7-0.2.2-beta.zip"))
        self.assertEqual(app2["versions"], [{"version": "0.2.1-beta", "versionCode": 2, "url": app["url"], "size": app["size"],
                                             "sha256": app["sha256"], "ihu": ["3.2"]}])
        self.assertTrue(os.path.isfile(os.path.join(repo, app["url"])))        # the older package is still there
        self.assertTrue(os.path.isfile(os.path.join(repo, app2["url"])))

        with open(index_path, "rb") as f:
            before = f.read()
        code, said = run("package.py", "repo", self.pkg, repo)                 # back to number 1: refused
        self.assertEqual(code, 2, said)
        self.assertIn("lower number", said)
        with open(index_path, "rb") as f:
            self.assertEqual(f.read(), before)

        taken = os.path.join(self.tmp, "taken")                                # the ID belongs to another app there
        os.makedirs(taken)
        with open(os.path.join(taken, "spappstore.json"), "w") as f:
            json.dump({"format": 1, "name": "x", "apps": [{"id": 167, "name": "Radio", "versionCode": 1}]}, f)
        code, said = run("package.py", "repo", self.pkg, taken)
        self.assertEqual(code, 2, said)
        self.assertIn("another app, Radio", said)
        self.assertFalse(os.path.exists(os.path.join(taken, "packages")))

    # ----------------------------------------------------------------------------------------------------------- usb

    def inspect(self, path):
        done = subprocess.run([sys.executable, VBF_PACK, "inspect", path], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return json.loads(done.stdout)

    def test_vbf_pack_is_the_authors_file(self):
        with open(VBF_PACK, "rb") as f:
            self.assertEqual(hashlib.sha256(f.read()).hexdigest(), package.VBF_PACK_SHA256)
        self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(VBF_PACK), "LICENSE")))
        done = subprocess.run([sys.executable, VBF_PACK, "selftest"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_usb_says_that_one_file_cannot_hold_the_app(self):
        out = os.path.join(self.tmp, "one.vbf")
        code, said = run("package.py", "usb", self.pkg, "AA", out)
        self.assertEqual(code, 2, said)
        self.assertIn("MORE THAN 8 FILES", said)
        self.assertIn("ONE .vbf CANNOT HOLD IT", said)
        self.assertIn("NOT TRIED ON ANY UNIT", said)
        self.assertEqual([n for n in os.listdir(self.tmp) if n.endswith(".vbf")], [])

    def test_usb_split_passes_inspect(self):
        out = os.path.join(self.tmp, "usb", "nearby.vbf")
        os.makedirs(os.path.dirname(out))
        code, said = run("package.py", "usb", self.pkg, "AY", out, "--split")
        self.assertEqual(code, 0, said)
        for word in ("NOT TRIED ON ANY UNIT", "MORE THAN 8 FILES", "refused this kind of container", "AY to BA"):
            self.assertIn(word, said)
        self.assertEqual(sorted(os.listdir(os.path.dirname(out))), ["nearby.qml-icons.vbf", "nearby.qml.vbf", "nearby.vbf"])
        have = files_of(self.pkg)
        got = {}
        for name, letters, folder in (("nearby.vbf", "AY", ""), ("nearby.qml.vbf", "AZ", "qml/"), ("nearby.qml-icons.vbf", "BA", "qml/icons/")):
            path = os.path.join(os.path.dirname(out), name)
            info = self.inspect(path)                                          # the vendored tool's own verdict
            self.assertEqual((info["part_number"], info["version"], info["part_type"], info["ecu_address"]),
                             ("32218469", letters, "DATA", "0x1201"))
            with open(path, "rb") as f:
                raw = f.read()
            for entry in info["files"]:
                self.assertEqual(entry["resolved_dir"], "\\HDD3\\Qt\\0x000000A7\\app" + ("\\" + folder.strip("/").replace("/", "\\") if folder else ""))
                self.assertTrue(entry["dest"].startswith("HDD4\\z\\..\\..\\HDD3\\Qt\\0x000000A7\\app\\"))
                got[folder + entry["name"]] = raw[entry["offset"]:entry["offset"] + entry["bytes"]]
            if folder == "":
                self.assertEqual([e["name"] for e in info["files"]][:2], ["ManifestFile.ini", "nearby.exe"])
        del have["store.json"]                                                 # for repository tools, not for the unit
        self.assertEqual(got, have)                                            # every other file, byte for byte
        self.assertGreater(len(got), 8)
        self.assertIn("%d FILES IN 3 FOLDERS" % len(got), said)

    def test_usb_refuses(self):
        out = os.path.join(self.tmp, "refused.vbf")
        for letters in ("aa", "A", "AAA", "A1"):
            code, said = run("package.py", "usb", self.pkg, letters, out, "--split")
            self.assertEqual(code, 2, said)
        code, said = run("package.py", "usb", self.pkg, "ZY", out, "--split")   # ZY, ZZ, and then?
        self.assertEqual(code, 2, said)
        self.assertIn("no version letters after ZZ", said)
        code, said = run("package.py", "usb", self.pkg, "AA", os.path.join(self.tmp, "refused.bin"), "--split")
        self.assertEqual(code, 2, said)
        broken = self.copy("usb-broken")
        os.remove(os.path.join(broken, "icon.png"))
        code, said = run("package.py", "usb", broken, "AA", out, "--split")
        self.assertEqual(code, 2, said)
        self.assertEqual([n for n in os.listdir(self.tmp) if n.startswith("refused")], [])
        self.assertEqual(package.next_letters("AA"), "AB")
        self.assertEqual(package.next_letters("AZ"), "BA")
        pinned = package.VBF_PACK_SHA256                                       # a changed vbf_pack.py is not run
        package.VBF_PACK_SHA256 = "0" * 64
        try:
            with open(os.devnull, "w") as quiet:
                old, sys.stderr = sys.stderr, quiet
                try:
                    self.assertEqual(package.main(["usb", self.pkg, "AA", out, "--split"]), 2)
                finally:
                    sys.stderr = old
        finally:
            package.VBF_PACK_SHA256 = pinned
        self.assertFalse(os.path.exists(out))

    def test_usb_fails_when_inspect_finds_something(self):
        """vbf_pack.py's inspect is played here: once it refuses the file, once it reports another checksum, once
        another folder. Each time the command must fail and leave no .vbf behind."""
        real = package.run_vbf_pack
        folder = os.path.join(self.tmp, "inspect")
        os.makedirs(folder)
        out = os.path.join(folder, "nearby.vbf")

        def refuses(done):
            done.returncode, done.stderr = 2, "error: block 1 CRC16 mismatch"

        def other_checksum(done):
            info = json.loads(done.stdout)
            info["files"][1]["crc32"] ^= 1
            done.stdout = json.dumps(info)

        def other_folder(done):
            info = json.loads(done.stdout)
            info["files"][0]["resolved_dir"] = "\\HDD3\\Qt\\0x000000C1\\app"
            done.stdout = json.dumps(info)

        def a_file_less(done):
            info = json.loads(done.stdout)
            del info["files"][-1]
            done.stdout = json.dumps(info)

        for spoil, word in ((refuses, "inspect refuses"), (other_checksum, "is not the"), (other_folder, "would go to"), (a_file_less, "the files are")):
            def played(arguments, spoil=spoil):
                done = real(arguments)
                if arguments[0] == "inspect":
                    spoil(done)
                return done
            package.run_vbf_pack = played
            said = io.StringIO()
            old_out, old_err, sys.stdout, sys.stderr = sys.stdout, sys.stderr, said, said
            try:
                code = package.main(["usb", self.pkg, "AA", out, "--split"])
            finally:
                package.run_vbf_pack = real
                sys.stdout, sys.stderr = old_out, old_err
            self.assertEqual(code, 2, said.getvalue())
            self.assertIn(word, said.getvalue())
            self.assertEqual(os.listdir(folder), [], word)

    def test_usb_one_folder_is_one_file(self):
        facts = {"values": manifest.as_dict(manifest.build(self.conf)), "program": "nearby.exe",
                 "names": ["LICENSE", "ManifestFile.ini", "app_pane.png", "icon.png", "mini.png", "nearby.exe", "store.json", "tile.png"]}
        self.assertEqual(package.usb_plan(self.pkg, facts),
                         [("", ["ManifestFile.ini", "nearby.exe", "app_pane.png", "icon.png", "mini.png", "tile.png", "LICENSE"])])

    # ------------------------------------------------------------------------------------------------------ licences

    def test_licences(self):
        with open(os.path.join(HERE, "LICENSE"), encoding="utf-8") as f:
            own = f.read()
        self.assertTrue(own.startswith("MIT License\n\nCopyright (c) 2026 Enzo and contributors\n"))
        with open(os.path.join(HERE, "THIRD-PARTY.md"), encoding="utf-8") as f:
            third = f.read()
        for line in ("Copyright (c) 2026 X119 and OpenIHU contributors", "Copyright (c) 2026 AYastrebov",
                     "Copyright (c) 2016 Thomas Pornin <pornin@bolet.org>", "Copyright (c) 2026 madboydwg",
                     "CC BY-SA 4.0", "aaayd", "sls13n", "brssl ta", "Mozilla", "PolyForm"):
            self.assertIn(line, third)
        found = 0
        for part, name in (("openihu-sdk", "LICENSE"), ("sensus-slint", "LICENSE"), ("bearssl", "LICENSE.txt"), ("vbf-usb-pack", "LICENSE")):
            path = os.path.join(HERE, "vendor", part, name)
            if os.path.isfile(path):                                           # the text in the package is the vendored one, word for word
                with open(path, encoding="utf-8") as f:
                    self.assertIn(f.read().strip("\n"), third, path)
                found += 1
        self.assertGreaterEqual(found, 1)                                      # vbf-usb-pack at least is this tool's own to bring

    def test_nothing_claims_a_unit(self):
        said = self.folder_said + run("package.py", "check", self.pkg)[1] + run("package.py", "--help")[1] + run("manifest.py")[1]
        for name in ("manifest.py", "package.py"):
            with open(os.path.join(TOOLS, name), encoding="utf-8") as f:
                said += f.read()
        for claim in ("tested in a car", "tested on a unit", "works in a car", "works on a unit", "works on the unit", "car-tested", "verified on a unit"):
            self.assertNotIn(claim, said.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
