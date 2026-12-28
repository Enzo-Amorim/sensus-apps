// SPDX-License-Identifier: MIT
// Place.qml - one row of the list: how far away a place is and in which direction, its name, and what it is.
//
//     Place { item: app.items[0]; onClicked: app.open(item) }
//     Place { item: app.items[2]; last: true }              the row at the end has no rule under it
import QtQuick 2.0

Item {
    id: place
    objectName: "place"

    property var item: null                // a place of app.items; for a moment there may be none while the list changes
    property bool last: false
    signal clicked()

    property bool given: item !== null && item !== undefined
    property real towards: given && typeof item.bearing === "number" ? item.bearing : 0

    width: parent ? parent.width : 0
    height: 108

    // under the finger
    Rectangle { anchors.fill: parent; visible: finger.pressed; color: "#18ffffff" }

    // how far, and which way
    Column {
        id: way
        x: 24
        width: 124
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2
        Words {
            width: parent.width
            level: "heading"
            text: place.given ? app.far(place.item.dist) : ""
        }
        Row {
            spacing: 8
            Glyph {
                anchors.verticalCenter: parent.verticalCenter
                picture: "north"
                side: 22
                opacity: 0.75
                rotation: place.towards
            }
            Words {
                anchors.verticalCenter: parent.verticalCenter
                level: "fine"
                text: place.given ? app.point(place.towards) : ""
            }
        }
    }

    // what is there
    Column {
        anchors.left: way.right; anchors.leftMargin: 16
        anchors.right: onwards.left; anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2
        Words {
            width: parent.width
            level: "heading"
            text: place.given ? place.item.title : ""
        }
        Words {
            width: parent.width
            level: "fine"
            visible: text !== ""
            text: place.given && typeof place.item.desc === "string" ? place.item.desc : ""
        }
    }

    // it opens: not while the car drives
    Glyph {
        id: onwards
        anchors.right: parent.right; anchors.rightMargin: 20
        anchors.verticalCenter: parent.verticalCenter
        picture: "next"
        side: 32
        opacity: app.moving ? 0.25 : 0.8
    }

    Rectangle {
        visible: !place.last
        anchors.bottom: parent.bottom
        x: 24
        width: parent.width - 48; height: 1
        color: "#26ffffff"
    }

    MouseArea { id: finger; anchors.fill: parent; onClicked: place.clicked() }
}
