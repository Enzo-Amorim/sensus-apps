// SPDX-License-Identifier: MIT
// Smooth.js - the line through the handles, worked out with + - * / and comparisons only: the unit's engine gets sin,
// cos, tan, log, pow and % wrong once it has compiled a function (tools/lint51.py refuses them in this folder).
// root() and angle() are the ones of our app Nearby (nearby/qml/Wiki.js, MIT), run in a car on 28 Dec 2026.
.pragma library

var PI = 3.141592653589793

// the square root, by Newton's steps on a number brought between 1 and 4; 0 for what has none
function root(v) {
    var s = 1, r, i
    if (!(v > 0) || v > 1e300) return 0
    while (v >= 4) { v /= 4; s *= 2 }
    while (v < 1) { v *= 4; s /= 2 }
    r = (1 + v) / 2
    for (i = 0; i < 6; i++) r = (r + v / r) / 2
    return r * s
}

// the angle of the point (x, y) in radians, from -PI to PI; 0 for no point at all
function angle(y, x) {
    var ax = x < 0 ? -x : x, ay = y < 0 ? -y : y, a, t, q, r
    if (!(ax > 0) && !(ay > 0)) return 0
    a = ax > ay ? ay / ax : ax / ay                      // 0 to 1: at most 45 degrees
    t = a > 0.41421356 ? (a - 1) / (a + 1) : a           // beyond 22.5 degrees: 45 degrees less
    q = t * t
    r = t * (1 - q * (1 / 3 - q * (1 / 5 - q * (1 / 7 - q * (1 / 9 - q * (1 / 11 - q * (1 / 13 - q / 15)))))))
    if (a > 0.41421356) r += PI / 4
    if (ay > ax) r = PI / 2 - r
    if (x < 0) r = PI - r
    return y < 0 ? -r : r
}

// The levels between the handles: `steps` even steps from the first handle to the last, steps + 1 numbers. The line
// goes through every handle and never above or below the two it runs between, so it promises nothing that is not set.
function line(levels, steps) {
    var gaps = levels.length - 1, each = steps / gaps, rise = [], slope = [], out = [], i, k, t, a, b
    for (i = 0; i < gaps; i++) rise.push(levels[i + 1] - levels[i])
    slope.push(rise[0])
    for (i = 1; i < gaps; i++) {
        a = rise[i - 1]; b = rise[i]
        slope.push(a * b > 0 ? 2 * a * b / (a + b) : 0)
    }
    slope.push(rise[gaps - 1])
    for (i = 0; i < gaps; i++) {
        for (k = 0; k < each; k++) {
            t = k / each
            a = t * t; b = a * t
            out.push((2 * b - 3 * a + 1) * levels[i] + (b - 2 * a + t) * slope[i] + (3 * a - 2 * b) * levels[i + 1] + (b - a) * slope[i + 1])
        }
    }
    out.push(levels[gaps])
    return out
}
