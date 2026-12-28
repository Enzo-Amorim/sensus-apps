// SPDX-License-Identifier: MIT
// Status.qml - what stands where the list would be while there is none: the empty dial, with a hand that goes round
// while something is awaited, a sentence that says why, and a button when the user can do something about it.
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: standIn

    property string why: app.instead       // "waiting", "nogps", "looking", "error" or "nothing"
    property bool busy: why === "waiting" || why === "looking"
    property bool further: why === "nothing" && app.radius < 10000

    // ---- full screen only: the name, and the way to the settings
    Words {
        visible: !app.tile
        x: 40; y: 16
        width: parent.width - 40 - 108
        level: "title"
        text: app.tr("name")
    }
    Tap {
        objectName: "settings"
        visible: !app.tile
        anchors.right: parent.right; anchors.rightMargin: 20
        y: 14
        look: "bare"
        picture: "tune"
        onClicked: app.page = "settings"
    }

    Dial {
        x: app.tile ? 440 : Math.round((parent.width - width) / 2)
        y: app.tile ? 74 : 160
        size: app.tile ? 128 : 170
        bare: true
        searching: standIn.busy && standIn.visible
    }
    Words {
        objectName: "why"
        x: 40; y: app.tile ? 48 : 552
        width: app.tile ? 360 : parent.width - 80
        font.pixelSize: app.tile ? 26 : 32
        wraps: true
        maximumLineCount: app.tile ? 6 : 5
        color: standIn.why === "error" ? Look.TROUBLE : Look.WHITE
        text: standIn.why === "waiting" ? app.tr("waitingFix")
            : standIn.why === "nogps" ? app.tr("noGps")
            : standIn.why === "looking" ? app.tr("looking")
            : standIn.why === "error" ? app.reason()
            : standIn.why === "nothing" ? app.tr("nothing", app.far(app.radius)) : ""
    }
    Tap {
        objectName: "act"
        visible: standIn.why === "error" || standIn.further
        x: 40
        anchors.bottom: parent.bottom; anchors.bottomMargin: 28
        width: app.tile ? 350 : parent.width - 80
        look: "main"
        text: standIn.why === "error" ? app.tr("retry") : app.tr("widen")
        onClicked: {
            if (standIn.why === "error") app.refresh()
            else if (standIn.further) app.command(3, 10000)
        }
    }
}
