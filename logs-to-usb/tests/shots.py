#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Walks through the app on a PC, off the screen, as the unit would place it. The screens are the real QML and behind
them is the real logic (core/, the C code that goes into the car, built by `make pc`), hosted by tools/pchost.py over
a make-believe unit (tools/fakeunit.py). Checks what must hold and leaves a picture of every screen in build/shots.

    python tests/shots.py         needs: make pc, pip install PySide6-Essentials (or PySide2)"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "tests"))
import fakeunit  # noqa: E402
import lint51  # noqa: E402
import pchost  # noqa: E402
from eyes import SHOTS, Screen, qVersion  # noqa: E402

failed, count = [], 0
LOGS = "\\HDD3\\homebrew\\logs\\"


def check(what, ok, more=""):
    global count
    count += 1
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)))
    if not ok:
        failed.append(what)


def main():
    shutil.rmtree(SHOTS, ignore_errors=True)
    os.makedirs(SHOTS)
    found = lint51.lint()
    check("nothing in qml/ that the unit's Qt 5.1 lacks", not found, found)

    host = pchost.PcHost(pchost.options(["--steps", "40"]))
    sc = Screen(host)
    app = sc.core
    asked = []
    sc.plane.wantsFullScreen.connect(lambda: asked.append(1))

    def rest(seconds=10):
        return sc.until(lambda: not host.logic.busy() and app.property("phase") == 0 and not app.property("saving"), seconds)

    def start(unit, tile=False):
        host.steps = 40
        host.reset(unit)
        sc.place(tile)
        return rest()

    # ---- full screen, a unit with logs and a stick
    check("after the start the app comes to rest", rest(), host.logic.state())
    check("it says how much it found", sc.says("7 folders · 13 files · 666 KB"), sc.texts())
    check("the list names the shared folders", sc.says("Homebrew") and sc.says("Weather"), sc.texts())
    check("and the folders of apps that keep their own logs", sc.says("Qt-0x000000B9-data-out") and sc.says("3 files · 63 KB"), sc.texts())
    check("with a stick in, it says what Save to USB will do", sc.says("A stick is in") and sc.says("Nothing on the unit is changed"), sc.texts())
    check("nothing stands outside the app's area", not sc.cut_off(), sc.cut_off())
    sc.picture("1-list")

    # ---- a save, seen in the middle
    host.steps = 0                              # the logic stands still between the test's own steps
    sc.tap("go")
    check("the tap reaches the logic", host.logic.busy(), host.logic.state())
    for _ in range(400):
        if host.logic.state()["phase"] == 2 and host.logic.state()["done"] >= 3: break
        host.logic.step()
    host.beat()
    sc.wait(0.3)
    check("while it copies it says which file", sc.says("Copying file 4 of 13") and sc.says("Leave the stick in"), sc.texts())
    check("and the button says so too", sc.says("Copying...") and not sc.says("Save to USB"), sc.texts())
    made = len(host.unit.made)
    sc.tap("go")
    for _ in range(3): host.logic.step()
    check("a second tap meanwhile starts nothing", host.logic.state()["phase"] == 2 and not [m for m in host.unit.made[made:] if m[1].endswith("0002")], host.unit.made[made:])
    sc.picture("2-copying")
    host.steps = 40
    check("the save ends", rest(20), host.logic.state())
    check("it says what was saved and where", sc.says("13 files, 666 KB saved to SensusLogs\\0001. You can take the stick out."), sc.texts())
    check("the stick has the files", host.unit.has("\\UH10\\SensusLogs\\0001\\Qt-0x000000B9-data-out\\view-0003.log") and host.unit.has("\\UH10\\SensusLogs\\0001\\index.txt"), host.unit.below("\\UH10")[:6])
    check("the button is back", sc.says("Save to USB"), sc.texts())
    check("nothing stands outside the app's area after a save", not sc.cut_off(), sc.cut_off())
    sc.picture("3-saved")
    sc.tap("go")
    check("a second save goes to a new folder", rest(20) and sc.says("saved to SensusLogs\\0002") and host.unit.has("\\UH10\\SensusLogs\\0002\\Weather\\view.log"), sc.texts())

    # ---- the place on the home screen
    sc.place(True)
    check("the smaller place has the summary, the result and the button", sc.says("7 folders · 13 files · 666 KB") and sc.says("saved to SensusLogs\\0002") and sc.says("Save to USB"), sc.texts())
    check("and no list", not sc.says("Weather"), sc.texts())
    check("nothing stands outside the smaller place", not sc.cut_off(), sc.cut_off())
    sc.picture("4-tile-saved")
    sc.tap("wider")
    check("List asks the unit for the full screen", len(asked) == 1, asked)
    sc.tap("go")
    check("a save from the smaller place", rest(20) and sc.says("saved to SensusLogs\\0003"), sc.texts())

    # ---- no stick
    unit = fakeunit.sample()
    del unit.nodes["\\uh10"]
    unit.order.remove("\\uh10")
    check("a unit without a stick comes to rest", start(unit), host.logic.state())
    check("without a stick it asks for one", sc.says("Put a USB stick in, then tap Save to USB."), sc.texts())
    sc.picture("5-no-stick")
    sc.tap("go")
    check("a save without a stick says so", rest() and sc.says("No USB stick was found. Put one in and tap Save to USB again."), sc.texts())
    check("and has made nothing", not unit.made, unit.made)
    sc.picture("6-no-stick-said")
    unit.folder("\\UH3")
    sc.tap("go")
    check("with a stick put in, the next tap saves", rest(20) and sc.says("saved to SensusLogs\\0001") and unit.has("\\UH3\\SensusLogs\\0001\\index.txt"), sc.texts())

    # ---- no logs
    unit = fakeunit.Unit().folder("\\UH10").folder("\\HDD3\\Qt\\0x000000C1\\app")
    check("a unit without logs comes to rest", start(unit), host.logic.state())
    check("it says that there are none", sc.says("No logs found") and sc.says("No app has written a log"), sc.texts())
    sc.picture("7-no-logs")
    sc.tap("go")
    check("and a save says why nothing was saved", rest() and sc.says("No logs were found on the unit") and not unit.made, (sc.texts(), unit.made))

    # ---- a stick that runs full
    unit = fakeunit.sample()
    unit.write_room = 300000
    check("a unit with a small stick comes to rest", start(unit), host.logic.state())
    sc.tap("go")
    check("a full stick is called a full stick", rest(20) and sc.says("The stick is full: 5 of 13 files are in SensusLogs\\0001."), sc.texts())
    check("nothing stands outside the app's area then", not sc.cut_off(), sc.cut_off())
    sc.picture("8-stick-full")
    sc.place(True)
    check("the smaller place says it too", sc.says("The stick is full"), sc.texts())
    sc.picture("9-tile-stick-full")

    # ---- a file in use, and more folders than the list names
    unit = fakeunit.sample()
    unit.open_error[LOGS + "Weather\\view.log"] = 32
    unit.file(LOGS + "Ünïcode 日本 &amp; [x]\\view.log", b"x")
    for i in range(60): unit.file(LOGS + "App%02d\\view.log" % i, b"line\r\n" * (50 * i + 3))
    check("a unit with many folders comes to rest", start(unit), host.logic.state())
    check("the list names forty and counts the rest", app.property("more") == 28 and sc.says("68 folders · 74 files"), (app.property("more"), sc.texts()[:3]))
    check("a name is shown as it is written", sc.says("Ünïcode 日本 &amp; [x]"), sc.texts())
    sc.picture("10-many")
    sc.tap("go")
    check("a file that cannot be read is counted and the rest is saved",
          rest(30) and sc.says("73 files") and sc.says("1 could not be read. index.txt there says which."), sc.texts())
    sc.picture("11-one-unread")

    # ---- what is no JSON changes nothing
    before = sc.texts()
    sc.plane.setProperty("stateJson", "{ this is not JSON")
    sc.wait(0.3)
    check("a text that cannot be read leaves the screen as it was", sc.texts() == before, sc.texts())

    check("every tap of this walk found what it was to tap", not sc.missed, sc.missed[:3])
    check("the screens gave no warnings", not sc.warnings, sc.warnings[:6])
    check("the make-believe unit saw nothing it must not see", not host.unit.broken, host.unit.broken)
    print("\n%d of %d FAILED" % (len(failed), count) if failed else "\nall %d hold on Qt %s; %s" % (count, qVersion(), "no pictures: this Qt cannot grab them off the screen" if sc.blind else "pictures in " + SHOTS))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
