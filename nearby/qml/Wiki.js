// SPDX-License-Identifier: MIT
// Wiki.js - everything the screens work out themselves: distances, directions, the list made from Wikipedia's
// answer, and the app's own words in each language.
//
// Written for the JavaScript of Qt 5.1 (ES5): no arrow functions, no let/const, no template strings.
.pragma library

var EARTH = 6371000

function rad(d) { return d * Math.PI / 180 }

// metres between two positions in degrees
function distance(lat1, lon1, lat2, lon2) {
    var a = Math.sin(rad(lat2 - lat1) / 2), b = Math.sin(rad(lon2 - lon1) / 2)
    var h = a * a + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * b * b
    return 2 * EARTH * Math.asin(Math.min(1, Math.sqrt(h)))
}

// degrees from north, clockwise, from the first position to the second
function bearing(lat1, lon1, lat2, lon2) {
    var y = Math.sin(rad(lon2 - lon1)) * Math.cos(rad(lat2))
    var x = Math.cos(rad(lat1)) * Math.sin(rad(lat2)) - Math.sin(rad(lat1)) * Math.cos(rad(lat2)) * Math.cos(rad(lon2 - lon1))
    var d = Math.atan2(y, x) * 180 / Math.PI
    return (d + 360) % 360
}

var POINTS = {
    en: ["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
    pt: ["N", "NE", "L", "SE", "S", "SO", "O", "NO"],
    es: ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]
}
function cardinal(deg, lang) {
    var p = POINTS[lang] || POINTS.en
    return p[Math.round(deg / 45) % 8]
}

// one decimal, none when it would be a nought: "1,3", "5"
function decimal(v, lang) {
    var s = v.toFixed(1)
    if (s.slice(-2) === ".0") return s.slice(0, -2)
    return lang === "en" ? s : s.replace(".", ",")
}

// "350 m", "1.2 km", "12 km"; in miles "0.2 mi", "7 mi"
function far(m, lang, miles) {
    if (miles) {
        var mi = m / 1609.344
        return (mi < 10 ? decimal(mi, lang) : Math.round(mi)) + " mi"
    }
    if (m < 950) return Math.max(10, Math.round(m / 10) * 10) + " m"
    var km = m / 1000
    return (km < 10 ? decimal(km, lang) : Math.round(km)) + " km"
}

// Wikipedia's answer (action=query, generator=geosearch, prop=coordinates|description|extracts) as a list, nearest first.
// "pages" is a list with formatversion=2 and an object without it: both are read. A page without a position is left out.
function build(data, lat, lon) {
    var out = [], pages = data && data.query ? data.query.pages : null, list = [], k, i
    if (!pages || typeof pages !== "object") return out
    if (pages.length === undefined) { for (k in pages) list.push(pages[k]) } else list = pages
    for (i = 0; i < list.length; i++) {
        var p = list[i]
        if (!p || typeof p !== "object" || typeof p.title !== "string" || p.title === "") continue
        var c = p.coordinates && p.coordinates.length ? p.coordinates[0] : null
        if (!c || typeof c.lat !== "number" || typeof c.lon !== "number") continue
        out.push({
            id: typeof p.pageid === "number" ? p.pageid : p.title,
            title: p.title,
            desc: first(typeof p.description === "string" ? p.description : ""),
            extract: tidy(typeof p.extract === "string" ? p.extract : ""),
            lat: c.lat, lon: c.lon,
            dist: distance(lat, lon, c.lat, c.lon),
            bearing: bearing(lat, lon, c.lat, c.lon)
        })
    }
    out.sort(function (a, b) { return a.dist - b.dist })
    return out
}

function first(s) { return s.length ? s.charAt(0).toUpperCase() + s.slice(1) : s }

// Extracts come as plain text. Out of them go: carriage returns, blanks at the end of a line, the empty lines before
// the first and after the last line, and all but one of the empty lines between two paragraphs.
// The text is walked through once, line by line, and no character is looked at more than twice, so the time grows
// with the length and not faster: 40 000 blanks or 40 000 empty lines take a few milliseconds.
function tidy(s) {
    if (typeof s !== "string" || s === "") return ""
    if (s.indexOf("\r") >= 0) s = s.split("\r").join("")
    var out = [], gap = false, n = s.length, from = 0, to, end, start
    while (from <= n) {
        to = s.indexOf("\n", from)
        if (to < 0) to = n
        end = to
        while (end > from && blank(s.charCodeAt(end - 1))) end--
        if (end === from) gap = true                         // an empty line, or one of blanks only
        else {
            start = from
            if (out.length === 0) { while (blank(s.charCodeAt(start))) start++ }      // the text begins with its first word
            else if (gap) out.push("")
            out.push(s.substring(start, end))
            gap = false
        }
        from = to + 1
    }
    return out.join("\n")
}

function blank(code) { return code === 32 || code === 9 || code === 160 || code === 11 || code === 12 }

// the same place as before, in a list made anew; null when it is no longer there
function again(items, id) {
    for (var i = 0; i < items.length; i++) if (items[i].id === id) return items[i]
    return null
}

var LANGS = [
    { code: "pt", name: "Português" },
    { code: "en", name: "English" },
    { code: "es", name: "Español" }
]

var WORDS = {
    en: {
        name: "Nearby",
        starting: "Starting...",
        silent: "The app's service does not answer. Close the app and open it again.",
        welcome: "Wikipedia articles about the places around the car.",
        welcomeAsk: "To find them, the app sends the car's position, rounded to about 100 m, to Wikipedia. Nothing is sent before you agree, and there is no account.",
        goOnline: "Go online",
        goOffline: "Go offline",
        parked: "Read only while parked.",
        waitingFix: "Waiting for the car's position...",
        noGps: "This unit does not give apps its position.",
        looking: "Looking around...",
        nothing: "No articles within %1.",
        widen: "Look further",
        retry: "Try again",
        noNetShort: "No connection to Wikipedia",
        noNet: "No connection to Wikipedia. The car needs internet that apps may use, such as a phone's hotspot.",
        clock: "The secure connection failed. Is the car's date right?",
        within: "%1 places within %2",
        one: "1 place within %2",
        justNow: "just now",
        minAgo: "%1 min ago",
        hAgo: "%1 h ago",
        old: "from %1",
        moving: "Stop the car to read",
        movingLong: "The article opens when the car stands still.",
        noText: "Wikipedia has no summary for this article.",
        source: "Text from Wikipedia, CC BY-SA 4.0",
        settings: "Settings",
        language: "Language of the articles",
        radius: "How far to look",
        back: "Back",
        full: "Full screen",
        from: "%1 %2 from the car",
        refused: "Wikipedia did not accept the request. Check the position in the settings.",
        garbled: "Wikipedia's answer could not be read.",
        position: "The car's position",
        noFix: "Not known yet",
        swap: "Exchange latitude and longitude",
        swapWhy: "If the position above is not where the car is, the unit may name the two numbers the other way round."
    },
    pt: {
        name: "Por perto",
        starting: "Iniciando...",
        silent: "O serviço do app não responde. Feche o app e abra de novo.",
        welcome: "Artigos da Wikipédia sobre os lugares ao redor do carro.",
        welcomeAsk: "Para encontrá-los, o app envia à Wikipédia a posição do carro, arredondada para cerca de 100 m. Nada é enviado antes de você aceitar, e não há conta.",
        goOnline: "Ficar online",
        goOffline: "Ficar offline",
        parked: "Leia somente com o carro parado.",
        waitingFix: "Aguardando a posição do carro...",
        noGps: "Esta central não informa a posição aos apps.",
        looking: "Procurando ao redor...",
        nothing: "Nenhum artigo em um raio de %1.",
        widen: "Procurar mais longe",
        retry: "Tentar de novo",
        noNetShort: "Sem conexão com a Wikipédia",
        noNet: "Sem conexão com a Wikipédia. O carro precisa de internet liberada para apps, como o hotspot do celular.",
        clock: "A conexão segura falhou. A data do carro está certa?",
        within: "%1 lugares em um raio de %2",
        one: "1 lugar em um raio de %2",
        justNow: "agora mesmo",
        minAgo: "há %1 min",
        hAgo: "há %1 h",
        old: "de %1",
        moving: "Pare o carro para ler",
        movingLong: "O artigo abre quando o carro estiver parado.",
        noText: "A Wikipédia não tem resumo para este artigo.",
        source: "Texto da Wikipédia, CC BY-SA 4.0",
        settings: "Ajustes",
        language: "Idioma dos artigos",
        radius: "Até onde procurar",
        back: "Voltar",
        full: "Tela cheia",
        from: "a %1 %2 do carro",
        refused: "A Wikipédia não aceitou o pedido. Confira a posição nos ajustes.",
        garbled: "Não foi possível ler a resposta da Wikipédia.",
        position: "Posição do carro",
        noFix: "Ainda desconhecida",
        swap: "Trocar latitude e longitude",
        swapWhy: "Se a posição acima não for onde o carro está, a central pode nomear os dois números ao contrário."
    },
    es: {
        name: "Cerca",
        starting: "Iniciando...",
        silent: "El servicio de la app no responde. Cierra la app y ábrela de nuevo.",
        welcome: "Artículos de Wikipedia sobre los lugares alrededor del coche.",
        welcomeAsk: "Para encontrarlos, la app envía a Wikipedia la posición del coche, redondeada a unos 100 m. No se envía nada antes de que aceptes, y no hay cuenta.",
        goOnline: "Conectar",
        goOffline: "Desconectar",
        parked: "Lee solo con el coche parado.",
        waitingFix: "Esperando la posición del coche...",
        noGps: "Esta unidad no da su posición a las apps.",
        looking: "Buscando alrededor...",
        nothing: "Ningún artículo en un radio de %1.",
        widen: "Buscar más lejos",
        retry: "Reintentar",
        noNetShort: "Sin conexión con Wikipedia",
        noNet: "Sin conexión con Wikipedia. El coche necesita internet abierto a las apps, como el punto de acceso del móvil.",
        clock: "La conexión segura falló. ¿Es correcta la fecha del coche?",
        within: "%1 lugares en un radio de %2",
        one: "1 lugar en un radio de %2",
        justNow: "ahora mismo",
        minAgo: "hace %1 min",
        hAgo: "hace %1 h",
        old: "de %1",
        moving: "Para el coche para leer",
        movingLong: "El artículo se abre cuando el coche esté parado.",
        noText: "Wikipedia no tiene resumen de este artículo.",
        source: "Texto de Wikipedia, CC BY-SA 4.0",
        settings: "Ajustes",
        language: "Idioma de los artículos",
        radius: "Hasta dónde buscar",
        back: "Volver",
        full: "Pantalla completa",
        from: "a %1 %2 del coche",
        refused: "Wikipedia no aceptó la petición. Revisa la posición en los ajustes.",
        garbled: "No se pudo leer la respuesta de Wikipedia.",
        position: "Posición del coche",
        noFix: "Aún desconocida",
        swap: "Intercambiar latitud y longitud",
        swapWhy: "Si la posición de arriba no es donde está el coche, la unidad puede nombrar los dos números al revés."
    }
}

// the app's own words; %1 and %2 are filled in
function tr(lang, key, a, b) {
    var w = WORDS[lang] || WORDS.en
    var s = w[key] !== undefined ? w[key] : WORDS.en[key] !== undefined ? WORDS.en[key] : key
    if (a !== undefined) s = s.replace("%1", a)
    if (b !== undefined) s = s.replace("%2", b)
    return s
}

// how old the list is, in words
function age(lang, seconds) {
    if (seconds < 90) return tr(lang, "justNow")
    if (seconds < 3600) return tr(lang, "minAgo", Math.round(seconds / 60))
    return tr(lang, "hAgo", Math.round(seconds / 3600))
}
