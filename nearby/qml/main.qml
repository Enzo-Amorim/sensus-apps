// SPDX-License-Identifier: MIT
// main.qml - what the host shows (host/host.cpp on the unit, tools/pchost.py on a PC). The host owns the whole screen
// and says here which part of it is the app's; the rest stays see-through. The app itself is App.qml.
import QtQuick 2.0
import "Look.js" as Look

Item {
    id: root
    width: 768; height: 1024

    // ---- set by the host
    property int placeX: 0                 // the rectangle of the screen that is the app's
    property int placeY: 0
    property int placeWidth: 0
    property int placeHeight: 0
    property int banner: 0                 // on the home screen: the height of a strip directly above the place, where the
                                           // unit writes its own title and takes the touches; 0 in full screen
    property int full: 1                   // 1 full screen, 0 the smaller place on the home screen
    property string stateJson: ""          // the logic's state, about twice a second
    property string nearbyJson: ""         // Wikipedia's answer, when one was taken

    // ---- heard by the host
    signal wantsFullScreen()
    signal command(int what, int value)    // 1 online (1) or offline (0); 2 language, an index of Wiki.LANGS; 3 distance in
                                           // metres; 4 refresh now; 5 exchange latitude and longitude (1 or 0)
                                           // 100 to 138 and 200 to 204: what the engine's arithmetic gives, for the log

    property bool placed: placeWidth > 0 && placeHeight > 0       // until the host has said where, the app has all of it

    // the dark ground of the app: under the app and under the unit's title above it
    Rectangle {
        x: app.x; y: app.y - strip
        width: app.width; height: app.height + strip
        color: Look.GROUND
        property int strip: root.placed ? Math.max(0, root.banner) : 0
    }

    App {
        id: app
        x: root.placed ? root.placeX : 0
        y: root.placed ? root.placeY : 0
        width: root.placed ? root.placeWidth : root.width
        height: root.placed ? root.placeHeight : root.height
        tile: root.full === 0
        stateJson: root.stateJson
        nearbyJson: root.nearbyJson
    }

    Component.onCompleted: {
        app.fullScreenAsked.connect(root.wantsFullScreen)
        app.command.connect(root.command)
    }
}
