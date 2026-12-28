// SPDX-License-Identifier: MIT
// App.qml - the one screen of the app, in its two sizes: the full screen, with the list of folders that hold logs,
// and the smaller place on the home screen, without the list. It reads the text of the logic (core/lg.h,
// lg_state_json), which comes about twice a second, and asks for one thing: command(1, 0), save now.
//
//   {"v":"0.1.0-beta","phase":0,"saving":0,"stick":1,"folders":7,"files":13,"size":"666 KB",
//    "groups":[{"n":"Lysview","f":3,"s":"63 KB"}],"more":0,"done":0,"of":0,"kind":1,"said":"13 files, ..."}
//   phase: 0 at rest, 1 looking for logs, 2 copying. kind: 0 nothing said, 1 it went well, 2 something is wrong.
import QtQuick 2.0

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
    property int phase: known && typeof st.phase === "number" ? st.phase : 0
    property bool saving: known && (st.saving === 1 || phase === 2)
    property bool stick: known && st.stick === 1
    property int folders: known && typeof st.folders === "number" ? st.folders : 0
    property int files: known && typeof st.files === "number" ? st.files : 0
    property int more: known && typeof st.more === "number" ? st.more : 0
    property int kind: known && typeof st.kind === "number" ? st.kind : 0
    property string size: known && typeof st.size === "string" ? st.size : ""
    property string said: known && typeof st.said === "string" ? st.said : ""
    property string version: known && typeof st.v === "string" ? st.v : ""
    property var rows: []                  // the folders: { n: name, f: files, s: size }
    property string rowsKey: ""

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
    // one line about what was found
    function summary() {
        if (!known) return ""
        if (files === 0) return phase === 1 ? "Looking for logs..." : "No logs found"
        return count(folders, "folder", "folders") + " · " + count(files, "file", "files") + " · " + size
    }
    // what is going on, or what the last save came to, or what to do next
    function status() {
        if (!known) return "Starting..."
        if (phase === 2) return "Copying file " + Math.min(st.done + 1, st.of) + " of " + st.of + ". Leave the stick in."
        if (saving) return "Looking for logs..."
        if (said !== "") return said
        if (phase === 1) return "Looking for logs..."
        if (files === 0) return "No app has written a log that this app can find."
        if (!stick) return "Put a USB stick in, then tap Save to USB."
        return "A stick is in. Save to USB copies these logs to a new folder in SensusLogs on it. Nothing on the unit is changed."
    }
    function save() { if (known && !saving) command(1, 0) }

    // ---- the top: the name and what was found
    Words {
        id: title
        x: 24; y: app.tile ? 14 : 18
        width: parent.width - 48 - (wider.visible ? wider.width + 16 : 0)
        level: "title"
        text: "Logs to USB"
    }
    Tap {
        id: wider
        objectName: "wider"
        visible: app.tile
        anchors.right: parent.right; anchors.rightMargin: 16
        y: 8
        height: 64
        text: "List"
        onClicked: app.fullScreenAsked()
    }
    Words {
        id: found
        objectName: "found"
        x: 24
        anchors.top: title.bottom; anchors.topMargin: app.tile ? 10 : 6
        width: parent.width - 48
        level: "fine"
        text: app.summary()
    }

    // ---- full screen only: the folders
    ListView {
        id: list
        objectName: "list"
        visible: !app.tile
        x: 24
        anchors.top: found.bottom; anchors.topMargin: 14
        anchors.bottom: told.top; anchors.bottomMargin: 14
        width: parent.width - 48
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: app.rows
        delegate: Item {
            width: list.width; height: 62
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#2a3038" }
            Words {
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - amount.width - 16
                text: typeof modelData.n === "string" ? modelData.n : ""
            }
            Words {
                id: amount
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right
                level: "fine"
                text: app.count(typeof modelData.f === "number" ? modelData.f : 0, "file", "files") + " · " + (typeof modelData.s === "string" ? modelData.s : "")
            }
        }
        footer: Item {
            width: list.width; height: app.more > 0 ? 62 : 0
            Words {
                visible: app.more > 0
                anchors.verticalCenter: parent.verticalCenter
                level: "fine"
                text: "and " + app.count(app.more, "more folder", "more folders")
            }
        }
    }

    // ---- the bottom: what is going on, and the one button
    Words {
        id: told
        objectName: "told"
        x: 24
        anchors.bottom: go.top; anchors.bottomMargin: app.tile ? 14 : 20
        width: parent.width - 48
        wraps: true
        maximumLineCount: app.tile ? 4 : 5
        lineHeight: 1.12
        color: app.kind === 2 && app.phase !== 2 && !app.saving ? "#ffcf70" : "#ffffff"
        text: app.status()
    }
    Tap {
        id: go
        objectName: "go"
        x: 24
        anchors.bottom: parent.bottom; anchors.bottomMargin: app.tile ? 16 : 24
        width: parent.width - 48
        height: app.tile ? 84 : 96
        look: "main"
        ready: app.known && !app.saving
        text: app.phase === 2 ? "Copying..." : "Save to USB"
        onClicked: app.save()
    }
}
