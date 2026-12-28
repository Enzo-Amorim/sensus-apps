// SPDX-License-Identifier: MIT
// Half.qml - the app's place on the home screen: the nearest place, large, beside the dial with all of them, and the
// way to the full screen. Nothing scrolls here.
import QtQuick 2.0

Item {
    id: half

    Nearest {
        id: near
        x: 40; y: 34
        width: 350
        size: 96
    }
    Words {
        objectName: "more"
        visible: app.items.length > 1
        x: 40
        anchors.bottom: parent.bottom; anchors.bottomMargin: 26
        width: 350
        level: "fine"
        text: app.tr("andMore", app.items.length - 1, app.far(ring.reach))
    }

    Dial {
        id: ring
        x: 418
        anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 14
        size: 128
        words: false
        MouseArea { anchors.fill: parent; onClicked: app.fullScreenAsked() }
    }
    Tap {
        objectName: "full"
        anchors.right: parent.right; anchors.rightMargin: 6
        y: 6
        look: "bare"
        picture: "full"
        onClicked: app.fullScreenAsked()
    }
}
