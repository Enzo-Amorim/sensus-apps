// SPDX-License-Identifier: MIT
// Presets.js - made by tools/make-presets.py, which holds the curves and the frequencies: change them there.
// For each preset the level of every band, from the lowest to the highest, for a car with 5 bands (100, 300, 1k, 3k, 10k Hz: read
// off a car's own page) and one with 9 (frequencies ASSUMED).
.pragma library

var LIST = [
    { name: "Flat", five: [0, 0, 0, 0, 0], nine: [0, 0, 0, 0, 0, 0, 0, 0, 0] },
    { name: "Rock", five: [3, -1, -1, 2, 4], nine: [4, 3, 0, -2, -1, 1, 3, 4, 3] },
    { name: "Electronic", five: [4, -1, 0, 1, 4], nine: [5, 3, 0, -1, 0, 1, 2, 3, 4] },
    { name: "Hip-hop", five: [5, 1, 0, 2, 2], nine: [6, 4, 1, 0, 0, 1, 2, 2, 2] },
    { name: "Acoustic", five: [2, 1, 1, 2, 2], nine: [2, 2, 1, 0, 1, 1, 3, 2, 2] },
    { name: "Voice", five: [-2, 0, 2, 4, 0], nine: [-3, -1, 0, 1, 2, 3, 3, 1, -1] },
    { name: "Podcast", five: [-4, 0, 2, 4, -2], nine: [-6, -3, -1, 1, 2, 3, 4, -1, -2] },
    { name: "Night", five: [-3, -1, 1, 1, -2], nine: [-4, -3, -1, 0, 1, 2, 1, -1, -3] },
    { name: "Highway", five: [4, 2, 2, 2, 3], nine: [5, 3, 2, 1, 2, 2, 2, 2, 3] }
]
