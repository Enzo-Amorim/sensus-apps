// SPDX-License-Identifier: MIT
// Nearest.qml - the nearest place, large: how far, which way, its name, and what it is. A tap opens it.
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: nearest
    objectName: "nearest"

    property var item: app.items.length > 0 ? app.items[0] : null
    property bool given: item !== null && item !== undefined
    property int size: 104                 // of the number
    height: all.height

    Rectangle { anchors.fill: parent; visible: finger.pressed; color: Look.PRESSED }

    Column {
        id: all
        width: parent.width
        Metres {
            size: nearest.size
            given: nearest.given
            distance: nearest.given ? nearest.item.dist : 0
        }
        Words {
            width: parent.width
            level: "heading"
            font.pixelSize: 30
            wraps: true
            maximumLineCount: 2
            text: nearest.given ? nearest.item.title : ""
        }
        Item { width: 1; height: 6 }
        Words {
            width: parent.width
            level: "fine"
            font.pixelSize: 24
            wraps: true
            maximumLineCount: 2
            visible: text !== ""
            text: nearest.given && typeof nearest.item.desc === "string" ? nearest.item.desc : ""
        }
    }
    MouseArea { id: finger; anchors.fill: parent; onClicked: app.open(nearest.item) }
}
