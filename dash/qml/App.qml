// SPDX-License-Identifier: MIT
// App.qml - the control panel on the centre screen, in its two sizes: the full screen and the smaller place on the
// home screen. Nothing is drawn on the driver display from here: the panel shows what the rules (core/run.h,
// run_state_json) last said, about twice a second, and asks for four things:
//
//   command(1, 0)  start            command(2, 0)  stop
//   command(3, n)  the page: 0 sport, 1 range, 2 trip, 3 compass
//   command(4, 0)  clear the lock that a run which did not end has left
//
//   {"version":"0.2.1-beta","phase":"running","locked":0,"page":0,"secs":754,"step":12,"stepName":"draw",
//    "frames":9048,"seen":9047,"others":0,"w":640,"h":480,"plain":0,"error":0,"failedAt":"","released":1,
//    "markKept":0,"before":0,"after":0,"swapMs":17,"paintMs":35,"restored":0,"unwiped":0,"why":""}
//   phase: idle, running, ending, done, stopped, failed, stuck.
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

    // ---- what the rules last said, where it could be read
    property var st: null
    property bool known: st !== null
    property string phase: known && typeof st.phase === "string" ? st.phase : "idle"
    property bool underWay: phase === "running" || phase === "ending"
    property bool locked: known && st.locked === 1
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

    // locked, failed or stuck: said in the colour of trouble
    property bool trouble: locked || phase === "failed" || phase === "stuck"

    // how long it has been shown, in words
    function time() {
        var s = num("secs")
        if (s < 60) return s + " s"
        var m = Math.floor(s / 60)
        if (m < 60) return m + " min"
        return Math.floor(m / 60) + " h " + (m - Math.floor(m / 60) * 60) + " min"
    }
    // the one line that says where things stand
    function headline() {
        if (!known) return "Starting..."
        if (locked) return "Locked for this start of the app"
        if (phase === "running") return num("step") < 12 ? "Getting the driver display..." : "On the driver display · " + time()
        if (phase === "ending") return "Giving the display back..."
        if (phase === "done" || phase === "stopped") return "Stopped"
        if (phase === "failed") return "Stopped by an error"
        if (phase === "stuck") return "The display does not answer"
        return "Ready"
    }
    // and what stands under it
    function detail() {
        if (!known) return ""
        var why = str("why")
        if (locked) return (tile ? "The last run did not end as it should. Save the logs with Logs to USB first."
                                 : "The last time, Dash did not end as it should soon after Start, so nothing is drawn now. "
                                   + "If the unit froze or restarted, save the logs with Logs to USB first.")
                         + (why !== "" && why.indexOf("Locked") !== 0 ? " " + why : "")
        if (phase === "running") {
            if (num("step") < 12) return "Step " + num("step") + " of 12: " + str("stepName") + "."
            if (num("plain") === 1) return "Plain colour frames only: the picture could not be loaded."
            if (num("secs") > 5 && num("seen") === 0) return "The driver display does not take the picture. Is Driver Display Information set to Show map?"
            if (num("others") > 0) return "The car's own map drew over it " + num("others") + (num("others") === 1 ? " time." : " times.")
            return "It stays when you leave this app for the home screen."
        }
        if (phase === "ending") return ""
        var left = num("unwiped") === 1 ? " The picture may still be on the driver display." : ""
        var back = num("released") === 1 && num("markKept") === 0 ? "" : " Not everything was given back: the app will be locked at its next start."
        var map = num("frames") === 0 || num("unwiped") === 1 ? "" : num("restored") === 1 ? "The car's map is back in its place."
                : "The place of the map stays black until the map moves: zoom it once on this screen."
        if (phase === "done" || phase === "stopped") return (why !== "" && why !== "Stop was tapped" ? why.charAt(0).toUpperCase() + why.substring(1) + ". " : "") + map + back
        if (phase === "failed") return (str("failedAt") !== "" ? "At step " + str("failedAt") : "Before the first step")
                                     + (num("error") > 0 ? ", error 0x" + Number(num("error")).toString(16) : "") + ". "
                                     + (why !== "" ? why + " " : "") + map + back + left
        if (phase === "stuck") return tile ? "Leave this app. If the driver display stays wrong, hold the home button for about 20 seconds."
                                           : "Nothing more is asked of it. Leave this app. If the driver display stays wrong, "
                                             + "hold the home button under this screen for about 20 seconds."
        return why !== "" ? why : "Start draws Dash behind the wheel, in the place of the map."
    }

    // whether every part has its own room: the tests ask this, the unit does not
    property bool fits: detail.y + detail.height <= board.height && pages.y >= board.y + board.height
                        && pages.y + pages.height <= buttons.y && (tile || board.height >= 150)

    // ---- the name of the app
    Words {
        id: title
        x: 40; y: (app.tile ? 38 : 52) - height / 2
        level: "title"
        text: "Dash"
    }
    Words {
        anchors.left: title.right; anchors.leftMargin: 14
        anchors.baseline: title.baseline
        width: app.width - x - (wider.visible ? wider.width + 56 : 40)
        level: "fine"
        text: (app.version !== "" ? app.version + " · " : "") + "for the driver display"
    }
    Tap {
        id: wider
        objectName: "wider"
        visible: app.tile
        anchors.right: parent.right; anchors.rightMargin: 40
        y: 6; height: 64
        text: "Open"
        onClicked: app.fullScreenAsked()
    }

    // ---- what this is, in plain words: the full screen only
    Words {
        id: about
        objectName: "about"
        visible: !app.tile
        x: 40; width: app.width - 80
        anchors.top: title.bottom; anchors.topMargin: 18
        wraps: true
        maximumLineCount: 7
        text: "Start draws Dash on the driver display, behind the wheel, until you tap Stop. It uses the place of "
            + "the map: set Driver Display Information to Show map in the car's settings first. Dash goes on when "
            + "you leave for the home screen, and ends when another app or CarPlay takes its place."
    }
    Words {
        id: unsure
        visible: !app.tile
        x: 40; width: app.width - 80
        anchors.top: about.bottom; anchors.topMargin: 14
        level: "fine"
        wraps: true
        maximumLineCount: 4
        text: "Beta: try it parked first. While the car's own map moves, both draw in the same place and Dash may "
            + "flicker. If the screens freeze: hold the home button under this screen for about 20 seconds, then "
            + "save the logs with Logs to USB."
    }

    // ---- where things stand, under a thin rule
    Item {
        id: board
        x: 40; width: app.width - 80
        y: app.tile ? 76 : unsure.y + unsure.height + 22
        height: app.tile ? pages.y - 10 - y : pagesLabel.y - 16 - y

        Rectangle { width: parent.width; height: 1; color: Look.LINE }

        Words {
            id: head
            objectName: "head"
            y: app.tile ? 10 : 18
            width: parent.width
            level: "heading"
            color: app.trouble ? Look.TROUBLE : Look.WHITE
            text: app.headline()
        }
        Words {
            id: detail
            objectName: "detail"
            width: parent.width
            anchors.top: head.bottom; anchors.topMargin: app.tile ? 4 : 10
            level: "fine"
            wraps: true
            maximumLineCount: app.tile ? 3 : 4
            color: app.trouble ? Look.TROUBLE : Look.GREY
            text: app.detail()
        }
    }

    // ---- which picture: the chosen one has the orange edge
    Words {
        id: pagesLabel
        visible: !app.tile
        x: 40; width: app.width - 80
        anchors.bottom: pages.top; anchors.bottomMargin: 14
        level: "fine"
        wraps: true
        maximumLineCount: 2
        text: "The page behind the wheel. You can change it while it is shown."
    }
    Row {
        id: pages
        x: 40
        y: buttons.y - height - (app.tile ? 10 : 16)
        spacing: 12
        Repeater {
            model: ["Sport", "Range", "Trip", "Compass"]
            Item {
                width: (app.width - 80 - 3 * 12) / 4; height: app.tile ? 64 : 76
                Tap {
                    objectName: "page" + index
                    width: parent.width; height: parent.height
                    text: modelData
                    onClicked: app.command(3, index)
                }
                Rectangle {
                    objectName: app.page === index ? "chosen" + index : ""
                    visible: app.page === index
                    anchors.fill: parent
                    radius: 2
                    color: "transparent"
                    border.width: 2
                    border.color: Look.MARK
                }
            }
        }
    }

    // ---- what can be asked for now, across the whole width
    Row {
        id: buttons
        x: 40
        anchors.bottom: parent.bottom; anchors.bottomMargin: app.tile ? 14 : 24
        spacing: 12
        Tap {
            objectName: "start"
            visible: app.known && !app.underWay && !app.locked && app.phase !== "stuck"
            look: "main"
            width: app.width - 80
            height: app.tile ? 76 : 96
            text: "Start"
            onClicked: app.command(1, 0)
        }
        Tap {
            objectName: "stop"
            visible: app.underWay
            look: "main"
            ready: app.phase === "running"
            width: app.width - 80
            height: app.tile ? 76 : 96
            text: app.phase === "ending" ? "Stopping..." : "Stop"
            onClicked: app.command(2, 0)
        }
        Tap {
            objectName: "unlock"
            visible: app.locked
            look: "main"
            width: app.width - 80
            height: app.tile ? 76 : 96
            text: "Clear the lock"
            onClicked: app.command(4, 0)
        }
    }
}
