#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The dashboard's logic (core/, C) on a PC, with a made-up drive.

    python3 tools/dash.py shots        pictures of every page into build/shots, and one sheet of them (needs pillow)

`make pc` first. A drive here is positions once a second, as the tests give them: no car, no head unit."""
import ctypes
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 640, 480
PAGE_COMPASS, PAGE_TRIP, PAGE_FRAME, PAGE_SPORT, PAGE_RANGE, PAGE_STATUS, PAGE_SHOW = range(7)
CMD_PAGE, CMD_MILES, CMD_RESET, CMD_ZONE, CMD_SWAP, CMD_DEMO = 1, 2, 3, 4, 5, 6
GPS = {"off": 0, "asked": 1, "fix": 2, "missing": 3}
START = (10.0000, 20.0000)              # a made-up place: no real one is in these files


class Car(ctypes.Structure):
    """dash_car of core/sport.h"""
    _fields_ = [("has", ctypes.c_uint32), ("demo", ctypes.c_int)] + [(n, ctypes.c_float) for n in ("side", "ahead", "speed", "rpm")] + [("gear", ctypes.c_int)] + \
               [(n, ctypes.c_float) for n in ("range_km", "left_s", "use")] + [("doors", ctypes.c_uint32), ("tyres", ctypes.c_uint32)] + \
               [(n, ctypes.c_float) for n in ("trip_km", "average", "heading")]


HAS = dict(side=1, ahead=1, speed=2, rpm=4, gear=8, range_km=16, left_s=32, use=64, doors=128, tyres=256, trip_km=512, average=512, heading=1024)


class Dash:
    def __init__(self, miles=False, zone=-180):               # zone None: nobody tells it one, as on the unit
        self.c = ctypes.CDLL(os.path.join(HERE, "build", "pc", "libdash.so"))
        self.c.dash_frame.restype = ctypes.POINTER(ctypes.c_ubyte * (W * H * 4))
        self.c.dash_frame.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32)]
        self.c.dash_state_json.restype = ctypes.c_char_p
        self.c.pc_start(1 if miles else 0)
        if zone is not None:
            self.c.dash_command(CMD_ZONE, zone)
        self.ticks, self.clock = 1000, 1798405200.0          # a Sunday evening: 21:00 UTC, 18:00 in Brazil
        self.pos, self.gps, self.alt = list(START), "fix", 12.0
        self.fix = self.clock

    def command(self, what, value=0):
        self.c.dash_command(what, value)

    def news(self, **said):
        """what the car says: only the values that are named here are known"""
        car = Car(**said)
        for name in said:
            car.has |= HAS[name]
        self.c.dash_news(ctypes.byref(car))

    def beat(self):
        s, f = self.clock, self.fix
        self.c.pc_beat(int(s), int(s % 1 * 1000), self.ticks & 0xFFFFFFFF, GPS[self.gps], int(round(self.pos[0] * 1e6)), int(round(self.pos[1] * 1e6)),
                       0 if self.alt is None else 1, 0 if self.alt is None else int(round(self.alt * 10)), int(f), int(f % 1 * 1000))

    def frame(self):
        serial = ctypes.c_uint32()
        px = self.c.dash_frame(self.ticks & 0xFFFFFFFF, ctypes.byref(serial))
        return bytes(px.contents), serial.value

    def state(self):
        import json
        return json.loads(self.c.dash_state_json())

    def drive(self, seconds, speed, course, turn=0.0, climb=0.0, frames=0):
        """the car goes on for so many seconds, at metres a second, towards course (degrees), turning so many degrees a
        second; a position every second, and so many pictures a second asked for in between"""
        for _ in range(int(seconds)):
            course += turn
            north, east = speed * math.cos(math.radians(course)), speed * math.sin(math.radians(course))
            self.pos[0] += north / 111195.0
            self.pos[1] += east / (111195.0 * math.cos(math.radians(self.pos[0])))
            if self.alt is not None:
                self.alt += climb
            self.clock += 1
            self.fix = self.clock
            self.ticks += 1000
            self.beat()
            for k in range(frames):
                self.c.dash_frame((self.ticks + (k + 1) * 1000 // frames) & 0xFFFFFFFF, None)
        return course


def picture(dash):
    from PIL import Image
    data, _ = dash.frame()
    return Image.frombytes("RGBA", (W, H), data)


def shots():
    from PIL import Image, ImageDraw, ImageFont
    out = os.path.join(HERE, "build", "shots")
    os.makedirs(out, exist_ok=True)
    made = []

    d = Dash()
    d.gps = "asked"; d.beat()
    made.append(("waiting", picture(d)))
    d = Dash()
    d.beat()
    course = d.drive(20, 16, 300, frames=10)
    course = d.drive(12, 16, course, turn=2.3, frames=10)
    made.append(("compass", picture(d)))
    course = d.drive(120, 22, course, turn=0.1, climb=0.2)
    course = d.drive(90, 9, course, turn=-0.8)
    course = d.drive(40, 0, course)
    course = d.drive(200, 27, course, turn=0.2, climb=-0.05)
    course = d.drive(100, 14, course, turn=0.5)
    d.command(CMD_PAGE, PAGE_TRIP)
    made.append(("trip", picture(d)))
    d.command(CMD_PAGE, PAGE_FRAME)
    made.append(("frame", picture(d)))
    for name, im in made:
        im.save(os.path.join(out, name + ".png"))

    # one sheet: the pages, and the compass as it might sit between the car's own dials
    font = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Medium.otf", 20)
    sheet = Image.new("RGB", (4 * W + 5 * 20, H + 60 + 560), (30, 33, 38))
    draw = ImageDraw.Draw(sheet)
    for k, (name, im) in enumerate(made):
        sheet.paste(im.convert("RGB"), (20 + k * (W + 20), 50))
        draw.text((20 + k * (W + 20), 16), name, font=font, fill=(200, 205, 212))
    # the driver display, drawn from imagination: two round dials over the edges of the picture
    cw, ch = 1440, 540
    cluster = Image.new("RGB", (cw, ch), (2, 3, 4))
    cluster.paste(made[1][1].convert("RGB").resize((720, 540), Image.LANCZOS), (360, 0))
    cd = ImageDraw.Draw(cluster)
    for x in (300, cw - 300):
        cd.ellipse((x - 250, 270 - 250, x + 250, 270 + 250), fill=(6, 8, 10), outline=(70, 78, 88), width=3)
        cd.ellipse((x - 150, 270 - 150, x + 150, 270 + 150), outline=(40, 46, 53), width=2)
    cd.text((300, 262), "the car's own dial", font=font, fill=(110, 118, 128), anchor="mm")
    cd.text((cw - 300, 262), "the car's own dial", font=font, fill=(110, 118, 128), anchor="mm")
    sheet.paste(cluster, ((sheet.width - cw) // 2, H + 100))
    draw.text(((sheet.width - cw) // 2, H + 66), "between the dials - a guess at how much the car's own dials cover; the frame page is there to find out", font=font, fill=(200, 205, 212))
    sheet = sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS)
    sheet.save(os.path.join(out, "sheet.png"))
    print("pictures in build/shots:", ", ".join(n for n, _ in made), "and sheet.png;", d.state())


if __name__ == "__main__":
    if sys.argv[1:] == ["shots"]:
        shots()
    else:
        sys.exit(__doc__)
