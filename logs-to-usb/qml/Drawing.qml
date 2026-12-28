// SPDX-License-Identifier: MIT
// The picture of the screen: the head unit, the stick, and the wire between them that fills while files are copied.
// It is made of rectangles only, 668 x 128, so it costs the unit nothing and needs no picture files.
//
//     Drawing { stick: true; part: 0.38 }           part: how much of the wire is filled, 0 to 1
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: drawing
    property bool stick: false             // a stick is in; without one it is drawn grey
    property real part: 0
    property color edge: stick ? Look.WHITE : "#555555"

    width: 668; height: 128

    // the head unit: its edge, a picture and three lines on its screen, the button under it
    Rectangle { width: 96; height: 128; radius: 9; color: "transparent"; border.width: 2; border.color: Look.WHITE }
    Item {
        opacity: 0.55
        Rectangle { x: 11; y: 15; width: 74; height: 32; color: "transparent"; border.width: 2; border.color: Look.WHITE }
        Rectangle { x: 11; y: 53; width: 74; height: 2; color: Look.WHITE }
        Rectangle { x: 11; y: 71; width: 74; height: 2; color: Look.WHITE }
        Rectangle { x: 11; y: 89; width: 74; height: 2; color: Look.WHITE }
    }
    Rectangle { x: 42; y: 106; width: 12; height: 12; radius: 6; color: "transparent"; border.width: 2; border.color: Look.WHITE }

    // the wire, and how far it is filled
    Rectangle { id: wire; x: 112; y: 64; width: 390; height: 2; color: "#3a3a3a" }
    Rectangle { x: wire.x; y: wire.y; width: wire.width * drawing.part; height: 2; color: Look.MARK }
    Rectangle {
        visible: drawing.part > 0 && drawing.part < 1
        x: wire.x + wire.width * drawing.part - 8; y: wire.y - 7
        width: 16; height: 16; radius: 8
        color: Look.MARK
    }

    // the stick: its body, its plug and the two contacts in it
    Rectangle { x: 518; y: 35; width: 98; height: 58; radius: 7; color: "transparent"; border.width: 2; border.color: drawing.edge }
    Rectangle { x: 614; y: 45; width: 46; height: 38; color: "transparent"; border.width: 2; border.color: drawing.edge }
    Rectangle { x: 629; y: 56; width: 10; height: 2; color: drawing.edge }
    Rectangle { x: 629; y: 70; width: 10; height: 2; color: drawing.edge }
}
