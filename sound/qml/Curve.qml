// SPDX-License-Identifier: MIT
// The picture of the equalizer: five lines for the levels, the curve, and one handle for each band. It is drawn from
// Rectangles, which the unit has shown to draw; nothing in a car has tried a Canvas yet.
//
//     Curve { levels: [3, -1, -1, 2, 4]; names: ["100", ...]; usable: true; onDragged: ...; onDropped: ... }
//
// A finger takes the band whose column it touches, and the handle moves by as much as the finger does: a touch alone
// changes nothing. dragged(band, level) comes for every whole step, dropped() once, when the finger lifts.
import QtQuick 2.0
import "Look.js" as Look
import "Smooth.js" as Smooth

Item {
    id: curve
    property var levels: null              // null: not known, then there are no handles and no curve
    property var names: []                 // what stands under the bands
    property bool ends: false              // Bass and Treble under the first and the last
    property bool usable: false
    property bool plain: false             // grey: the sound from before, to compare
    property int band: -1                  // the one under the finger
    signal dragged(int band, int level)
    signal dropped()
    signal lost()                          // the finger was taken away by the unit: as if nothing had been touched

    property bool drawn: levels !== null && levels.length > 1
    property int count: drawn ? levels.length : 0
    property real step: 10                 // pixels for one level
    property real start: 66                // the first handle
    property real wide: width - start - 26  // from the first handle to the last
    property real gap: count > 1 ? wide / (count - 1) : wide
    property int steps: 80
    property bool lit: usable && !plain

    height: 24 * step + 70
    function high(level) { return (12 - level) * step }

    Repeater {                             // the levels
        model: [12, 6, 0, -6, -12]
        Item {
            y: curve.high(modelData)
            width: curve.width
            Rectangle { x: 40; width: parent.width - 40; height: 1; color: modelData === 0 ? Look.ZERO : Look.RULE }
            Words {
                anchors.right: parent.left; anchors.rightMargin: -32
                anchors.verticalCenter: parent.top
                level: "fine"; font.pixelSize: 18
                color: Look.OFF
                text: modelData > 0 ? "+" + modelData : "" + modelData
            }
        }
    }
    Repeater {                             // the bands
        model: curve.count
        Item {
            x: curve.start + index * curve.gap
            Rectangle { x: -0.5; width: 1; height: 24 * curve.step; color: curve.band === index ? Look.MARK : Look.LINE }
            Words {
                anchors.horizontalCenter: parent.left
                y: 24 * curve.step + 18
                level: "fine"; font.pixelSize: 20
                color: curve.band === index ? Look.WHITE : Look.GREY
                text: index < curve.names.length ? curve.names[index] : ""
            }
            Words {
                visible: curve.ends && (index === 0 || index === curve.count - 1)
                anchors.horizontalCenter: parent.left
                y: 24 * curve.step + 42
                level: "fine"; font.pixelSize: 20
                text: index === 0 ? "Bass" : "Treble"
            }
        }
    }

    // ---- the curve: 80 short pieces, moved only when a level changes
    Repeater {
        id: under
        model: curve.steps
        Rectangle { visible: false; color: curve.lit ? Look.UNDER : Look.UNDER_OFF }
    }
    Repeater {
        id: pieces
        model: curve.steps
        Rectangle {
            visible: false
            height: 4; radius: 2
            antialiasing: true
            transformOrigin: Item.Left
            color: curve.lit ? Look.MARK : "#666666"
        }
    }
    onLevelsChanged: draw()
    onWidthChanged: draw()
    Component.onCompleted: draw()
    function draw() {
        var i, a, b, x, dx, dy, y, item, zero = high(0)
        if (pieces.count < steps || under.count < steps) return
        if (levels === null || levels.length < 2) {        // `drawn` may still be the old one here
            for (i = 0; i < steps; i++) { pieces.itemAt(i).visible = false; under.itemAt(i).visible = false }
            return
        }
        a = Smooth.line(levels, steps)
        dx = wide / steps
        for (i = 0; i < steps; i++) {
            x = start + i * dx
            y = high(a[i])
            b = high(a[i + 1])
            dy = b - y
            item = pieces.itemAt(i)
            item.x = x; item.y = y - 2
            item.width = Smooth.root(dx * dx + dy * dy) + 1.5
            item.rotation = Smooth.angle(dy, dx) * 180 / Smooth.PI
            item.visible = true
            item = under.itemAt(i)
            y = (y + b) / 2
            item.x = Math.round(x); item.width = Math.round(x + dx) - Math.round(x)        // whole pixels: no seams
            item.y = y < zero ? y : zero
            item.height = y < zero ? zero - y : y - zero
            item.visible = true
        }
    }

    Repeater {                             // the handles
        model: curve.count
        Rectangle {
            property bool taken: curve.band === index
            objectName: "handle"
            width: taken ? 36 : 26; height: width
            radius: width / 2
            antialiasing: true
            x: curve.start + index * curve.gap - width / 2
            y: curve.high(curve.levels !== null && index < curve.levels.length ? curve.levels[index] : 0) - height / 2
            color: curve.lit ? Look.WHITE : "#777777"
            border.width: taken ? 4 : 0
            border.color: Look.MARK
        }
    }
    MouseArea {
        id: finger
        objectName: "columns"
        property real from: 0
        property int first: 0
        x: curve.start - 40; width: curve.wide + 66; height: 24 * curve.step + 36
        y: -18
        enabled: curve.usable && curve.drawn
        onPressed: {
            var near = Math.round((mouseX - 40) / curve.gap)
            curve.band = Math.max(0, Math.min(curve.count - 1, near))
            from = mouseY
            first = curve.levels[curve.band]
        }
        onPositionChanged: {
            if (curve.band < 0) return
            var to = Math.max(-12, Math.min(12, first + Math.round((from - mouseY) / curve.step)))
            if (to !== curve.levels[curve.band]) curve.dragged(curve.band, to)
        }
        onReleased: { if (curve.band >= 0) { curve.band = -1; curve.dropped() } }
        onCanceled: { if (curve.band >= 0) { curve.band = -1; curve.lost() } }
    }
}
