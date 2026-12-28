#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Looks in qml/*.qml and qml/*.js for what the head unit does not have.

The unit runs Qt 5.1: its screens are QtQuick 2.0 and its JavaScript is ES5. A PC with Qt 5.15 or Qt 6 shows a file that
uses something newer without a word, and the unit shows nothing. So what is known to be newer is looked for by name.
This is a list of known things, not a Qt 5.1: what is not on the list passes.

    python3 tools/lint51.py                prints "file:line: what" for each and ends with 1; with none, one line and 0
    python3 tools/lint51.py --self-test    tries a sample of every construct it knows, and look-alikes that are harmless

    import lint51; lint51.lint()           the same lines as a list

Comments and the insides of texts are not read: the app's own words may say "let" and "class" as they like.
"""
import bisect
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QML = os.path.join(HERE, "qml")
NOTHING = "nothing the unit's Qt 5.1 lacks was found in qml/"


# ---- the code without its comments and without the insides of its texts ----

REGEX_AFTER = set("(,=:[!&|?{};+-*%<>~^")
REGEX_AFTER_WORD = {"return", "typeof", "case", "do", "else", "in", "instanceof", "new", "delete", "void", "throw"}


class Bare:
    """A source text in which every comment is blanks and every text literal is a pair of quotes with blanks between:
    as long as the source and with the same lines. Regular expressions become such pairs too and are kept apart."""

    def __init__(self, text):
        self.text = text
        self.code = list(text)
        self.templates = []                 # where a template string begins
        self.regexes = []                   # (where, body, flags, where it ends)
        self.walk()
        self.code = "".join(self.code)
        self.starts = [0] + [m.end() for m in re.finditer("\n", text)]

    def line(self, at):
        return bisect.bisect_right(self.starts, at)

    def blank(self, a, b):
        for k in range(a, min(b, len(self.code))):
            if self.code[k] != "\n":
                self.code[k] = " "

    def walk(self):
        t, n, i = self.text, len(self.text), 0
        last, glued = "", False             # the last thing that was not a blank; whether it doubled a + or a -
        while i < n:
            c = t[i]
            if t.startswith("//", i):
                j = t.find("\n", i)
                j = n if j < 0 else j
                self.blank(i, j)
                i = j
            elif t.startswith("/*", i):
                j = t.find("*/", i + 2)
                j = n if j < 0 else j + 2
                self.blank(i, j)
                i = j
            elif c in "\"'":
                j = i + 1
                while j < n and t[j] != c and t[j] != "\n":
                    j += 2 if t[j] == "\\" else 1
                self.blank(i + 1, j)
                i, last = j + 1, '"'
            elif c == "`":
                j = i + 1
                while j < n and t[j] != "`":
                    j += 2 if t[j] == "\\" else 1
                self.templates.append(i)
                self.blank(i, j + 1)
                i, last = j + 1, '"'
            elif c == "/" and (last == "" or last in REGEX_AFTER_WORD or (last in REGEX_AFTER and not glued)) and self.regex(i):
                i, last = self.regexes[-1][3], '"'
            elif c.isalnum() or c in "_$":
                j = i
                while j < n and (t[j].isalnum() or t[j] in "_$"):
                    j += 1
                i, last = j, t[i:j]
            else:
                if not c.isspace():
                    glued = c in "+-" and last == c and t[i - 1] == c
                    last = c
                i += 1

    def regex(self, i):
        """the end of the regular expression that begins here, or 0 when it is a division after all"""
        t, n, j, group = self.text, len(self.text), i + 1, False
        while j < n and t[j] != "\n" and (group or t[j] != "/"):
            if t[j] == "\\":
                j += 1
            elif t[j] == "[":
                group = True
            elif t[j] == "]":
                group = False
            j += 1
        if j >= n or t[j] != "/" or j == i + 1:
            return 0
        k = j + 1
        while k < n and t[k].isalpha():
            k += 1
        self.regexes.append((i, t[i + 1:j], t[j + 1:k], k))
        self.blank(i, k)
        self.code[i] = self.code[k - 1] = '"'
        return k


class Nest:
    """Which QML object a place of a .qml file belongs to: `Rectangle {` and `NumberAnimation on x {` open an object,
    `anchors {` a group of its properties, any other brace a piece of JavaScript."""

    OBJECT = re.compile(r"(?:^|[^\w.])([A-Z]\w*(?:\.[A-Z]\w*)*)(?:\s+on\s+[\w.]+)?\s*$")
    GROUP = re.compile(r"(?:^|[;{}\n])\s*[a-z_][\w.]*\s*$")

    def __init__(self, code):
        self.at, self.what = [0], [("", "")]
        stack = []
        for m in re.finditer(r"[{}]", code):
            if m.group() == "{":
                before = code[max(0, m.start() - 160):m.start()]
                named = self.OBJECT.search(before)
                inside_js = bool(stack) and stack[-1][0] == "js"
                if named and not inside_js:
                    stack.append(("object", named.group(1)))
                elif self.GROUP.search(before) and not inside_js:
                    stack.append(("group", ""))
                else:
                    stack.append(("js", ""))
            elif stack:
                stack.pop()
            kind = stack[-1][0] if stack else ""
            owner = next((name for k, name in reversed(stack) if k == "object"), "")
            self.at.append(m.end())
            self.what.append((kind, owner))

    def of(self, at):
        """(what the innermost brace around this place is: "object", "group", "js" or "", the type of the object around)"""
        return self.what[bisect.bisect_right(self.at, at) - 1]


# ---- what is looked for ----

RULES = []      # (kinds, compiled pattern, what, [(kind, sample, what it must be reported as)], judge or None)


def rule(kinds, pattern, what, samples, judge=None):
    """kinds: "qml", "js" or "qml js". what: may hold %s for the first group of the match. samples: texts in which the
    rule must find something; one of the kind "qml" is put into an Item. judge(kind of brace, type of object) -> bool
    limits a rule to places in a .qml file."""
    kind = kinds.split()[0]
    filled = []
    for s in samples if isinstance(samples, list) else [samples]:
        name, s = s if isinstance(s, tuple) else (None, s)
        filled.append((kind, s, what % name if name else what))
    RULES.append((kinds.split(), re.compile(pattern, re.M), what, filled, judge))


def family(kinds, pattern, names, what, sample, judge=None):
    """one rule for several names: %s in the pattern is their list, in the sample and in `what` each of them"""
    rule(kinds, pattern % "|".join(re.escape(n) for n in names), what, [(n, sample % n) for n in names], judge)


def in_object(kind, owner):
    return kind in ("object", "group")


def only_in(*types):
    return lambda kind, owner: kind in ("object", "group") and owner in types


def not_in(*types):
    return lambda kind, owner: kind in ("object", "group") and owner not in types


ES = "js qml"
# the language: ES5 only
rule(ES, r"\b(let|const)\s+(?=[A-Za-z_$\[{])", "%s: ES6, the unit's JavaScript is ES5 (var)",
     [("let", "function f() { let a = 1; return a }"), ("const", "function f() { const a = 1; return a }")])
rule(ES, r"=>", "arrow function: ES6 (function (a) { ... })", "function f(l) { return l.map(x => x * 2) }")
rule(ES, r"\bfunction\b[^(){};]*\([^)]*=", "default value of a parameter: ES6", "function f(a, b = 2) { return a + b }")
rule(ES, r"\b(?:var|let|const)\s*[\[{]|\bfunction\b[^(){};]*\([^)]*[\[{]", "destructuring: ES6",
     ["function f(o) { var { a, b } = o; return a + b }", "function f(o) { var [a, b] = o; return a + b }", "function f({ a, b }) { return a + b }"])
rule(ES, r"\bfor\s*\(\s*(?:(?:var|let|const)\s+)?[\w$]+\s+of\b", "for-of: ES6 (for with an index)", "function f(l) { for (var x of l) g(x) }")
rule(ES, r"\.\.\.", "spread or rest (...): ES6", ["function f(l) { return g(...l) }", "function f(a, ...more) { return more }"])
rule(ES, r"\bclass\s+[A-Za-z_$][\w$]*\s*(?:extends\b[^{]*)?\{", "class: ES6", ["class A { }", "class B extends A { }"])
family(ES, r"\bnew\s+(%s)\b", ["Map", "Set", "WeakMap", "WeakSet", "Promise", "Proxy"], "%s: ES6 (an object or a list)", "function f() { return new %s() }")
family(ES, r"\b(%s)\s*[.(]", ["Symbol", "Reflect", "Promise", "BigInt"], "%s: ES6 or later", "function f() { return %s.x }")
rule(ES, r"\bglobalThis\b", "globalThis: ES2020", "function f() { return globalThis }")
# the engine's own arithmetic: in a car (IHU 3.2, 27 Dec 2026) distances worked out with it came out wrong, so what is
# shown is worked out by Wiki.js's own functions; only Probe.js, which asks the engine for the log, may call these
MATHS_WHAT = "Math.%s: the unit's engine is not trusted with it (Wiki.js: root, sine, cosine, arcsine, angle, PI); only Probe.js may"
family(ES, r"\bMath\s*\.\s*(%s)\b", ["sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sqrt", "pow", "exp", "log", "PI"],
       MATHS_WHAT, "function f(a) { return Math.%s(a) }")
MATHS_ALLOWED_IN = "Probe.js"
rule(ES, r"\.includes\s*\(", "includes() of a text or a list: later than ES5 (indexOf(x) >= 0)", "function f(s) { return s.includes(1) }")
family(ES, r"\.(%s)\s*\(", ["startsWith", "endsWith", "repeat", "padStart", "padEnd", "trimStart", "trimEnd", "codePointAt",
                           "normalize", "matchAll", "replaceAll", "at"],
       "String.%s(): later than ES5 (indexOf, slice, a loop)", "function f(s) { return s.%s(1) }")
family(ES, r"(?<!\bObject)\.(%s)\s*\(", ["find", "findIndex", "findLast", "findLastIndex", "flat", "flatMap", "copyWithin", "entries", "values"],
       "Array.%s(): later than ES5 (a loop)", "function f(l) { return l.%s(g) }")
rule(ES, r"\.fill\s*\(\s*[^)\s]", "Array.fill(): ES6 (a loop)", "function f(l) { return l.fill(0) }")
rule(ES, r"(?<!\bObject)\.keys\s*\(", "Array.keys(): ES6 (a loop)", "function f(l) { return l.keys() }")
family(ES, r"\bArray\.(%s)\s*\(", ["from", "of"], "Array.%s(): ES6", "function f(l) { return Array.%s(l) }")
family(ES, r"\bObject\.(%s)\s*\(", ["assign", "entries", "values", "fromEntries", "is", "setPrototypeOf", "getOwnPropertySymbols"],
       "Object.%s(): later than ES5 (for-in)", "function f(o) { return Object.%s(o) }")
family(ES, r"\bNumber\.(%s)\b", ["isInteger", "isFinite", "isNaN", "isSafeInteger", "parseFloat", "parseInt", "EPSILON", "MAX_SAFE_INTEGER", "MIN_SAFE_INTEGER"],
       "Number.%s: ES6", "function f(v) { return Number.%s }")
family(ES, r"\bMath\.(%s)\s*\(", ["trunc", "sign", "cbrt", "log2", "log10", "log1p", "expm1", "hypot", "fround", "imul", "clz32",
                                  "sinh", "cosh", "tanh", "asinh", "acosh", "atanh"],
       "Math.%s(): ES6", "function f(v) { return Math.%s(v) }")
rule(ES, r"\?\?", "??: ES2020 (a === undefined || a === null ? b : a)", ["function f(a, b) { return a ?? b }", "function f(a, b) { a ??= b }"])
rule(ES, r"\?\.(?!\d)", "?.: ES2020 (a && a.b)", ["function f(a) { return a?.b }", "function f(a) { return a?.[0] }"])
rule(ES, r"%", "%: the unit's engine gets the rest of a division wrong once it has compiled the function; only Probe.js may",
     "function f(a) { return a % 8 }")
rule(ES, r"\*\*", "**: ES2016 (Math.pow)", "function f(a) { return a ** 2 }")
rule(ES, r"\basync\s+function\b|\basync\s*\(|\bawait\s+[\w$(]", "async or await: ES2017", ["async function f() { }", "function f() { await g() }"])
rule(ES, r"\bfunction\s*\*|\byield\b", "generator: ES6", ["function* f() { }", "function f() { yield 1 }"])
rule(ES, r"\bcatch\s*\{", "catch without a name: ES2019 (catch (e))", "function f() { try { g() } catch { } }")
rule(ES, r"\b0[bBoO][0-9]+\b", "binary or octal number: ES6", ["var a = 0b101", "var a = 0o17"])
rule("js", r"^[ \t]*(?:import|export)\b", "import/export: ES6 modules (.import \"file.js\" as Name)", ["import { a } from \"./a.js\"", "export function f() { }"])
rule("js", r"^[ \t]*\.pragma\s+(?!library\b)\w+", ".pragma other than library", ".pragma strict")

# QML: the language of QtQuick 2.0
rule("qml", r"\bon[A-Z]\w*\s*:\s*function\b", "signal handler written as a function: Qt 5.15 (onX: { ... })", "MouseArea { onClicked: function(mouse) { } }")
rule("qml", r"\bfunction\s+on[A-Z]\w*\s*\(", "function as a handler in Connections: Qt 5.15 (onX: { ... })", "Connections { target: a; function onDone() { } }",
     only_in("Connections"))
rule("qml", r"^[ \t]*component\s+[A-Z]\w*\s*:", "inline component: Qt 5.15 (a file of its own)", "component Dot: Rectangle { }")
rule("qml", r"^[ \t]*required\s+\w", "required property: Qt 5.15", ["required property int n", "required model"])
rule("qml", r"^[ \t]*pragma\s+\w+", "pragma: Qt 5.2 and later", "pragma Singleton")
rule("qml", r"^[ \t]*enum\s+[A-Z]\w*\s*\{", "enum in QML: Qt 5.10", "enum Way { Up, Down }")
rule("qml", r"\bfunction\b[^(){};]*\([^)]*:|\bfunction\b[^(){};]*\([^)]*\)\s*:\s*[\w.<>]+\s*\{|\bsignal\s+\w+\s*\([^)]*:",
     "type written after a name (a: int): Qt 5.15 and later", ["function f(a: int) { }", "function f(a): int { return a }", "signal done(code: int)"])

# QML: types that QtQuick 2.0 does not have
family("qml", r"\b(%s)\b(?=\s*(?:\{|\.[a-z]|on\s))",
       ["Window", "Screen", "Shortcut", "TextMetrics", "FontMetrics", "OpacityAnimator", "XAnimator", "YAnimator", "ScaleAnimator", "RotationAnimator",
        "UniformAnimator", "TapHandler", "DragHandler", "PinchHandler", "PointHandler", "HoverHandler", "WheelHandler", "TableView", "Instantiator",
        "DelegateModel", "ObjectModel", "LoggingCategory", "EnterKey", "GraphicsInfo", "OpenGLInfo", "PathMove", "PathPolyline", "PathAngleArc"],
       "%s: not a type of QtQuick 2.0", "%s { }")

# QML: properties, signals and functions that came after QtQuick 2.0
family("qml", r"\b(%s)\b",
       ["containsPress", "mipmap", "renderType", "activeFocusOnTab", "autoTransform", "sourceClipRect", "scrollGestureEnabled", "pressAndHoldInterval",
        "containmentMask", "displayMarginBeginning", "displayMarginEnd", "headerPositioning", "footerPositioning", "keyNavigationEnabled", "reuseItems",
        "boundsMovement", "synchronousDrag", "hoveredLink", "onLinkHovered", "fontInfo", "MarkdownText", "overwriteMode", "preeditText",
        "tabStopDistance", "restoreMode", "grabToImage", "mapToGlobal", "mapFromGlobal", "nextItemInFocusChain", "onShortcutOverride",
        "AutoFlickIfNeeded"],
       "%s: later than QtQuick 2.0", "property var v: a.%s")
family("qml", r"\b(%s)\s*:", ["padding", "leftPadding", "rightPadding", "topPadding", "bottomPadding"], "%s: Qt 5.6", "Text { %s: 4 }", in_object)
family(ES, r"\bQt\.(%s)\b", ["callLater", "styleHints", "colorEqual", "hsva", "exit", "uiLanguage", "alpha", "color", "labs"],
       "Qt.%s: later than Qt 5.1", "function f() { return Qt.%s }")
family("qml", r"\bfont\.(%s)\b", ["hintingPreference", "kerning", "preferShaping", "styleName", "features", "variableAxes"],
       "font.%s: later than QtQuick 2.0", "Text { font.%s: 1 }")
rule("qml", r"\benabled\s*:", "enabled outside a MouseArea: Item.enabled is not counted on with QtQuick 2.0 (visible, or a MouseArea's own enabled)",
     ["Item { enabled: false }", "Rectangle { enabled: a.b }"], not_in("MouseArea", "PinchArea", "MultiPointTouchArea", "Behavior"))
rule("qml", r"\bantialiasing\s*:", "antialiasing outside a Rectangle: QtQuick 2.1", "Text { antialiasing: true }", not_in("Rectangle"))
rule("qml", r"\bdelayed\s*:", "Binding.delayed: Qt 5.8", "Binding { delayed: true }", only_in("Binding"))
rule("qml", r"\bonFinished\s*:", "an animation's finished(): Qt 5.12 (onStopped, onRunningChanged)", "NumberAnimation { onFinished: g() }",
     lambda kind, owner: kind == "object" and (owner.endswith("Animation") or owner.endswith("Action")))

OWN = re.compile(r"\bproperty\s+[\w.<>]+\s+$")
IMPORT_OK = re.compile(r"""\.?import\s+(?:QtQuick\s+2\.0|"(?![a-zA-Z][a-zA-Z0-9+.-]*:)[^"]+")(?:\s+as\s+[A-Z]\w*)?\s*;?\s*$""")
IMPORTS = [("qml", "import QtQuick 2.1"), ("qml", "import QtQuick 2.15"), ("qml", "import QtQuick"), ("qml", "import QtQuick.Controls 1.0"),
           ("qml", "import QtQuick.Layouts 1.0"), ("qml", "import QtQuick.Window 2.0"), ("qml", "import Qt.labs.settings 1.0"), ("qml", "import QtQml 2.0"),
           ("qml", "import \"http://example.org/parts\""), ("js", ".import QtQuick.LocalStorage 2.0 as Sql"), ("js", ".import QtQuick 2.2 as Quick")]
IMPORT_WHAT = "import: only QtQuick 2.0 and the app's own files are on the unit"
TEMPLATE_WHAT = "template string (`...`): ES6 (\"...\" + ...)"
REGEX_WHAT = "regular expression with what ES5 does not have (flags u, y, s, d, v; (?<...); \\p{...})"
REGEXES = ["function f(s) { return /a.b/s.test(s) }", "function f(s) { return s.replace(/(?<=a)b/g, \"\") }", "function f(s) { return /\\p{L}/u.test(s) }",
           "function f(s) { return s.match(/(?<year>[0-9]+)/) }"]

# ---- harmless look-alikes: none of this may be reported ----

FINE_QML = r'''// SPDX-License-Identifier: MIT
// let x = 1; const y = `text`; a => b; import QtQuick.Controls 2.0; a ?? b; a?.b; Qt.callLater(f)
/* required property int z
   class A { } ... */
import QtQuick 2.0
import "Wiki.js" as Wiki
import "parts"

Item {
    id: top
    property string words: "let it be: const, class Map => `x` ?? ?. ... includes( startsWith( mipmap renderType Window { }"
    property string more: 'import QtQuick.Controls 2.0 // "not" a comment; onClicked: function() { }'
    property string slash: "a \" quote and \\ and // no comment"
    property bool required: false
    property bool letter: !required
    property var at: null
    property real constant: width / 2 / 3
    property int padding: 4
    signal componentReady()
    function onward(a) { return a >= 1 ? .5 : a <= 0 ? 0 : a }
    function onThing() { return Object.keys({ of: 1, enabled: 2, padding: 3 }).length }
    function clean(s) { return s.replace(/["'`]+/g, "").replace(/=>|\.\.\.|\?\?|\/\*/, "").replace(/[/]+$/, "") }
    function half(i) { i++ / 2; return i / 2 / top.width }
    function paint(c) { c.fill(); return top.at !== c.at && c.fill !== undefined }
    function known(l, k) { var set = [], map = {}; for (var i in l) set.push(l[i].class); return set.indexOf(k) >= 0 ? map : null }
    anchors { left: parent.left; margins: 4 }
    MouseArea { enabled: top.required; onClicked: top.componentReady(); onPressed: { var o = { delayed: 1 } } }
    Rectangle { antialiasing: true; radius: 4; color: mouse.pressed ? "#22ffffff" : "#00000000" }
    MouseArea { id: mouse; anchors.fill: parent }
    Connections { target: top; onComponentReady: console.log("ready") }
    Repeater { model: 3; Item { visible: index > 0 } }
    Text { text: "a ? b : c ?? d"; elide: Text.ElideRight; wrapMode: Text.Wrap; font.pixelSize: 25; font.bold: true }
    NumberAnimation on opacity { running: false; alwaysRunToEnd: true; onStopped: top.componentReady() }
    Timer { interval: 100; onTriggered: { top.letter = !top.letter } }
    Loader { source: top.letter ? "A.qml" : ""; onLoaded: item.finished.connect(top.componentReady) }
    Flickable { boundsBehavior: Flickable.StopAtBounds; flickableDirection: Flickable.VerticalFlick }
}
'''
FINE_JS = r'''// SPDX-License-Identifier: MIT
// const f = () => `${x}`; export default class { }
.pragma library
.import "Other.js" as Other
.import QtQuick 2.0 as Quick
var WORDS = { en: { class: "let", of: "const => ...", at: "a ?? b", important: 'import x from "y"' } }
function tr(key, a) { var s = WORDS.en[key]; return a !== undefined ? s.replace("%1", a) : s }
function tidy(s) { var re = /[/"'`]+=>/g; return s ? s.replace(re, "").replace(/\s+$/, "") : .5 }
function keys(o) { return Object.keys(o).filter(function (k) { return k.indexOf("includes(") < 0 }) }
function ratio(a, b) { return a.at / b.of / 2 }
'''


# ---- looking ----

def look(kind, text):
    """[(line, what)] for one source text; kind: "qml" or "js" """
    bare = Bare(text)
    code = bare.code
    nest = Nest(code) if kind == "qml" else None
    found = [(bare.line(at), TEMPLATE_WHAT) for at in bare.templates]
    for at, body, flags, _ in bare.regexes:
        if set(flags) & set("uysdv") or "(?<" in body or "\\p{" in body or "\\P{" in body:
            found.append((bare.line(at), REGEX_WHAT))
    lines, bared = text.split("\n"), code.split("\n")
    for n, line in enumerate(bared):
        if re.match(r"\s*\.?import\b", line) and (kind == "qml") != line.lstrip().startswith("."):
            whole = lines[n][:len(line.rstrip())].strip()
            if not IMPORT_OK.match(whole):
                found.append((n + 1, IMPORT_WHAT))
    for kinds, pattern, what, _, judge in RULES:
        if kind not in kinds:
            continue
        for m in pattern.finditer(code):
            if judge and not (nest and judge(*nest.of(m.start()))):
                continue
            if judge and OWN.search(code, max(0, m.start() - 80), m.start()):
                continue                    # a property of that name which the file declares itself
            name = next((g for g in m.groups() if g), None) if "%s" in what else None
            found.append((bare.line(m.start()), what % name if name else what))
    return sorted(set(found))


def lint(folder=QML):
    """every finding in the .qml and .js files of the folder, as "file:line: what" """
    out = []
    for name in sorted(os.listdir(folder)):
        kind = os.path.splitext(name)[1][1:]
        if kind not in ("qml", "js"):
            continue
        path = os.path.join(folder, name)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        shown = os.path.relpath(path, HERE).replace(os.sep, "/")
        found = look(kind, text)
        if name == MATHS_ALLOWED_IN:
            found = [(line, what) for line, what in found if not what.startswith(("Math.", "%:"))]
        out += ["%s:%d: %s" % (shown, line, what) for line, what in found]
    return out


def self_test():
    """every construct on the list is found in a sample of it; the look-alikes are left alone"""
    wrong, tried = [], 0

    def must(kind, sample, what):
        text = "import QtQuick 2.0\nItem {\n    %s\n}\n" % sample if kind == "qml" and not sample.startswith("import") else sample
        got = [w for _, w in look(kind, text)]
        if what not in got:
            wrong.append("not found: %s   in (%s) %s   found instead: %s" % (what, kind, sample, got or "nothing"))
        return 1

    for _, _, _, samples, _ in RULES:
        for kind, sample, what in samples:
            tried += must(kind, sample, what)
    for kind, sample in IMPORTS:
        tried += must(kind, sample, IMPORT_WHAT)
    for sample in REGEXES:
        tried += must("js", sample, REGEX_WHAT)
    tried += must("js", "function f(a) { return `a is ${a}` }", TEMPLATE_WHAT)
    for kind, text in (("qml", FINE_QML), ("js", FINE_JS)):
        for line, what in look(kind, text):
            wrong.append("found in the harmless %s sample, line %d (%s): %s" % (kind, line, text.split("\n")[line - 1].strip()[:60], what))
    for w in wrong:
        print(w)
    print("self-test: %d of %d constructs found, %d wrong findings in %d harmless lines" % (
        tried - sum(w.startswith("not found") for w in wrong), tried, sum(w.startswith("found in") for w in wrong), len((FINE_QML + FINE_JS).split("\n"))))
    return 1 if wrong else 0


def main(argv):
    if "--self-test" in argv:
        return self_test()
    found = lint()
    print("\n".join(found) if found else NOTHING)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
