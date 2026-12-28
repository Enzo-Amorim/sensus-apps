// SPDX-License-Identifier: MIT
// Welcome.qml - what is shown while the app is offline: what the app is for, what it would send and that it asks
// first, the language, and the button that takes it online. On the home screen there is room for one sentence and
// the way to the full screen.
import QtQuick 2.0
import "Wiki.js" as Wiki

Item {
    id: welcome

    Dial {
        id: rings
        x: app.tile ? 440 : Math.round((parent.width - width) / 2)
        y: app.tile ? 74 : 66
        size: app.tile ? 128 : 132
        bare: true
    }

    // ---- full screen
    Item {
        visible: !app.tile
        anchors.fill: parent

        Column {
            x: 40; y: 362
            width: parent.width - 80
            spacing: 14
            Words {
                width: parent.width
                level: "title"
                wraps: true
                maximumLineCount: 2
                text: app.tr("welcome")
            }
            Words {
                width: parent.width
                level: "fine"
                wraps: true
                lineHeight: 1.15
                text: app.tr("welcomeAsk")
            }
            Words {
                width: parent.width
                level: "fine"
                wraps: true
                text: app.tr("parked")
            }
        }
        Row {
            x: 40
            anchors.bottom: go.top; anchors.bottomMargin: 14
            spacing: 40
            Repeater {
                model: Wiki.LANGS.length
                Tap {
                    objectName: "lang:" + Wiki.LANGS[index].code
                    look: "choice"
                    text: Wiki.LANGS[index].name
                    picked: app.lang === Wiki.LANGS[index].code
                    onClicked: app.command(2, index)
                }
            }
        }
        Tap {
            id: go
            objectName: "online"
            x: 40
            anchors.bottom: parent.bottom; anchors.bottomMargin: 28
            width: parent.width - 80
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
            x: 40; y: 48
            width: 350
            font.pixelSize: 30
            wraps: true
            maximumLineCount: 5
            text: app.tr("welcome")
        }
        Tap {
            objectName: "full"
            x: 40
            anchors.bottom: parent.bottom; anchors.bottomMargin: 28
            width: 350
            look: "main"
            text: app.tr("full")
            onClicked: app.fullScreenAsked()
        }
    }
}
