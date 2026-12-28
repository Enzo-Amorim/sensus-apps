# SPDX-License-Identifier: MIT
"""The test's hands and eyes on the app's screens: a Qt window that is never shown, with qml/main.qml in it, the
app's logic behind it (tools/pchost.py), and ways to read what is on the screen and to tap it. tests/shots.py uses it."""
import json
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.*=false")
try:                                    # Qt 6, or Qt 5.15 (PySide2, Python up to 3.10): the older one is nearer to the unit's Qt 5.1
    from PySide6.QtCore import QEventLoop, QPoint, Qt, QTimer, QUrl, qVersion  # noqa: E402
    from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication  # noqa: E402
    from PySide6.QtQml import QQmlComponent  # noqa: E402
    from PySide6.QtQuick import QQuickView  # noqa: E402
    from PySide6.QtTest import QTest  # noqa: E402
except ImportError:
    os.environ.setdefault("QT_QUICK_BACKEND", "software")      # off the screen, Qt 5 has no OpenGL
    from PySide2.QtCore import QEventLoop, QPoint, Qt, QTimer, QUrl, qVersion  # noqa: E402
    from PySide2.QtGui import QFont, QFontDatabase, QGuiApplication  # noqa: E402
    from PySide2.QtQml import QQmlComponent  # noqa: E402
    from PySide2.QtQuick import QQuickView  # noqa: E402
    from PySide2.QtTest import QTest  # noqa: E402


HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(HERE, "build", "shots" if qVersion().startswith("6") else "shots-qt5")
if os.environ.get("SHOW_FONTS"):        # pictures in typefaces that are not ours stay out of the project
    SHOTS = os.path.join(tempfile.gettempdir(), "nearby-shots")


# The test's eyes: a piece of QML that walks the visible items and answers in JSON. Reading the items from Python
# goes wrong with PySide2, and in here the same code serves Qt 5 and Qt 6.
EYES = b"""
import QtQuick 2.0
QtObject {
    property Item root
    property string ask
    property string answer
    function seen(i, out) {
        if (!i.visible || i.opacity <= 0) return out
        out.push(i)
        var c = i.children
        for (var k = 0; k < c.length; k++) seen(c[k], out)
        return out
    }
    function isText(i) { return typeof i.text === "string" && i.text !== "" && i.font !== undefined }
    function app() { var c = root.children; for (var k = 0; k < c.length; k++) if (c[k].instead !== undefined) return c[k]; return null }
    function spot(i) {
        // scrolls the list around the item so that it can be tapped, as a finger would
        var f = i.parent
        while (f && f.contentY === undefined) f = f.parent
        if (f) {
            var y = i.mapToItem(f, 0, i.height / 2).y
            if (y < 40 || y > f.height - 60) {
                var top = f.originY || 0        // a list with a header begins above 0
                f.contentY = Math.max(top, Math.min(Math.max(top, top + f.contentHeight - f.height), f.contentY + y - f.height / 2))
            }
        }
        var p = i.mapToItem(root, i.width / 2, i.height / 2)
        return [Math.round(p.x), Math.round(p.y)]
    }
    function run(q) {
        var all = seen(root, []), k, out = []
        if (q.op === "texts") { for (k = 0; k < all.length; k++) if (isText(all[k])) out.push(all[k].text); return out }
        if (q.op === "count") { for (k = 0; k < all.length; k++) if (all[k].objectName === q.name) out.push(1); return out.length }
        if (q.op === "name") { for (k = 0; k < all.length; k++) if (all[k].objectName === q.name) return spot(all[k]); return null }
        if (q.op === "words") { for (k = 0; k < all.length; k++) if (isText(all[k]) && all[k].text.indexOf(q.words) >= 0) return spot(all[k]); return null }
        if (q.op === "app") { var v = app()[q.prop]; return v === undefined ? null : v }
        if (q.op === "cut") {
            // texts that stand outside the app's area
            for (k = 0; k < all.length; k++) {
                var i = all[k]
                if (!isText(i) || i.width <= 0) continue
                var x = i.mapToItem(root, 0, 0).x
                if (x < root.placeX || x + Math.min(i.width, i.contentWidth || 0) > root.placeX + 748) out.push(i.text.substring(0, 40))
            }
            return out
        }
        return null
    }
    onAskChanged: answer = JSON.stringify(run(JSON.parse(ask)))
}
"""


class App:
    """the app's own properties (qml/App.qml), read through the eyes"""

    def __init__(self, screen):
        self.screen = screen

    def property(self, name):
        return self.screen.see(op="app", prop=name)


class Screen:
    """the window that is never shown, the screens in it, and the app's logic behind them"""

    def __init__(self, host):
        self.qt = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
        self.qt.setFont(QFont("Open Sans"))
        for name in sorted(os.listdir(os.environ["SHOW_FONTS"])) if os.environ.get("SHOW_FONTS") else []:
            if name.lower().endswith(".ttf"):   # SHOW_FONTS=a folder of typefaces: a closer look for whoever has the unit's
                QFontDatabase.addApplicationFont(os.path.join(os.environ["SHOW_FONTS"], name))
        self.warnings = []                      # what the screens complain of while they run, as texts
        self.blind = False
        self.missed = []                        # taps that found nothing to tap
        self.view = QQuickView()
        self.view.engine().warnings.connect(lambda found: self.warnings.extend(e.toString() for e in found))
        self.view.setSource(QUrl.fromLocalFile(os.path.join(HERE, "qml", "main.qml")))
        self.plane = self.view.rootObject()
        if self.plane is None or self.view.errors():
            raise SystemExit("qml/main.qml: " + "\n".join(e.toString() for e in self.view.errors()))
        self.part = QQmlComponent(self.view.engine())
        self.part.setData(EYES, QUrl())
        self.eyes = self.part.create()
        if self.eyes is None:
            raise SystemExit("the test's own QML: " + "\n".join(e.toString() for e in self.part.errors()))
        self.eyes.setParent(self.view)          # it lives as long as the window
        self.eyes.setProperty("root", self.plane)
        self.asked = 0
        self.core = App(self)
        self.view.resize(768, 1024)
        self.place(False)
        self.view.show()
        self.host = host
        host.attach(self.plane)
        self.beats = QTimer()
        self.beats.timeout.connect(host.beat)
        self.beats.start(250)

    def place(self, tile):
        """puts the app where the unit would: the place on the home screen, or the full screen"""
        where = dict(placeX=8, placeY=499, placeWidth=748, placeHeight=397, banner=179, full=0) if tile else \
            dict(placeX=10, placeY=84, placeWidth=748, placeHeight=856, banner=0, full=1)
        for name, value in where.items():
            self.plane.setProperty(name, value)
        self.wait(0.3)

    def wait(self, s):
        """lets time pass for the screens: timers, animations and the host's beats go on"""
        loop = QEventLoop()
        QTimer.singleShot(int(s * 1000), loop.quit)
        (loop.exec if hasattr(loop, "exec") else loop.exec_)()

    def until(self, what, seconds=12):
        """asks ten times a second until the answer is yes; False when the time is over"""
        import time
        end = time.monotonic() + seconds
        while not what():
            if time.monotonic() >= end:
                return False
            self.wait(0.1)
        return True

    def see(self, **q):
        self.asked += 1
        q["n"] = self.asked                     # never the same question twice: the answer comes when the text changes
        self.eyes.setProperty("ask", json.dumps(q))
        return json.loads(self.eyes.property("answer"))

    def count(self, name):
        return self.see(op="count", name=name)

    def texts(self):
        return self.see(op="texts")

    def says(self, words):
        """whether a text that can be seen contains these words"""
        return any(words in t for t in self.texts())

    def finger(self, **ask):
        """A finger on the middle of the item that the question to the eyes finds. The eyes scroll a list to the item
        first, so they are asked twice. False when there is no such item; self.missed then says which."""
        spot = self.see(**ask)
        if spot is not None:
            self.wait(0.2)
            spot = self.see(**ask)
        if spot is None:
            self.missed.append("%s; on the screen: %s" % (ask.get("name") or ask.get("words"), " | ".join(self.texts()[:12])))
            return False
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(spot[0], spot[1]))
        self.wait(0.4)
        return True

    def tap(self, name):
        """taps the item with this objectName, waiting up to 6 s for it"""
        self.until(lambda: self.count(name) > 0, 6)
        return self.finger(op="name", name=name)

    def tap_text(self, words):
        """taps the text that has these words in it"""
        return self.finger(op="words", words=words)

    def picture(self, name):
        """the app's place as a PNG in SHOTS. Qt 5 off the screen has nothing to grab: self.blind says so, and the
        checks, which read the items, are not touched by it."""
        self.wait(0.3)
        box = [self.plane.property(k) for k in ("placeX", "placeY", "placeWidth", "placeHeight")]
        shot = self.view.grabWindow().copy(*box)
        if shot.isNull() or not shot.save(os.path.join(SHOTS, name + ".png")):
            self.blind = True

    def cut_off(self):
        """texts that stand outside the app's area"""
        return self.see(op="cut")
