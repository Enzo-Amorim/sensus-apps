// SPDX-License-Identifier: MIT
// Half.qml - the list in the app's place on the home screen: the nearest places, as many as fit and three at the
// most, and the way to the full screen. Nothing scrolls here.
import QtQuick 2.0

Item {
    id: half

    property int rowHeight: 108            // the height of a Place
    property int rows: Math.max(0, Math.min(3, app.items.length, Math.floor(height / rowHeight)))

    Column {
        id: nearest
        width: parent.width - 84           // the button has the rest
        y: Math.max(0, Math.round((parent.height - half.rows * half.rowHeight) / 2))
        Repeater {
            model: half.rows
            Place {
                item: app.items[index]
                last: index === half.rows - 1
                onClicked: app.open(item)
            }
        }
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
