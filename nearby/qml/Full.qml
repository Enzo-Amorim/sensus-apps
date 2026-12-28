// SPDX-License-Identifier: MIT
// Full.qml - the full screen: the app's name, one line about the list (or about what went wrong with the last try),
// the two buttons, the nearest place beside the dial, and under them every other place, nearest first.
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: full

    property string trouble: app.reason(true)      // "" when the last try went well

    Item {
        id: head
        width: parent.width
        height: Math.max(108, lines.y + lines.height + 8)

        Column {
            id: lines
            x: 40; y: 16
            width: buttons.x - x - 12
            spacing: 3
            Words {
                width: parent.width
                level: "title"
                text: app.tr("name")
            }
            // the count and the age of the list on one line; a failure may take two, so that its advice can be read
            Words {
                width: parent.width
                level: "fine"
                wraps: full.trouble !== ""
                maximumLineCount: 2
                color: full.trouble !== "" ? Look.TROUBLE : Look.GREY
                text: full.trouble !== "" ? full.trouble : app.summary()
            }
        }

        Row {
            id: buttons
            anchors.right: parent.right; anchors.rightMargin: 20
            y: 14
            Tap {
                objectName: "refresh"
                look: "bare"
                picture: "refresh"
                working: app.refreshing
                onClicked: app.refresh()
            }
            Tap {
                objectName: "settings"
                look: "bare"
                picture: "tune"
                onClicked: app.page = "settings"
            }
        }
    }

    // A row for each number up to the count of places, and each row looks its place up: when the car moves on and the
    // list is made anew with as many places, the rows stay and the list is not thrown back to its top.
    ListView {
        objectName: "list"
        anchors.top: head.bottom; anchors.bottom: locked.top
        width: parent.width
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        header: Item {
            width: parent ? parent.width : 0
            height: 336
            Nearest { x: 40; y: 36; width: 330 }
            Dial { x: 396; y: 26; size: 150 }
        }
        model: Math.max(0, app.items.length - 1)
        delegate: Place {
            item: app.items[index + 1]
            onClicked: app.open(item)
        }
    }

    // while the car drives nothing opens, and this says so before anybody tries
    Item {
        id: locked
        anchors.bottom: parent.bottom
        width: parent.width
        height: app.moving ? 84 : 0
        visible: app.moving
        Rectangle { x: 40; width: parent.width - 80; height: 1; color: Look.LINE }
        Words {
            x: 40
            width: parent.width - 80
            anchors.verticalCenter: parent.verticalCenter
            text: app.tr("movingLong")
        }
    }
}
