// SPDX-License-Identifier: MIT
// Status.qml - what stands where the list would be while there is none: a picture, a sentence that says why, and a
// button when the user can do something about it.
import QtQuick 2.0

Item {
    id: standIn

    property string why: app.instead       // "waiting", "nogps", "looking", "error" or "nothing"
    property bool busy: why === "waiting" || why === "looking"
    property bool further: why === "nothing" && app.radius < 10000

    // ---- full screen only: the name, and the way to the settings
    Words {
        visible: !app.tile
        x: 24; y: 16
        width: parent.width - 24 - 96
        level: "title"
        text: app.tr("name")
    }
    Tap {
        objectName: "settings"
        visible: !app.tile
        anchors.right: parent.right; anchors.rightMargin: 8
        y: 16
        look: "bare"
        picture: "tune"
        onClicked: app.page = "settings"
    }

    // ---- in the middle
    Column {
        anchors.centerIn: parent
        width: parent.width - 112
        spacing: 26

        Glyph {
            id: sign
            anchors.horizontalCenter: parent.horizontalCenter
            side: 72
            opacity: 0.85
            picture: standIn.why === "error" || standIn.why === "nogps" ? "warn" : standIn.why === "nothing" ? "pin" : "refresh"
            // round and round while something is awaited, and only while the screen is seen; upright after that
            NumberAnimation on rotation {
                running: standIn.busy && standIn.visible
                loops: Animation.Infinite
                from: 0; to: 360
                duration: 1500
                onRunningChanged: if (!running) sign.rotation = 0
            }
        }
        Words {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wraps: true
            lineHeight: 1.15
            text: standIn.why === "waiting" ? app.tr("waitingFix")
                : standIn.why === "nogps" ? app.tr("noGps")
                : standIn.why === "looking" ? app.tr("looking")
                : standIn.why === "error" ? app.reason()
                : standIn.why === "nothing" ? app.tr("nothing", app.far(app.radius)) : ""
        }
        Tap {
            objectName: "act"
            visible: standIn.why === "error" || standIn.further
            anchors.horizontalCenter: parent.horizontalCenter
            look: "main"
            text: standIn.why === "error" ? app.tr("retry") : app.tr("widen")
            onClicked: {
                if (standIn.why === "error") app.refresh()
                else if (standIn.further) app.command(3, 10000)
            }
        }
    }
}
