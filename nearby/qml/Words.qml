// SPDX-License-Identifier: MIT
// A piece of text of the app, in one of four sizes. It is shown as it is written: never read as markup, so nothing
// that Wikipedia sends can change how the screen looks. What does not fit ends in "…".
//
//     Words { text: "..." }                          25 px, white
//     Words { level: "title" }                       34 px bold: the name of a screen
//     Words { level: "heading" }                     27 px bold: the name of a place, a distance
//     Words { level: "fine" }                        21 px, grey: what stands under a heading
//     Words { width: 400; wraps: true }              as many lines as it needs; maximumLineCount limits them
import QtQuick 2.0

Text {
    property string level: "text"
    property bool wraps: false

    color: level === "fine" ? "#aab6c2" : "#ffffff"
    font.pixelSize: level === "title" ? 34 : level === "heading" ? 27 : level === "fine" ? 21 : 25
    font.bold: level === "title" || level === "heading"
    textFormat: Text.PlainText
    wrapMode: wraps ? Text.Wrap : Text.NoWrap
    elide: Text.ElideRight
}
