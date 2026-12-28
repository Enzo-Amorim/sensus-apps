// SPDX-License-Identifier: MIT
// App.qml - the one screen of the app, in its two sizes. It answers one question in large: are the logs on the stick
// yet? The full screen draws the way from the unit to the stick and lists the folders that hold logs; the smaller place
// on the home screen has the answer, one line and the button. It reads the text of the logic (core/lg.h,
// lg_state_json), which comes about twice a second, and asks for one thing: command(1, 0), save now.
//
//   {"v":"0.2.0-beta","phase":0,"saving":0,"stick":1,"folders":7,"files":13,"size":"666 KB",
//    "groups":[{"n":"Lysview","f":3,"s":"63 KB"}],"more":0,"done":0,"of":0,"kind":1,"saved":1,"said":"13 files, ..."}
//   phase: 0 at rest, 1 looking for logs, 2 copying. kind: 0 nothing said, 1 it went well, 2 something is wrong.
//   saved: 1 after a save that came to its end with files on the stick; with kind 2, not every file is among them.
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
    property int phase: number("phase")
    property bool saving: known && (st.saving === 1 || phase === 2)
    property bool stick: known && st.stick === 1
    property int folders: number("folders")
    property int files: number("files")
    property int more: number("more")
    property int done: number("done")
    property int of: number("of")
    property int kind: number("kind")
    property string size: known && typeof st.size === "string" ? st.size : ""
    property string said: known && typeof st.said === "string" ? st.said : ""
    property var rows: []                  // the folders: { n: name, f: files, s: size }
    property string rowsKey: ""

    function number(name) { return st !== null && typeof st[name] === "number" ? st[name] : 0 }

    onStateJsonChanged: read()
    function read() {
        var o = null
        try { o = JSON.parse(stateJson) } catch (e) { o = null }
        if (o === null || typeof o !== "object") return
        st = o
        var list = o.groups instanceof Array ? o.groups : []
        var key = JSON.stringify(list)
        if (key !== rowsKey) {             // a list that is the same stays where the finger has moved it
            rowsKey = key
            rows = list
        }
    }

    function count(n, one, many) { return n + " " + (n === 1 ? one : many) }

    // ---- what the screen says
    property bool told: said !== "" && !saving                    // the logic's own sentence about the last save stands
    property bool saved: told && (kind === 1 || number("saved") === 1)
    property string answer: large()
    property bool counts: answer.charAt(0) >= "0" && answer.charAt(0) <= "9"        // the answer is a number

    // the one word or number that is shown in large
    function large() {
        if (!known) return "Starting"
        if (phase === 2) return "" + done
        if (saved) return "Saved"
        if (told && said.indexOf("The stick is full") === 0) return "Stick full"
        if (told && !stick) return "No stick"
        if (files === 0) return phase === 1 ? "Looking" : "No logs"
        if (told) return "Not saved"
        return stick || saving ? "" + files : "No stick"
    }
    // the small words beside it
    function beside() {
        if (phase === 2) return "of " + of
        if (answer === "Looking") return "for logs"
        return counts ? (files === 1 ? "log file, " : "log files, ") + size : ""
    }
    // the line under it: what is going on, or what the last save came to, or what to do next
    function line() {
        if (phase === 2) return "Copying. Leave the stick in."
        if (told) return said
        if (!known || answer === "Looking") return ""
        if (phase === 1 || saving) return "Looking for logs..."
        if (files === 0) return "No app has written a log that this app can find."
        if (!stick) return "Put a USB stick in to save " + count(files, "log file", "log files") + "."
        return tile ? "The stick is in" : "The stick is in. Nothing in the car is changed."
    }
    // what was found, as far as the large answer does not say it
    function summary() {
        if (files === 0) return ""
        var where = count(folders, "folder", "folders")
        return counts && phase !== 2 ? where : where + " · " + count(files, "file", "files") + " · " + size
    }
    function save() { if (known && !saving) command(1, 0) }

    // ---- full screen only: the name, what was found, and the picture
    Words {
        id: title
        visible: !app.tile
        x: 40; y: 52 - height / 2
        level: "title"
        text: "Logs to USB"
    }
    Words {
        objectName: "found"
        visible: !app.tile
        anchors.left: title.right; anchors.leftMargin: 24
        anchors.right: parent.right; anchors.rightMargin: 40
        anchors.baseline: title.baseline
        horizontalAlignment: Text.AlignRight
        level: "fine"
        text: app.summary()
    }
    Drawing {
        objectName: "drawing"
        visible: !app.tile
        x: 40; y: 112
        stick: app.stick
        part: app.saved ? 1 : app.phase === 2 && app.of > 0 ? Math.min(1, app.done / app.of) : 0
    }

    // ---- the answer. It stands on a line of its own, so that its place does not depend on the typeface.
    Words {
        id: answered
        objectName: "answer"
        x: 36
        anchors.baseline: parent.top
        anchors.baselineOffset: app.tile ? (app.counts ? 116 : 98) : (app.counts ? 361 : 331)
        level: "large"
        font.pixelSize: app.tile ? (app.counts ? 96 : 72) : (app.counts ? 112 : 76)
        text: app.answer
    }
    Words {
        objectName: "beside"
        anchors.left: answered.right; anchors.leftMargin: 12
        anchors.right: app.tile ? wider.left : parent.right; anchors.rightMargin: app.tile ? 16 : 40
        anchors.baseline: answered.baseline
        font.pixelSize: app.answer.length > 3 && app.counts ? 26 : app.tile ? 34 : 36
        text: app.beside()
    }
    Tap {
        id: wider
        objectName: "wider"
        visible: app.tile
        anchors.right: parent.right; anchors.rightMargin: 40
        y: 36
        text: "List"
        onClicked: app.fullScreenAsked()
    }
    Words {
        id: under
        objectName: "told"
        x: 40
        y: app.tile ? (app.counts ? 154 : 126) : (app.counts ? 397 : 367)
        width: parent.width - 80
        wraps: true
        maximumLineCount: 3
        lineHeight: 1.2
        font.pixelSize: text.length > 120 ? 22 : 26
        color: app.told && app.kind === 2 ? Look.TROUBLE : Look.GREY
        text: app.line()
    }

    // ---- full screen only: the folders
    ListView {
        id: list
        objectName: "list"
        visible: !app.tile
        x: 40; y: Math.max(456, under.y + under.height + 22)
        width: parent.width - 80
        height: go.y - 16 - y
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: app.rows
        delegate: Item {
            width: list.width; height: 64
            Rectangle { width: parent.width; height: 1; color: Look.LINE }
            Words {
                anchors.verticalCenter: parent.verticalCenter
                anchors.left: parent.left
                anchors.right: amount.left; anchors.rightMargin: 16
                text: typeof modelData.n === "string" ? modelData.n : ""
            }
            Words {
                id: amount
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right; anchors.rightMargin: 136
                level: "fine"
                text: app.count(typeof modelData.f === "number" ? modelData.f : 0, "file", "files")
            }
            Words {
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right
                level: "fine"
                text: typeof modelData.s === "string" ? modelData.s : ""
            }
        }
        footer: Item {
            width: list.width; height: app.more > 0 ? 64 : 0
            Rectangle { visible: app.more > 0; width: parent.width; height: 1; color: Look.LINE }
            Words {
                visible: app.more > 0
                anchors.verticalCenter: parent.verticalCenter
                level: "fine"
                text: "and " + app.count(app.more, "more folder", "more folders")
            }
        }
    }
    Rectangle {                            // beside a list that is longer than its room: where in it the screen stands
        visible: list.visible && list.contentHeight > list.height
        x: 722; width: 3
        y: list.y + list.visibleArea.yPosition * list.height
        height: list.visibleArea.heightRatio * list.height
        color: Look.RING
    }

    // ---- the one button. Without a stick there is nothing it could do.
    Tap {
        id: go
        objectName: "go"
        x: 40
        anchors.bottom: parent.bottom; anchors.bottomMargin: app.tile ? 43 : 24
        width: parent.width - 80
        height: 96
        look: "main"
        ready: app.known && !app.saving && app.stick
        text: app.phase === 2 ? "Copying" : app.saved ? "Save again" : "Save to USB"
        onClicked: app.save()
    }
}
