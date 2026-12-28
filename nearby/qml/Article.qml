// SPDX-License-Identifier: MIT
// Article.qml - an article, over the list: the way back, the name of the place, how far it is from the car, and
// Wikipedia's summary to scroll through.
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: article

    property var a: app.shown              // the place; for an instant there may be none
    property bool given: a !== null && a !== undefined
    property string body: given && typeof a.extract === "string" ? a.extract : ""
    property string what: given && typeof a.desc === "string" ? a.desc : ""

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

    Column {
        id: head
        anchors.left: back.right; anchors.leftMargin: 4
        anchors.right: parent.right; anchors.rightMargin: 40
        y: 24
        spacing: 10
        Words {
            width: parent.width
            level: "title"
            font.pixelSize: app.tile ? 34 : 42
            wraps: true
            maximumLineCount: app.tile ? 1 : 2
            text: article.given ? article.a.title : ""
        }
        Row {
            width: parent.width
            spacing: 12
            Glyph {
                id: sign
                anchors.verticalCenter: parent.verticalCenter
                picture: "north"
                side: 22
                rotation: article.given ? article.a.bearing : 0
            }
            Words {
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - sign.width - parent.spacing
                level: "fine"
                font.pixelSize: 24
                text: !article.given ? ""
                    : app.tr("from", app.far(article.a.dist), app.point(article.a.bearing)) + (article.what !== "" ? " · " + article.what : "")
            }
        }
    }

    Rectangle {
        id: rule
        x: 40
        y: Math.max(back.y + back.height, head.y + head.height + 20)
        width: parent.width - 80; height: 1
        color: Look.LINE
    }

    Flickable {
        objectName: "text"
        anchors.top: rule.bottom; anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        flickableDirection: Flickable.VerticalFlick
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: width
        contentHeight: page.y + page.height + 32

        Column {
            id: page
            x: 92; y: 28
            width: parent.width - 92 - 44
            spacing: 28
            Words {
                visible: article.body !== ""
                width: parent.width
                wraps: true
                font.pixelSize: 30
                lineHeight: 1.28
                text: article.body
            }
            Words {
                visible: article.body === ""
                width: parent.width
                wraps: true
                font.pixelSize: 30
                color: Look.GREY
                text: app.tr("noText")
            }
            Words {
                width: parent.width
                level: "fine"
                wraps: true
                text: app.tr("source")
            }
        }
    }
}
