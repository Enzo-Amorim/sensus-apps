// SPDX-License-Identifier: MIT
// Settings.qml - the settings, over the list: the language of the articles, how far to look, going offline, and the
// car's position as the app has it, with the way to put it right when the unit names its two numbers the other way.
import QtQuick 2.0
import "Look.js" as Look
import "Wiki.js" as Wiki

Item {
    id: settings

    property bool swapped: app.st !== null && app.st.swap === true

    // nothing of the list shows through, and no touch reaches it
    Rectangle { anchors.fill: parent; color: Look.GROUND }
    MouseArea { anchors.fill: parent }

    Tap {
        id: back
        objectName: "back"
        x: 12; y: 14
        look: "bare"
        picture: "back"
        onClicked: app.page = ""
    }
    Words {
        anchors.left: back.right; anchors.leftMargin: 4
        anchors.right: parent.right; anchors.rightMargin: 40
        anchors.verticalCenter: back.verticalCenter
        level: "title"
        text: app.tr("settings")
    }

    Flickable {
        anchors.top: back.bottom; anchors.topMargin: 10
        anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        flickableDirection: Flickable.VerticalFlick
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: width
        contentHeight: all.height + 32

        Column {
            id: all
            x: 40
            width: parent.width - 80
            spacing: 18

            // ---- the language
            Column {
                width: parent.width
                spacing: 2
                Words { width: parent.width; level: "fine"; text: app.tr("language") }
                Row {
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
            }
            Rectangle { width: parent.width; height: 1; color: Look.LINE }

            // ---- how far
            Column {
                width: parent.width
                spacing: 2
                Words { width: parent.width; level: "fine"; text: app.tr("radius") }
                Row {
                    id: reach
                    property var steps: [1000, 5000, 10000]        // metres
                    spacing: 40
                    Repeater {
                        model: reach.steps.length
                        Tap {
                            objectName: "radius:" + reach.steps[index]
                            look: "choice"
                            text: app.far(reach.steps[index])
                            picked: app.radius === reach.steps[index]
                            onClicked: app.command(3, reach.steps[index])
                        }
                    }
                }
            }
            Rectangle { width: parent.width; height: 1; color: Look.LINE }

            // ---- online: off takes the app back to its first screen, which asks before anything is sent again
            Item {
                visible: app.online
                width: parent.width; height: 76
                Words {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 116
                    font.pixelSize: 32
                    text: app.tr("online")
                }
                Switch {
                    objectName: "offline"
                    anchors.right: parent.right
                    on: app.online
                    onClicked: {
                        app.command(1, 0)
                        app.page = ""
                    }
                }
            }
            Rectangle { visible: app.online; width: parent.width; height: 1; color: Look.LINE }

            // ---- where the car is
            Column {
                width: parent.width
                spacing: 6
                Words { width: parent.width; level: "fine"; text: app.tr("position") }
                Item {
                    width: parent.width; height: 76
                    Words {
                        objectName: "where"
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - (exchange.visible ? exchange.width + 16 : 0)
                        font.pixelSize: 32
                        text: app.fix ? app.st.pos.lat.toFixed(5) + ", " + app.st.pos.lon.toFixed(5) : app.tr("noFix")
                    }
                    Tap {
                        id: exchange
                        objectName: "swap"
                        visible: app.online
                        anchors.right: parent.right
                        text: app.tr("swap")
                        picked: settings.swapped
                        onClicked: app.command(5, settings.swapped ? 0 : 1)
                    }
                }
                Words {
                    width: parent.width
                    level: "fine"
                    wraps: true
                    text: app.tr("swapWhy")
                }
            }
            Rectangle { width: parent.width; height: 1; color: Look.LINE }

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
