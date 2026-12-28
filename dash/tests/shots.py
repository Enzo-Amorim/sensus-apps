#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Walks through the control panel on a PC, off the screen, as the unit would place it. The screens are the real QML
and behind them are the real rules (core/run.c, the C code that goes into the car, built by `make pc`), hosted by
tools/pchost.py, which plays the run on the driver display. Checks what must hold and leaves a picture of every
screen in build/shots. What a real driver display does is not in here.

    python tests/shots.py         needs: make pc, pip install PySide6-Essentials (or PySide2)"""
import os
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
    check("at rest it says that nothing is drawn", sc.says("Nothing is being drawn") and sc.says("stops by itself"), sc.texts())
    check("it says in plain words what the test does and where", sc.says("Only with the car parked") and sc.says("Show map"), sc.texts())
    check("and what to do if the screens freeze", sc.says("hold the home button") and sc.says("Logs to USB"), sc.texts())
    check("Start is there; Stop, the longer run and the lock button are not", seen("start") and not seen("stop") and not seen("long") and not seen("unlock"))
    check("the frame is the page chosen at first", seen("chosen0") and not seen("chosen1") and not seen("chosen2"))
    check("before Start nothing was asked of the unit", host.begun is None and not host.mark and host.sent == [], host.sent)
    check("nothing stands outside the app's area or over another part", not sc.cut_off() and roomy(), sc.cut_off())
    sc.picture("1-rest")

    # ---- the page choice
    sc.tap("page1")
    check("a tap on Compass reaches the rules and the painter", host.sent == [(3, 1)] and host.pages[-1:] == [1] and seen("chosen1"), (host.sent, host.pages))
    sc.tap("page2")
    check("and one on Trip", host.state()["page"] == 2 and seen("chosen2"), host.state())
    sc.tap("page3")
    check("and one on Sport", host.state()["page"] == 3 and seen("chosen3"), host.state())
    sc.tap("page0")
    check("and back to the frame", host.state()["page"] == 0 and seen("chosen0") and host.begun is None, host.state())

    # ---- a test of 20 seconds
    sc.tap("start")
    check("Start sets the mark and begins a run of 20 seconds", host.mark and host.limit == 20000 and host.sent[-1] == (1, 0), (host.mark, host.limit))
    go(host, 0.5)
    check("first it says that it is getting the display, and that nothing is drawn yet", sc.says("Getting the driver display") and sc.says("Nothing is drawn yet"), sc.texts())
    check("Stop is there now and Start is not", seen("stop") and not seen("start") and not seen("long"))
    sc.picture("2-taking")
    go(host, 7)
    st = host.state()
    check("while it draws it says how long is left and how many frames", sc.says("Drawing on the driver display · 14 s left") and sc.says("48 frames given, 47 seen on the display · 640 x 480"), sc.texts())
    check("nothing stands outside the app's area or over another part while it runs", not sc.cut_off() and roomy(), sc.cut_off())
    sc.picture("3-drawing")
    sc.tap("start")
    check("there is no Start to tap meanwhile", host.sent.count((1, 0)) == 1 and st["phase"] == "running", host.sent)
    go(host, 16)
    st = host.state()
    check("after 20 seconds it ends by itself, with no tap", st["phase"] == "done" and st["frames"] == 160 and (2, 0) not in host.sent, st)
    check("it says so, and that everything was given back", sc.says("The test ended by itself") and sc.says("Everything that was taken was given back"), sc.texts())
    check("the mark is gone", not host.mark)
    check("only now is the longer run offered", seen("long") and seen("start") and not seen("stop"))
    sc.picture("4-done")

    # ---- the longer run, and Stop
    sc.tap("long")
    check("the longer run is two minutes", host.limit == 120000 and host.mark and host.sent[-1] == (1, 1), host.limit)
    go(host, 10)
    check("it counts down from two minutes", sc.says("s left") and host.state()["left"] > 100, host.state())
    sc.tap("stop")
    check("Stop reaches the run", host.asked and host.sent[-1] == (2, 0) and host.state()["phase"] == "ending", host.state())
    check("while it ends the button says so and is deaf", sc.says("Stopping...") and sc.says("Stopping and giving the display back"), sc.texts())
    n = len(host.sent)
    sc.tap("stop")
    check("a second tap on it asks nothing", len(host.sent) == n, host.sent[n:])
    go(host, 3)
    check("then it says Stopped, why, and that all was given back", sc.says("Stopped") and sc.says("Stop was tapped") and sc.says("Everything that was taken was given back")
          and not host.mark, sc.texts())
    sc.picture("5-stopped")

    # ---- the tile is closed while it draws
    h = fresh()
    sc.tap("start"); go(h, 5)
    h.shown = False; go(h, 0.5)
    check("a tile that is closed stops the run", h.asked and h.state()["phase"] == "ending", h.state())
    h.shown = True; go(h, 3)
    check("and the panel says why it stopped", sc.says("the tile was closed") and h.state()["phase"] == "stopped", sc.texts())

    # ---- the lock
    h = fresh("--locked")
    go(h, 1)
    check("a start that finds the mark says that it is locked, and why", sc.says("Locked for this start of the app") and sc.says("did not end as it should") and sc.says("Logs to USB"), sc.texts())
    check("locked, there is no Start and no longer run, only the button that clears the lock", not seen("start") and not seen("long") and not seen("stop") and seen("unlock"))
    check("nothing stands outside the app's area or over another part when locked", not sc.cut_off() and roomy(), sc.cut_off())
    sc.picture("6-locked")
    sc.tap("unlock")
    check("Clear the lock deletes the mark and gives Start back", not h.mark and h.state()["locked"] == 0 and seen("start") and not seen("unlock"), h.state())
    check("and nothing was begun by that", h.begun is None)

    # ---- a run that fails
    h = fresh("--fails", "window")
    sc.tap("start"); go(h, 2)
    st = h.state()
    check("a failed call is named with its step and its error", sc.says("Stopped by an error") and sc.says("At step window, error 0x3003") and st["phase"] == "failed", sc.texts())
    check("it says that all was given back, and the longer run is not offered", sc.says("Everything that was taken was given back") and not seen("long") and seen("start"), sc.texts())
    sc.picture("7-failed")

    # ---- a run that cannot give back what it took
    h = fresh("--fails", "draw", "--keeps")
    sc.tap("start"); go(h, 2)
    check("what was not given back is said, with the lock that follows", sc.says("Not everything was given back: the app will be locked at its next start") and h.mark, sc.texts())
    check("the longest text of the panel has its room too", roomy())
    sc.picture("8-kept")

    # ---- a run whose picture cannot be wiped
    h = fresh("--fails", "draw", "--unwiped")
    sc.tap("start"); go(h, 2)
    check("a picture that could not be wiped is said", sc.says("The test picture may still be on the driver display") and roomy(), sc.texts())

    # ---- something else draws on the layer too
    h = fresh("--shared")
    sc.tap("start"); go(h, 24)
    check("what else drew on the layer is said at the end", sc.says("Something else drew there 3 times in the second before") and roomy(), sc.texts())

    # ---- a run that stops answering
    h = fresh("--hangs")
    sc.tap("start"); go(h, 40)
    st = h.state()
    check("a run that does not answer is given up, and the mark stays", st["phase"] == "stuck" and h.mark and h.asked, st)
    check("the panel says what to do then, and offers nothing to start", sc.says("The run does not answer") and sc.says("hold the home button") and not seen("start") and not seen("long")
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
    check("a run that cannot be begun leaves no mark and says so", not h.mark and h.state()["phase"] == "failed" and sc.says("The run could not be begun"), sc.texts())

    # ---- the place on the home screen
    h = fresh(tile=True)
    go(h, 1)
    check("on the home screen: the state, the pages and Start", sc.says("Nothing is being drawn") and seen("start") and seen("page0") and seen("page3") and not seen("about"), sc.texts())
    check("nothing stands outside the app's area or over another part there", not sc.cut_off() and roomy(), sc.cut_off())
    sc.picture("10-tile-rest")
    sc.tap("wider")
    check("Open asks the unit for the full screen", asked == [1], asked)
    sc.tap("start"); go(h, 6)
    check("a test can be started and watched from there", sc.says("Drawing on the driver display") and seen("stop") and h.limit == 20000, sc.texts())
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

    check("every tap found what it was meant for", sc.missed == ["start; on the screen: " + m.split("; on the screen: ")[1] for m in sc.missed] and len(sc.missed) == 1, sc.missed)
    check("the screens complained of nothing", not sc.warnings, sc.warnings[:5])
    if sc.blind: print("(no pictures: this Qt has nothing to grab off the screen)")
    print("\nQt %s: %s" % (qVersion(), "%d checks hold" % count if not failed else "%d of %d checks FAIL" % (len(failed), count)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
