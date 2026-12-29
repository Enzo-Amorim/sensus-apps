// SPDX-License-Identifier: MIT
// Something to press with a fingertip, in a car: 62 pixels high at the least.
//
//     Tap { look: "main"; text: "Read my sound" }    the one that the screen is about: a dark plate, orange edge
//     Tap { text: "Put my old sound back" }          a quiet one: the same plate, grey edge
//     Tap { look: "set"; text: "Rock"; chosen: true; faint: false }    one of many: no edge, orange when it is chosen
//     Tap { ...; ready: false }                      grey, and deaf to the finger
//     Tap { ...; holds: true; onHeld: ... }          tells a long press apart from a tap: held() after 0.8 s, no clicked()
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: tap
    property string text: ""
    property string look: "quiet"          // "quiet", "main" or "set"
    property bool ready: true
    property bool chosen: false
    property bool faint: false             // an own place with nothing in it yet
    property bool holds: false
    signal clicked()
    signal held()

    height: 72
    width: Math.max(76, words.width + 48)

    Rectangle {
        anchors.fill: parent
        radius: 2
        color: finger.pressed ? Look.PRESSED : Look.PANEL
        border.width: tap.look === "set" && !tap.chosen ? 0 : 2
        border.color: tap.chosen ? (tap.ready ? Look.MARK : "#7a4310") : !tap.ready ? "#333333" : tap.look === "main" ? Look.MARK : "#444444"
    }
    Words {
        id: words
        anchors.centerIn: parent
        level: tap.look === "set" && !tap.chosen ? "text" : "heading"
        font.pixelSize: 24
        text: tap.text
        color: !tap.ready ? Look.OFF : tap.faint ? Look.GREY : Look.WHITE
    }
    Timer {
        id: hold
        interval: 800
        onTriggered: { finger.done = true; tap.held() }
    }
    MouseArea {
        id: finger
        property bool done: false          // the long press was told: letting go is no tap any more
        anchors.fill: parent
        enabled: tap.ready
        onPressed: { done = false; if (tap.holds) hold.restart() }
        onReleased: hold.stop()
        onExited: hold.stop()
        onCanceled: hold.stop()
        onClicked: if (!done) tap.clicked()
    }
}
