#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""tools/package.py on the program that was built: the folder, its check, the zip, the repository, the file for the
stick and dist/. Everything here is about files on a PC; that a unit or Homebrew takes them is for a car to say.

    python3 tests/test_package.py        needs: make unit, and for the file for the stick a clone of aaayd/SPAppstore
                                         (SPAPPSTORE=PATH, or ../SPAppstore, or ../refs/aaayd_SPAppstore)"""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import manifest  # noqa: E402
import package  # noqa: E402

EXE = os.path.join(HERE, "build", "unit", "logstousb.exe")
failed, count = [], 0


def check(what, ok, more=""):
    global count
    count += 1
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)[:500]))
    if not ok:
        failed.append(what)


def run(*argv):
    """a command of the tool -> (its exit code, what it printed)"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = package.main(list(argv))
    return code, out.getvalue()


def sha(path): return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    if not os.path.isfile(EXE):
        sys.exit("there is no %s: make unit" % EXE)
    work = tempfile.mkdtemp(prefix="logs-package-")
    folder = os.path.join(work, "logstousb")
    conf = manifest.read_conf(package.CONF)

    # ---- the folder and its check
    code, said = run("folder", EXE, folder)
    names = sorted(os.path.relpath(os.path.join(b, n), folder).replace(os.sep, "/") for b, _, ns in os.walk(folder) for n in ns)
    check("the folder is written", code == 0 and names == ["LICENSE", "ManifestFile.ini", "THIRD-PARTY.md", "app_pane.png", "icon.png", "logstousb.exe", "mini.png",
                                                            "qml/App.qml", "qml/Drawing.qml", "qml/Look.js", "qml/Tap.qml", "qml/Words.qml", "qml/main.qml", "store.json", "tile.png"], (code, names, said))
    check("the program in it is the one that was built", sha(os.path.join(folder, "logstousb.exe")) == sha(EXE))
    code, said = run("check", folder)
    check("the folder passes its check", code == 0 and "is in order: package 0x000000A8 \"Logs to USB\", version 2 (0.2.0-beta), 15 files" in said and "PE for Thumb, subsystem 9" in said, said)
    text = open(os.path.join(folder, "ManifestFile.ini"), "rb").read().decode("utf-16")
    check("the manifest names the app and no service", 'PackageID = 0x000000A8' in re.sub(r" +", " ", text) and '"logstousb.exe"' in text and "ServiceProcessName" not in text, text[:300])
    for what, damage in (("a folder without main.qml", lambda d: os.remove(os.path.join(d, "qml", "main.qml"))),
                         ("a program that is no program", lambda d: open(os.path.join(d, "logstousb.exe"), "wb").write(b"not a PE" * 100)),
                         ("a program for a PC", lambda d: open(os.path.join(d, "logstousb.exe"), "r+b").write(b"MZ" + bytes(58) + struct.pack("<I", 64) + b"PE\0\0" + struct.pack("<H", 0x8664))),
                         ("a folder without its manifest", lambda d: os.remove(os.path.join(d, "ManifestFile.ini"))),
                         ("a screen that is not the source's", lambda d: open(os.path.join(d, "qml", "App.qml"), "a").write("\n// changed\n")),
                         ("a file that does not belong", lambda d: open(os.path.join(d, "extra.dll"), "wb").write(b"x")),
                         ("an empty picture", lambda d: open(os.path.join(d, "icon.png"), "wb").close())):
        bad = os.path.join(work, "bad")
        shutil.rmtree(bad, ignore_errors=True)
        shutil.copytree(folder, bad)
        damage(bad)
        code, said = run("check", bad)
        check("the check refuses " + what, code != 0, said)
        code, said = run("zip", bad, os.path.join(work, "bad.zip"))
        check("and no zip is made of it", code != 0 and not os.path.exists(os.path.join(work, "bad.zip")), said)

    # ---- the zip
    one, two = os.path.join(work, "a.zip"), os.path.join(work, "b.zip")
    code, said = run("zip", folder, one)
    run("zip", folder, two)
    check("the zip is written, and the same files give the same bytes", code == 0 and sha(one) == sha(two), said)
    z = zipfile.ZipFile(one)
    check("it holds the folder's contents with the manifest at the top, and no folder entries", sorted(z.namelist()) == names and "ManifestFile.ini" in z.namelist(), z.namelist())
    check("every file in it has the bytes of the folder", all(z.read(n) == open(os.path.join(folder, *n.split("/")), "rb").read() for n in names))

    # ---- the repository
    repo = os.path.join(work, "repo")
    code, said = run("repo", folder, repo)
    index = json.load(open(os.path.join(repo, "spappstore.json"), encoding="utf-8"))
    app = index["apps"][0]
    packed = os.path.join(repo, *app["url"].split("/"))
    check("the repository lists the app with what Homebrew reads", code == 0 and index["format"] == 1 and (app["id"], app["name"], app["version"], app["versionCode"], app["ihu"]) ==
          ("0x000000A8", "Logs to USB", "0.2.0-beta", 2, ["3.2"]) and app["url"] == "packages/0x000000A8-0.2.0-beta.zip", app)
    check("size and sha256 are those of the package", app["size"] == os.path.getsize(packed) and app["sha256"] == sha(packed), app)
    code, said = run("repo", folder, repo)
    check("the same version again takes the place of the first", code == 0 and len(json.load(open(os.path.join(repo, "spappstore.json")))["apps"]) == 1, said)

    # ---- the file for the stick
    vbf = os.path.join(work, "LogsToUSB_v0.2.0-beta.vbf")
    code, said = run("usb", folder, os.path.join(work, "x.vbf"), "--spappstore", os.path.join(work, "no-such-clone"))
    check("without Homebrew's tool there is no file, and the reason is said", code != 0 and "deploy-vbf.py was not found" in said and not os.path.exists(os.path.join(work, "x.vbf")), said)
    try:
        tool = package.deploy_tool(None)
    except package.Stop as e:
        tool = None
        check("Homebrew's deploy-vbf.py is at hand for the file for the stick (NOT TESTED WITHOUT IT)", False, e)
    if tool:
        code, said = run("usb", folder, vbf)
        check("the file for the stick is written and read back", code == 0 and "every checksum agrees and every file comes out with its bytes" in said and os.path.isfile(vbf), said)
        check("it says where on the stick it belongs", "IN A FOLDER OF THE STICK, NOT IN ITS ROOT" in said, said)
        data = open(vbf, "rb").read()
        head = package.vbf_header(data)
        check("its header is that of the deployment shape", (head.get("sw_part_number"), head.get("sw_part_type"), head.get("data_format_identifier"), head.get("sw_version")) == ("31667039", "EXE", "0x10", "AA"), head)
        info = subprocess.run([sys.executable, tool, "info", vbf], capture_output=True, text=True).stdout
        listed = re.findall(r"^\s+(\d+)\s+\.\.\\Qt\\0x000000A8\\app\\(\S+)$", info, re.M)
        check("Homebrew's tool lists every file of the folder at its place and size", sorted((n.replace("\\", "/"), int(size)) for size, n in listed) ==
              sorted((n, os.path.getsize(os.path.join(folder, *n.split("/")))) for n in names), listed)
        check("and the two launcher icons", "..\\Qt\\APPICON\\0x000000A8001.png" in info and "..\\Qt\\OTAICON\\0x000000A8001.png" in info, info)
        hurt = os.path.join(work, "hurt.vbf")
        open(hurt, "wb").write(data[:len(data) // 2] + bytes([data[len(data) // 2] ^ 0x40]) + data[len(data) // 2 + 1:])
        again = subprocess.run([sys.executable, tool, "info", hurt], capture_output=True, text=True)
        check("one changed bit in the file is found by its checksums", "checksums, offsets and sizes all agree" not in again.stdout, (again.stdout + again.stderr)[-300:])
        code, said = run("usb", folder, os.path.join(work, "letters.vbf"), "--letters", "ab")
        check("version letters that are none are refused", code != 0 and not os.path.exists(os.path.join(work, "letters.vbf")), said)
        theirs = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(tool))), "elliotnash_ihu-emmc-dump", "packages", "0x000000D4-0.1.0.vbf")
        if os.path.isfile(theirs):                      # a package of this shape that a Homebrew on a car has installed (from its repository)
            out = os.path.join(work, "theirs")
            subprocess.run([sys.executable, tool, "unpack", theirs, out], capture_output=True, text=True)
            other = open(os.path.join(out, "HDD3", "Qt", "0x000000D4", "app", "ManifestFile.ini"), "rb").read()

            def keys(raw): return [(ln.split("=", 1)[0].strip()) for ln in raw.decode("utf-16").splitlines() if "=" in ln and not ln.strip().startswith(";")] + [ln.strip() for ln in raw.decode("utf-16").splitlines() if ln.strip().startswith("[")]
            mine = open(os.path.join(folder, "ManifestFile.ini"), "rb").read()
            check("the manifest has the same settings, in the same form, as that of a package Homebrew has installed on a car", keys(mine) == keys(other) and mine[:2] == other[:2], sorted(set(keys(mine)) ^ set(keys(other))))
            theirs_head = package.vbf_header(open(theirs, "rb").read())
            check("and the file has the same header settings as that package", {k: v for k, v in head.items() if k != "file_checksum"} == {k: v for k, v in theirs_head.items() if k != "file_checksum"}, (head, theirs_head))
        else:
            print("note  the IHU eMMC Dump package was not at hand: the manifest was not compared with one a car has taken")

        # ---- dist
        build = os.path.join(work, "build")
        os.makedirs(build)
        shutil.copy(vbf, build)
        shutil.copy(one, os.path.join(build, "logstousb-0.2.0-beta.zip"))
        shutil.copytree(repo, os.path.join(build, "repo"))
        dist = os.path.join(work, "dist")
        code, said = run("dist", build, dist)
        readme = open(os.path.join(dist, "README.txt"), encoding="utf-8").read() if code == 0 else ""
        check("dist holds the file for the stick, the zip, the repository and a README", code == 0 and sorted(os.listdir(dist)) == ["LogsToUSB_v0.2.0-beta.vbf", "README.txt", "logstousb-0.2.0-beta.zip", "repo"], said)
        check("the README names the sums of the files it lies beside", sha(os.path.join(dist, "LogsToUSB_v0.2.0-beta.vbf")) in readme and sha(os.path.join(dist, "logstousb-0.2.0-beta.zip")) in readme)
        check("and says: into a folder, not the root; never run in a car; how to get rid of it", "INTO THAT FOLDER" in readme and "NOTHING HERE HAS RUN IN A CAR" in readme and "Uninstall" in readme and conf["PackageID"] in readme)
        junk = os.path.join(work, "mine")
        os.makedirs(junk)
        open(os.path.join(junk, "thesis.doc"), "w").write("not ours")
        code, said = run("dist", build, junk)
        check("dist does not empty a folder that is not its own", code != 0 and os.path.isfile(os.path.join(junk, "thesis.doc")), said)

    shutil.rmtree(work, ignore_errors=True)
    print("\n%d of %d FAILED" % (len(failed), count) if failed else "\nall %d hold" % count)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
