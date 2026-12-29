#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The head-unit side without a head unit.

    python3 tests/test_host.py pc        host/send.c, host/player.c and host/glue.c, built for the PC with a make-believe
                                         unit (tests/host_pc.c): the lock before sending, the check of the Player's
                                         build, the app's file and what happens when it cannot be written
    python3 tests/test_host.py exe       what build/unit/sound.exe can call at all: its import list and its strings
    python3 tests/test_host.py           both"""
import contextlib
import ctypes
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tests"))
import sim  # noqa: E402  (only for its make-believe car; no simulator runs here)

failed, count = [], 0


def check(what, ok, more=""):
    global count
    count += 1
    if not ok:
        failed.append(what)
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or more == "" else "   <- " + str(more)[:600]), flush=True)


# ---------------------------------------------------------------- the program for the unit
# Functions that change another program, its memory or the system. None may be imported, and none may be named: a program
# can only find a function by its name.
NEVER = """WriteProcessMemory NtWriteVirtualMemory VirtualAllocEx VirtualFreeEx VirtualProtect VirtualCopy VirtualSetAttributes
CreateRemoteThread DebugActiveProcess ContinueDebugEvent SetThreadContext SuspendThread TerminateProcess TerminateThread SetProcPermissions
SetKMode KernelIoControl KernelLibIoControl DeviceIoControl MapViewOfFile CreateFileMappingW OpenFileMappingW MmMapIoSpace DuplicateHandle
SetSystemPowerState RegSetValueExW RegDeleteKeyW RegDeleteValueW NDeviceLibInitializer LoadDriver ActivateDevice""".split()
OURS = {"OpenProcess", "ReadProcessMemory", "CreateToolhelp32Snapshot", "Process32First", "Process32Next", "CloseToolhelp32Snapshot", "MoveFileW",
        "??0NSubCpuSystem@@QAA@XZ", "??1NSubCpuSystem@@UAA@XZ", "?SendCmd@NSubCpuSystem@@QAA?AW4NSUBCPU_SEND_RET@@W4NSUB_CPU@@KPAXK@Z"}


def imports(d):
    """[(dll, name or number)] of a PE file"""
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    n, opt = struct.unpack_from("<H", d, pe + 6)[0], struct.unpack_from("<H", d, pe + 20)[0]
    parts = [struct.unpack_from("<IIII", d, pe + 24 + opt + 40 * i + 8) for i in range(n)]

    def at(rva): return next(raw + rva - va for size, va, held, raw in parts if va <= rva < va + max(size, held))
    def text(p): return d[p:d.index(b"\0", p)].decode()
    out, p = [], at(struct.unpack_from("<I", d, pe + 24 + 96 + 8)[0])
    while struct.unpack_from("<I", d, p + 12)[0]:
        names, dll = struct.unpack_from("<I", d, p)[0] or struct.unpack_from("<I", d, p + 16)[0], text(at(struct.unpack_from("<I", d, p + 12)[0]))
        q = at(names)
        while struct.unpack_from("<I", d, q)[0]:
            v = struct.unpack_from("<I", d, q)[0]
            out.append((dll, v & 0xFFFF if v >> 31 else text(at(v) + 2)))
            q += 4
        p += 20
    return out


def exe():
    path = os.path.join(HERE, "build", "unit", "sound.exe")
    if not os.path.isfile(path):
        sys.exit("there is no %s: make unit" % path)
    d = open(path, "rb").read()
    names = imports(d)
    check("the import list was read: the unit's system and Qt, everything by name", len(names) > 40 and {a.lower() for a, _ in names} == {"coredll.dll", "qt5core.dll", "qt5gui.dll", "qt5quick.dll"} and
          all(isinstance(n, str) for _, n in names) and "CreateFileW" in {n for _, n in names}, names)
    bad = [n for n in NEVER if any(n in str(x) for _, x in names)]
    check("no function that changes another program or the system is imported", not bad, bad)
    bad = [n for n in NEVER if n.encode() in d or n.encode("utf-16-le") in d]
    check("and none is named anywhere in the program, in either kind of text", not bad, bad)
    check("the search for names works: it finds the ones that are there", all(n.encode("utf-16-le") in d for n in OURS))
    source = "".join(open(os.path.join(HERE, "host", n), encoding="utf-8").read() for n in ("glue.c", "player.c", "send.c"))
    code = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    asked = re.findall(r'GetProcAddressW\(\w+,\s*L"([^"]+)"\)', code)
    check("glue.c, player.c and send.c look for these ten functions by name and for no other", set(asked) == OURS and len(asked) == code.count("GetProcAddressW("), asked)
    opened = re.findall(r"= open_to_read\(([^,]*),", code)
    check("one place opens a program, with the right to read and no other", [x.strip() for x in opened] == ["0x0010"], opened)
    check("one place sends, and right before it the lock is asked", len(re.findall(r"= send_cmd\(", code)) == 1 and len(re.findall(r"if \(!packet_fits\(p, n\)\)", code)) == 1)


# ---------------------------------------------------------------- the host's files on the PC
FAKE = {"ce": """#pragma once
#include <stddef.h>
typedef unsigned char BYTE; typedef unsigned short WORD; typedef unsigned int DWORD; typedef int LONG; typedef unsigned int UINT; typedef int BOOL;
typedef void *HANDLE; typedef const wchar_t *LPCWSTR; typedef wchar_t *LPWSTR;
#define INVALID_HANDLE_VALUE ((HANDLE)-1)
#define GENERIC_READ 0x80000000u
#define GENERIC_WRITE 0x40000000u
#define FILE_SHARE_READ 1
#define CREATE_ALWAYS 2
#define OPEN_EXISTING 3
#define FILE_ATTRIBUTE_NORMAL 0x80
#define INVALID_FILE_ATTRIBUTES 0xFFFFFFFFu
void Sleep(DWORD ms); DWORD GetLastError(void);
HANDLE CreateFileW(LPCWSTR, DWORD, DWORD, void *, DWORD, DWORD, HANDLE); BOOL ReadFile(HANDLE, void *, DWORD, DWORD *, void *);
BOOL WriteFile(HANDLE, const void *, DWORD, DWORD *, void *); BOOL FlushFileBuffers(HANDLE); BOOL CloseHandle(HANDLE);
BOOL DeleteFileW(LPCWSTR); DWORD GetFileAttributesW(LPCWSTR); HANDLE LoadLibraryW(LPCWSTR); void *GetProcAddressW(HANDLE, LPCWSTR);
HANDLE CreateThread(void *, DWORD, DWORD (*)(void *), void *, DWORD, DWORD *); int wsprintfW(LPWSTR, LPCWSTR, ...);
""", "ihu": "#pragma once\n#include <string.h>\n#include <ihu/ce.h>\n"}


def build():
    out = os.path.join(HERE, "build", "pc", "host")
    os.makedirs(os.path.join(out, "ihu"), exist_ok=True)
    for name, text in FAKE.items():
        with open(os.path.join(out, "ihu", name + ".h"), "w") as f:
            f.write(text)
    lib = os.path.join(out, "libhost.so")
    subprocess.run([*os.environ.get("CC", "cc").split(), "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-O1", "-g", "-fPIC", "-shared", "-fshort-wchar", "-fno-builtin", "-pthread",
                    "-fsanitize=undefined", "-fno-sanitize-recover=undefined", "-fno-sanitize=function",
                    "-I" + out, "-Ihost", "-Icore", "-Ivendor/sensus-slint/host", "-o", lib,
                    "host/send.c", "host/player.c", "host/glue.c", "core/sound.c", "tests/host_pc.c"], cwd=HERE, check=True)
    return lib


class Clock:
    """what sim.Car wants of a simulator; twenty times faster, as Sleep is"""
    class o: close_at = None
    def __init__(self): self.start, self.problems = time.monotonic(), []
    def now(self): return (time.monotonic() - self.start) * 20
    def problem(self, s): self.problems.append(s)


READ_T, SEND_T = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint), ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_uint)


class Seen(ctypes.Structure): _fields_ = [("type", ctypes.c_int), ("preset", ctypes.c_int), ("level", ctypes.c_int * 9), ("tone", ctypes.c_int * 2)]


class Unit:
    """a fresh copy of the program: its own library, its own folder, its own car"""
    copies, folders = 0, []

    def __init__(self, lib, *how, file=None, second=None, fail=0, missing=0):
        Unit.copies += 1
        mine = lib[:-3] + "-%d.so" % Unit.copies
        shutil.copy(lib, mine)
        self.lib = ctypes.CDLL(mine)
        os.remove(mine)
        self.clock = Clock()
        self.car = sim.Car(self.clock, how)
        self.change, self.reads = None, 0
        self.keep = READ_T(self.read), SEND_T(self.send)
        ctypes.c_void_p.in_dll(self.lib, "fake_read").value = ctypes.cast(self.keep[0], ctypes.c_void_p).value
        ctypes.c_void_p.in_dll(self.lib, "fake_send").value = ctypes.cast(self.keep[1], ctypes.c_void_p).value
        self.set("fake_missing", missing)
        self.set("fake_fail", fail)
        self.folder = tempfile.mkdtemp(prefix="sound-host-")
        Unit.folders.append(self.folder)
        os.makedirs(os.path.join(self.folder, "data"))
        for name, text in (("sound.txt", file), ("sound.new", second)):
            if text is not None:
                with open(os.path.join(self.folder, "data", name), "wb") as f:
                    f.write(text if isinstance(text, bytes) else text.encode())
        self.lib.glue_state.restype = ctypes.c_void_p
        self.state = {}

    def read(self, at, to, n):
        self.reads += 1
        d = self.car.read(at, n)
        if self.change:
            d = self.change(at, n, d)
        if d is None:
            return -1
        ctypes.memmove(to, bytes(d), len(d))
        return len(d)

    def send(self, p, n):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.car.send(ctypes.string_at(p, n))

    def set(self, name, v): ctypes.c_int.in_dll(self.lib, name).value = v
    def value(self, name): return ctypes.c_int.in_dll(self.lib, name).value
    def log(self): return ctypes.string_at(ctypes.addressof(ctypes.c_char.in_dll(self.lib, "logged"))).decode()

    def look(self):
        s = Seen()
        return self.lib.player_look(ctypes.byref(s)), (s.type, s.preset, list(s.level))

    def start(self):
        self.lib.glue_start(ctypes.create_string_buffer((self.folder + "\\\0").encode("utf-16-le")))
        return self.tell()

    def tell(self):
        n = ctypes.c_uint(0)
        p = self.lib.glue_state(ctypes.byref(n))
        if p:
            self.state = json.loads(ctypes.string_at(p, 2 * n.value).decode("utf-16-le"))
        return self.state

    def do(self, what, value=0, wait=True):
        self.lib.glue_command(what, value)
        end = time.monotonic() + 8
        while self.tell()["busy"] and wait:
            if time.monotonic() > end:
                raise TimeoutError("a job does not end")
            time.sleep(0.002)
        return self.state

    def set_to(self, levels):
        for what, v in sim.wish(levels):
            self.lib.glue_command(what, v)
        return self.do(sim.SET)

    def file(self):
        try:
            return open(os.path.join(self.folder, "data", "sound.txt"), encoding="utf-8").read()
        except OSError:
            return None

    def moved(self): return [p for p in self.car.got if p[8] == 0x1D]
    def ok(self): return not self.clock.problems and not self.value("wrong")
    def why(self): return self.clock.problems, self.value("wrong"), self.log()[-400:]


def the_lock(lib):
    u = Unit(lib)
    fits = u.lib.packet_fits
    ask, move = bytes.fromhex("2f0124000007090123000001"), bytes.fromhex("2f012400000709011d00000105f4")
    good = [f for f in range(256) if fits(ask[:8] + bytes([f]) + ask[9:], 12)]
    check("of 256 messages of 12 bytes two fit: 0C and 23", good == [0x0C, 0x23], good)
    check("of 16 million messages of 14 bytes 275 fit: nine bands, bass and subwoofer, 25 levels each", u.lib.count_fits() == 275, u.lib.count_fits())
    check("band 5 to -12 fits; band 0 and 10, level -13 and 13 do not", bool(fits(move, 14)) and not any(fits(move[:12] + bytes(x), 14) for x in ((0, 0), (10, 0), (5, 243), (5, 13))))
    bass, sub = move[:8] + b"\x06" + move[9:12] + b"\x80\xf4", move[:8] + b"\x18" + move[9:12] + b"\x80\x0c"
    check("bass to -12 and subwoofer to 12 fit; -13, 13 and another word before the level do not", bool(fits(bass, 14)) and bool(fits(sub, 14)) and
          not any(fits(m[:12] + bytes(x), 14) for m in (bass, sub) for x in ((0x80, 243), (0x80, 13), (0, 0), (1, 0), (0x81, 0))))
    wrong = []
    for m in (ask, move, bass, sub):
        wrong += [n for n in range(0, 40) if fits((m + bytes(40))[:40], n) and n != len(m)]
        for i in range(12):
            if i not in (5, 6, 8):
                wrong += [(i, v) for v in range(256) if v != m[i] and fits(m[:i] + bytes([v]) + m[i + 1:], len(m))]
    check("no other length, and no other byte in any fixed place", not wrong, wrong[:5])
    for bad in (ask[:8] + b"\x24" + ask[9:], move[:12] + b"\x0a\x00", ask + b"\0"):
        u.lib.packet_send(bad, len(bad))
    check("what does not fit is refused before the unit's function is called", u.car.calls == 0 and u.value("made") == 0 and u.log().count("REFUSED") == 3, u.log())
    r = u.lib.packet_send(bytes.fromhex("2f0124000000000123000001"), 12)
    check("what fits is sent, with one object made and dropped", r == 1 and u.car.calls == 1 and (u.value("made"), u.value("dropped")) == (1, 1) and u.ok(), u.why())
    for n in (8, 9, 10):
        u = Unit(lib, missing=n)
        r = u.lib.packet_send(ask, 12), u.lib.packet_send(ask, 12)
        check("without function %d of NDeviceLib nothing is called and nothing falls over" % n, r == (0, 0) and u.value("made") == 0 and u.car.calls == 0)


def the_player(lib):
    full = sim.START5 + sim.JUNK
    for how, name in (((), "15 July 2021"), (("older",), "19 August 2020")):
        for head in ((), ("header",)):
            u = Unit(lib, "played", *how, *head)
            check("the build of %s is known, %s its header in memory" % (name, "with" if head else "without"), u.look() == (1, (2, 0, full)) and u.ok(), u.why())
    check("it was opened to read, once for the look, and closed", (u.value("open_calls"), u.value("open_access"), u.value("closed")) == (1, 0x10, 1))
    r = Unit(lib, "played", "nine").look()
    check("nine bands and the type are read", r == (1, (4, 0, sim.START9)), r)

    def one_bit(at):
        def change(a, n, d):
            return d if d is None or not a <= at < a + n else d[:at - a] + bytes([d[at - a] ^ 0x10]) + d[at - a + 1:]
        return change
    C = sim.Car
    u = Unit(lib, "played", "header")
    places = [*range(C.RECORD, C.RECORD + 28), *range(C.NAME, C.NAME + 24), *range(C.START, C.START + 64), *range(C.CODE, C.CODE + 0x1800, 97), C.CODE + 0x17FF,
              *(0x10000 + i for i in (0, 1, 0x3C, 0xE8, 0xF0, 0xF3, 0x110, 0x112, 0x138, 0x13A))]
    missed = []
    for at in places:
        u.change = one_bit(at)
        if u.look()[0] != -1:
            missed.append(hex(at))
    check("one changed bit in any of %d checked places is another version" % len(places), not missed, missed)
    u.change = None
    check("and without the change it is the known one again", u.look()[0] == 1)
    cuts = (("cannot be read", lambda d: None), ("comes one byte short", lambda d: d[:-1]))
    for a, name, want in ((C.RECORD, "build record", -1), (C.NAME, "build name", -1), (C.CODE + 0x400, "stretch of code", -1), (C.START, "start", -1), (C.POINTER, "pointer", 0), (C.OBJECT, "object", 0)):
        for what, cut in cuts:
            u.change = lambda at, n, d: cut(d) if at == a else d
            check("a %s that %s: %s" % (name, what, "another version" if want else "no values"), u.look()[0] == want)
    followed = []
    for v in (0, 1, 0x1FFFC, 0x20002, 0x123451, 0x40000000, 0x3FFFFF58, 0x80000000, 0xFFFFFFFC):
        asked = []

        def wild(at, n, d):
            if n == 0xAC:
                asked.append(at)
            return struct.pack("<I", v) if at == C.POINTER else d
        u.change = wild
        if u.look()[0] != 0 or asked:
            followed.append(hex(v))
    check("a pointer outside a program's own memory is not followed", not followed, followed)
    u = Unit(lib)
    check("the object as it is made (no preset, off, all flat) is no answer", u.look()[0] == 0 and "no answer has come yet" in u.log())
    u.car.memory[C.OBJECT][0x84:0x94] = struct.pack("<4i", *sim.JUNK)
    check("nor is it one if there is junk above the fifth band", u.look()[0] == 0)
    u.car.memory[C.OBJECT][0x70:0x74] = struct.pack("<i", 3)
    seen = u.look()[0]
    u.car.memory[C.OBJECT][0x70:0x74] = struct.pack("<i", 0)
    check("once it has held an answer, all flat and no preset are values", seen == 1 and u.look()[0] == 1 and u.look()[1][1] == 255 and u.look()[1][2][:5] == [0] * 5, (seen, u.look()))
    u = Unit(lib, "played"); u.set("fake_player", 0)
    check("a program with a similar name is not the Player", u.look()[0] == -2 and u.value("open_calls") == 0)
    for n in (1, 2, 4, 5, 6, 7):
        check("without function %d of the unit: no Player, and nothing falls over" % n, Unit(lib, "played", missing=n).look()[0] == -2)


GOOD = "v 1\nbands 5\nmoved 1\nbegin 2 0 -1 0 3\nown0 \nown1 1 2 3 4 5\nown2 -12 12 0 0 0\n"
KEPT = [2, 0, -1, 0, 3, 0, 0, 0, 0]


def the_file(lib):
    want = dict(ready=1, bands=5, moved=1, first=1, begin=KEPT, own=[[], [1, 2, 3, 4, 5], [-12, 12, 0, 0, 0]], busy=0, end=0, build=0)
    for what, text in (("a good file is read", GOOD), ("and one with the line ends of Windows", GOOD.replace("\n", "\r\n"))):
        s = Unit(lib, file=text).start()
        check(what, {k: s[k] for k in want} == want, s)
    s = Unit(lib).start()
    check("no file: ready, and nothing is known", (s["ready"], s["bands"], s["first"], s["moved"], s["own"]) == (1, 0, 0, 0, [[], [], []]), s)
    for what, text, gone in (
            ("a level outside the range", GOOD.replace("begin 2", "begin 13"), dict(first=0)), ("a word for a level", GOOD.replace("begin 2", "begin two"), dict(first=0)),
            ("a level that is no whole number", GOOD.replace("begin 2", "begin 2.5"), dict(first=0)), ("a number that runs over", GOOD.replace("begin 2", "begin 4294967298"), dict(first=0)),
            ("too few levels", GOOD.replace("begin 2 0", "begin 2"), dict(first=0)), ("too many levels", GOOD.replace("begin 2", "begin 1 1 1 1 1 1 1 1 1 2"), dict(first=0)),
            ("six levels for five bands", GOOD.replace("begin 2", "begin 2 2"), dict(first=0)), ("no line for the first values", GOOD.replace("begin 2 0 -1 0 3\n", ""), dict(first=0)),
            ("a number of bands that no car has", GOOD.replace("bands 5", "bands 7"), dict(bands=0, first=0, moved=0, own=[[], [], []])),
            ("no number of bands", GOOD.replace("bands 5\n", ""), dict(bands=0, first=0, moved=0)), ("moved 2", GOOD.replace("moved 1", "moved 2"), dict(moved=0, first=1)),
            ("an own place with a hole", GOOD.replace("own1 1 2 3", "own1 1 - 3"), dict(own=[[], [], [-12, 12, 0, 0, 0]], first=1)), ("nothing in it", "", dict(ready=1, bands=0, first=0)),
            ("bytes that are no text", bytes(range(256)) * 3, dict(ready=1, bands=0, first=0)), ("no end", GOOD * 40, dict(ready=1, bands=5, first=1)),
            ("a zero in the middle", GOOD.replace("own1", "\0own1"), dict(first=1, own=[[], [], []]))):
        s = Unit(lib, file=text).start()
        check("a file with %s: that part is missing, the rest is not" % what, all(s[k] == v for k, v in gone.items()), s)
    later = "v 2\nbands 5\nother 1\n"
    u = Unit(lib, file=later); s = u.start(); r = u.do(sim.TRY)
    check("the file of a later version is left alone, and nothing is changed in the car", s["ready"] == 0 and r["end"] == 7 and u.file() == later and not u.moved(), (r, u.log()[-300:]))
    s = Unit(lib, second=GOOD).start()
    check("only the second name is there, and whole: it is read", s["first"] == 1 and s["begin"] == KEPT, s)
    for n in (len(GOOD) - 20, 40, 5):
        s = Unit(lib, second=GOOD[:n]).start()
        check("only the second name is there, cut off after %d bytes: its first values are not trusted" % n, s["ready"] == 1 and s["first"] == 0, s)
    u = Unit(lib, file=GOOD, fail=8); s = u.start(); u.set("fake_fail", 0); u.lib.glue_beat(1); t = u.tell()
    check("a file that cannot be opened at first is read at a later beat", s["ready"] == 0 and t["ready"] == 1 and t["begin"] == KEPT, (s, t))


def the_keeping(lib):
    """the first values are safe before anything is changed, and they stay"""
    line = "\nbegin %s\n" % " ".join(map(str, sim.START5))
    for fail, what in ((1, "the file cannot be made"), (4, "it cannot get its name"), (8, "it cannot be read back"), (16, "half of it is written")):
        u = Unit(lib, fail=fail)
        u.start(); s = u.do(sim.TRY)
        check("%s: the try ends there and no band is moved" % what, s["end"] == 7 and s["first"] == 0 and not u.moved() and u.ok(), (s, u.why()))
        u.set("fake_fail", 0); s = u.do(sim.TRY)
        check("   and when it can be written again, the try works", s["end"] == 1 and s["moved"] == 1 and line in u.file(), (s, u.file()))
    empty = "v 1\nbands 5\nmoved 0\nbegin \nown0 \nown1 \nown2 \n"
    u = Unit(lib, file=empty, fail=2); u.start(); s = u.do(sim.TRY)
    check("the old file cannot be taken away: no band is moved, and the old file is whole", s["end"] == 7 and u.file() == empty and not u.moved(), s)
    u = Unit(lib, file=GOOD.replace("begin 2 0 -1 0 3", "begin 5 5 5 5 5"))
    u.start(); u.do(sim.READ); u.do(sim.KEEP, 2); u.do(sim.TRY); u.set_to([1, 2, 3, 4, 5]); u.do(sim.KEEP, 0)
    lines = u.file().splitlines()
    check("the first values of the file stay, whatever is done after", "begin 5 5 5 5 5" in lines and "own0 1 2 3 4 5" in lines and u.state["begin"] == [5] * 5 + [0] * 4 and u.ok(), (lines, u.why()))
    check("what stands above the fifth band is not in the file, an own place or the state", "own2 4 6 -2 -2 -3" in lines and u.state["level"] == [1, 2, 3, 4, 5, 0, 0, 0, 0] and
          not {"99", "-128", "7"} & set(u.file().split()), (lines, u.state))
    s = u.do(sim.BACK)
    check("and the way back leads to the first values", s["end"] == 1 and u.car.real[:5] == [5] * 5, (s, u.car.real))
    s = u.do(sim.USE, 1)
    check("an own place is used, five messages at the most and none above the fifth band", s["end"] == 1 and u.car.real == [1, 2, 3, 4, 5] + sim.JUNK and all(p[12] <= 5 for p in u.moved()), (s, u.car.real))
    n, before = len(u.car.got), u.file()
    for what, v in ((sim.KEEP, 3), (sim.KEEP, -1), (sim.USE, 3), (sim.USE, -1), (0, 0), (10, 0), (sim.BOOST, 4), (sim.BOOST, -1), (sim.WISH, 64 * 5 + 12), (sim.WISH, -5), (sim.WISH, 63)):
        u.do(what, v)
    check("numbers that mean nothing do nothing", len(u.car.got) == n and u.file() == before)
    u.set("fake_fail", 1); s = u.do(sim.KEEP, 1)
    check("a place that could not be written is not shown as kept", s["own"][1] == [1, 2, 3, 4, 5] and u.file() == before, s)


def the_boost(lib):
    u = Unit(lib); u.start(); u.do(sim.TRY)
    n = len(u.car.got); s = u.do(sim.TONE)
    check("reading bass and subwoofer: two questions, nothing moved, nothing in the file", s["end"] == 1 and s["tone"] == [2, -1] and s["toneread"] == 1 and s["toned"] == 0 and len(u.car.got) == n + 2 and "tone" not in u.file(), s)
    s = u.do(sim.BOOST, 3)
    check("high: both are up, and the file has what they were", s["end"] == 1 and s["boost"] == 3 and u.car.tone == [8, 8] and "\ntone 3 2 -1\n" in u.file() and s["plain"] == [2, -1], (s, u.file()))
    text = u.file()
    u = Unit(lib, file=text); u.car.tone = [8, 8]; s = u.start()
    check("opened again: the step and the values without it are known", s["boost"] == 3 and s["toned"] == 1 and s["plain"] == [2, -1], s)
    s = u.do(sim.BACK)
    check("the old sound: the boost goes off as well", s["end"] == 1 and s["boost"] == 0 and u.car.tone == [2, -1] and "\ntone 0 2 -1\n" in u.file() and u.car.real[:5] == sim.START5 and u.ok(), (s, u.car.tone, u.why()))
    u = Unit(lib, file=text, fail=1); u.car.tone = [8, 8]; u.start(); s = u.do(sim.BOOST, 1)
    check("the file cannot be written: nothing moves", s["end"] == 7 and u.car.tone == [8, 8] and s["boost"] == 3, (s, u.car.tone))
    for line in ("tone 4 2 -1", "tone -1 2 -1", "tone 2 2", "tone 2 2 13", "tone 2 2 -1 0", "tone 2 x 1", "tone"):
        s = Unit(lib, file=text.replace("tone 3 2 -1", line)).start()
        check("a line \"%s\" is none: no boost, the rest is read" % line, s["boost"] == 0 and s["toned"] == 0 and s["first"] == 1 and s["bands"] == 5, s)
    u = Unit(lib, "no-sub"); u.start(); u.do(sim.TRY); s = u.do(sim.BOOST, 2)
    check("a car without a subwoofer to move: the bass stays boosted", s["end"] == 1 and s["deaf"] == 2 and u.car.tone == [6, -1] and s["boost"] == 2, (s, u.car.tone))
    u = Unit(lib); u.start(); u.do(sim.TRY); u.do(sim.BOOST, 2, wait=False)
    while not [p for p in u.car.got if p[8] == 6]: time.sleep(0.001)
    u.lib.glue_end()
    check("closed in the middle of the boost: bass and subwoofer are back", u.car.tone == [2, -1] and u.ok(), (u.car.tone, u.why()))


def the_order(lib):
    all5 = sim.START5 + sim.JUNK
    u = Unit(lib); s = u.start()
    for _ in range(5):
        u.lib.glue_beat(1); u.lib.glue_tick()
    time.sleep(0.05)
    check("after the start nothing has been sent, looked at or written", u.tell()["busy"] == 0 and u.car.calls == 0 and u.reads == 0 and u.value("open_calls") == 0 and u.file() is None)
    s = u.set_to([1, 1, 1, 1, 1])
    check("no set before the step was tried", u.car.calls == 0 and s["end"] == 0)
    u.do(sim.BACK)
    check("no way back before the first values are known", u.car.calls == 0)
    u = Unit(lib, "breaks"); u.start(); s = u.do(sim.TRY)
    check("a try whose way home is refused says so and leaves the way back open", (s["end"], s["first"], s["moved"]) == (8, 1, 0) and u.car.real[0] == 5, (s, u.car.real))
    n = len(u.car.got); u.set_to([1, 1, 1, 1, 1])
    check("   presets stay shut", len(u.car.got) == n)
    s = u.do(sim.BACK)
    check("   and the way back works", s["end"] == 1 and s["moved"] == 0 and u.car.real == all5 and u.ok(), (s, u.car.real, u.why()))
    u = Unit(lib); u.start(); u.do(sim.TRY)
    u.lib.glue_command(sim.WISH, 64 * 3 + 5 + 12); s = u.do(sim.SET)
    check("one wish moves one band", s["end"] == 1 and u.car.real[:5] == [4, 6, -2, 5, -3], u.car.real)
    u.do(sim.SET, wait=False)
    u.lib.glue_command(sim.WISH, 64 * 0 - 4 + 12); u.lib.glue_command(sim.READ, 0)
    while u.tell()["busy"]:
        time.sleep(0.002)
    s = u.do(sim.SET)
    check("a wish while it is busy waits for the next set, a command is dropped", s["end"] == 1 and s["job"] == 2 and u.car.real[:5] == [-4, 6, -2, 5, -3] and u.ok(), (u.car.real, u.why()))
    check("the log holds every message as it was sent", all(" ".join("%02x" % b for b in p) in u.log() for p in u.car.got))
    u = Unit(lib, "nine"); u.start(); u.do(sim.TRY)
    for what, v in sim.wish([-v if v else 1 for v in sim.START9]):
        u.lib.glue_command(what, v)
    u.lib.glue_command(sim.SET, 0)
    end = time.monotonic() + 5
    while u.car.real[7] == 12 and time.monotonic() < end:
        time.sleep(0.001)
    t = u.clock.now(); u.lib.glue_end(); t = u.clock.now() - t
    check("closed in the middle of nine bands: all of them are back when the app ends", u.car.real == sim.START9 and u.tell()["end"] == 11 and "nothing is left to do" in u.log(), (u.car.real, u.log()[-300:]))
    print("      that took %.1f s of the unit's time" % t)
    u = Unit(lib); u.start(); t = u.clock.now(); u.lib.glue_end()
    check("closed while nothing runs: at once", u.clock.now() - t < 1)


def pc():
    lib = build()
    try:
        for part in (the_lock, the_player, the_file, the_keeping, the_boost, the_order):
            part(lib)
    finally:
        for d in Unit.folders:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    todo = sys.argv[1:] or ["pc", "exe"]
    if set(todo) - {"pc", "exe"}:
        sys.exit(__doc__)
    if "pc" in todo:
        pc()
    if "exe" in todo:
        exe()
    print("\n%d of %d FAILED" % (len(failed), count) if failed else "\nall %d hold" % count)
    sys.exit(bool(failed))
