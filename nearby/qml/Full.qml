// SPDX-License-Identifier: MIT
// Full.qml - the list in full screen: the app's name, one line about the list (or about what went wrong with the last
// try), the two buttons, and under them every place, nearest first.
import QtQuick 2.0

Item {
    id: full

    property string trouble: app.reason(true)      // "" when the last try went well

    Item {
        id: head
        width: parent.width
        height: Math.max(108, lines.y + lines.height + 16)

        Column {
            id: lines
            x: 24; y: 16
            width: buttons.x - x - 12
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
                color: full.trouble !== "" ? "#ffb4a8" : "#aab6c2"
                text: full.trouble !== "" ? full.trouble : app.summary()
            }
        }

        Row {
            id: buttons
            anchors.right: parent.right; anchors.rightMargin: 8
            y: 16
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

    Rectangle {
        id: rule
        anchors.top: head.bottom
        width: parent.width; height: 1
        color: "#26ffffff"
    }

    // A row for each number up to the count of places, and each row looks its place up: when the car moves on and the
    // list is made anew with as many places, the rows stay and the list is not thrown back to its top.
    ListView {
        objectName: "list"
        anchors.top: rule.bottom; anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: app.items.length
        delegate: Place {
            item: app.items[index]
            last: index === app.items.length - 1
            onClicked: app.open(item)
        }
    }
}
