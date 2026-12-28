// SPDX-License-Identifier: MIT
// Something to press with a fingertip, in a car: 76 pixels high at the least, and as wide as its words need.
//
//     Tap { text: "List"; onClicked: ... }                 a quiet one: grey, white words
//     Tap { look: "main"; text: "Save to USB" }            the one that the screen is about: white, dark words
//     Tap { ...; ready: false }                            pale, and deaf to the finger
import QtQuick 2.0

Item {
    id: tap
    property string text: ""
    property string look: "quiet"          // "quiet" or "main"
    property bool ready: true
    signal clicked()

    height: 76
    width: Math.max(76, words.width + 52)
    opacity: ready ? 1 : 0.35

    Rectangle {
        anchors.fill: parent
        radius: 12
        color: tap.look === "main" ? (finger.pressed ? "#c9d1d9" : "#ffffff")
             : (finger.pressed ? "#414a55" : "#2a3038")
    }
    Words {
        id: words
        anchors.centerIn: parent
        text: tap.text
        font.bold: true
        color: tap.look === "main" ? "#10151b" : "#ffffff"
    }
    MouseArea { id: finger; anchors.fill: parent; enabled: tap.ready; onClicked: tap.clicked() }
}
