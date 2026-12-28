#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Walks through the control panel on a PC, off the screen, as the unit would place it. The screens are the real QML
and behind them are the real rules (core/run.c, the C code that goes into the car, built by `make pc`), hosted by
tools/pchost.py, which plays the run on the driver display. Checks what must hold and leaves a picture of every
screen in build/shots. What a real driver display does is not in here.

    python tests/shots.py         needs: make pc, pip install PySide6-Essentials (or PySide2)"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "tests"))
import lint51  # noqa: E402
import pchost  # noqa: E402
from eyes import SHOTS, Screen, qVersion  # noqa: E402

failed, count = [], 0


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

    host = pchost.PcHost(pchost.options(["--still"]))
    sc = Screen(host)
    asked = []
    ever, read_texts = set(), sc.texts                     # every text a check has looked at

    def texts():
        found = read_texts()
        ever.update(found)
        return found

    sc.texts = texts
    sc.plane.wantsFullScreen.connect(lambda: asked.append(1))

    def fresh(*args, tile=False):
        h = pchost.PcHost(pchost.options(["--still"] + list(args)))
        sc.host = h
        try: sc.plane.command.disconnect()
        except (RuntimeError, TypeError): pass
        h.attach(sc.plane)
        sc.place(tile)
        return h

    def go(h, seconds):
        h.pass_time(seconds)
        sc.wait(0.25)

    def seen(name): return sc.count(name) > 0
    def roomy(): return sc.core.property("fits") is True

    # ---- full screen, at rest
    go(host, 1)
    check("at rest it says Ready, and what Start does", sc.says("Ready") and sc.says("Start draws Dash behind the wheel"), sc.texts())
    check("it says in plain words what Start does and where", sc.says("until you tap Stop") and sc.says("Show map") and sc.says("parked"), sc.texts())
    check("and what to do if the screens freeze", sc.says("hold the home button") and sc.says("Logs to USB"), sc.texts())
    check("Start is there; Stop and the lock button are not", seen("start") and not seen("stop") and not seen("unlock"))
    check("Sport is the page chosen at first", seen("chosen0") and not seen("chosen1") and not seen("chosen2") and not seen("chosen3"))
    check("before Start nothing was asked of the unit", host.begun is None and not host.mark and host.sent == [], host.sent)
    check("nothing stands outside the app's area or over another part", not sc.cut_off() and roomy(), sc.cut_off())
    sc.picture("1-rest")

    # ---- the page choice
    sc.tap("page1")
    check("a tap on Range reaches the rules and the painter", host.sent == [(3, 1)] and host.pages[-1:] == [1] and seen("chosen1"), (host.sent, host.pages))
    sc.tap("page2")
    check("and one on Trip", host.state()["page"] == 2 and seen("chosen2"), host.state())
    sc.tap("page3")
    check("and one on Compass", host.state()["page"] == 3 and seen("chosen3"), host.state())
    sc.tap("page0")
    check("and back to Sport", host.state()["page"] == 0 and seen("chosen0") and host.begun is None, host.state())

    # ---- a run
    sc.tap("start")
    check("Start sets the mark and begins a run without an end", host.mark == 1 and host.limit == 0 and host.sent[-1] == (1, 0), (host.mark, host.limit))
    go(host, 0.5)
    check("first it says that it is getting the display", sc.says("Getting the driver display") and sc.says("of 12"), sc.texts())
    check("Stop is there now and Start is not", seen("stop") and not seen("start"))
    sc.picture("2-taking")
    go(host, 6)
    st = host.state()
    check("while it draws it says for how long, after 5 s in seconds", sc.says("On the driver display · 5 s") and st["secs"] == 5 and st["frames"] == 62, (st, sc.texts()))
    check("and that it stays on the home screen", sc.says("It stays when you leave this app"), sc.texts())
    check("nothing stands outside the app's area or over another part while it runs", not sc.cut_off() and roomy(), sc.cut_off())
    sc.picture("3-drawing")
    sc.tap("start")
    check("there is no Start to tap meanwhile", host.sent.count((1, 0)) == 1 and st["phase"] == "running", host.sent)
    go(host, 720)
    check("after 12 minutes it goes on, and says it in minutes", sc.says("On the driver display · 12 min") and host.state()["phase"] == "running", (host.state(), sc.texts()))
    check("after the first minute the mark says that the run went well", host.mark == 2, host.mark)
    go(host, 3180)
    check("after 1 h 5 min it still draws, and says it in hours", sc.says("On the driver display · 1 h 5 min") and host.state()["phase"] == "running"
          and (2, 0) not in host.sent, (host.state(), sc.texts()))
    check("the long time has its room too", not sc.cut_off() and roomy(), sc.cut_off())

    # ---- Stop
    sc.tap("stop")
    check("Stop reaches the run", host.asked and host.sent[-1] == (2, 0) and host.state()["phase"] == "ending", host.state())
    check("while it ends the button says so and is deaf", sc.says("Stopping...") and sc.says("Giving the display back"), sc.texts())
    n = len(host.sent)
    sc.tap("stop")
    check("a second tap on it asks nothing", len(host.sent) == n, host.sent[n:])
    go(host, 3)
    check("then it says Stopped and that the car's map is back", sc.says("Stopped") and sc.says("The car's map is back in its place.") and host.state()["restored"] == 1, sc.texts())
    check("the mark is gone, and nothing is said to be kept", not host.mark and not sc.says("Not everything was given back"), (host.mark, sc.texts()))
    check("Start is there again, Stop is not", seen("start") and not seen("stop"))
    sc.picture("4-done")

    # ---- the car's map cannot be put back
    h = fresh("--unrestored")
    sc.tap("start"); go(h, 5); sc.tap("stop"); go(h, 3)
    check("a map that was not put back: it says how to get it", h.state()["restored"] == 0 and sc.says("stays black until the map moves")
          and not sc.says("is back in its place") and roomy(), sc.texts())
    sc.picture("5-stopped")

    # ---- the app is left while it draws
    h = fresh()
    sc.tap("start"); go(h, 5)
    h.shown = False; go(h, 10)
    check("a hidden tile keeps drawing", not h.asked and h.state()["phase"] == "running" and h.state()["secs"] == 13, h.state())
    h.shown = True
    sc.place(True); go(h, 2)
    check("leaving the full screen does not stop it either", not h.asked and h.state()["phase"] == "running" and sc.says("On the driver display") and seen("stop"), sc.texts())
    sc.place(False)

    # ---- the lock
    h = fresh("--locked")
    go(h, 1)
    check("a start that finds the mark says that it is locked, and why", sc.says("Locked for this start of the app") and sc.says("did not end as it should") and sc.says("Logs to USB"), sc.texts())
    check("locked, there is no Start and no Stop, only the button that clears the lock", not seen("start") and not seen("stop") and seen("unlock"))
    check("nothing stands outside the app's area or over another part when locked", not sc.cut_off() and roomy(), sc.cut_off())
    sc.picture("6-locked")
    sc.tap("unlock")
    check("Clear the lock deletes the mark and gives Start back", not h.mark and h.state()["locked"] == 0 and seen("start") and not seen("unlock"), h.state())
    check("and nothing was begun by that", h.begun is None)

    # ---- a run that was cut off
    h = fresh("--cut")
    go(h, 1)
    check("a run that was cut off after going well is told", sc.says("Last time the drawing was cut off") and h.state()["locked"] == 0, sc.texts())
    check("nothing is locked by it: Start is there and the mark is gone", seen("start") and not seen("unlock") and not h.mark and roomy(), h.mark)

    # ---- a run that fails
    h = fresh("--fails", "window")
    sc.tap("start"); go(h, 2)
    st = h.state()
    check("a failed call is named with its step and its error", sc.says("Stopped by an error") and sc.says("At step window, error 0x3003") and st["phase"] == "failed", sc.texts())
    check("nothing is said to be kept, and Start is there", not sc.says("Not everything was given back") and seen("start") and st["restored"] == 0 and not h.mark, sc.texts())
    sc.picture("7-failed")

    # ---- a run that cannot give back what it took
    h = fresh("--fails", "draw", "--keeps")
    sc.tap("start"); go(h, 2)
    check("what was not given back is said, with the lock that follows", sc.says("Not everything was given back: the app will be locked at its next start") and h.mark == 1, sc.texts())
    check("the longest text of the panel has its room too", roomy())
    sc.picture("8-kept")

    # ---- a run whose picture cannot be wiped
    h = fresh("--fails", "draw", "--unwiped")
    sc.tap("start"); go(h, 2)
    check("a picture that could not be wiped is said", sc.says("The picture may still be on the driver display") and roomy(), sc.texts())

    # ---- the car's own map draws over ours
    h = fresh("--shared")
    sc.tap("start"); go(h, 5)
    check("how often the car's map drew over it is told while it runs", sc.says("The car's own map drew over it 3 times.") and h.state()["phase"] == "running" and roomy(), sc.texts())

    # ---- a run that stops answering
    h = fresh("--hangs")
    sc.tap("start"); go(h, 40)
    st = h.state()
    check("a run that does not answer is given up, and the mark stays", st["phase"] == "stuck" and h.mark == 1 and h.asked, st)
    check("the panel says what to do then, and offers nothing to start", sc.says("The display does not answer") and sc.says("hold the home button") and not seen("start")
          and not seen("stop"), sc.texts())
    check("nothing stands outside the app's area or over another part then", not sc.cut_off() and roomy(), sc.cut_off())
    sc.picture("9-stuck")

    # ---- plain frames
    h = fresh("--plain")
    sc.tap("start"); go(h, 5)
    check("when the picture cannot be loaded it says that plain frames are drawn", sc.says("Plain colour frames only"), sc.texts())

    # ---- a run that cannot be begun
    h = fresh("--no-start")
    sc.tap("start"); go(h, 1)
    check("a run that cannot be begun leaves no mark and says so", not h.mark and h.state()["phase"] == "failed" and sc.says("The drawing could not be begun"), sc.texts())
    check("and nothing of an earlier run is told with it", h.state()["released"] == 1 and h.state()["frames"] == 0 and not sc.says("Not everything was given back"), (h.state(), sc.texts()))

    # ---- the place on the home screen
    h = fresh(tile=True)
    go(h, 1)
    check("on the home screen: the state, the pages and Start", sc.says("Ready") and seen("start") and seen("page0") and seen("page3") and not seen("about"), sc.texts())
    check("nothing stands outside the app's area or over another part there", not sc.cut_off() and roomy(), sc.cut_off())
    sc.picture("10-tile-rest")
    sc.tap("wider")
    check("Open asks the unit for the full screen", asked == [1], asked)
    sc.tap("start"); go(h, 6)
    check("a run can be started and watched from there", sc.says("On the driver display") and seen("stop") and h.limit == 0, sc.texts())
    sc.picture("11-tile-drawing")
    sc.tap("stop"); go(h, 3)
    check("and stopped", h.state()["phase"] == "stopped" and seen("start"), h.state())
    h = fresh("--locked", tile=True)
    go(h, 1)
    check("locked on the home screen: it says so and offers only the lock button", sc.says("Locked for this start") and seen("unlock") and not seen("start"), sc.texts())
    check("and its parts keep to their room", not sc.cut_off() and roomy(), sc.cut_off())
    sc.picture("12-tile-locked")

    # ---- a text that is not the rules'
    sc.plane.setProperty("stateJson", "{not json")
    sc.wait(0.2)
    check("a state that cannot be read changes nothing", sc.says("Locked for this start"), sc.texts())

    # the 20 seconds that the home button is held for after a freeze is the one time the panel may name them
    said = [t for t in ever if re.search(r"\btests?\b|\bdemo\b", t, re.I) or ("20 seconds" in t and "hold the home button" not in t)]
    check("the panel never speaks of a test, of 20 seconds or of DEMO", not said, said)
    check("every tap found what it was meant for", sc.missed == ["start; on the screen: " + m.split("; on the screen: ")[1] for m in sc.missed] and len(sc.missed) == 1, sc.missed)
    check("the screens complained of nothing", not sc.warnings, sc.warnings[:5])
    if sc.blind: print("(no pictures: this Qt has nothing to grab off the screen)")
    print("\nQt %s: %s" % (qVersion(), "%d checks hold" % count if not failed else "%d of %d checks FAIL" % (len(failed), count)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
