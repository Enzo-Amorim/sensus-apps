#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The app's logic (core/, the C code that goes into the car, built by `make pc` with the checks of the compiler for
undefined behaviour) against make-believe units (tools/fakeunit.py): what it finds, what it copies, what it says, and
above all what it must never do.

    python3 tests/test_core.py        needs: make pc"""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
from fakeunit import Logic, Unit, sample  # noqa: E402

failed, count = [], 0
LOGS = "\\HDD3\\homebrew\\logs\\"
MB = 1024 * 1024
EVER = []                                      # every unit of this run: looked at once more at the end


def check(what, ok, more=""):
    global count
    count += 1
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)[:600]))
    if not ok:
        failed.append(what)


def unit(*a, **k):
    u = Unit(*a, **k)
    EVER.append(u)
    return u


def looked(u):
    app = Logic(u)
    app.beat(True)
    app.run()
    return app


def saved(u):
    app = looked(u)
    return app, app.save()


def index(u, stick="\\UH10", n="0001"): return u.data(stick + "\\SensusLogs\\" + n + "\\index.txt").decode("utf-8")
def unit_side(u): return {p: u.nodes[p] for p in u.nodes if not p.startswith("\\uh")}


def records():
    """the unit's own records of a restart"""
    RING = "\\HDD6\\ScreenShots_log\\"
    u = unit().folder("\\UH10")
    slots = ["250_20261227231455_R", "003_20261228010203_R", "251_20261227231500_r", "120_20260601120000_R", "002_20261227231501_DTC930086", "009_20110101000151_R", "001_20261226080000_R",
             "004_20261229000000_H", "05_20261229000000_R", "006_2026122900000_R", "007_20261229000000_R2", "0x8_20261229000000_R"]
    for f in slots:
        for name, data in (("HL.TXT", b"DiPO.exe"), ("Exception.log", b"E001"), ("ERROR.LOG", b"error"), ("SER_MSG.LOG", b"messages"), ("IHUInfo.txt", b"numbers of the unit"),
                           ("040.bmp", b"BM"), ("FILEMGR.LOG", b"names of files"), ("HL.TXT.log", b"no record"), ("MYHL.TXT", b"no record")):
            u.file(RING + f + "\\" + name, data)
    before = dict(unit_side(u))
    app, st = saved(u)
    got = sorted(g["n"] for g in app.state()["groups"])
    check("the newest four records of a restart are taken, by their date and not by their number",
          got == ["Restart-20261226-080000", "Restart-20261227-231455", "Restart-20261227-231500", "Restart-20261228-010203"], got)
    kept = sorted(p.lower().split("sensuslogs\\0001\\")[1] for p in u.nodes if "sensuslogs\\0001\\restart-20261227-231455\\" in p.lower())
    check("of a record only the four files that say what failed", kept == ["restart-20261227-231455\\" + n for n in ("error.log", "exception.log", "hl.txt", "ser_msg.log")], kept)
    check("with their contents", u.data("\\UH10\\SensusLogs\\0001\\Restart-20261227-231455\\HL.TXT") == b"DiPO.exe" and st["files"] == 16, st)
    check("the index names the unit's own folder", "\\HDD6\\ScreenShots_log\\250_20261227231455_R  ->  Restart-20261227-231455" in index(u), index(u)[:600])
    check("nothing else there is opened", all(p.lower().rsplit("\\", 1)[1] in ("hl.txt", "exception.log", "error.log", "ser_msg.log") for p in u.read_opened if "screenshots_log" in p.lower()), u.read_opened)
    check("and the unit is as it was", unit_side(u) == before)
    u = unit().folder("\\UH10").file(RING + "250_20261227231455_R\\040.bmp", b"BM").file(RING + "readme.log", b"loose")
    app = looked(u)
    check("a record without those files is no folder with logs", app.state()["folders"] == 0 and app.state()["files"] == 0, app.state())
    u = unit().folder("\\UH10")
    for i in range(256): u.file(RING + "%03d_202612%02d%02d%02d%02d_R\\HL.TXT" % ((i + 77) % 256, 1 + i // 24, i % 24, i % 60, i % 60), b"%d" % i)
    app = looked(u)
    got = sorted(g["n"] for g in app.state()["groups"])
    check("a full ring of 256 gives its newest four", got == ["Restart-20261211-%02d%02d%02d" % (i % 24, i % 60, i % 60) for i in (252, 253, 254, 255)], got)


def main():
    # ---- the look
    u = sample(unit())
    before = dict(unit_side(u))
    app = looked(u)
    st = app.state()
    check("a look finds the folders with logs", [g["n"] for g in st["groups"]] == ["Homebrew", "Weather", "IHUeMMCD", "LogsToUSB", "Qt-0x000000C1-data", "Temp", "Qt-0x000000B9-data-out"], st["groups"])
    check("and counts files and bytes", (st["folders"], st["files"], st["size"]) == (7, 13, "666 KB") and st["groups"][0] == {"n": "Homebrew", "f": 3, "s": "100 KB"}, st)
    check("a look makes nothing and opens no file", not u.made and not u.read_opened, (u.made, u.read_opened))
    check("a look sees the stick", st["stick"] == 1 and st["phase"] == 0 and st["kind"] == 0 and st["said"] == "", st)
    check("it only lists what it is meant to list", set(f.rsplit("\\", 1)[0].lower() for f in u.finds) <=
          {"", "\\hdd3\\homebrew\\logs", "\\hdd3\\qt", "\\temp", "\\hdd6\\screenshots_log", "\\hdd3\\qt\\0x000000b9\\data", "\\hdd3\\qt\\0x000000c1\\data", "\\hdd3\\qt\\0x000000b9\\data\\out"} |
          {LOGS.lower() + a for a in ("homebrew", "weather", "ihuemmcd", "logstousb")}, sorted(set(u.finds)))

    # ---- the save
    st = app.save()
    check("a save says what it saved and where", st["said"] == "13 files, 666 KB saved to SensusLogs\\0001. You can take the stick out." and st["kind"] == 1 and st["saved"] == 1 and st["phase"] == 0, st)
    copies = {LOGS + "Homebrew\\view.log": "Homebrew\\view.log", LOGS + "Weather\\view.1.log": "Weather\\view.1.log",
              "\\HDD3\\Qt\\0x000000B9\\data\\out\\view-0003.log": "Qt-0x000000B9-data-out\\view-0003.log",
              "\\HDD3\\Qt\\0x000000C1\\data\\store.log": "Qt-0x000000C1-data\\store.log", "\\Temp\\SPAppstore.log": "Temp\\SPAppstore.log"}
    check("each copy has the bytes of its file", all(u.data("\\UH10\\SensusLogs\\0001\\" + to) == u.data(src) for src, to in copies.items()))
    files = [p for p in u.below("\\UH10") if not u.is_dir(p)]
    check("thirteen copies and the index, nothing else", len(files) == 14 and all(p.startswith("\\UH10\\SensusLogs\\0001\\") for p in files), files)
    text = index(u)
    check("the index names the app, the place and the unit's time", text.startswith("Logs to USB 0.2.0-beta\r\nsaved to SensusLogs\\0001 on \\UH10, 2026-12-28 01:50:07 UTC by the unit's clock\r\n"), text[:200])
    check("the index says where each folder came from", "\r\n\\HDD3\\Qt\\0x000000B9\\data\\out  ->  Qt-0x000000B9-data-out\r\n    view-0001.log    10800 bytes\r\n" in text, text)
    check("and ends with the sums", text.endswith("\r\n13 files, 682188 bytes. 0 could not be read, 0 are cut, 0 were left out.\r\n"), text[-200:])
    check("every line of the index ends as Windows ends lines", "\n" not in text.replace("\r\n", ""), "")
    check("the unit itself is as it was", unit_side(u) == before)
    check("only .log files were opened", all(p.lower().endswith(".log") for p in u.read_opened) and len(u.read_opened) == 13, u.read_opened)
    check("everything that was opened is closed", not u.handles, u.handles)
    check("no executable was touched", "\\HDD3\\Qt\\0x000000C1\\app\\SPAppstore.exe" not in u.read_opened)

    # ---- numbers
    st = app.save()
    check("the next save takes the next number", "SensusLogs\\0002" in st["said"] and u.has("\\UH10\\SensusLogs\\0002\\index.txt"), st["said"])
    check("and leaves the first as it was", index(u) == text)
    u = sample(unit()).folder("\\UH10\\SensusLogs\\0007").file("\\UH10\\SensusLogs\\0041", b"a file with a number for a name").folder("\\UH10\\SensusLogs\\notes").folder("\\UH10\\SensusLogs\\00012")
    app, st = saved(u)
    check("the number is one above the highest that is there, be it a file", "SensusLogs\\0042" in st["said"], st["said"])
    u = sample(unit()).folder("\\UH10\\SensusLogs\\9999").folder("\\UH10\\SensusLogs\\0001").folder("\\UH10\\SensusLogs\\0003")
    app, st = saved(u)
    check("after 9999 the lowest free number is taken", "SensusLogs\\0002" in st["said"], st["said"])
    u = sample(unit())
    for i in range(1, 10000): u.folder("\\UH10\\SensusLogs\\%04d" % i)
    made = len(u.made)
    app, st = saved(u)
    check("a stick with 9999 saves gets no more, and is told so", st["said"].startswith("The stick holds 9999 saves") and st["kind"] == 2 and len(u.made) == made, st["said"])
    u = sample(unit())
    u.create_error["\\UH10\\SensusLogs\\0001"] = 183
    u.create_error["\\UH10\\SensusLogs\\0002"] = 80
    app, st = saved(u)
    check("a number that is taken after all is passed over", "SensusLogs\\0003" in st["said"] and not u.has("\\UH10\\SensusLogs\\0001"), st["said"])

    # ---- sticks
    u = sample(unit())
    del u.nodes["\\uh10"]; u.order.remove("\\uh10")
    u.folder("\\UHX").folder("\\UH").file("\\UH5", b"a file").folder("\\USB1").folder("\\UH12345678")
    app, st = saved(u)
    check("without a stick nothing is saved, and it is said", st["said"] == "No USB stick was found. Put one in and tap Save to USB again." and st["kind"] == 2 and not u.made and st["stick"] == 0, (st["said"], u.made))
    check("and no file was opened", not u.read_opened)
    u = sample(unit()).folder("\\UH3").folder("\\uh200")
    app, st = saved(u)
    check("of several sticks the one with the lowest number is used", u.has("\\UH3\\SensusLogs\\0001\\index.txt") and not u.has("\\UH10\\SensusLogs") and "on \\UH3" in index(u, "\\UH3"), u.below("\\UH10")[:3])
    u = sample(unit()).folder("\\UH3")
    u.create_error["\\UH3\\SensusLogs"] = 19
    app, st = saved(u)
    check("a stick that refuses is passed over for the next", u.has("\\UH10\\SensusLogs\\0001\\index.txt") and st["kind"] == 1, st["said"])
    u = sample(unit())
    u.create_error["\\UH10\\SensusLogs"] = 19
    app, st = saved(u)
    check("a stick that cannot be written to is called that", st["said"] == "The stick cannot be written to (error 19): nothing was saved." and st["kind"] == 2, st["said"])
    u = sample(unit()).file("\\UH10\\SensusLogs", b"a file where the folder would be")
    app, st = saved(u)
    check("a file named SensusLogs is not replaced", u.data("\\UH10\\SensusLogs") == b"a file where the folder would be" and st["kind"] == 2 and "error 183" in st["said"], st["said"])

    # ---- nothing to save
    u = unit().folder("\\UH10")
    app, st = saved(u)
    check("a unit without the shared folder says so", "there is no folder \\HDD3\\homebrew\\logs" in st["said"] and st["kind"] == 2 and not u.made, st["said"])
    u = unit().folder("\\UH10").folder(LOGS + "Weather").folder(LOGS + "Empty").folder("\\HDD3\\Qt\\0x000000C1\\data\\out").folder("\\Temp")
    app, st = saved(u)
    check("empty folders are no logs", st["said"] == "No logs were found on the unit: nothing to save." and st["folders"] == 0 and not u.made, st)

    # ---- what is a log
    u = unit().folder("\\UH10")
    for name in ("view.log", "VIEW.1.LOG", "notes.txt", "view.log.bak", "log", ".log", "data.bin", "view.logx"): u.file(LOGS + "App\\" + name, name.encode())
    u.file(LOGS + "App\\folder.log\\inner.log", b"in a folder whose name ends in .log")
    u.file(LOGS + "stray.log", b"beside the folders")
    app, st = saved(u)
    got = sorted(p.rsplit("\\", 1)[1] for p in u.below("\\UH10\\SensusLogs\\0001\\App"))
    check("only names that end in .log are copied, in any case of letters", got == [".log", "VIEW.1.LOG", "view.log"], got)
    check("a folder is not a log, and nothing beside the app folders is taken", st["files"] == 3 and st["folders"] == 1, st)

    # ---- a file that cannot be read
    u = sample(unit())
    u.open_error[LOGS + "Weather\\view.log"] = 32
    app, st = saved(u)
    check("a file in use is left out and the rest is saved", st["said"] == "12 files, 658 KB saved to SensusLogs\\0001. 1 could not be read. index.txt there says which. You can take the stick out." and st["kind"] == 2, st["said"])
    check("which is a save all the same", st["saved"] == 1, st)
    check("the index says which and why", "    view.log    NOT READ: error 32\r\n    view.1.log    9112 bytes\r\n" in index(u) and "1 could not be read" in index(u), index(u))
    check("and nothing was made for it", not u.has("\\UH10\\SensusLogs\\0001\\Weather\\view.log"))
    u = unit().folder("\\UH10").file(LOGS + "Weather\\view.log", b"held")
    u.open_error[LOGS + "Weather\\view.log"] = 32
    app, st = saved(u)
    check("a save that could read nothing is not called one", st["said"].startswith("0 files, 0 bytes saved") and st["kind"] == 2 and st["saved"] == 0, st)
    u = sample(unit())
    u.read_error[LOGS + "IHUeMMCD\\view.log"] = (200000, 23)
    app, st = saved(u)
    check("a file that fails in the middle is kept as far as it came", u.data("\\UH10\\SensusLogs\\0001\\IHUeMMCD\\view.log") == u.data(LOGS + "IHUeMMCD\\view.log")[:200000], len(u.data("\\UH10\\SensusLogs\\0001\\IHUeMMCD\\view.log")))
    check("and is called cut", "    view.log    200000 bytes, CUT: read error 23 after them\r\n" in index(u) and "1 is cut." in st["said"] and st["kind"] == 2 and not u.handles, (st["said"], index(u)))

    # ---- a stick that fails
    u = sample(unit())
    u.write_room = 300000
    app, st = saved(u)
    check("a full stick is called full, with what is on it", st["said"] == "The stick is full: 5 of 13 files are in SensusLogs\\0001." and st["kind"] == 2 and st["saved"] == 0 and st["phase"] == 0, st["said"])
    check("nothing is left open then", not u.handles, u.handles)
    check("what was copied whole is whole", u.data("\\UH10\\SensusLogs\\0001\\Homebrew\\view.log") == u.data(LOGS + "Homebrew\\view.log"))
    u = sample(unit())
    u.write_error = 21
    app, st = saved(u)
    check("a stick that takes nothing: nothing saved, error named", st["said"] == "The stick cannot be written to (error 21): nothing was saved." and not u.handles, st["said"])
    u = sample(unit())
    app = looked(u)
    app.command(1)
    while app.state()["phase"] != 2 or app.state()["done"] < 2: app.step()
    u.write_error = 1167                        # the stick is pulled out
    app.run()
    st = app.state()
    check("a stick that is pulled out in the middle ends the save with what it has", st["said"] == "Writing to the stick failed (error 1167): 2 of 13 files are in SensusLogs\\0001." and not u.handles and st["phase"] == 0, st["said"])
    u.write_error = 0
    st = app.save()
    check("and the next save works again, in a new folder", "13 files" in st["said"] and "SensusLogs\\0002" in st["said"], st["said"])
    was = st["saved"]
    u.write_error = 21
    st = app.save()
    check("a save that fails after one that went well is not called saved", was == 1 and st["saved"] == 0 and st["kind"] == 2, (was, st))
    u = sample(unit())
    u.flush_error = 1117
    app, st = saved(u)
    check("a stick that does not keep what it got is not called saved", st["kind"] == 2 and "error 1117" in st["said"] and not u.handles, st["said"])
    u = sample(unit())
    u.flush_error_of["\\UH10\\SensusLogs\\0001\\Weather\\view.log"] = 1117
    app, st = saved(u)
    check("nor is a single copy that the stick did not keep", st["said"] == "Writing to the stick failed (error 1117): 3 of 13 files are in SensusLogs\\0001." and not u.handles, st["said"])
    u = sample(unit())
    u.create_error["\\UH10\\SensusLogs\\0001\\Weather"] = 5
    app, st = saved(u)
    check("a folder that cannot be made ends the save", st["kind"] == 2 and "Writing to the stick failed (error 5): 3 of 13" in st["said"] and "STOPPED: writing to the stick failed, error 5. 3 files were copied before.\r\n" in index(u), st["said"])
    u = sample(unit())
    u.file("\\UH10\\SensusLogs\\0001\\Weather\\view.log", b"somebody else's")       # cannot be: the folder is new. But if it ever is:
    u.nodes.pop("\\uh10\\sensuslogs\\0001"); u.order.remove("\\uh10\\sensuslogs\\0001")
    u.create_error["\\UH10\\SensusLogs\\0001\\Weather\\view.log"] = 80
    app, st = saved(u)
    check("a file that is there is never replaced", "NOT COPIED: a file of this name is there already, error 80" in index(u) and "12 files" in st["said"], st["said"])

    # ---- names
    long100, long101 = "a" * 96 + ".log", "b" * 97 + ".log"
    u = unit().folder("\\UH10").file(LOGS + "N" * 100 + "\\" + long100, b"fits").file(LOGS + "N" * 100 + "\\" + long101, b"too long").file(LOGS + "M" * 101 + "\\view.log", b"folder too long")
    app, st = saved(u)
    check("names of a hundred characters are taken, longer ones are left out and counted", u.has("\\UH10\\SensusLogs\\0001\\" + "N" * 100 + "\\" + long100) and st["folders"] == 1 and
          "1 were left out" in st["said"] and "+ 1 more .log files here were NOT COPIED" in index(u), (st, index(u)))
    odd = "Ünïcode 日本 🙂 &amp; [x] 100%"
    u = unit().folder("\\UH10").file(LOGS + odd + "\\vïew.log", b"odd").file(LOGS + "Lone\ud800Half\\view.log", b"half")
    app, st = saved(u)
    check("names in other letters come through whole", u.data("\\UH10\\SensusLogs\\0001\\" + odd + "\\vïew.log") == b"odd" and (LOGS + odd + "  ->  " + odd + "\r\n    vïew.log    3 bytes") in index(u), index(u))
    check("the screen is told the name as it is", st["groups"][0]["n"] == odd, st["groups"])
    check("half a character in a name is copied and shown as a mark", u.data("\\UH10\\SensusLogs\\0001\\Lone\ud800Half\\view.log") == b"half" and "Lone\ufffdHalf" in index(u) and st["groups"][1]["n"] == "Lone\ufffdHalf", st["groups"])
    u = unit().folder("\\UH10").file(LOGS + "ok\\view.log", b"1")
    for bad in ("a:b", "que?", "st*r", 'qu"ote', "pi|pe", "les<s", "dot.", "blank ", "tab\tin"): u.file(LOGS + bad + "\\view.log", b"2"); u.file(LOGS + "ok\\" + bad + ".x.log" if not bad.endswith((".", " ")) else LOGS + "ok\\" + bad, b"3")
    app, st = saved(u)
    check("names that a stick would not take are left out", st["folders"] == 1 and st["files"] == 1 and len([p for p in u.below("\\UH10") if not u.is_dir(p)]) == 2, (st, u.below("\\UH10")))

    # ---- apps' own folders
    u = unit().folder("\\UH10")
    u.file("\\HDD3\\Qt\\0x000000B9\\data\\out\\view-0001.log", b"lysview").file("\\HDD3\\Qt\\0x000000B9\\data\\top.log", b"top")
    u.file("\\HDD3\\Qt\\0x000000B9\\data\\out\\deeper\\x.log", b"too deep").file("\\HDD3\\Qt\\0x000000B9\\app\\app.log", b"not data").file("\\HDD3\\Qt\\0x000000B9\\x.log", b"not data")
    u.file("\\HDD3\\Qt\\" + "L" * 41 + "\\data\\view.log", b"name too long").file("\\HDD3\\Qt\\0x00000001\\data\\" + "S" * 41 + "\\view.log", b"name too long")
    u.file("\\HDD3\\Qt\\0x00000002\\data.log", b"a file named data.log")
    app, st = saved(u)
    got = sorted(p[len("\\UH10\\SensusLogs\\0001\\"):] for p in u.below("\\UH10") if not u.is_dir(p))
    check("an app's data folder and one level inside it are looked into, no more", got == ["Qt-0x000000B9-data-out\\view-0001.log", "Qt-0x000000B9-data\\top.log", "index.txt"], got)
    u = unit().folder("\\UH10").file(LOGS + "Temp\\view.log", b"an app named Temp").file("\\Temp\\x.log", b"the unit's Temp").file(LOGS + "qt-7-DATA\\a.log", b"1").file("\\HDD3\\Qt\\7\\data\\b.log", b"2")
    app, st = saved(u)
    check("two folders never share a name on the stick: the second is left out and counted", st["folders"] == 2 and u.data("\\UH10\\SensusLogs\\0001\\Temp\\view.log") == b"an app named Temp" and
          "2 folders were not looked into" in index(u), (st, index(u)))

    # ---- limits
    u = unit().folder("\\UH10")
    for i in range(70): u.file(LOGS + "Many\\f%02d.log" % i, b"%d" % i)
    app, st = saved(u)
    check("of one folder 64 files are taken, and the rest is counted", st["files"] == 64 and "64 files" in st["said"] and "6 were left out" in st["said"] and "+ 6 more .log files here were NOT COPIED" in index(u), st["said"])
    u = unit().folder("\\UH10")
    for i in range(120): u.file(LOGS + "App%03d\\view.log" % i, b"x")
    app, st = saved(u)
    check("96 folders are looked into, the screen names 40, and the index says what was left", (st["folders"], st["more"], len(st["groups"])) == (96, 56, 40) and "96 files" in st["said"] and "folders were not looked into" in index(u), (st["folders"], st["more"], st["said"]))
    big = bytes(range(256)) * (5 * MB // 256)
    u = unit().folder("\\UH10").file(LOGS + "Big\\view.log", big + b"THE END")
    app, st = saved(u)
    check("of a file over 4 MB the end is copied", u.data("\\UH10\\SensusLogs\\0001\\Big\\view.log") == (big + b"THE END")[-4 * MB:] and "    view.log    4194304 bytes, THE END of 5242887\r\n" in index(u) and "1 is cut." in st["said"], st["said"])
    u = unit().folder("\\UH10").file(LOGS + "Big\\view.log", big)
    u.no_seek = True
    app, st = saved(u)
    check("where the end cannot be reached, nothing wrong is copied", st["files"] == 1 and not u.has("\\UH10\\SensusLogs\\0001\\Big\\view.log") and "NOT READ: it is over 4 MB" in index(u), index(u))
    u = unit().folder("\\UH10").file(LOGS + "Grows\\view.log", b"start")
    u.grows[LOGS + "Grows\\view.log"] = b"more and more " * 5000
    app, st = saved(u)
    check("a log that grows while it is read ends the copy at 4 MB", len(u.data("\\UH10\\SensusLogs\\0001\\Grows\\view.log")) == 4 * MB and "THE BEGINNING of a longer file" in index(u) and st["phase"] == 0, st["said"])
    u = unit().folder("\\UH10")
    for i in range(30): u.file(LOGS + "Heavy%02d\\view.log" % i, bytes([i]) * (7 * MB // 2))
    app, st = saved(u)
    copied = [p for p in u.below("\\UH10") if p.endswith("view.log")]
    check("a save stops at 96 MB and says what it left", len(copied) == 28 and "The limit of 96 MB for one save is reached: 2 more files were NOT COPIED." in index(u) and "2 were left out" in st["said"], (len(copied), st["said"]))
    u = unit().folder("\\UH10")
    for i in range(4100): u.file("\\Temp\\t%04d.log" % i, b"")
    app, st = saved(u)
    check("of a folder with thousands of names 4000 are looked at each time", st["files"] == 64 and u.nexts <= 4 * 4000, (st["files"], u.nexts))

    # ---- step by step
    u = sample(unit())
    app = looked(u)
    app.command(1)
    app.command(1)
    worst, states, phases = 0, [], []
    while app.busy():
        at = u.written
        app.step()
        worst = max(worst, u.written - at)
        states.append(app.state())
        phases.append(states[-1]["phase"])
    check("no step writes more than 64 KB and a few lines", worst <= 65536 + 2000, worst)
    done = [s["done"] for s in states if s["phase"] == 2]
    check("the count of copied files only grows, up to all of them", done == sorted(done) and max(done) == 13 and all(s["of"] == 13 for s in states if s["phase"] == 2), done[-5:])
    check("the screen is told that a save is under way until it is over", all(s["saving"] == 1 for s in states[:-1] if s["phase"] == 2) and states[-1]["saving"] == 0, [s["saving"] for s in states][-3:])
    check("a new save is not called saved before it is over", app.state()["saved"] == 1 and all(s["saved"] == 0 for s in states if s["saving"]), [s["saved"] for s in states][-5:])
    check("two taps are one save", u.has("\\UH10\\SensusLogs\\0001") and not u.has("\\UH10\\SensusLogs\\0002"), u.below("\\UH10\\SensusLogs")[:2])
    check("after a save the list is looked for anew", phases[-1] == 0 and 1 in phases[phases.index(2):], phases[-6:])
    u = sample(unit())
    app = Logic(u)
    app.beat(False)
    check("off the screen nothing is looked for", not app.busy() and not u.finds, u.finds)
    app.beat(True)
    check("coming to the screen starts a look", app.busy())
    app.run()
    n = len(u.finds)
    app.beat(True); app.beat(True)
    check("staying on it only asks for the stick", not app.busy() and [f for f in u.finds[n:]] == ["\\UH*", "\\UH*"], u.finds[n:])
    app.beat(False); app.beat(True)
    check("coming back looks again", app.busy())
    app.run()
    u.nodes.pop("\\uh10"); u.order.remove("\\uh10")
    app.beat(True)
    check("a stick that is taken out is missed at the next beat", app.state()["stick"] == 0)
    app.command(2); app.command(0); app.command(-1, 7)
    check("only the one command there is does anything", not app.busy())
    u = sample(unit(clock=0))
    app, st = saved(u)
    check("a unit without a clock gets an index without a date", index(u).split("\r\n")[1] == "saved to SensusLogs\\0001 on \\UH10", index(u).split("\r\n")[1])

    records()

    # ---- what must never happen, over every unit of this run
    made = [p for u in EVER for _, p in u.made]
    check("nothing was ever made outside \\UH<n>\\SensusLogs", made and all(re.match(r"\\UH\d+\\SensusLogs(\\\d{4}(\\[^\\]+){0,2})?$", p, re.I) for p in made), [p for p in made if not re.match(r"\\UH\d+\\SensusLogs", p, re.I)][:3])
    check("nothing but .log files and the unit's HL.TXT was ever opened", all(p.lower().endswith(".log") or (p.lower().startswith("\\hdd6\\screenshots_log\\") and p.lower().endswith("\\hl.txt"))
                                                                              for u in EVER for p in u.read_opened))
    check("every handle of every unit is closed", not any(u.handles for u in EVER), [u.handles for u in EVER if u.handles][:1])
    check("no unit saw a call it should not see", not any(u.broken for u in EVER), [u.broken for u in EVER if u.broken][:1])

    print("\n%d of %d FAILED" % (len(failed), count) if failed else "\nall %d hold" % count)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
