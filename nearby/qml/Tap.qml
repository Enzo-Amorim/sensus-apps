// SPDX-License-Identifier: MIT
// Something to press with a fingertip, in a car: 76 pixels high at the least, and as wide as its words need.
//
//     Tap { text: "English"; onClicked: ... }              a quiet one: grey, white words
//     Tap { look: "main"; text: "Go online" }               the one that the screen is about: white, dark words
//     Tap { look: "bare"; picture: "back" }                 a picture alone, 76 x 76, nothing drawn around it
//     Tap { text: "5 km"; picked: true }                    the one of a group that is in force
//     Tap { look: "bare"; picture: "refresh"; working: true }     its picture turns round while something is under way
import QtQuick 2.0

Item {
    id: tap
    property string text: ""
    property string picture: ""            // a name of qml/icons, see Glyph
    property string look: "quiet"          // "quiet", "main" or "bare"
    property bool picked: false
    property bool working: false
    signal clicked()

    property bool light: look === "main" || (picked && look !== "bare")     // a white plate: its words are dark

    height: 76
    width: look === "bare" ? 76 : Math.max(76, inside.width + 52)

    Rectangle {
        anchors.fill: parent
        radius: 12
        color: tap.look === "bare" ? (finger.pressed ? "#22ffffff" : "#00000000")
             : tap.light ? (finger.pressed ? "#c9d1d9" : "#ffffff")
             : (finger.pressed ? "#414a55" : "#2a3038")
    }
    Row {
        id: inside
        anchors.centerIn: parent
        spacing: 12
        Glyph {
            id: sign
            anchors.verticalCenter: parent.verticalCenter
            visible: tap.picture !== ""
            picture: tap.picture
            side: 40
            // a turn is always finished, so the picture stands upright again when the work is done
            NumberAnimation on rotation { running: tap.working; loops: Animation.Infinite; alwaysRunToEnd: true; from: 0; to: 360; duration: 1000 }
        }
        Words {
            anchors.verticalCenter: parent.verticalCenter
            visible: tap.text !== ""
            text: tap.text
            font.bold: true
            color: tap.light ? "#10151b" : "#ffffff"
        }
    }
    MouseArea { id: finger; anchors.fill: parent; onClicked: tap.clicked() }
}
