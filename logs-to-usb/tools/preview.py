#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Shows the app in a window on a PC: the real screens (qml/) over the real logic (core/, through tools/pchost.py),
with a make-believe unit that holds a few logs and a stick (tools/fakeunit.py). Nothing on this PC is read or written.

    make pc                                   once, and after every change in core/: the logic as a library for the PC
    python3 tools/preview.py                  the app in full screen (748 x 856)
    python3 tools/preview.py --half           the place on the home screen (748 x 397)
    python3 tools/preview.py --no-stick       no stick is in;  --no-logs: nothing to save;  --full: the stick runs full
    python3 tools/preview.py --many           sixty more folders, more than the list names

The window shows the app's place only, not the unit's whole screen. Key H changes between the two sizes, and the
app's own "List" button makes it full. --help lists the options of tools/pchost.py.

Needs PySide6 (pip install PySide6-Essentials) or, failing that, PySide2.
"""
import os
import signal
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
FULL, HALF = (748, 856), (748, 397)


def main(argv):
    half = "--half" in argv
    rest = [a for a in argv if a != "--half"]
    if "-h" in rest or "--help" in rest:
        print(__doc__)
    try:
        from PySide6.QtCore import Qt, QTimer, QUrl
        from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication
        from PySide6.QtQuick import QQuickView
    except ImportError:
        try:
            from PySide2.QtCore import Qt, QTimer, QUrl
            from PySide2.QtGui import QColor, QFont, QFontDatabase, QGuiApplication
            from PySide2.QtQuick import QQuickView
        except ImportError:
            raise SystemExit("the preview needs Qt for Python: pip install PySide6-Essentials (or PySide2)")
    import pchost

    host = pchost.PcHost(pchost.options(rest))          # ends here with a line when the logic is not built: make pc

    class Window(QQuickView):
        """the app's place and nothing around it"""

        def __init__(self):
            super().__init__()
            self.setTitle("Logs to USB - preview (H: home screen / full screen)")
            self.setColor(QColor("#000000"))
            self.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
            self.setSource(QUrl.fromLocalFile(os.path.join(HERE, "qml", "main.qml")))
            self.root = self.rootObject()
            if self.root is None or self.errors():
                raise SystemExit("qml/main.qml: " + "\n".join(e.toString() for e in self.errors()))
            self.root.wantsFullScreen.connect(lambda: self.place(False))
            self.half = None

        def place(self, half):
            self.half = half
            width, height = HALF if half else FULL
            for name, value in (("placeX", 0), ("placeY", 0), ("placeWidth", width), ("placeHeight", height), ("banner", 0), ("full", 0 if half else 1)):
                self.root.setProperty(name, value)
            self.resize(width, height)

        def keyPressEvent(self, event):
            if event.key() == Qt.Key.Key_H:
                self.place(not self.half)
            else:
                super().keyPressEvent(event)

    app = QGuiApplication(sys.argv[:1])
    app.setFont(QFont("Open Sans"))                     # the font the screens were laid out with; another one serves if it is missing
    fonts = os.environ.get("SHOW_FONTS")               # a folder of typefaces, for whoever has the unit's own
    for name in sorted(os.listdir(fonts)) if fonts else []:
        if name.lower().endswith(".ttf"):
            QFontDatabase.addApplicationFont(os.path.join(fonts, name))
    signal.signal(signal.SIGINT, signal.SIG_DFL)        # Ctrl+C in the terminal ends it
    window = Window()
    window.place(half)
    host.attach(window.root)
    beats, ticks = QTimer(), QTimer()
    beats.timeout.connect(host.beat)
    beats.start(500)
    ticks.timeout.connect(host.tick)
    ticks.start(20)
    if os.environ.get("SHOW_AT"):                       # "40,60": where on the PC's screen the window stands
        window.setPosition(*(int(v) for v in os.environ["SHOW_AT"].split(",")))
    window.show()
    return (app.exec if hasattr(app, "exec") else app.exec_)()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
