// SPDX-License-Identifier: MIT
// App.qml - the one screen of the app, in its two sizes. It answers one question in large: does the car answer the
// centre screen? Under it, in plain words, how far the question came, and the values if any came. It reads the state
// that host/glue.c makes of core/ask.h and asks for one thing: command(1, 0), ask the car now.
//
//   {"v":1,"asked":1,"busy":0,"step":6,"end":1,"code":0,"way":0,"wait":0,"answers":80,"pace":5000,"longest":41,
//    "rows":[{"n":"Speed","u":"km/h","has":1,"t":0}, ...]}          t: tenths of the unit
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: app
    clip: true

    // ---- from the host, through main.qml
    property bool tile: false              // the place on the home screen, not the full screen
    property string stateJson: ""
    signal fullScreenAsked()
    signal command(int what, int value)

    // ---- what the logic last said, where it could be read
    property var st: null
    property bool known: st !== null
    property bool busy: number("busy") === 1
    property bool asked: number("asked") === 1
    property int step: number("step")
    property int end: number("end")
    property int code: number("code")
    property int waiting: number("wait")
    property var rows: []

    function number(name) { return st !== null && typeof st[name] === "number" ? st[name] : 0 }

    onStateJsonChanged: read()
    function read() {
        var o = null
        try { o = JSON.parse(stateJson) } catch (e) { o = null }
        if (o === null || typeof o !== "object") return
        st = o
        rows = o.rows instanceof Array ? o.rows : []
    }
    function amount(row) {                 // tenths as the number a person reads; no % of a fraction (tools/lint51.py)
        if (typeof row.t !== "number" || row.has !== 1) return "–"
        var whole = Math.round(row.t)
        var text = "" + Math.abs(whole)
        if (text.length < 2) text = "0" + text
        return (whole < 0 ? "-" : "") + text.slice(0, -1) + "." + text.slice(-1) + " " + row.u
    }
    function hex(n) { var t = n.toString(16).toUpperCase(); return "0x" + (t.length < 2 ? "0" + t : t) }

    // ---- what the screen says
    property string answer: large()
    function large() {
        if (!known) return "Starting"
        if (busy) return waiting > 0 ? "Waiting" : "Asking"
        if (!asked) return "Ready"
        return end === 1 ? "It answered" : end === 11 ? "Line taken" : end === 9 ? "Car moves" : end === 10 ? "Stopped" : "No answer"
    }
    function line() {
        if (!known) return ""
        if (busy && waiting === 1) return "The line is taken. Waiting."
        if (busy && waiting === 2) return "The car closed the line. Asking once more in 10 seconds."
        if (busy) return step < 2 ? "Looking for the car's module..." : step === 2 ? "The module is there. Asking to be let in..."
                       : step < 5 ? "Let in. Asking the engine's computer..." : "Values come. Counting how many a second..."
        if (!asked) return "Parked, ignition on, no OBD cable plugged in. It reads six values and changes nothing. About 10 seconds, up to 40 if the line is taken or the car closes it."
        if (end === 1) return perSecond() + " answers a second, the slowest took " + number("longest") + " ms."
        if (end === 2) return code === 10013 ? "The unit's own firewall does not let this app through."
                            : code === 10061 ? "The car's module is there, but this door is shut (10061)."
                            : "The car's module does not answer at this door (" + code + ")."
        if (end === 3) return step === 2 ? "The door opened, but nobody speaks." : "The module lets us in, but no value comes back."
        if (end === 4) return "The module does not accept a question from the centre screen (" + hex(code) + ")."
        if (end === 5) return "The module does not pass the question on to the engine (" + hex(code) + ")."
        if (end === 6) return "The engine's computer answers, and says no (" + hex(code) + ")."
        if (end === 7) return step === 2 ? "The car did not say if the line is free." : "The car's module closed the conversation."
        if (end === 11) return "The line is taken."
        if (end === 12) return "The line is free, but the car closed the conversation."
        if (end === 8) return "What came back makes no sense."
        if (end === 9) return "This test is for a parked car. Nothing more was asked."
        return "Stopped."
    }
    function perSecond() {
        var ms = number("pace")
        return ms > 0 ? "" + Math.round(number("answers") * 1000 / ms) : "0"
    }
    function ask() { if (known && !busy) command(1, 0) }

    Words {
        id: title
        visible: !app.tile
        x: 40; y: 52 - height / 2
        level: "title"
        text: "Ask the Car"
    }
    Words {
        objectName: "answer"
        x: 38
        anchors.baseline: parent.top
        anchors.baselineOffset: app.tile ? 98 : 196
        level: "large"
        font.pixelSize: app.tile ? 72 : 84
        text: app.answer
    }
    Words {
        id: under
        objectName: "told"
        x: 40; y: app.tile ? 126 : 232
        width: parent.width - 80
        wraps: true
        maximumLineCount: 3
        lineHeight: 1.2
        color: app.asked && !app.busy && app.end > 1 ? Look.TROUBLE : Look.GREY
        text: app.line()
    }
    Column {                               // full screen only: the six values
        objectName: "values"
        visible: !app.tile
        x: 40; y: 356
        width: parent.width - 80
        Repeater {
            model: app.rows
            delegate: Item {
                width: parent.width; height: 58
                Rectangle { width: parent.width; height: 1; color: Look.LINE }
                Words { anchors.verticalCenter: parent.verticalCenter; text: typeof modelData.n === "string" ? modelData.n : "" }
                Words {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.right: parent.right
                    color: modelData.has === 1 ? Look.WHITE : Look.OFF
                    text: app.amount(modelData)
                }
            }
        }
    }
    Tap {
        id: go
        objectName: "go"
        x: 40
        anchors.bottom: parent.bottom; anchors.bottomMargin: app.tile ? 43 : 24
        width: parent.width - 80
        height: 96
        look: "main"
        ready: app.known && !app.busy
        text: app.busy ? "Asking" : app.asked ? "Ask again" : "Ask the car"
        onClicked: app.ask()
    }
}
