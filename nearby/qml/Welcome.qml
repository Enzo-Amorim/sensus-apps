// SPDX-License-Identifier: MIT
// Welcome.qml - what is shown while the app is offline: what the app is for, what it would send and that it asks
// first, the language, and the button that takes it online. On the home screen there is room for one sentence and
// the way to the full screen.
import QtQuick 2.0
import "Wiki.js" as Wiki

Item {
    id: welcome

    // ---- full screen
    Column {
        visible: !app.tile
        x: 36; y: 48
        width: parent.width - 72
        spacing: 22

        Words {
            width: parent.width
            level: "title"
            text: app.tr("name")
        }
        Words {
            width: parent.width
            wraps: true
            text: app.tr("welcome")
        }
        Words {
            width: parent.width
            level: "fine"
            wraps: true
            lineHeight: 1.2
            text: app.tr("welcomeAsk")
        }
        Words {
            width: parent.width
            level: "fine"
            wraps: true
            color: "#ffd9a8"
            text: app.tr("parked")
        }
        Item { width: 1; height: 2 }       // a little more air above the buttons
        Row {
            spacing: 12
            Repeater {
                model: Wiki.LANGS.length
                Tap {
                    objectName: "lang:" + Wiki.LANGS[index].code
                    text: Wiki.LANGS[index].name
                    picked: app.lang === Wiki.LANGS[index].code
                    onClicked: app.command(2, index)
                }
            }
        }
        Tap {
            objectName: "online"
            look: "main"
            text: app.tr("goOnline")
            onClicked: app.command(1, 1)
        }
    }

    // ---- on the home screen
    Item {
        visible: app.tile
        anchors.fill: parent
        Words {
            anchors.left: parent.left; anchors.leftMargin: 36
            anchors.right: wider.left; anchors.rightMargin: 28
            anchors.verticalCenter: parent.verticalCenter
            wraps: true
            maximumLineCount: 4
            text: app.tr("welcome")
        }
        Tap {
            id: wider
            objectName: "full"
            anchors.right: parent.right; anchors.rightMargin: 36
            anchors.verticalCenter: parent.verticalCenter
            look: "main"
            text: app.tr("full")
            onClicked: app.fullScreenAsked()
        }
    }
}
