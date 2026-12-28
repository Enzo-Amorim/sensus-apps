// SPDX-License-Identifier: MIT
// Something to press with a fingertip, in a car: 76 pixels high at the least, and as wide as its words need.
//
//     Tap { look: "main"; text: "Start" }                 the one that the screen is about: a dark plate, orange edge
//     Tap { text: "Open"; onClicked: ... }          a quiet one: the same plate, grey edge
//     Tap { ...; ready: false }                     grey, and deaf to the finger
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: tap
    property string text: ""
    property string look: "quiet"          // "quiet" or "main"
    property bool ready: true
    signal clicked()

    height: look === "main" ? 92 : 76
    width: Math.max(76, words.width + 52)

    Rectangle {
        anchors.fill: parent
        radius: 2
        color: finger.pressed ? Look.PRESSED : Look.PANEL
        border.width: 2
        border.color: !tap.ready ? "#333333" : tap.look === "main" ? Look.MARK : "#444444"
    }
    Words {
        id: words
        anchors.centerIn: parent
        level: "heading"
        text: tap.text
        color: tap.ready ? Look.WHITE : Look.OFF
    }
    MouseArea { id: finger; anchors.fill: parent; enabled: tap.ready; onClicked: tap.clicked() }
}
