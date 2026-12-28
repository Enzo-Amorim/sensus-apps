// SPDX-License-Identifier: MIT
// Article.qml - an article, over the list: the way back, the name of the place, how far it is from the car, and
// Wikipedia's summary to scroll through.
import QtQuick 2.0

Item {
    id: article

    property var a: app.shown              // the place; for an instant there may be none
    property bool given: a !== null && a !== undefined
    property string body: given && typeof a.extract === "string" ? a.extract : ""
    property string what: given && typeof a.desc === "string" ? a.desc : ""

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

    Column {
        id: head
        anchors.left: back.right; anchors.leftMargin: 4
        anchors.right: parent.right; anchors.rightMargin: 24
        y: 22
        spacing: 4
        Words {
            width: parent.width
            level: "title"
            wraps: true
            maximumLineCount: app.tile ? 1 : 2
            text: article.given ? article.a.title : ""
        }
        Words {
            width: parent.width
            level: "fine"
            color: "#7fc0ff"
            text: !article.given ? ""
                : app.tr("from", app.far(article.a.dist), app.point(article.a.bearing)) + (article.what !== "" ? " · " + article.what : "")
        }
    }

    Rectangle {
        id: rule
        y: Math.max(back.y + back.height, head.y + head.height + 14)
        width: parent.width; height: 1
        color: "#26ffffff"
    }

    Flickable {
        objectName: "text"
        anchors.top: rule.bottom; anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        flickableDirection: Flickable.VerticalFlick
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: width
        contentHeight: page.y + page.height + 28

        Column {
            id: page
            x: 28; y: 24
            width: parent.width - 56
            spacing: 28
            Words {
                visible: article.body !== ""
                width: parent.width
                wraps: true
                font.pixelSize: 27
                lineHeight: 1.35
                text: article.body
            }
            Words {
                visible: article.body === ""
                width: parent.width
                wraps: true
                color: "#aab6c2"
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
