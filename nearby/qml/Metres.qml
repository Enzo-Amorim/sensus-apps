// SPDX-License-Identifier: MIT
// Metres.qml - a distance: the number large, its unit small beside it, on one line.
//
//     Metres { distance: place.item.dist; size: 40 }
import QtQuick 2.0

Item {
    id: metres
    property real distance: 0
    property bool given: true              // false: nothing is shown
    property int size: 40

    property string words: given ? app.far(distance) : ""
    property int gap: words.lastIndexOf(" ")

    width: number.width + unit.anchors.leftMargin + unit.width
    height: number.height

    Words {
        id: number
        level: "large"
        font.pixelSize: metres.size
        text: metres.gap < 0 ? metres.words : metres.words.substring(0, metres.gap)
    }
    Words {
        id: unit
        anchors.left: number.right; anchors.leftMargin: metres.size > 60 ? 12 : 6
        anchors.baseline: number.baseline
        font.pixelSize: metres.size > 60 ? metres.size * 0.42 : 22
        text: metres.gap < 0 ? "" : metres.words.substring(metres.gap + 1)
    }
}
