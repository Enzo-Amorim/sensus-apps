// SPDX-License-Identifier: MIT
// Place.qml - one row of the list: how far away a place is and in which direction, its name, and what it is.
//
//     Place { item: app.items[1]; onClicked: app.open(item) }
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: place
    objectName: "place"

    property var item: null                // a place of app.items; for a moment there may be none while the list changes
    signal clicked()

    property bool given: item !== null && item !== undefined
    property real towards: given && typeof item.bearing === "number" ? item.bearing : 0

    width: parent ? parent.width : 0
    height: 104

    Rectangle { x: 40; width: parent.width - 80; height: 1; color: Look.LINE }

    // under the finger
    Rectangle { anchors.fill: parent; visible: finger.pressed; color: Look.PRESSED }

    // how far, and which way
    Metres {
        x: 40; y: 10
        size: 40
        given: place.given
        distance: place.given ? place.item.dist : 0
    }
    Row {
        x: 42
        anchors.baseline: what.baseline
        height: 24
        spacing: 9
        Glyph {
            anchors.verticalCenter: parent.verticalCenter
            picture: "north"
            side: 20
            opacity: 0.65
            rotation: place.towards
        }
        Words {
            anchors.verticalCenter: parent.verticalCenter
            level: "fine"
            text: place.given ? app.point(place.towards) : ""
        }
    }

    // what is there
    Words {
        id: name
        x: 196; y: 17
        width: (app.moving ? parent.width - 40 : onwards.x - 12) - x
        level: "heading"
        text: place.given ? place.item.title : ""
    }
    Words {
        id: what
        x: 196
        anchors.top: name.bottom; anchors.topMargin: 3
        width: name.width
        level: "fine"
        text: place.given && typeof place.item.desc === "string" ? place.item.desc : ""
    }

    // it opens: not while the car drives
    Glyph {
        id: onwards
        visible: !app.moving
        anchors.right: parent.right; anchors.rightMargin: 36
        anchors.verticalCenter: parent.verticalCenter
        picture: "next"
        side: 32
        opacity: 0.6
    }

    MouseArea { id: finger; anchors.fill: parent; onClicked: place.clicked() }
}
