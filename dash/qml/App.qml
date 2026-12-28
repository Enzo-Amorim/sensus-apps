// SPDX-License-Identifier: MIT
// App.qml - the control panel on the centre screen, in its two sizes: the full screen and the smaller place on the
// home screen. Nothing is drawn on the driver display from here: the panel shows what the rules (core/run.h,
// run_state_json) last said, about twice a second, and asks for four things:
//
//   command(1, 0)  start the test of 20 seconds        command(1, 1)  the longer run, when it is offered
//   command(2, 0)  stop                                 command(3, n)  the page: 0 frame, 1 compass, 2 trip
//   command(4, 0)  clear the lock that a run which did not end has left
//
//   {"version":"0.1.0-beta","phase":"running","locked":0,"longOffered":0,"long":0,"page":0,"left":14,"step":12,
//    "stepName":"draw","frames":48,"seen":47,"w":640,"h":480,"plain":0,"error":0,"failedAt":"","released":1,
//    "markKept":0,"before":0,"after":0,"swapMs":17,"paintMs":6,"unwiped":0,"why":""}
//   phase: idle, running, ending, done, stopped, failed, stuck.
import QtQuick 2.0

Item {
    id: app
    clip: true

    // ---- from the host, through main.qml
    property bool tile: false              // the place on the home screen, not the full screen
    property string stateJson: ""
    signal fullScreenAsked()
    signal command(int what, int value)

    // ---- what the rules last said, where it could be read
    property var st: null
    property bool known: st !== null
    property string phase: known && typeof st.phase === "string" ? st.phase : "idle"
    property bool underWay: phase === "running" || phase === "ending"
    property bool locked: known && st.locked === 1
    property bool longOffered: known && st.longOffered === 1
    property int page: known && typeof st.page === "number" ? st.page : 0
    property string version: known && typeof st.version === "string" ? st.version : ""

    onStateJsonChanged: read()
    function read() {
        var o = null
        try { o = JSON.parse(stateJson) } catch (e) { o = null }
        if (o === null || typeof o !== "object") return
        st = o
    }

    function num(name) { return known && typeof st[name] === "number" ? st[name] : 0 }
    function str(name) { return known && typeof st[name] === "string" ? st[name] : "" }

    // the one line that says where things stand
    function headline() {
        if (!known) return "Starting..."
        if (locked) return "Locked for this start of the app"
        if (phase === "running") {
            if (num("step") < 12) return "Getting the driver display..."
            return "Drawing on the driver display · " + num("left") + " s left"
        }
        if (phase === "ending") return "Stopping and giving the display back..."
        if (phase === "done") return "The test ended by itself"
        if (phase === "stopped") return "Stopped"
        if (phase === "failed") return "Stopped by an error"
        if (phase === "stuck") return "The run does not answer"
        return "Nothing is being drawn"
    }
    // and what stands under it
    function detail() {
        if (!known) return ""
        var why = str("why")
        if (locked) return (tile ? "The last run did not end as it should. Save the logs with Logs to USB first."
                                 : "The last run on the driver display did not end as it should, so nothing is drawn now. "
                                   + "If the unit froze or restarted, save the logs with Logs to USB first.")
                         + (why !== "" && why.indexOf("Locked") !== 0 ? " " + why : "")
        if (phase === "running" && num("step") < 12) return "Step " + num("step") + " of 12: " + str("stepName") + ". Nothing is drawn yet."
        var counts = num("frames") + " frames given, " + num("seen") + " seen on the display"
        var size = num("w") > 0 ? " · " + num("w") + " x " + num("h") : ""
        var boxes = num("plain") === 1 ? " Plain colour frames only: the picture could not be loaded." : ""
        if (phase === "running") return counts + size + "." + boxes
        if (phase === "ending") return counts + "."
        var left = num("unwiped") === 1 ? " The test picture may still be on the driver display." : ""
        var back = num("released") === 1 && num("markKept") === 0 ? "Everything that was taken was given back."
                 : "Not everything was given back: the app will be locked at its next start."
        var other = num("before") > 0 ? " Something else drew there " + num("before") + " times in the second before." : ""
        if (phase === "done") return counts + ", slowest swap " + num("swapMs") + " ms. " + back + boxes + other
        if (phase === "stopped") return (why !== "" ? why + ". " : "") + counts + ". " + back
        if (phase === "failed") return (str("failedAt") !== "" ? "At step " + str("failedAt") : "Before the first step")
                                     + (num("error") > 0 ? ", error 0x" + Number(num("error")).toString(16) : "") + ". "
                                     + (why !== "" ? why + " " : "") + back + left
        if (phase === "stuck") return tile ? "Leave this app. If the driver display stays wrong, hold the home button for about 20 seconds."
                                           : "Nothing more is asked of it. Leave this app. If the driver display stays wrong, "
                                             + "hold the home button under this screen for about 20 seconds."
        return why !== "" ? why : "Start draws a test picture for 20 seconds and stops by itself."
    }

    // whether every part has its own room: the tests ask this, the unit does not
    property bool fits: detail.y + detail.height <= board.height && pages.y >= board.y + board.height
                        && pages.y + pages.height <= buttons.y && (tile || board.height >= 150)

    // ---- the name of the app
    Words {
        id: title
        x: 24; y: app.tile ? 14 : 18
        level: "title"
        text: "Dash"
    }
    Words {
        anchors.left: title.right; anchors.leftMargin: 14
        anchors.baseline: title.baseline
        width: app.width - x - (wider.visible ? wider.width + 36 : 24)
        level: "fine"
        text: (app.version !== "" ? app.version + " · " : "") + "a parked test of the driver display"
    }
    Tap {
        id: wider
        objectName: "wider"
        visible: app.tile
        anchors.right: parent.right; anchors.rightMargin: 24
        y: 8; height: 56
        text: "Open"
        onClicked: app.fullScreenAsked()
    }

    // ---- what this is, in plain words: the full screen only
    Words {
        id: about
        objectName: "about"
        visible: !app.tile
        x: 24; width: app.width - 48
        anchors.top: title.bottom; anchors.topMargin: 14
        wraps: true
        maximumLineCount: 7
        text: "Only with the car parked. Start draws a test picture on the driver display, behind the wheel, for "
            + "20 seconds, then wipes it and gives the display back. Before you start, set Driver Display "
            + "Information to Show map in the car's settings: the picture uses the place of the map."
    }
    Words {
        id: unsure
        visible: !app.tile
        x: 24; width: app.width - 48
        anchors.top: about.bottom; anchors.topMargin: 10
        level: "fine"
        wraps: true
        maximumLineCount: 4
        text: "This has not run in a car yet. If the screens freeze: hold the home button under this screen for about "
            + "20 seconds, do not open this app again, and save the logs with Logs to USB."
    }

    // ---- where things stand
    Rectangle {
        id: board
        x: 16; width: app.width - 32
        y: app.tile ? 70 : unsure.y + unsure.height + 18
        height: app.tile ? 122 : pagesLabel.y - 16 - y
        radius: 12
        color: app.locked || app.phase === "failed" || app.phase === "stuck" ? "#3a1f1c" : app.phase === "running" ? "#1d2f24" : "#1a2028"

        Words {
            id: head
            objectName: "head"
            x: 16; y: app.tile ? 10 : 16
            width: parent.width - 32
            level: "heading"
            text: app.headline()
        }
        Words {
            id: detail
            objectName: "detail"
            x: 16; width: parent.width - 32
            anchors.top: head.bottom; anchors.topMargin: app.tile ? 4 : 10
            level: "fine"
            wraps: true
            maximumLineCount: app.tile ? 2 : 4
            text: app.detail()
        }
    }

    // ---- which picture
    Words {
        id: pagesLabel
        visible: !app.tile
        x: 24
        anchors.bottom: pages.top; anchors.bottomMargin: 10
        level: "fine"
        text: "The picture to draw. Compass and trip need the car's position."
        width: app.width - 48
    }
    Row {
        id: pages
        x: 24
        y: app.tile ? 204 : buttons.y - height - 12
        spacing: 12
        Repeater {
            model: ["Frame", "Compass", "Trip"]
            Item {
                width: 190; height: app.tile ? 64 : 84
                Tap {
                    objectName: "page" + index
                    width: parent.width; height: app.tile ? 56 : 76
                    text: modelData
                    onClicked: app.command(3, index)
                }
                Rectangle {
                    objectName: app.page === index ? "chosen" + index : ""
                    visible: app.page === index
                    anchors.bottom: parent.bottom
                    x: 12; width: parent.width - 24; height: 5; radius: 2
                    color: "#e3b341"
                }
            }
        }
    }

    // ---- what can be asked for now
    Row {
        id: buttons
        x: 24
        anchors.bottom: parent.bottom; anchors.bottomMargin: app.tile ? 14 : 24
        spacing: 12
        Tap {
            objectName: "start"
            visible: app.known && !app.underWay && !app.locked && app.phase !== "stuck"
            look: "main"
            height: app.tile ? 76 : 96
            text: "Start test (20 s)"
            onClicked: app.command(1, 0)
        }
        Tap {
            objectName: "long"
            visible: app.longOffered && !app.underWay && app.phase !== "stuck"
            height: app.tile ? 76 : 96
            text: "Longer run (2 min)"
            onClicked: app.command(1, 1)
        }
        Tap {
            objectName: "stop"
            visible: app.underWay
            look: "main"
            ready: app.phase === "running"
            width: 320
            height: app.tile ? 76 : 96
            text: app.phase === "ending" ? "Stopping..." : "Stop"
            onClicked: app.command(2, 0)
        }
        Tap {
            objectName: "unlock"
            visible: app.locked
            height: app.tile ? 76 : 96
            text: "Clear the lock"
            onClicked: app.command(4, 0)
        }
    }
}
