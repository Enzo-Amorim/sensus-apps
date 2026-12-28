#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The host of the app on a PC.

On the unit host/host.cpp runs the app's logic (core/, plain C) and shows qml/main.qml. This file does the same on a
PC with the SAME logic, built as build/pc/libnearby.so (`make pc`): it beats it twice a second, plays the car's position,
fetches what the logic asks for, and hands the logic's JSON to the screens. So the walk-through in tests/shots.py and
the preview exercise the C code that goes into the car, not a copy of it.

    PcHost(options()).attach(root)      # root: the root object of qml/main.qml in a QQuickView

Where the answers come from:
    sample (default)   tests/sample/nearby-<lang>.json, wrapped as a web server would send it. The three ways a server
                       may frame a body (with a length, in chunks, until the line closes) take turns.
    --live             the real Wikipedia over this PC's connection, with the request the unit would send
"""
import argparse
import ctypes
import json
import math
import os
import random
import socket
import ssl
import threading
import time
import urllib.parse

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(HERE, "build", "pc", "libnearby.so")
START = (-22.8959, -43.1240)                   # the centre of Niterói, where the sample data is
GPS = {"off": 0, "asked": 1, "fix": 2, "missing": 3}
CMD_ONLINE, CMD_LANG, CMD_RADIUS, CMD_REFRESH, CMD_SWAP = 1, 2, 3, 4, 5


def metres(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371000 * math.asin(min(1, math.sqrt(h)))


class Core:
    """the C logic"""

    def __init__(self, settings, log="", miles=False):
        if not os.path.isfile(LIB):
            raise SystemExit("build the logic for the PC first: make pc")
        c = self.c = ctypes.CDLL(LIB)
        c.pc_start.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
        c.pc_beat.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_int, ctypes.c_int32, ctypes.c_int32, ctypes.c_uint32, ctypes.c_uint32]
        c.pc_allocations.restype = ctypes.c_long
        c.nb_command.argtypes = [ctypes.c_int, ctypes.c_int]
        c.nb_request.argtypes = [ctypes.c_char_p, ctypes.c_uint32, ctypes.c_char_p, ctypes.c_uint32]
        c.nb_fetched.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32]
        c.nb_state_json.restype = ctypes.c_char_p
        c.nb_nearby_json.restype = ctypes.c_char_p
        c.nb_nearby_json.argtypes = [ctypes.POINTER(ctypes.c_uint32)]
        c.nb_agent.restype = ctypes.c_char_p
        c.pc_start(settings.encode(), log.encode(), int(miles))

    def beat(self, now, ticks, gps, lat, lon, fix_at):
        self.c.pc_beat(int(now), int(now * 1000) % 1000, ticks & 0xFFFFFFFF, GPS[gps], int(round(lat * 1e6)), int(round(lon * 1e6)), int(fix_at), int(fix_at * 1000) % 1000)

    def command(self, what, value):
        self.c.nb_command(int(what), int(value))

    def request(self):
        host, path = ctypes.create_string_buffer(80), ctypes.create_string_buffer(400)
        return (host.value.decode(), path.value.decode()) if self.c.nb_request(host, 80, path, 400) else None

    def fetched(self, why, answer=b""):
        self.c.nb_fetched(why.encode() if why else None, answer, len(answer))

    def state(self):
        return self.c.nb_state_json().decode("utf-8")

    def nearby(self):
        serial = ctypes.c_uint32()
        return self.c.nb_nearby_json(ctypes.byref(serial)).decode("utf-8"), serial.value

    def agent(self):
        return self.c.nb_agent().decode()

    def allocations(self):
        return self.c.pc_allocations()


def framed(body, how):
    """the bytes a web server sends for this body: 0 with its length, 1 in chunks, 2 until the line closes"""
    head = b"HTTP/1.1 200 OK\r\nDate: Sun, 27 Dec 2026 05:00:00 GMT\r\nContent-Type: application/json; charset=utf-8\r\nConnection: close\r\n"
    if how == 0:
        return head + b"Content-Length: %d\r\n\r\n" % len(body) + body
    if how == 2:
        return head + b"\r\n" + body
    out, at, rnd = [head + b"Transfer-Encoding: chunked\r\n\r\n"], 0, random.Random(len(body))
    while at < len(body):
        n = rnd.choice((1, 7, 300, 4096, 16384))
        out.append(b"%x\r\n" % len(body[at:at + n]) + body[at:at + n] + b"\r\n")
        at += n
    return b"".join(out) + b"0\r\n\r\n"


class PcHost:
    def __init__(self, o):
        self.o = o
        os.makedirs(o.root, exist_ok=True)
        settings = os.path.join(o.root, "settings.txt")
        if o.fresh and os.path.exists(settings):
            os.remove(settings)
        self.core = Core(settings, os.path.join(o.root, "nearby.log"), o.miles)
        self.pos, self.pos_at = [o.lat, o.lon], time.time()
        self.gps, self.drive, self.fail = o.gps, o.drive, False
        self.speed = o.speed                    # how much faster than a clock the logic's ticks run: the tests do not wait 20 s
        self.started = time.monotonic()
        self.job, self.done = None, None        # the request that is out; its result, set by the thread
        self.fetches, self.framing = 0, 0
        self.how, self.read = None, [0, 0, 0]   # how the sample answer that is out was framed; how many of each kind the logic took
        self.override = None                    # the tests: these bytes come in place of any answer
        self.root, self.said, self.serial = None, None, None
        self.last_beat = time.monotonic()

    # ---- the screen

    def attach(self, root):
        self.root = root
        root.command.connect(self.on_command)
        self.beat()

    def on_command(self, what, value):
        self.core.command(what, value)
        self.push()

    def push(self):
        s = self.core.state()
        if s != self.said:
            self.said = s
            self.root.setProperty("stateJson", s)
        n, serial = self.core.nearby()
        if serial != self.serial:
            self.serial = serial
            self.root.setProperty("nearbyJson", n)

    # ---- twice a second

    def beat(self):
        now, mono = time.time(), time.monotonic()
        if self.drive and self.gps == "fix":   # towards the north-east
            step = self.drive / 3.6 * (mono - self.last_beat) / math.sqrt(2)
            self.pos[0] += step / 111320.0
            self.pos[1] += step / (111320.0 * math.cos(math.radians(self.pos[0])))
            self.pos_at = now
        self.last_beat = mono
        online = json.loads(self.core.state()).get("online")
        gps = self.gps if online else "off"
        self.core.beat(now, int((mono - self.started) * 1000 * self.speed), gps, self.pos[0], self.pos[1], self.pos_at)
        if self.done is not None:
            why, answer = self.done
            self.job, self.done = None, None
            stamp = json.loads(self.core.state())["stamp"]
            self.core.fetched(why, answer)
            if self.how is not None and json.loads(self.core.state())["stamp"] != stamp:
                self.read[self.how] += 1
            self.how = None
        if self.job is None:
            r = self.core.request()
            if r:
                self.job = r
                self.fetches += 1
                threading.Thread(target=self.fetch, args=r, daemon=True).start()
        self.push()

    # ---- the network, on a thread of its own as on the unit

    def fetch(self, host, path):
        try:
            if self.fail:
                raise OSError("no connection (10013)")
            answer = self.override if self.override is not None else self.live(host, path) if self.o.live else self.sample(host, path)
            self.done = ("", answer)
        except OSError as e:
            self.done = (str(e) or "no connection", b"")

    def sample(self, host, path):
        time.sleep(self.o.slow)
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)
        lat, lon = (float(v) for v in q["ggscoord"][0].split("|"))
        radius = int(q["ggsradius"][0])
        lang = host.split(".")[0]
        data = json.load(open(os.path.join(HERE, "tests", "sample", "nearby-%s.json" % lang), encoding="utf-8"))
        if radius < 10000:                      # the sample is not searched: it is cut to the distance asked for
            data["query"]["pages"] = [p for p in data["query"]["pages"] if p.get("coordinates") and
                                      metres((lat, lon), (p["coordinates"][0]["lat"], p["coordinates"][0]["lon"])) <= radius]
        self.framing += 1
        self.how = self.framing % 3
        return framed(json.dumps(data, ensure_ascii=False).encode("utf-8"), self.how)

    def live(self, host, path):
        ask = ("GET %s HTTP/1.1\r\nHost: %s\r\nUser-Agent: %s\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n" % (path, host, self.core.agent())).encode()
        with socket.create_connection((host, 443), timeout=15) as plain, ssl.create_default_context().wrap_socket(plain, server_hostname=host) as s:
            s.sendall(ask)
            parts = []
            while True:
                b = s.recv(65536)
                if not b:
                    break
                parts.append(b)
        return b"".join(parts)


def options(argv=None):
    p = argparse.ArgumentParser(description="The host of the app on a PC.")
    p.add_argument("--root", default=os.path.join(HERE, "build", "preview"), help="where the settings and the log are kept")
    p.add_argument("--fresh", action="store_true", help="forget the settings: start as on the first day")
    p.add_argument("--live", action="store_true", help="ask the real Wikipedia")
    p.add_argument("--lat", type=float, default=START[0])
    p.add_argument("--lon", type=float, default=START[1])
    p.add_argument("--gps", default="fix", choices=("fix", "asked", "missing"))
    p.add_argument("--drive", type=float, default=0, help="km/h")
    p.add_argument("--miles", action="store_true")
    p.add_argument("--slow", type=float, default=0.4, help="seconds the sample data takes to come")
    p.add_argument("--speed", type=float, default=1, help="how much faster than a clock the logic's waiting times pass")
    return p.parse_args(argv)
