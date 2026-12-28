// SPDX-License-Identifier: MIT
// Switch.qml - on or off, for a fingertip: 100 x 76 to touch, 84 x 46 to see.
//
//     Switch { on: app.online; onClicked: ... }
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: change
    property bool on: false
    signal clicked()

    width: 100; height: 76

    Rectangle {
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: 84; height: 46
        radius: 23
        antialiasing: true
        color: finger.pressed ? Look.PRESSED : Look.PANEL
        border.width: 2
        border.color: change.on ? Look.MARK : "#555555"
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            x: change.on ? parent.width - width - 8 : 8
            width: 30; height: 30
            radius: 15
            antialiasing: true
            color: change.on ? Look.WHITE : "#8a8a8a"
        }
    }
    MouseArea { id: finger; anchors.fill: parent; onClicked: change.clicked() }
}
