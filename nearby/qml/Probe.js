// SPDX-License-Identifier: MIT
// Probe.js - asks the unit's JavaScript engine what its built-in arithmetic gives, for the log.
//
// Version 0.2.0 worked out distances with Math.sin, cos, asin, sqrt and atan2, and in a car most of them came out
// wrong (see Wiki.js). This file is the only one in the folder that may still call those functions (tools/lint51.py
// lets it and no other), and nothing it works out is ever shown: App.qml hands each result to the logic as a number,
// and the logic writes one line of the log for it (core/probe.c has the same list, with what a correct engine gives).
// No position and no name of a place goes through here: the questions are fixed, and what is said about the places
// of a list is a percentage, an angle and one of three bands of distance.
//
// Written for the JavaScript of Qt 5.1 (ES5).
.pragma library

// A result times 1e9 as a whole number of 32 bits, which is what a command of the screens can carry.
var NOT_A_NUMBER = -2147483648, NO_NUMBER = -2147483647, THREW = -2147483646, TOO_LARGE = 2147483647
function scaled(v) {
    var s
    if (typeof v !== "number") return NO_NUMBER
    if (v !== v) return NOT_A_NUMBER
    s = v * 1e9
    if (s > 2147483000 || s < -2147483000) return TOO_LARGE
    return s >= 0 ? (s + 0.5) | 0 : -((-s + 0.5) | 0)
}

// The questions, in the order of core/probe.c. 0 to 2 are one question three times: a small sine before and after
// the sine of nought, in case the engine hands out an answer it has kept.
var QUESTIONS = [
    function () { return Math.sin(0.001) },
    function () { return Math.sin(0) },
    function () { return Math.sin(0.001) },
    function () { return Math.sin(0.0005) },
    function () { return Math.sin(1) },
    function () { return Math.sin(-1) },
    function () { return Math.cos(0) },
    function () { return Math.cos(0.4) },
    function () { return Math.cos(-0.4) },
    function () { return Math.cos(0.001) },
    function () { return Math.sqrt(2) },
    function () { return Math.sqrt(1e-7) },
    function () { return Math.asin(0.0005) },
    function () { return Math.asin(0.5) },
    function () { return Math.atan2(1, 1) },
    function () { return Math.atan2(0.001, 1) },
    function () { return Math.atan2(0, 1) },
    function () { return Math.atan2(-1, -1) / 2 },
    function () { return Math.PI / 2 },
    function () { return 1 / 3 },
    function () { return 0.1 + 0.2 },
    function () { return parseFloat("0.123456789") },
    function () { return Number("-1.25") },
    function () { return JSON.parse("0.123456789") },
    function () { return JSON.parse("{\"a\":-1.25}").a },
    function () { return (0.5).toFixed(1) === "0.5" ? 1 : 0 },
    function () { return Math.round(2.5) / 10 },
    function () { return Math.floor(-0.5) },
    function () { return Math.abs(-1.5) },
    function () { return Math.pow(2, 0.5) },
    function () { return Math.log(2) },
    function () { return Math.exp(0.5) },
    function () { return Math.tan(0.5) },
    function () { return Math.acos(0.5) },
    function () { return Math.atan(1) },
    function () { return Math.max(0.25, Math.min(0.5, 0.75)) },
    function () { return distance(10, 20, 10.05, 20.05) / 10000 },
    function () { return bearing(10, 20, 10.05, 20.05) / 360 },
    function () { return distance(-10, -20, -10.05, -20.05) / 10000 }
]

// the answer to question i, scaled; a question that cannot even be asked says so
function ask(i) {
    try { return scaled(QUESTIONS[i]()) } catch (e) { return THREW }
}

// ---- the formulas of version 0.2.0, word for word, with the engine's own functions ----
function rad(d) { return d * Math.PI / 180 }
function distance(lat1, lon1, lat2, lon2) {
    var a = Math.sin(rad(lat2 - lat1) / 2), b = Math.sin(rad(lon2 - lon1) / 2)
    var h = a * a + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * b * b
    return 2 * 6371000 * Math.asin(Math.min(1, Math.sqrt(h)))
}
function bearing(lat1, lon1, lat2, lon2) {
    var y = Math.sin(rad(lon2 - lon1)) * Math.cos(rad(lat2))
    var x = Math.cos(rad(lat1)) * Math.sin(rad(lat2)) - Math.sin(rad(lat1)) * Math.cos(rad(lat2)) * Math.cos(rad(lon2 - lon1))
    var d = Math.atan2(y, x) * 180 / Math.PI
    return (d + 360) % 360
}

// What the old formulas give for the first places of a list, beside what the list shows: for each of up to five,
// one number of three parts. percent (0 to 996; 997 more than that, 998 not a number, 999 it threw): the old distance
// as a part of the shown one. degrees (0 to 180; 181 not a number): how far the old direction is from the shown one.
// band: 0 under 1 km, 1 up to 5 km, 2 beyond. The number is percent * 1000000 + degrees * 1000 + band.
function compare(items, lat, lon) {
    var out = [], i, it, percent, degrees, old, turned
    for (i = 0; i < items.length && i < 5; i++) {
        it = items[i]
        percent = 999
        degrees = 181
        try {
            old = distance(lat, lon, it.lat, it.lon)
            if (old !== old) percent = 998
            else if (!(it.dist > 0)) percent = old > 0.5 ? 997 : 100
            else {
                percent = old / it.dist * 100
                percent = percent > 996 ? 997 : percent < 0 ? 0 : (percent + 0.5) | 0
            }
            turned = bearing(lat, lon, it.lat, it.lon) - it.bearing
            if (turned === turned) {
                if (turned < 0) turned = -turned
                if (turned > 180) turned = 360 - turned
                degrees = turned > 180 || turned < 0 ? 181 : (turned + 0.5) | 0
            }
        } catch (e) { percent = 999 }
        out.push(percent * 1000000 + degrees * 1000 + (it.dist < 1000 ? 0 : it.dist < 5000 ? 1 : 2))
    }
    return out
}
