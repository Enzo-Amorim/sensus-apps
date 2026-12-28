// SPDX-License-Identifier: MIT
// App.qml - the app between the host and the screens. It reads the two texts of the logic (its state, about twice a
// second, and Wikipedia's answer, when one was taken), keeps the list of places, works out whether the car is driving,
// and decides which screen is shown. The screens are loaded inside it and reach it by its id, `app`.
import QtQuick 2.0
import "Wiki.js" as Wiki
import "Probe.js" as Probe
import "Look.js" as Look

Item {
    id: app
    clip: true

    // ---- from the host, through main.qml
    property bool tile: false              // the place on the home screen, not the full screen
    property string stateJson: ""
    property string nearbyJson: ""
    signal fullScreenAsked()
    signal command(int what, int value)    // see main.qml; 100 and above are for the log only (Probe.js)

    // ---- for the screens
    property var st: null                  // the last state that could be read; null until the first has come
    property string lang: st !== null && typeof st.lang === "string" ? st.lang : "en"
    property bool miles: st !== null && st.miles === true
    property bool online: st !== null && st.online === true
    property bool fix: st !== null && located(st)
    property int radius: st !== null && typeof st.radius === "number" ? st.radius : 10000

    property var nearby: null              // the last answer that could be read, with where and when it was asked
    property bool unread: false            // the newest answer could not be read: `nearby` is still the one before
    property var items: []                 // the places, nearest first (Wiki.build)

    property string page: ""               // "": the list, or what stands in for it; "article"; "settings"
    property var shown: null               // the place of the open article
    property string instead: stands()      // what stands in for the list: "", "welcome", "nogps", "waiting", "looking",
                                           // "error" or "nothing"
    property bool moving: false            // the car drives: nothing is opened to read
    property bool refreshing: false        // the user asked for a new answer and the try has not ended yet
    property bool silent: false            // no state has come for a long time after the start
    property bool notice: false            // "stop the car to read" is on the screen

    function tr(key, a, b) { return Wiki.tr(lang, key, a, b) }
    function far(metres) { return Wiki.far(metres, lang, miles) }
    function point(degrees) { return Wiki.cardinal(degrees, lang) }

    // opens the article of a place of the list; not while the car drives
    function open(item) {
        if (!item) return
        if (moving) {
            notice = true
            noticeTime.restart()
            return
        }
        shown = item
        page = "article"
    }

    // asks for a new answer now. It is under way until the count of ended tries changes.
    function refresh() {
        if (st === null || !online || refreshing) return
        memo.tries = st.tries
        refreshing = true
        command(4, 0)
    }

    // why the last try failed, in the user's words; "" when it did not. few: there is room for one line only.
    function reason(few) {
        var e = st !== null ? st.error : ""
        if (e === "") return garbled() ? tr("garbled") : ""
        if (e.indexOf("clock") >= 0) return tr("clock")
        if (e.indexOf("answer") === 0) return tr("refused")
        return few ? tr("noNetShort") : tr("noNet")
    }

    // the line over the list: how many places, within which distance the shown list was asked for, and how old it is
    function summary() {
        if (st === null || nearby === null) return ""
        var n = items.length, within = far(typeof nearby.radius === "number" ? nearby.radius : radius)
        return (n === 1 ? tr("one", "", within) : tr("within", n, within)) + " · " + Wiki.age(lang, st.now - nearby.at)
    }

    // ---- inside

    // what is remembered from one state to the next; nothing on the screen depends on it
    QtObject {
        id: memo
        property real clock: 0             // st.now of the last state
        property bool seen: false          // there is a last position: the three below
        property real lat: 0
        property real lon: 0
        property real at: 0
        property real drivingUntil: 0      // in the time of st.now
        property bool built: false         // the list was made: with or without the car's position, and from where
        property bool builtFix: false
        property real builtLat: 0
        property real builtLon: 0
        property real tries: 0             // st.tries when refresh was asked for
        property int compared: 0           // lists whose first places were compared with the old formulas, for the log
    }

    // a text of the host as an object; null when it is not one
    function read(text) {
        var v = null
        if (text === "") return null
        try { v = JSON.parse(text) } catch (e) { return null }
        return v !== null && typeof v === "object" && v.length === undefined ? v : null
    }

    function located(s) {
        return s.pos.state === "fix" && typeof s.pos.lat === "number" && typeof s.pos.lon === "number"
    }

    // the state says that an answer was taken which could not be read here
    function garbled() {
        return unread && st !== null && (nearby === null || nearby.stamp !== st.stamp)
    }

    function stands() {
        if (st === null) return ""
        if (!online) return "welcome"
        if (st.pos.state === "missing") return "nogps"
        if (items.length > 0) return ""
        if (!fix) return "waiting"
        if (garbled()) return "error"
        if (st.busy !== "" || nearby === null || !nearby.data) return st.error !== "" ? "error" : "looking"
        return "nothing"
    }

    // Is the car driving? Worked out from where it is and when: two positions of different times give a speed. A walk
    // (up to 2.5 m/s) is the position's own unrest, and 90 m/s or more is a position that jumped, not a car. After the
    // last sign of driving the car counts as driving for 8 seconds more, in the time of the states.
    function watch(s) {
        var now = typeof s.now === "number" ? s.now : memo.clock
        if (now < memo.clock) {            // the clock was set back: what was marked on it means nothing now
            memo.drivingUntil = 0
            memo.seen = false
        }
        memo.clock = now
        if (!located(s) || typeof s.pos.at !== "number") {
            memo.seen = false
        } else {
            var span = s.pos.at - memo.at
            if (memo.seen && span > 0) {
                var speed = Wiki.distance(memo.lat, memo.lon, s.pos.lat, s.pos.lon) / span
                if (speed > 2.5 && speed < 90) memo.drivingUntil = now + 8
            }
            memo.lat = s.pos.lat
            memo.lon = s.pos.lon
            memo.at = s.pos.at
            memo.seen = true
        }
        return now < memo.drivingUntil
    }

    // Makes the list anew: from the car when its position is known, else from where the answer was asked for.
    function build() {
        var here = st !== null && located(st)
        var lat = here ? st.pos.lat : nearby !== null && typeof nearby.lat === "number" ? nearby.lat : 0
        var lon = here ? st.pos.lon : nearby !== null && typeof nearby.lon === "number" ? nearby.lon : 0
        var list = nearby !== null && nearby.data ? Wiki.build(nearby.data, lat, lon) : []
        memo.built = true
        memo.builtFix = here
        memo.builtLat = lat
        memo.builtLon = lon
        items = list
        if (page === "article" && shown !== null) {          // the open article keeps up with the car, if it is still there
            var same = Wiki.again(list, shown.id)
            if (same !== null) shown = same
        }
    }

    // The list is not made anew with every state: only when the position came or went, or the car is more than 25 m
    // from where the list was made last.
    function stale(s) {
        var here = located(s)
        if (!memo.built || here !== memo.builtFix) return true
        return here && Wiki.distance(memo.builtLat, memo.builtLon, s.pos.lat, s.pos.lon) > 25
    }

    onStateJsonChanged: {
        var s = read(stateJson)
        if (s === null) return             // not a state: the last one stays
        if (s.pos === null || typeof s.pos !== "object") s.pos = { state: "off", lat: 0, lon: 0, at: 0 }
        if (typeof s.error !== "string") s.error = ""
        if (typeof s.busy !== "string") s.busy = ""
        var driving = watch(s)
        st = s
        moving = driving
        if (refreshing && (s.online !== true || s.tries !== memo.tries)) refreshing = false
        if (page === "article" && (driving || s.online !== true)) page = ""
        if (stale(s)) build()
    }

    onNearbyJsonChanged: {
        var n = read(nearbyJson)           // read once for every answer: it can be 400 KB long
        if (n === null) {                  // not an answer: the last one stays
            unread = nearbyJson !== ""
            return
        }
        unread = false
        nearby = n
        build()
        compareLater.restart()             // not from inside the host's call that brought the answer
    }

    // ---- for the log only: what this engine's own arithmetic gives (Probe.js). Nothing on the screen depends on it,
    // and whatever goes wrong in it ends here.
    function probe() {
        try {
            for (var i = 0; i < Probe.QUESTIONS.length; i++) command(100 + i, Probe.ask(i))
        } catch (e) { }
    }
    // the first places of the first three lists of a run, by the formulas of 0.2.0 beside what is shown
    function compare() {
        try {
            if (memo.compared >= 3 || items.length === 0) return
            memo.compared++
            var parts = Probe.compare(items, memo.builtLat, memo.builtLon)
            for (var i = 0; i < parts.length; i++) command(200 + i, parts[i])
        } catch (e) { }
    }
    Timer { interval: 2500; running: true; onTriggered: app.probe() }
    Timer { id: compareLater; interval: 400; onTriggered: app.compare() }

    Timer { interval: 15000; running: app.st === null; onTriggered: app.silent = true }
    Timer { id: noticeTime; interval: 4000; onTriggered: app.notice = false }

    // before the first state
    Words {
        visible: app.st === null
        anchors.centerIn: parent
        width: parent.width - 96
        horizontalAlignment: Text.AlignHCenter
        wraps: true
        level: app.silent ? "text" : "fine"
        font.pixelSize: 28
        text: app.silent ? app.tr("silent") : app.tr("starting")
    }

    // the list, or what stands in for it
    Loader {
        anchors.fill: parent
        visible: app.page === ""
        source: app.st === null ? "" : app.instead === "welcome" ? "Welcome.qml" : app.instead !== "" ? "Status.qml"
              : app.tile ? "Half.qml" : "Full.qml"
    }

    // over it: an article, or the settings
    Loader {
        anchors.fill: parent
        source: app.page === "article" ? "Article.qml" : app.page === "settings" ? "Settings.qml" : ""
    }

    // a place was tapped while the car drives
    Rectangle {
        objectName: "notice"
        visible: app.notice
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin: 16
        width: parent.width - 80; height: 92
        radius: 2
        color: Look.PANEL
        border.width: 2
        border.color: Look.MARK
        Words {
            anchors.centerIn: parent
            width: parent.width - 48
            horizontalAlignment: Text.AlignHCenter
            level: "heading"
            text: app.tr("moving")
        }
        MouseArea { anchors.fill: parent; onClicked: { noticeTime.stop(); app.notice = false } }
    }
}
