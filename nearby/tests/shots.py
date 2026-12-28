#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Walks through the app on a PC, off the screen, as the unit would place it. The screens are the real QML and behind
them is the real logic (core/, the C code that goes into the car, built by `make pc`), hosted by tools/pchost.py.
Checks what must hold and leaves a picture of every screen in build/shots.

    python tests/shots.py         needs: make pc, pip install PySide6-Essentials (or PySide2)"""
import json
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "tests"))
import lint51  # noqa: E402
import pchost  # noqa: E402
from eyes import SHOTS, Screen, qVersion  # noqa: E402

failed = []


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)))
    if not ok:
        failed.append(what)


def main():
    shutil.rmtree(SHOTS, ignore_errors=True)
    os.makedirs(SHOTS)
    found = lint51.lint()
    check("nothing in qml/ that the unit's Qt 5.1 lacks", not found, found)

    root = tempfile.mkdtemp(prefix="nearby-test-")
    host = pchost.PcHost(pchost.options(["--root", root, "--fresh", "--slow", "0.2", "--speed", "4"]))
    sc = Screen(host)
    app = sc.core

    def debug(lat=None, lon=None, gps=None, drive=None, fail=None):
        if lat is not None:
            host.pos, host.pos_at = [lat, lon], time.time()
        if gps is not None:
            host.gps = gps
        if drive is not None:
            host.drive = drive
        if fail is not None:
            host.fail = bool(fail)

    def listed():
        return app.property("items")

    # ---- the first day: the question, and nothing goes out before the answer
    check("the first screen asks before going online", sc.until(lambda: sc.says("Go online")), sc.texts())
    sc.tap("lang:pt")
    check("the language can be chosen before anything else", sc.until(lambda: sc.says("Ficar online")), sc.texts())
    sc.wait(2.5)
    check("nothing was asked of Wikipedia before the user agreed", host.fetches == 0)
    check("the question says what is sent", sc.says("posição do carro"))
    sc.picture("1-welcome")
    sc.place(True)
    sc.picture("1-welcome-half")
    sc.place(False)

    # ---- online: the list
    sc.tap("online")
    check("the list comes", sc.until(lambda: len(listed()) > 0), sc.texts())
    items = listed()
    check("16 places: the page without a position is left out", len(items) == 16, len(items))
    check("nearest first", all(items[i]["dist"] <= items[i + 1]["dist"] for i in range(len(items) - 1)))
    check("the nearest is the ferry station, 250 to 300 m away", items[0]["title"] == "Estação Arariboia" and 230 < items[0]["dist"] < 300, (items[0]["title"], items[0]["dist"]))
    mac = [i for i in items if i["title"].startswith("Museu de Arte")][0]
    check("the museum is 1.3 km to the south", 1250 < mac["dist"] < 1400 and 170 < mac["bearing"] < 195, (mac["dist"], mac["bearing"]))
    check("distances with a comma in Portuguese", any(re.search(r"^\d,\d$", t) for t in sc.texts()) and "km" in sc.texts(), sc.texts()[:20])
    check("the dial shows every place of the list, and names its rings", sc.count("spot") == 16 and sc.says("5 km") and sc.says("10 km"), sc.count("spot"))
    check("the summary line counts them", sc.says("16 lugares em um raio de 10 km"), sc.texts()[:4])
    sc.picture("2-list")
    check("no text outside the app's area", not sc.cut_off(), sc.cut_off())

    # ---- an article
    sc.tap_text("Museu de Arte")
    check("the article opens", app.property("page") == "article" and sc.says("inaugurado em 1996"), sc.texts()[:6])
    check("it says whose text it is", sc.says("CC BY-SA 4.0"))
    sc.picture("3-article")
    check("no text outside the app's area in the article", not sc.cut_off(), sc.cut_off())
    sc.tap("back")
    check("back to the list", app.property("page") == "")

    # ---- an article without a summary
    sc.tap_text("Solar do Jambeiro")
    check("an article without a summary says so", sc.says("não tem resumo"), sc.texts()[:6])
    sc.tap("back")

    # ---- the place on the home screen
    sc.place(True)
    check("the home screen shows the nearest, how many more there are, and all of them on the dial",
          sc.says("Estação Arariboia") and sc.says("e mais 15 em até 10 km") and sc.count("spot") == 16 and sc.count("place") == 0, sc.texts())
    sc.picture("4-half")
    check("no text outside the app's area on the home screen", not sc.cut_off(), sc.cut_off())
    sc.place(False)

    # ---- the car drives: the list stays, the article does not open
    sc.tap_text("Museu de Arte")
    check("an article is open before the car moves", app.property("page") == "article")
    debug(drive=60)
    check("the app sees that the car moves", sc.until(lambda: app.property("moving"), 8))
    check("the open article closes when the car moves", app.property("page") == "")
    check("while the car drives the screen says when articles open", sc.says("Os artigos abrem com o carro parado"), sc.texts())
    sc.tap_text("Estação Arariboia")
    check("a tap on a place while driving opens nothing", app.property("page") == "" and sc.says("Pare o carro para ler"), sc.texts()[-3:])
    sc.picture("5-driving")
    debug(drive=0)
    check("it opens again when the car stands", sc.until(lambda: not app.property("moving"), 14))
    debug(lat=pchost.START[0] + 0.05, lon=pchost.START[1])       # 5.5 km in no time: the position jumped, nobody drove
    sc.wait(2.5)
    check("a jump of the position is not taken for driving", not app.property("moving"))
    debug(lat=pchost.START[0], lon=pchost.START[1])
    sc.wait(2.5)
    check("nor the jump back", not app.property("moving"))
    check("back where it was, the nearest is the ferry station again", sc.until(lambda: listed() and listed()[0]["title"] == "Estação Arariboia" and listed()[0]["dist"] < 300, 12), listed()[:1])

    # ---- settings: how far, which language
    sc.tap("settings")
    check("the distances to choose from are whole numbers", sc.says("1 km") and sc.says("5 km") and not sc.says("1,0 km"), sc.texts())
    check("the settings show where the car is", sc.says("-22.89590, -43.12400"), [t for t in sc.texts() if "22" in t])
    sc.picture("6-settings")
    sc.tap("swap")
    check("latitude and longitude can be exchanged", sc.until(lambda: sc.says("-43.12400, -22.89590"), 6), [t for t in sc.texts() if "22" in t])
    sc.tap("swap")
    check("and exchanged back", sc.until(lambda: sc.says("-22.89590, -43.12400"), 6), [t for t in sc.texts() if "22" in t])
    sc.tap("radius:1000")
    sc.tap("back")
    check("within 1 km there are fewer", sc.until(lambda: sc.says("em um raio de 1 km"), 12), sc.texts()[:4])
    n1 = listed()
    check("the line and the list agree", sc.says("1 lugar em um raio de" if len(n1) == 1 else "%d lugares em um raio de" % len(n1)), sc.texts()[:4])
    check("all of them within 1 km", 0 < len(n1) < 16 and all(i["dist"] <= 1000 for i in n1), len(n1))
    sc.tap("settings")
    sc.tap("lang:en")
    sc.tap("radius:10000")
    sc.tap("back")
    check("English articles and English words", sc.until(lambda: sc.says("Arariboia Station") and sc.says("places within 10 km"), 14), sc.texts()[:6])
    check("distances with a point in English", any(re.search(r"^\d\.\d$", t) for t in sc.texts()), sc.texts()[:20])
    sc.picture("7-english")

    # ---- no connection: the list stays and the reason is shown
    debug(fail=1)
    sc.tap("refresh")
    check("without a connection the reason is shown", sc.until(lambda: sc.says("No connection to Wikipedia"), 12), sc.texts()[:4])
    check("and the last list stays", sc.says("Arariboia Station"))
    sc.picture("8-no-connection")
    debug(fail=0)
    sc.tap("refresh")
    check("with the connection back the reason goes", sc.until(lambda: not sc.says("No connection to Wikipedia"), 30), sc.texts()[:4])

    # ---- an answer that is not a list: Wikipedia's own "no"
    host.override = pchost.framed(b'{"error":{"code":"invalid-coord","info":"Invalid coordinate provided"},"servedby":"test"}', 0)
    sc.tap("refresh")
    check("when Wikipedia refuses, the app says so", sc.until(lambda: sc.says("Wikipedia did not accept the request"), 12), sc.texts()[:4])
    host.override = None
    sc.tap("refresh")
    check("a good answer clears it", sc.until(lambda: not sc.says("Wikipedia did not accept the request"), 30), sc.texts()[:4])
    tries = host.fetches
    host.override = pchost.framed(b'{"query":{"pages":[{"title":"cut', 0)
    sc.tap("refresh")
    check("half an answer is refused, and the list that was there stays", sc.until(lambda: sc.says("Wikipedia did not accept the request"), 12) and sc.says("Arariboia Station") and host.fetches == tries + 1,
          (sc.texts()[:4], host.fetches - tries))
    host.override = None
    sc.tap("refresh")
    check("and the next good answer clears that too", sc.until(lambda: not sc.says("Wikipedia did not accept the request"), 30), sc.texts()[:4])

    # ---- a unit that does not give its position
    sc.tap("settings")
    sc.tap("offline")
    check("offline: the question again", sc.until(lambda: sc.says("Go online")))
    debug(gps="missing")
    sc.tap("online")
    check("a unit without a position says so", sc.until(lambda: sc.says("does not give apps its position")), sc.texts())
    sc.picture("9-no-position")
    debug(gps="asked")
    check("while the position is awaited it says so", sc.until(lambda: sc.says("Waiting for the car's position")), sc.texts())

    # ---- for the log: what the engine's own arithmetic gives, asked once, and the first places by the old formulas
    with open(os.path.join(root, "nearby.log"), encoding="utf-8") as f:
        maths = [ln for ln in f.read().splitlines() if ln.startswith("[maths]")]
    asked = [ln for ln in maths if ln[8:10].isdigit() and ln[10] == " " and " questions answered, " not in ln]
    check("the screens asked their engine its questions once, and on this PC every answer was the expected one",
          len(asked) == host.core.c.nb_probe_count() and all(ln.endswith(" ok") for ln in asked) and sum(", 0 wrong: " in ln for ln in maths) == 1,
          [ln for ln in maths if not ln.endswith(" ok")][:3])
    places = [ln for ln in maths if ln.startswith("[maths] place ")]
    check("the first places of at most three lists were compared with the old formulas: 100 % and 0 degrees here",
          0 < len(places) <= 15 and all(ln.endswith("the 0.2.0 distance is 100 % of the shown one, its direction 0 degrees off") for ln in places), places[:2])
    check("no line of that holds a coordinate", not any(re.search(r"\d\.\d{3,}", ln) for ln in places), places[:2])

    check("every tap of this walk found what it was to tap", not sc.missed, sc.missed[:3])
    check("the screens gave no warnings", not sc.warnings, sc.warnings[:6])
    check("answers framed in each of the three ways a server has were taken", min(host.read) >= 1, host.read)
    check("the logic holds no more than its one answer in memory", host.core.allocations() <= 1, host.core.allocations())
    check("the settings were written", os.path.isfile(os.path.join(root, "settings.txt")), os.listdir(root))
    print("\n%d failed" % len(failed) if failed else "\nall of it holds on Qt %s; %s" % (qVersion(), "no pictures: this Qt cannot grab them off the screen" if sc.blind else "pictures in " + os.path.relpath(SHOTS, HERE)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
