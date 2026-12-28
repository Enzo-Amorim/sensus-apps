// SPDX-License-Identifier: MIT
// Something to press with a fingertip, in a car: 76 pixels high at the least, and as wide as its words need.
//
//     Tap { look: "main"; text: "Go online" }               the one that the screen is about: a dark plate, orange edge
//     Tap { text: "Exchange"; onClicked: ... }              a quiet one: the same plate, grey edge
//     Tap { look: "choice"; text: "5 km"; picked: true }    one of a group: words alone, underlined when in force
//     Tap { look: "bare"; picture: "back" }                 a picture alone, 76 x 76, nothing drawn around it
//     Tap { look: "bare"; picture: "refresh"; working: true }     its picture turns round while something is under way
//     Tap { ...; ready: false }                             grey, and deaf to the finger
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: tap
    property string text: ""
    property string picture: ""            // a name of qml/icons, see Glyph
    property string look: "quiet"          // "quiet", "main", "choice" or "bare"
    property bool picked: false
    property bool working: false
    property bool ready: true
    signal clicked()

    property bool plate: look === "main" || look === "quiet"

    height: look === "main" ? 92 : 76
    width: look === "bare" ? 76 : look === "choice" ? inside.width + 4 : Math.max(76, inside.width + 52)

    Rectangle {
        visible: tap.plate || finger.pressed
        anchors.fill: parent
        radius: 2
        color: finger.pressed ? Look.PRESSED : Look.PANEL
        border.width: tap.plate ? 2 : 0
        border.color: !tap.ready ? "#333333" : tap.look === "main" || tap.picked ? Look.MARK : "#444444"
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
            side: 44
            // a turn is always finished, so the picture stands upright again when the work is done
            NumberAnimation on rotation { running: tap.working; loops: Animation.Infinite; alwaysRunToEnd: true; from: 0; to: 360; duration: 1000 }
        }
        Words {
            anchors.verticalCenter: parent.verticalCenter
            visible: tap.text !== ""
            level: tap.look === "choice" && !tap.picked ? "text" : "heading"
            font.pixelSize: tap.look === "choice" ? 32 : 28
            text: tap.text
            color: !tap.ready ? Look.OFF : tap.look === "choice" && !tap.picked ? "#cfcfcf" : Look.WHITE
        }
    }
    Rectangle {
        visible: tap.look === "choice" && tap.picked
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin: 8
        width: inside.width; height: 3
        color: Look.MARK
    }
    MouseArea { id: finger; anchors.fill: parent; enabled: tap.ready; onClicked: tap.clicked() }
}
