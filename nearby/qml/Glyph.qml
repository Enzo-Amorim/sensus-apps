// SPDX-License-Identifier: MIT
// One of the app's own pictures (qml/icons/<picture>.png: white lines, drawn by tools/make-icons.py), in a square of
// `side` pixels. Colour it with opacity, turn it with rotation.
//
//     Glyph { picture: "pin"; side: 64 }
import QtQuick 2.0

Image {
    property string picture: ""
    property int side: 40

    width: side; height: side
    source: picture === "" ? "" : "icons/" + picture + ".png"
    sourceSize.width: side; sourceSize.height: side          // read at the size it is shown: small and smooth
    fillMode: Image.PreserveAspectFit
    smooth: true
}
