// SPDX-License-Identifier: MIT
// App.qml - the one screen of the app, in its two sizes. It shows the car's equalizer as the logic last saw it
// (docs/interface.md has the line of state and the commands) and asks for one thing at a time. While something is
// being asked everything that would ask for more is shut, because the logic drops what comes meanwhile.
//
//   first use:  "Read my sound"  ->  "Try one step"  ->  the presets, the handles and Compare open
import QtQuick 2.0
import "Look.js" as Look
import "Presets.js" as Presets

Item {
    id: app
    clip: true

    // ---- from the host, through main.qml
    property bool tile: false              // the place on the home screen, not the full screen
    property string stateJson: ""
    signal fullScreenAsked()
    signal command(int what, int value)

    // ---- what the logic last said
    property var st: null
    property bool known: number("ready") === 1
    property bool busy: number("busy") === 1
    property int job: number("job")
    property int end: number("end")
    property int bands: number("bands") === 5 || number("bands") === 9 ? number("bands") : 0
    property bool first: number("first") === 1          // the values from before this app are kept
    property bool moved: number("moved") === 1          // one step was tried in this car, and it worked
    property var level: []                              // what the car has, as last seen
    property var begin: []                              // what it had before this app
    property var own: [[], [], []]
    property bool heard: false                          // `level` was read since the app started
    property int boost: number("boost")                 // the step that is on: 0 off, 1 to 3
    property bool toned: number("toned") === 1          // bass and subwoofer without the boost are kept
    property int next: 0                                // a step that is set by itself once the preset is there
    property bool compared: false                       // the person was shown what the car says about them, before the first boost
    property var steps: ["Off", "Low", "Medium", "High"]

    // ---- what the person is doing
    property var goal: null                // what was asked for and has not ended: { what, name, levels, saying }
    property bool asked: false             // the command is out, and no word about it has come back yet
    property var draft: null               // the levels under the finger
    property var mine: null                // while the old sound plays for comparison: the one to go back to, { name, levels }
    property string hint: ""               // the name that was chosen last; two sets may have the same levels
    property string note: ""               // one sentence about the last touch
    property var keeping: null             // an own place that was asked for: { place, levels }
    property int waited: 0                 // seconds
    property var four: ["Flat", "Rock", "Electronic", "Hip-hop"]        // the tile's
    property var fresh: []                 // names in the order of their last use, the latest first

    property bool idle: known && !busy && !asked && draft === null
    property bool open: idle && moved && bands > 0                      // the presets
    property bool comparing: mine !== null
    property var shown: draft !== null ? draft : goal !== null && goal.levels !== null ? goal.levels : heard && bands > 0 ? level : null
    property string name: nameOf()
    property bool failed: !busy && !asked && end > 1
    property bool carsOwn: number("preset") !== 0 && number("preset") !== 255   // Warm and the like; 255 is "none", as after a change of ours
    property bool custom: heard && carsOwn && !busy && !asked && (end === 1 || end === 6)
    property var handles: bands === 5 ? ["100", "300", "1k", "3k", "10k"] : ["1", "2", "3", "4", "5", "6", "7", "8", "9"]

    function number(name) { return st !== null && typeof st[name] === "number" ? st[name] : 0 }
    function row(v) {                      // as many levels as there are bands, or nothing
        var out = [], i
        if (!(v instanceof Array) || bands === 0 || v.length < bands) return out
        for (i = 0; i < bands; i++) out.push(typeof v[i] === "number" ? v[i] : 0)
        return out
    }
    function same(a, b) {
        if (!a || !b || a.length === 0 || a.length !== b.length) return false
        for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) return false
        return true
    }

    // ---- the state comes in
    onStateJsonChanged: read()
    function read() {
        var o = null, was = busy || asked
        try { o = JSON.parse(stateJson) } catch (e) { o = null }
        if (o === null || typeof o !== "object") return
        asked = false
        st = o
        level = row(o.level)
        begin = row(o.begin)
        own = o.own instanceof Array && o.own.length === 3 ? [row(o.own[0]), row(o.own[1]), row(o.own[2])] : [[], [], []]
        if (!busy && bands > 0 && (end === 1 || end === 6 || end === 7 || end === 9 || end === 10)) heard = true
        if (keeping !== null && same(own[keeping.place], keeping.levels)) kept()
        if (was && !busy) over()
    }
    function over() {                      // what was asked for has ended
        var g = goal
        goal = null
        if (g === null) return
        if (g.what === 8 || g.what === 9) { if (end === 1) boosted(g); return }
        if (end !== 1 || g.levels === null) { if (end === 1 && g.what === 2) note = "It works. Pick a preset, or drag a handle."; return }
        if (g.what === 40) { mine = { name: g.from, levels: g.old, boost: g.step }; return }
        mine = null
        hint = g.name
        used(g.name)
        if (g.then > 0) { next = g.then; soon.restart() }      // the comparison had switched it off
    }

    // ---- names and sets
    function presetNamed(n) {
        for (var i = 0; i < Presets.LIST.length; i++) if (Presets.LIST[i].name === n) return Presets.LIST[i]
        return null
    }
    function place(n) { return n === "My 1" ? 0 : n === "My 2" ? 1 : n === "My 3" ? 2 : -1 }
    function levelsOf(n) {
        var p = presetNamed(n)
        if (p !== null) return bands === 5 ? p.five : bands === 9 ? p.nine : []
        return place(n) >= 0 ? own[place(n)] : n === "Your old sound" ? begin : []
    }
    function nameOf() {
        var i, l = shown
        if (l === null) return ""
        if (goal !== null && goal.levels !== null && goal.name !== "") return goal.name
        if (hint !== "" && same(levelsOf(hint), l)) return hint
        for (i = 0; i < Presets.LIST.length; i++) if (same(levelsOf(Presets.LIST[i].name), l)) return Presets.LIST[i].name
        for (i = 1; i < 4; i++) if (same(levelsOf("My " + i), l)) return "My " + i
        return same(begin, l) ? "Your old sound" : "Changed"
    }
    function used(n) {                     // the four of the tile: a new one takes the place of the one that was used longest ago
        var i, k, oldest = 0, age = -1, list
        if (presetNamed(n) === null && place(n) < 0) return
        list = [n]
        for (i = 0; i < fresh.length; i++) if (fresh[i] !== n) list.push(fresh[i])
        if (four.indexOf(n) < 0) {
            for (i = 0; i < 4; i++) {
                k = list.indexOf(four[i])
                if (k < 0) k = 100 + i
                if (k > age) { age = k; oldest = i }
            }
            k = four.slice(0)
            k[oldest] = n
            four = k
        }
        fresh = list
    }

    // ---- what the screen asks for
    function ask(what, value, g) {
        note = ""
        goal = g
        waited = 0
        patience.restart()
        if (what === 3) wish(g.levels)
        asked = true
        command(what, value)
    }
    function wish(levels) { for (var i = 0; i < levels.length; i++) command(5, i * 64 + levels[i] + 12) }
    function readCar() { if (idle) ask(1, 0, { what: 1, name: "", levels: null, saying: "Reading your sound" }) }
    function tryStep() { if (idle) ask(2, 0, { what: 2, name: "", levels: null, saying: "Trying one step" }) }
    function putBack() { if (idle && first) ask(4, 0, { what: 4, name: "Your old sound", levels: begin, saying: "Putting your old sound back" }) }
    function choose(n) {
        var l = levelsOf(n)
        if (!open) return
        if (l.length === 0) { note = n + " is empty. Hold it to keep the present sound there."; return }
        if (place(n) >= 0) ask(7, place(n), { what: 7, name: n, levels: l, then: later(), saying: "Setting " + n })
        else ask(3, 0, { what: 3, name: n, levels: l, then: later(), saying: "Setting " + n })
    }
    function later() { return comparing ? mine.boost : 0 }
    function boostTo(n) {
        if (!open) return
        if (comparing) { note = "The old sound is playing. Tap Compare first."; return }
        if (n > 0 && !toned && !compared) ask(8, 0, { what: 8, name: "", levels: null, saying: "Reading bass and subwoofer" })
        else ask(9, n, { what: 9, name: "", levels: null, step: n, saying: n > 0 ? "Bass boost: " + steps[n] : "Bass boost off" })
    }
    function boosted(g) {                  // it was read, or it was moved
        var t = st.tone instanceof Array && st.tone.length === 2 ? st.tone : [0, 0]
        var values = "bass " + signed(t[0]) + (t[1] < -12 || t[1] > 12 ? "" : ", subwoofer " + signed(t[1]))
        if (g.what === 8) { compared = true; note = "The car says " + values + ". If its own Sound page says the same, tap the boost again."; return }
        if (g.step === 0) note = "The boost is off: " + values + ", as before."
        else if (number("deaf") > 0) note = "Only the " + (number("deaf") === 2 ? "bass" : "subwoofer") + " reacts in this car. Now " + values + "."
        else note = "Now " + values + ". Keep the volume low at first."
    }
    function signed(v) { return (v > 0 ? "+" : "") + v }
    function keep(n) {
        if (!open) return
        if (!heard) { note = "Read your sound first. Then hold " + n + " to keep it."; return }
        if (comparing) { note = "The old sound is playing. Tap Compare first, then hold " + n + "."; return }
        keeping = { place: place(n), levels: level }
        if (same(own[place(n)], level)) { kept(); return }
        note = ""
        wish(level)
        safe.restart()
        command(6, place(n))
    }
    function kept() {
        var n = "My " + (keeping.place + 1)
        keeping = null
        safe.stop()
        hint = n
        note = "Kept as " + n + ". Tap it to come back to this sound."
    }
    function compare() {
        if (!switchable()) return
        if (comparing) ask(3, 0, { what: 3, name: mine.name, levels: mine.levels, then: mine.boost, saying: "Back to " + (mine.name === "Changed" ? "your changes" : mine.name) })
        else ask(4, 0, { what: 40, name: "", levels: begin, from: name, old: level, step: boost, saying: "Your old sound, to compare" })
    }
    function switchable() { return open && heard && first && (comparing || boost > 0 || !same(level, begin)) }
    function drag(band, to) {
        var l = (draft !== null ? draft : level).slice(0)
        l[band] = to
        note = ""
        draft = l
    }
    function drop() {
        var l = draft
        draft = null
        if (l === null || same(l, level)) return
        ask(3, 0, { what: 3, name: "", levels: l, saying: "Setting your change" })
    }

    Timer {                                // no word came back: the logic dropped it, or it ended as the time before
        id: patience
        interval: 1500
        onTriggered: {
            if (!app.asked) return
            app.asked = false
            app.goal = null
            if (app.end < 2) app.note = "That did not start. Try again."
        }
    }
    Timer {                                // not from inside the news that the preset is there
        id: soon
        interval: 50
        onTriggered: app.boostTo(app.next)
    }
    Timer {
        id: safe
        interval: 1500
        onTriggered: {
            if (app.keeping === null) return
            app.note = "My " + (app.keeping.place + 1) + " could not be saved. Hold it once more."
            app.keeping = null
        }
    }
    Timer { interval: 1000; repeat: true; running: !app.known || app.busy; onTriggered: app.waited++ }

    // ---- what the screen says
    function heading() {                   // under the title: the name of the present set, or what is going on
        if (!known) return "Starting"
        if (busy || asked) return goal !== null ? goal.saying : "Asking the car"
        if (picture.band >= 0 && shown !== null) return finger()
        if (shown === null) return moved ? "Not read since the start" : "Not read yet"
        if (custom) return "One of the car's own presets"
        if (comparing) return "Your old sound, to compare"
        return moved ? name : "Your sound now"
    }
    function finger() {                    // the band under the finger, and where it stands
        var b = picture.band, v = shown[b]
        return (bands === 5 ? handles[b] + " Hz" : "Band " + handles[b]) + " at " + (v > 0 ? "+" : "") + v
    }
    function sentence() {                  // at the most two lines: what happens now, or what to do next
        if (!known) return waited < 6 ? "" : "The app's own saved file cannot be read, so nothing is asked. Close the app and open it again."
        if (busy || asked) {
            if (waited >= 6) return "The car has not confirmed it. If it does not, the values from before go back. This takes " + (goal !== null && goal.what === 9 ? 20 : 15) + " seconds at the most."
            if (goal !== null && goal.what === 2) return (bands === 5 ? "The 100 Hz band" : "Band 1") + " moves by one step and goes back. About 5 seconds."
            if (goal !== null && goal.what === 8) return "About 4 seconds. Nothing is changed."
            return goal !== null && goal.what === 1 ? "Asking the car for its values. About 2 seconds." : ""
        }
        if (note !== "") return note
        if (custom) return "Open the car's Sound settings and choose Custom (Personalizado) in the equalizer. Then come back."
        if (failed) return why()
        if (!heard) return moved ? "" : "For a parked car. This reads the equalizer and changes nothing."
        if (!moved) return (bands === 5 ? "The 100 Hz band" : "Band 1") + " moves by one step and goes back. If that works, the presets open."
        if (comparing) return "Tap Compare again to go back to " + (mine.name === "Changed" ? "your changes" : mine.name) + "."
        if (name === "Changed") return "Hold My 1, My 2 or My 3 to keep this sound."
        return heard && number("preset") === 255 ? "The car's own equalizer page is empty now. Tap Custom (Personalizado) there to get the car's sound back." : ""
    }
    function why() {
        if (end === 2) return "The car's sound program is not running. Play some music, then try again."
        if (end === 3) return "This car has another software version. Nothing was changed. Look for a newer version of this app."
        if (end === 4) return "The car did not answer. Play some music, wait a moment, then try again."
        if (end === 5) return "The car did not say how many bands it has, so nothing more was asked. Try again in a minute."
        if (end === 6) return "Open the car's Sound settings and choose Custom (Personalizado) in the equalizer. Then come back."
        if (end === 9 && job === 4) return "This car did not take the boost. Bass and subwoofer are where they were."
        if (end === 7) return "Your old sound could not be saved, so nothing was changed. Close the app, open it and try again."
        if (end === 8 && (job === 0 || !first)) return "The car did not take the question. Nothing was changed. Try again."
        if (end === 9 && (job === 0 || !first)) return "The car's answer was not clear. Nothing was changed. Try again."
        if (end === 8) return "The car did not take a message. If it sounds wrong, put your old sound back."
        if (end === 9) return "The car shows other values than asked for. If it sounds wrong, put your old sound back."
        if (end === 10) return "One level was out of the car's range. Nothing was changed. Pick a preset."
        return "It was stopped before the end. Read your sound again to see where it is."
    }
    function brief() {                     // the same on the home screen, where only the presets are
        if (!known) return waited < 6 ? "" : sentence()
        if (!moved) return "Open the app to set it up."
        if (busy || asked) return waited < 6 ? heading() : sentence()
        if (note !== "" || custom || end === 3) return sentence()
        if (failed) return "The car did not do it. Open the app to see what to do."
        return ""
    }

    // ==== the full screen
    Item {
        anchors.fill: parent
        visible: !app.tile
        Words {
            id: title
            x: 36; y: 18
            level: "title"; font.pixelSize: 46
            text: "Sound"
        }
        Words {
            objectName: "heading"
            x: 36; y: 76
            width: 460
            font.pixelSize: 24
            color: picture.band >= 0 ? Look.WHITE : Look.GREY
            text: app.heading()
        }
        Tap {
            objectName: "compare"
            x: parent.width - width - 36; y: 30
            width: 196; height: 68
            text: "Compare"
            chosen: app.comparing
            ready: app.switchable()
            onClicked: app.compare()
        }
        Curve {
            id: picture
            objectName: "curve"
            x: 36; y: 118
            width: parent.width - 72
            levels: app.shown
            names: app.handles
            ends: app.bands === 9
            usable: app.known && !app.busy && !app.asked && app.moved && app.heard && !app.comparing
            plain: app.comparing
            onDropped: app.drop()
            onLost: app.draft = null
            Component.onCompleted: dragged.connect(app.drag)
        }
        Item {
            objectName: "presets"
            x: 36; y: 432
            Repeater {
                model: 12
                Tap {
                    property string called: index < 9 ? Presets.LIST[index].name : "My " + (index - 8)
                    objectName: "set " + called
                    property int line: Math.floor(index / 4)
                    width: (app.width - 72 - 24) / 4; height: 64
                    x: (index - 4 * line) * (width + 8); y: line * 70
                    look: "set"
                    text: called
                    ready: app.open
                    chosen: app.shown !== null && app.draft === null && app.moved && !app.comparing && !app.custom && app.name === called
                    faint: index > 8 && app.own[index - 9].length === 0
                    holds: index > 8
                    onClicked: app.choose(called)
                    onHeld: app.keep(called)
                }
            }
        }
        Words {
            x: 36; y: 660
            width: 150
            font.pixelSize: 24
            color: Look.WHITE
            text: "Bass boost"
        }
        Repeater {
            model: 4
            Tap {
                objectName: "boost " + app.steps[index]
                width: 124; height: 64
                x: app.width - 36 - (4 - index) * (width + 8) + 8; y: 642
                look: "set"
                text: app.steps[index]
                ready: app.open
                chosen: app.moved && !app.comparing && (app.goal !== null && app.goal.what === 9 ? app.goal.step === index : app.boost === index)
                onClicked: app.boostTo(index)
            }
        }
        Words {
            objectName: "told"
            x: 36; y: 712
            width: parent.width - 72
            wraps: true
            maximumLineCount: 2
            font.pixelSize: 23
            lineHeight: 1.1
            color: (app.failed || app.custom) && app.note === "" ? Look.TROUBLE : Look.GREY
            text: app.sentence()
        }
        Item {
            id: buttons
            x: 36; y: parent.height - 76
            width: parent.width - 72; height: 64
            property bool trying: app.heard && !app.moved
            property bool one: !app.moved || !app.heard || app.failed || app.custom          // the one clear button
            property real half: (width - 12) / 2
            Tap {
                objectName: "go"
                visible: buttons.one
                width: app.first ? buttons.half : buttons.width
                look: "main"
                ready: app.idle
                text: buttons.trying ? "Try one step" : app.heard ? "Read again" : "Read my sound"
                onClicked: { if (buttons.trying) app.tryStep(); else app.readCar() }
            }
            Tap {
                objectName: "back"
                visible: app.first
                x: buttons.one ? buttons.half + 12 : 0
                width: buttons.one ? buttons.half : buttons.width
                ready: app.idle
                text: "Put my old sound back"
                onClicked: app.putBack()
            }
        }
    }

    // ==== the place on the home screen
    Item {
        anchors.fill: parent
        visible: app.tile
        MouseArea {
            objectName: "wider"
            width: parent.width
            height: app.moved ? 210 : parent.height
            onClicked: app.fullScreenAsked()
        }
        Words {
            objectName: "large"
            x: 34
            width: parent.width - 68
            anchors.baseline: parent.top
            anchors.baselineOffset: 98
            level: "large"; font.pixelSize: 72
            text: !app.known || !app.moved || app.shown === null ? "Sound" : app.comparing ? "Your old sound" : app.custom ? "Car's own preset" : app.name
        }
        Words {
            objectName: "brief"
            x: 40; y: 126
            width: parent.width - 80
            wraps: true
            maximumLineCount: 2
            lineHeight: 1.1
            color: app.known && app.moved && (app.failed || app.custom) && app.note === "" ? Look.TROUBLE : Look.GREY
            text: app.brief()
        }
        Item {
            objectName: "four"
            visible: app.known && app.moved
            x: 40; y: parent.height - 139
            Repeater {
                model: 4
                Tap {
                    property string called: app.four[index]
                    objectName: "tile " + index
                    width: (app.width - 80 - 24) / 4; height: 96
                    x: index * (width + 8)
                    look: "set"
                    text: called
                    ready: app.open
                    chosen: app.shown !== null && !app.comparing && !app.custom && app.name === called
                    onClicked: app.choose(called)
                }
            }
        }
    }
}
