// SPDX-License-Identifier: MIT
// A piece of text of the app, in one of four sizes. It is shown as it is written: never read as markup, so nothing
// that comes from outside can change how the screen looks. What does not fit ends in "…".
//
//     Words { text: "..." }                          26 px, light, white
//     Words { level: "title" }                       38 px, light: the name of the app
//     Words { level: "heading" }                     28 px, medium: where things stand, the words of a button
//     Words { level: "fine" }                        22 px, light, grey: what stands under a heading
//     Words { width: 400; wraps: true }              as many lines as it needs; maximumLineCount limits them
import QtQuick 2.0
import "Look.js" as Look

Text {
    property string level: "text"
    property bool wraps: false

    color: level === "fine" ? Look.GREY : Look.WHITE
    font.family: level === "heading" ? Look.MEDIUM : Look.LIGHT
    font.pixelSize: level === "title" ? 38 : level === "heading" ? 28 : level === "fine" ? 22 : 26
    textFormat: Text.PlainText
    wrapMode: wraps ? Text.Wrap : Text.NoWrap
    elide: Text.ElideRight
}
