// SPDX-License-Identifier: MIT
// Dial.qml - where the places are around the car: the car in the middle, north up, every place at its true direction.
// The three rings stand a tenth, a half and the whole of the search distance away, on a root scale, so that the near
// places, which are the many, do not all sit on the car.
//
//     Dial { size: 150 }                    300 x 300 pixels, and a little more above it for the N
//     Dial { size: 128; words: false }      without the distances at the rings
//     Dial { size: 170; bare: true }        rings only, no places
//     Dial { bare: true; searching: true }  and a hand that goes round while something is awaited
import QtQuick 2.0
import "Look.js" as Look
import "Wiki.js" as Wiki

Item {
    id: dial
    objectName: "dial"

    property int size: 150                 // the radius of the outer ring
    property bool words: true
    property bool bare: false
    property bool searching: false
    property real reach: app.nearby !== null && typeof app.nearby.radius === "number" && app.nearby.radius > 0 ? app.nearby.radius : app.radius

    property var rings: [0.1, 0.5, 1]
    property real free: words && !bare ? Wiki.clear(app.items, reach, size, rings) : 135      // where the distances stand

    width: size * 2; height: size * 2

    // ---- the rings and their distances
    Repeater {
        model: dial.rings
        Item {
            property real ring: dial.size * Wiki.root(modelData)
            Rectangle {
                x: dial.size - ring; y: dial.size - ring
                width: 2 * ring; height: 2 * ring
                radius: ring
                antialiasing: true
                color: "#00000000"
                border.width: 1
                border.color: Look.RING
            }
            // its distance, in a gap of the ring
            Rectangle {
                property var at: Wiki.spot(modelData, dial.free, 1, dial.size)
                visible: dial.words && !dial.bare
                width: far.width + 10; height: far.height
                x: dial.size + at.x - width / 2
                y: dial.size + at.y - height / 2
                color: Look.GROUND
                Words {
                    id: far
                    x: 5
                    level: "fine"
                    font.pixelSize: 18
                    text: app.far(dial.reach * modelData)
                }
            }
        }
    }

    // ---- north
    Rectangle { x: dial.size - 1; y: -9; width: 2; height: 9; color: Look.WHITE }
    Words {
        anchors.horizontalCenter: parent.horizontalCenter
        y: -10 - height
        level: "heading"
        font.pixelSize: 22
        text: "N"
    }

    // ---- the hand
    Rectangle {
        id: hand
        visible: dial.searching
        x: dial.size - 1; y: 0
        width: 2; height: dial.size
        antialiasing: true
        transformOrigin: Item.Bottom
        color: Look.MARK
        NumberAnimation on rotation { running: dial.searching && dial.visible; loops: Animation.Infinite; from: 0; to: 360; duration: 2400 }
    }

    // ---- the line to the nearest place
    Rectangle {
        property var item: dial.bare || app.items.length === 0 ? null : app.items[0]
        property real far: item === null ? 0 : Wiki.spot(item.dist, item.bearing, dial.reach, dial.size).r
        visible: item !== null
        x: dial.size - 1; y: dial.size - far
        width: 2; height: far
        antialiasing: true
        transformOrigin: Item.Bottom
        rotation: item === null ? 0 : item.bearing
        color: Look.MARK
    }

    // ---- the places; the nearest last, so that nothing covers it
    Repeater {
        model: dial.bare ? 0 : app.items.length
        Rectangle {
            property var item: app.items[app.items.length - 1 - index]
            property bool nearest: index === app.items.length - 1
            property var at: item ? Wiki.spot(item.dist, item.bearing, dial.reach, dial.size) : { x: 0, y: 0, r: 0 }
            objectName: "spot"
            width: nearest ? 18 : 10; height: width
            radius: width / 2
            antialiasing: true
            x: dial.size + at.x - width / 2
            y: dial.size + at.y - height / 2
            color: nearest ? Look.MARK : "#bdbdbd"
        }
    }

    // ---- the car: a ring, not an arrow, as nobody knows which way a parked car looks
    Rectangle {
        anchors.centerIn: parent
        width: 14; height: 14
        radius: 7
        antialiasing: true
        color: Look.GROUND
        border.width: 3
        border.color: Look.WHITE
    }
}
