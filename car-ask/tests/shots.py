#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Walks through the app's screens on a PC, off the screen, as the unit would place them, over the make-believe host of
tools/pchost.py. Checks what must hold and leaves a picture of every screen in build/shots.

    python tests/shots.py         needs: pip install PySide6-Essentials (or PySide2)"""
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
    if not ok: failed.append(what)


# end -> the large words, and a piece of the sentence under them
SAYS = {"no-module": ("No answer", "(10060)"), "shut": ("No answer", "this door is shut"), "firewall": ("No answer", "own firewall"), "mute": ("No answer", "nobody speaks"), "silent": ("No answer", "no value comes back"),
        "stranger": ("No answer", "from the centre screen (0x00)"), "no-way": ("No answer", "does not pass the question on"), "refuses": ("No answer", "says no (0x31)"), "closed": ("No answer", "closed the conversation"),
        "garbled": ("No answer", "makes no sense"), "drives": ("Car moves", "for a parked car"), "stopped": ("Stopped", "Stopped."),
        "busy": ("Line taken", "The line is taken."), "not-wanted": ("No answer", "The line is free, but the car closed the conversation.")}


def main():
    shutil.rmtree(SHOTS, ignore_errors=True)
    os.makedirs(SHOTS)
    found = lint51.lint()
    check("nothing in qml/ that the unit's Qt 5.1 lacks", not found, found)
    host = pchost.PcHost()
    sc = Screen(host)
    host.beat = lambda: None                             # the test moves the story on, not the clock
    step = lambda: pchost.PcHost.beat(host)

    def looks(name):
        sc.wait(0.2)
        cut = sc.cut_off()
        check(name + ": nothing is cut off or touches", not cut, cut)
        sc.picture(name)

    for tile in (False, True):
        where = "tile-" if tile else ""
        host.show(pchost.REST)
        sc.place(tile)
        asks = host.asks
        check(where + "at rest it says it is ready, and what it will do", sc.large() == "Ready" and sc.says("changes nothing") and sc.says("Parked"), sc.texts())
        looks(where + "1-ready")
        check(where + "the button asks", sc.tap("go") and host.asks == asks + 1, sc.missed)
        check(where + "while it asks it says so", sc.large() == "Asking", sc.texts())
        sc.tap("go")
        check(where + "a second tap meanwhile does nothing", host.asks == asks + 1)
        for _ in range(3): step(); sc.wait(0.1)
        looks(where + "2-asking")
        step(); step(); sc.wait(0.1)
        check(where + "values: the large words, and how often", sc.large() == "It answered" and sc.says("14 answers a second") and sc.says("48 ms"), sc.texts())
        if not tile:
            t = sc.texts()
            want = ["0.0 km/h", "800.0 rpm", "50.0 \u00b0C", "100.0 kPa", "50.1 %", "14.4 V"]
            check("the six values as a person reads them", [x for x in t if x in want] == want, t)
        looks(where + "3-answers")
        for end, (large, words) in SAYS.items():
            host.show(pchost.ENDS[end])
            sc.wait(0.1)
            check(where + end + ": " + large + ", and why", sc.large() == large and sc.says(words), sc.texts())
            looks(where + "4-" + end)
        for name, words in (("busy", "The line is taken. Waiting."), ("again", "once more in 10 seconds")):
            host.show(pchost.WAITS[name])
            sc.wait(0.1)
            check(where + "while it waits, " + name, sc.large() == "Waiting" and sc.says(words), sc.texts())
            looks(where + "5-waiting-" + name)
        host.show(pchost.state(asked=1, end=7, step=2))
        sc.wait(0.1)
        check(where + "closed with no word from the module: says so", sc.says("did not say if the line is free"), sc.texts())
        looks(where + "5-closed-unknown")
        host.show(pchost.ENDS["stopped"])
        check(where + "it can be asked again", sc.says("Ask again") and sc.tap("go") and host.asks == asks + 2)
    host.show(pchost.REST)
    sc.place(False)
    cold = pchost.state(asked=1, end=1, step=6, values=6)
    for tenths, words in ((-400, "-40.0 \u00b0C"), (-5, "-0.5 \u00b0C"), (5, "0.5 \u00b0C"), (0, "0.0 \u00b0C")):
        cold["rows"][2]["t"] = tenths
        host.said = None
        host.show(cold)
        sc.wait(0.1)
        check("a value of %d tenths reads %s" % (tenths, words), words in sc.texts(), sc.texts())
    for junk in ("", "{", "null", "[]", '{"rows":5}', '{"rows":[{}],"asked":1,"end":99}'):
        sc.plane.setProperty("stateJson", junk)
        sc.wait(0.05)
    check("no complaint of the screens, junk included", not sc.warnings, sc.warnings[:3])
    check("every tap found its button", not sc.missed, sc.missed)
    print("Qt %s: %d checks, %d failed%s" % (qVersion(), count, len(failed), "; no pictures (Qt 5 off the screen)" if sc.blind else ""))
    sys.stdout.flush()
    os._exit(1 if failed else 0)


if __name__ == "__main__":
    main()
