// SPDX-License-Identifier: MIT
// Settings.qml - the settings, over the list: the language of the articles, how far to look, going offline, and the
// car's position as the app has it, with the way to put it right when the unit names its two numbers the other way.
import QtQuick 2.0
import "Wiki.js" as Wiki

Item {
    id: settings

    property bool swapped: app.st !== null && app.st.swap === true

    // nothing of the list shows through, and no touch reaches it
    Rectangle { anchors.fill: parent; color: "#10151b" }
    MouseArea { anchors.fill: parent }

    Tap {
        id: back
        objectName: "back"
        x: 4; y: 8
        look: "bare"
        picture: "back"
        onClicked: app.page = ""
    }
    Words {
        anchors.left: back.right; anchors.leftMargin: 4
        anchors.right: parent.right; anchors.rightMargin: 24
        anchors.verticalCenter: back.verticalCenter
        level: "title"
        text: app.tr("settings")
    }
    Rectangle {
        id: rule
        y: back.y + back.height + 7
        width: parent.width; height: 1
        color: "#26ffffff"
    }

    Flickable {
        anchors.top: rule.bottom; anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        flickableDirection: Flickable.VerticalFlick
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: width
        contentHeight: all.y + all.height + 20

        Column {
            id: all
            x: 28; y: 20
            width: parent.width - 56
            spacing: 26

            // ---- the language
            Column {
                width: parent.width
                spacing: 10
                Words { width: parent.width; level: "fine"; font.bold: true; text: app.tr("language") }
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
            }

            // ---- how far
            Column {
                width: parent.width
                spacing: 10
                Words { width: parent.width; level: "fine"; font.bold: true; text: app.tr("radius") }
                Row {
                    id: reach
                    property var steps: [1000, 5000, 10000]        // metres
                    spacing: 12
                    Repeater {
                        model: reach.steps.length
                        Tap {
                            objectName: "radius:" + reach.steps[index]
                            text: app.far(reach.steps[index])
                            picked: app.radius === reach.steps[index]
                            onClicked: app.command(3, reach.steps[index])
                        }
                    }
                }
            }

            Tap {
                objectName: "offline"
                visible: app.online
                text: app.tr("goOffline")
                onClicked: {
                    app.command(1, 0)
                    app.page = ""
                }
            }

            // ---- where the car is
            Column {
                width: parent.width
                spacing: 10
                Words { width: parent.width; level: "fine"; font.bold: true; text: app.tr("position") }
                Words {
                    objectName: "where"
                    width: parent.width
                    text: app.fix ? app.st.pos.lat.toFixed(5) + ", " + app.st.pos.lon.toFixed(5) : app.tr("noFix")
                }
                Tap {
                    objectName: "swap"
                    visible: app.online
                    text: app.tr("swap")
                    picked: settings.swapped
                    onClicked: app.command(5, settings.swapped ? 0 : 1)
                }
                Words {
                    width: parent.width
                    level: "fine"
                    wraps: true
                    text: app.tr("swapWhy")
                }
            }

            // ---- small print
            Column {
                width: parent.width
                spacing: 2
                Words { width: parent.width; level: "fine"; wraps: true; text: app.tr("source") }
                Words { width: parent.width; level: "fine"; wraps: true; text: app.tr("parked") }
                Words {
                    width: parent.width
                    level: "fine"
                    text: app.st !== null && typeof app.st.version === "string" ? app.st.version : ""
                }
            }
        }
    }
}
