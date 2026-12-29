#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Runs build/unit/sound.exe, the real ARM program, in the simulator of AYastrebov's sensus-slint, scene by scene.

  python3 tests/sim.py                 all scenes; the exit code is 1 if one fails
  python3 tests/sim.py try five        only these
  SIM_JOBS=6                           how many run side by side
  SLINT=/path/to/sensus-slint          where the simulator is. It is GPL: used where it lies, never copied.

The car is a make-believe one: Car, below. It is the unit's Player program as this app looks at it (a list of programs,
and memory that can only be read), NDeviceLib.dll with its three functions, and the controller behind it with an
amplifier of five or nine bands. The controller writes down every byte that comes and fails the scene if a message is
anything but the three this app may send, if two come too close together, or if the running number is wrong.
The memory holds nothing of the real program: it is filled with bytes of our own, and four of them in each stretch are
chosen so that the check numbers come out as the real ones.

A pass here says nothing about a car: not that the Player can be looked at, that the message is taken, or that the
amplifier does what it is told."""
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / 'build/sim'
ID = 0xAD
READ, TRY, SET, BACK, WISH, KEEP, USE, TONE, BOOST = range(1, 10)
OPEN = '--state 0.3,3'
START5, START9 = [4, 6, -2, -2, -3], [2, 0, -1, 0, 3, 0, 0, 12, -12]       # the five are what a car with five bands showed on "Warm"
JUNK = [99, -128, 7, 0]                     # what stands above the five bands is not known: none of it may go anywhere


def do(t, *commands):
    """the person's touches from the time t on; a hundredth between them keeps them in their order"""
    return ''.join(f' --signal {t + i / 100:.2f},command,{what},{value}' for i, (what, value) in enumerate(commands))


def wish(levels): return [(WISH, 64 * i + v + 12) for i, v in enumerate(levels)]


# ---------------------------------------------------------------- the make-believe car, inside the simulator
def forged(data, want):
    """the same bytes, but for the last four, which make zlib.crc32 of the whole `want`"""
    raw = []
    for i in range(256):
        c = i
        for _ in range(8): c = c >> 1 ^ (0xEDB88320 if c & 1 else 0)
        raw.append(c)
    top = {raw[i] >> 24: i for i in range(256)}
    have, c, steps = zlib.crc32(data[:-4]) ^ 0xFFFFFFFF, want ^ 0xFFFFFFFF, []
    for _ in range(4):
        i = top[c >> 24]
        steps.insert(0, i)
        c = (c ^ raw[i]) << 8 & 0xFFFFFFFF
    c, out = have, b''
    for i in steps:
        b = (c ^ i) & 0xFF
        out += bytes([b])
        c = c >> 8 ^ raw[i]
    data = data[:-4] + out
    assert zlib.crc32(data) == want
    return data


class Car:
    """`how` is a list of words, each of them changes one thing"""
    PLAYER, OBJECT = 0x99, 0x0123450
    RECORD, NAME, CODE, START, POINTER = 0x4B7070, 0x5F57DC, 0x74E00, 0x49EA94, 0x68BD48

    def __init__(self, sim, how):
        self.sim, self.how, self.got, self.calls, self.last, self.later = sim, how, [], 0, -1, []
        self.nine = 'nine' in how
        self.real = list(START9 if self.nine else START5 + JUNK)
        self.type = 0xFF if 'type' in how else 4 if self.nine else 2
        self.preset = 2 if 'preset' in how else 0
        self.shown, self.answered = [0] * 9, False
        self.tone, self.tone_shown = [2, -1], [0, 0]            # bass and subwoofer
        stamp, crc = (0x5F3D685B, 0xDFC6E0BD) if 'older' in how else (0x60F06F05, 0xC271503A)
        both = forged(struct.pack('<7I', 0, stamp, 0, 2, 101, self.NAME - 0x10000, 0) + b'made up for this test...', crc)
        filler = bytes(i * 7 & 0xFF for i in range(0x1800))
        self.memory = {self.RECORD: bytearray(both[:28]), self.NAME: bytearray(both[28:]), self.CODE: bytearray(forged(filler, 0x0D6850E5)),
                       self.START: bytearray(forged(filler[:64], 0x5AC022D9)), self.POINTER: bytearray(4)}
        if 'header' in how or 'other-header' in how:
            head = bytearray(0x1000)
            head[:2] = b'MZ'; struct.pack_into('<I', head, 0x3C, 0xE8); struct.pack_into('<I', head, 0xE8, 0x4550)
            struct.pack_into('<I', head, 0xF0, stamp); struct.pack_into('<I', head, 0x110, 0x48EA94)
            struct.pack_into('<I', head, 0x138, 0xC84000 + 0x1000 * ('other-header' in how))
            self.memory[0x10000] = head
        if 'other-stamp' in how: self.memory[self.RECORD][5] ^= 1
        if 'other-record' in how: self.memory[self.NAME][9] ^= 1
        if 'other-code' in how: self.memory[self.CODE][0x17FF] ^= 1
        if 'other-start' in how: self.memory[self.START][0] ^= 1
        if 'no-values' not in how: struct.pack_into('<I', self.memory[self.POINTER], 0, self.OBJECT)
        if 'wild' in how: struct.pack_into('<I', self.memory[self.POINTER], 0, 0x7FFFFFF1)
        if 'played' in how: self.answer()                      # the Player has asked before, as when the car's menu was open
        self.draw()

    def answer(self): self.shown, self.answered, self.tone_shown = list(self.real), True, list(self.tone)

    def draw(self):
        """the Player's object, as it stands in its memory"""
        o = bytearray(0xAC)
        struct.pack_into('<I', o, 0, 0x4D1684 if 'other-object' not in self.how else 0x4D1688)
        struct.pack_into('<2I9i', o, 0x68, self.answered and 'off' not in self.how, self.preset if self.answered else 0xFF, *self.shown)
        struct.pack_into('<i', o, 0x2C, self.tone_shown[0]); struct.pack_into('<i', o, 0x54, self.tone_shown[1])
        o[0xA4], o[0xA5] = 0xFF, self.type if self.answered or 'played' in self.how else 0xFF
        self.memory[self.OBJECT] = o

    def read(self, at, n):
        while self.later and self.later[0] <= self.sim.now(): self.later.pop(0); self.answer(); self.draw()
        for a, d in self.memory.items():
            if a <= at and at + n <= a + len(d): return bytes(d[at - a:at - a + n])
        return None

    def send(self, p):
        """what SendCmd returns: 0, taken"""
        self.calls += 1
        now = self.sim.now()
        ok = len(p) in (12, 14) and p[:5] == b'\x2f\x01\x24\0\0' and p[7] == 1 and p[9:12] == b'\0\0\1' and \
            (p[8] in (0x0C, 0x23) if len(p) == 12 else p[8] in (6, 0x18) and p[12] == 0x80 and (p[13] <= 12 or p[13] >= 244) or p[8] == 0x1D and 1 <= p[12] <= (9 if self.nine else 5) and (p[13] <= 12 or p[13] >= 244))
        if not ok: self.sim.problem(f'the car got a message that this app may not send: {p.hex()}'); return 1
        if 'refuses' in self.how or 'breaks' in self.how and 3 <= self.calls - 1 < 9: print(f'sim: the car refuses {p.hex()}'); return 1
        if p[5] | p[6] << 8 != len(self.got): self.sim.problem(f'the running number is not {len(self.got)}: {p.hex()}')
        if now - self.last < 0.1: self.sim.problem(f'two messages in {now - self.last:.3f} s')
        self.last = now
        self.got.append(p)
        print(f'sim: the car gets {p.hex()} at {now:.2f}')
        if p[8] == 0x1D:
            if 'deaf' not in self.how: self.real[p[12] - 1] = p[13] - 256 * (p[13] > 127)
            if 'stays' not in self.how: self.preset = 0xFF     # the first real car: a moved band takes it off Custom
            moves = sum(q[8] == 0x1D for q in self.got)
            for word in self.how:
                if re.fullmatch(r'close-at-move-\d+', word) and moves == int(word[14:]): print('sim: now the unit wants to close the app'); self.sim.o.close_at = now
        elif p[8] in (6, 0x18):
            k = p[8] == 0x18
            if not (k and 'no-sub' in self.how): self.tone[k] = p[13] - 256 * (p[13] > 127)
            print(f'sim: bass and subwoofer {json.dumps(self.tone)}')
        elif 'silent' not in self.how: self.later.append(now + 0.25)
        print(f'sim: the car has {json.dumps(self.real)}')
        return 0


def as_sim(path, how):
    """the simulator with a Player and an NDeviceLib.dll"""
    sys.path.insert(0, os.path.dirname(path))
    spec = importlib.util.spec_from_file_location('tilesim', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    T = m.TileSim
    names = {'??0NSubCpuSystem@@QAA@XZ': 'nd_make', '??1NSubCpuSystem@@UAA@XZ': 'nd_drop',
             '?SendCmd@NSubCpuSystem@@QAA?AW4NSUBCPU_SEND_RET@@W4NSUB_CPU@@KPAXK@Z': 'nd_send'}
    if 'no-send' in how: del names['?SendCmd@NSubCpuSystem@@QAA?AW4NSUBCPU_SEND_RET@@W4NSUB_CPU@@KPAXK@Z']
    find, get, snap, cars = T.find, T.GetProcAddressW, T.h_CreateToolhelp32Snapshot, []

    def car(self):
        if not cars: cars.append(Car(self, how))
        return cars[0]

    def find_ours(self, dll, name): return getattr(self, name, None) if dll == 'ndevicelib.dll' else find(self, dll, name)

    def get_ours(self, mod, name, *a):
        if self.mods[mod] != 'ndevicelib.dll': return get(self, mod, name, *a)
        want = self.wstr(name)
        if want not in names:
            if 'no-send' not in how: self.problem(f'it asks NDeviceLib.dll for {want}')
            return 0
        return self.stub('ndevicelib.dll', names[want])

    def make(self, this, *_): self.wr(this, struct.pack('<2I', 0x0D0D0D0D, 0x0E0E0E0E)); return this
    def drop(self, this, *_): self.w32(this, 0); return this

    def send(self, this, cpu, command, p, n, *_):
        if self.rd(this, 8) != struct.pack('<2I', 0x0D0D0D0D, 0x0E0E0E0E): self.problem('SendCmd on something that is no NSubCpuSystem')
        if (cpu, command) != (1, 0xFF01): self.problem(f'SendCmd({cpu}, {command:#x})')
        self.rest(0.3 if 'slow' in how else 0.004)
        return car(self).send(self.rd(p, n))

    def snapshot(self, flags, pid, *_):
        if flags != 0x40000002: return snap(self, flags, pid)
        self.programs = ['nk.exe', 'HMIManager.exe', *([] if 'no-player' in how else ['PLAYER.EXE']), 'sound.exe']
        return 0x7201

    def first(self, h, p, *_): return next_one(self, h, p)

    def next_one(self, h, p, *_):
        if h != 0x7201 or self.r32(p) != 564: self.problem('PROCESSENTRY32: the size is not set, or it is another list')
        if not self.programs: return 0
        name = self.programs.pop(0)
        self.w32(p + 8, Car.PLAYER if name == 'PLAYER.EXE' else 0x11)
        self.wr(p + 36, (name + '\0').encode('utf-16-le'))
        return 1

    def open_process(self, access, inherit, pid, *_):
        print(f'sim: OpenProcess({access:#x})')
        if (access, inherit, pid) != (0x10, 0, Car.PLAYER): self.problem(f'OpenProcess({access:#x}, {inherit}, {pid:#x})')
        if 'locked' in how: self.last_error = 5; return 0
        class Handle: close = staticmethod(lambda: None)
        h = self.handle(Handle())
        self.player = h
        return h

    def read_memory(self, h, at, to, n, got, *_):
        if h != self.player or h not in self.handles: self.problem('ReadProcessMemory: a handle that is not the Player\'s')
        d = car(self).read(at, n)
        if d is None: self.last_error = 87; return 0
        if 'short' in how and n > 0x40: d = d[:-1]
        self.wr(to, d); self.w32(got, len(d))
        return 1
    T.find, T.GetProcAddressW, T.h_CreateToolhelp32Snapshot = find_ours, get_ours, snapshot
    T.h_Process32First, T.h_Process32Next, T.OpenProcess, T.ReadProcessMemory = first, next_one, open_process, read_memory
    T.nd_make, T.nd_drop, T.nd_send = make, drop, send
    m.main()


# ---------------------------------------------------------------- the scenes
def run(name, exe, args, how, most=80):
    root = OUT / name / 'root'
    data = root / f'HDD3/Qt/0x{ID:08X}/data'
    data.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(Path(__file__).resolve()), '--as-sim', str(SIM), ' '.join(how) or 'good', str(exe), '--id', hex(ID), '--root', str(root), *args.split()]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=most)
        log = p.stdout + p.stderr + f'exit code {p.returncode}\n'
    except subprocess.TimeoutExpired as e:
        log = (e.stdout or b'').decode(errors='replace') + (e.stderr or b'').decode(errors='replace') + f'the simulator did not end in {most} s\n'
    with open(OUT / name / 'log.txt', 'a') as f: f.write(log)
    lines = [ln for ln in log.splitlines() if not ln.startswith('sim: main.qml gets')]
    states = [json.loads(ln.split(' stateJson ', 1)[1]) for ln in log.splitlines() if ln.startswith('sim: main.qml gets stateJson ')]
    bad = [ln[:200] for ln in lines if re.search('PROBLEM|ERROR|Traceback|REFUSED here', ln)]
    if 'exit code 0\n' not in log: bad.append('it did not end well: ' + lines[-1][:160])
    if not states: bad.append('main.qml was told nothing'); states = [{}]
    got = [bytes.fromhex(x) for x in re.findall(r'^sim: the car gets (\w+)', log, re.M)]
    moves = [(p[12], p[13] - 256 * (p[13] > 127)) for p in got if p[8] == 0x1D]
    has = re.findall(r'^sim: the car has (\[.*\])', log, re.M)
    file = (data / 'sound.txt').read_text() if (data / 'sound.txt').exists() else None
    logged = re.findall(r'\[send\] ((?:[0-9a-f]{2} ?)+)$', log, re.M)
    if len(logged) < len(got): bad.append(f'{len(got)} messages and {len(logged)} of them in the log')
    if (data / 'sound.new').exists(): bad.append('the second name is left over')
    if 'nine' not in how:                    # the four numbers above the five bands: not in the file, not in the state
        if file and {'99', '-128', '7'} & set(file.split()): bad.append(f'junk is in the file: {file!r}')
        if any(set(JUNK[:3]) & {*s.get('level', []), *s.get('begin', []), *sum(s.get('own', []), [])} for s in states): bad.append('junk is in the state')
        if any(band > 5 for band, _ in moves): bad.append(f'a band above the fifth was sent: {moves}')
    return dict(states=states, last=states[-1], log=log, bad=bad, got=got, moves=moves, car=json.loads(has[-1]) if has else None, file=file)


def scene(args, *how, sent=None, moves=None, car=None, file=None, says=(), quiet=(), **want):
    """want: what the last state must be. sent: how many messages came; moves: the bands and levels in their order;
    car: what the amplifier has at the end; file: lines the app's file must have, False if there may be none"""
    def go(name, exe):
        r = run(name, exe, OPEN + args, how)
        bad = r['bad']
        for k, v in want.items():
            if r['last'].get(k) != v: bad.append(f'{k} is {r["last"].get(k)}, not {v}')
        if r['last'].get('busy') and '--exit-after' in args: bad.append('still busy at the end')
        if sent is not None and len(r['got']) != sent: bad.append(f'{len(r["got"])} messages, not {sent}')
        if moves is not None and r['moves'] != moves: bad.append(f'the bands: {r["moves"]}, not {moves}')
        if car is not None and (r['car'] or [])[:len(car)] != car: bad.append(f'the car ends with {r["car"]}, not {car}')
        if file is False and r['file'] is not None: bad.append('a file was written')
        if file: bad += [f'the file has no line {ln!r}: {r["file"]!r}' for ln in file if f'\n{ln}\n' not in '\n' + (r['file'] or '')]
        bad += [f'no {s!r} in the log' for s in says if s not in r['log']]
        bad += [f'{s!r} is in the log' for s in quiet if s in r['log']]
        return bad
    return go


ZERO4 = [0] * 4
FIVE, NINE = [-3, 1, 0, 2, 5], [1, 2, 3, 0, -2, -4, 0, 12, -12]
READ_TRY = do(1, (READ, 0)) + do(4.3, (TRY, 0))        # the first reading waits its two seconds out, for old values may stand there
TRIED = do(1, (TRY, 0))                                # over at about 4.7
BEGIN5 = 'begin ' + ' '.join(map(str, START5))
UP = [1, 2, 3, 4, 5]
STEP, HOME = (1, 5), (1, 4)
STEP9, HOME9 = (1, 3), (1, 2)
NEVER = dict(sent=0, moves=[], file=False)


def twice(name, exe):
    """the first values are written down once: a second start with other values in the car must not touch them, and the
    way back leads to the first ones"""
    a = run(name, exe, OPEN + TRIED + do(6, *wish(FIVE), (SET, 0)) + do(8.5, (KEEP, 1)) + ' --exit-after 9', ())
    b = run(name, exe, OPEN + do(1, *wish([1, 1, 1, 1, 1]), (SET, 0)) + do(6, (BACK, 0)) + do(8.5, (USE, 1)) + ' --exit-after 11', ('played',))
    bad = a['bad'] + b['bad']
    for r, what in ((a, 'first'), (b, 'second')):
        if not r['file'] or BEGIN5 not in r['file'].splitlines() or 'own1 -3 1 0 2 5' not in r['file'].splitlines() or 'moved 1' not in r['file'].splitlines():
            bad.append(f'the file after the {what} run: {r["file"]!r}')
    if b['states'][0].get('begin') != START5 + ZERO4 or b['states'][0].get('own') != [[], FIVE, []] or b['states'][0].get('moved') != 1:
        bad.append(f'the second start does not know the file: {b["states"][0]}')
    if (b['car'] or [])[:5] != FIVE: bad.append(f'the car ends with {b["car"]}')
    if HOME not in b['moves'][:-1]: bad.append(f'the way back is not seen: {b["moves"]}')
    return bad


SCENES = {
    # it starts, and nothing happens: no message, no look at the Player, no file
    'untouched': scene(' --exit-after 4', **NEVER, end=0, busy=0, ready=1, bands=0, first=0, build=0, quiet=('OpenProcess', '[send]', '[player]')),
    'read': scene(do(1, (READ, 0)) + ' --exit-after 4', sent=2, moves=[], file=['bands 5', 'moved 0'], end=1, bands=5, preset=0, first=0, build=1, level=START5 + ZERO4,
                  says=('[player] type 2, preset 0, on 1, levels 4 6 -2 -2 -3', 'header in memory: 0')),
    'older-bank': scene(do(1, (READ, 0)) + ' --exit-after 4', 'older', 'header', sent=2, end=1, bands=5, says=('header in memory: 1',)),
    'a9': scene(TRIED + ' --exit-after 6.5 --cpu a9', end=1, moved=1),
    'try': scene(READ_TRY + ' --exit-after 9.5', moves=[STEP, HOME], car=START5, file=[BEGIN5, 'moved 1', 'bands 5'], end=1, job=1, first=1, moved=1, begin=START5 + ZERO4),
    'five': scene(TRIED + do(5.2, (KEEP, 0)) + do(6, *wish(FIVE), (SET, 0)) + do(8.3, (KEEP, 2)) + ' --exit-after 9', moves=[STEP, HOME, (1, -3), (2, 1), (3, 0), (4, 2), (5, 5)], car=FIVE + JUNK,
                  file=[BEGIN5, 'own0 4 6 -2 -2 -3', 'own2 -3 1 0 2 5', 'bands 5'], own=[START5, [], FIVE], end=1, job=2, begin=START5 + ZERO4, level=FIVE + [0] * 4),
    'nine': scene(TRIED + do(6, *wish(NINE), (SET, 0)) + ' --exit-after 8.5', 'nine', moves=[STEP9, HOME9, (1, 1), (2, 2), (3, 3), (5, -2), (6, -4)], car=NINE,
                  file=['begin 2 0 -1 0 3 0 0 12 -12', 'bands 9'], end=1, bands=9, level=NINE),
    # no set before the step was tried, no command while one runs, no wish for a band the car does not have
    'too-early': scene(do(1, *wish(FIVE), (SET, 0)) + do(1.5, (READ, 0)) + do(4.5, (SET, 0), (BACK, 0), (USE, 0)) + ' --exit-after 5.5', sent=2, moves=[], end=1, moved=0),
    'while-busy': scene(do(1, (READ, 0), (READ, 0), (TRY, 0)) + ' --exit-after 4.5', sent=2, moves=[], end=1),
    'no-such-band': scene(TRIED + do(6, *wish(START5[:4] + [-4, 7]), (WISH, -1), (WISH, 64 * 3 + 40), (SET, 0)) + ' --exit-after 8', moves=[STEP, HOME, (5, -4)], end=1),
    # another program than the one we know: not one message
    **{f'other-{x}': scene(TRIED + do(2, (READ, 0)) + ' --exit-after 3', f'other-{x}', **NEVER, end=3, build=0) for x in ('stamp', 'record', 'code', 'start', 'header')},
    'short': scene(do(1, (READ, 0)) + ' --exit-after 3', 'short', **NEVER, end=3),
    'no-player': scene(TRIED + do(2, (READ, 0)) + ' --exit-after 3', 'no-player', **NEVER, end=2, says=('Player.exe is not running',)),
    'locked': scene(TRIED + do(2, (READ, 0)) + ' --exit-after 3', 'locked', **NEVER, end=2, says=('cannot be opened: error 5',)),
    'refuses': scene(TRIED + do(2, (READ, 0)) + ' --exit-after 3', 'refuses', **NEVER, end=8, says=('[send] not taken: 1',)),
    'no-dll': scene(do(1, (READ, 0)) + ' --without ndevicelib.dll --exit-after 3', **NEVER, end=8),
    'no-send': scene(do(1, (READ, 0)) + ' --exit-after 3', 'no-send', **NEVER, end=8, says=('SendCmd 0',)),
    # the values never come, or they are none
    'silent': scene(do(1, (READ, 0)) + ' --exit-after 5', 'silent', sent=2, moves=[], file=False, end=4, says=('no answer has come yet',)),
    'no-values': scene(do(1, (READ, 0)) + ' --exit-after 5', 'no-values', sent=2, file=False, end=4),
    'wild': scene(do(1, (READ, 0)) + ' --exit-after 5', 'wild', sent=2, file=False, end=4, says=('a pointer to nowhere',)),
    'other-object': scene(do(1, (READ, 0)) + ' --exit-after 5', 'other-object', sent=2, file=False, end=4),
    'type': scene(TRIED + ' --exit-after 5', 'type', moves=[], end=5),
    # what the first owner did on 28 Dec 2026: one sound after the other, then the old one, with the car off Custom since the try
    'again': scene(TRIED + do(6, *wish(FIVE), (SET, 0)) + do(9, *wish(UP), (SET, 0)) + do(12, (BACK, 0)) + ' --exit-after 15', car=START5, end=1, job=2, moved=1, preset=255,
                   level=START5 + ZERO4, file=[BEGIN5, 'moved 1']),
    'stays': scene(TRIED + do(6, *wish(FIVE), (SET, 0)) + do(9, (BACK, 0)) + ' --exit-after 12', 'stays', car=START5, end=1, job=2, moved=1, preset=0),
    # Flat, with the word "on" at 0: the values look like those of a Player that was never answered, and are values all the same
    'flat-off': scene(TRIED + do(6, *wish([0] * 5), (SET, 0)) + do(9, *wish(FIVE), (SET, 0)) + ' --exit-after 12', 'off', car=FIVE + JUNK, end=1, job=2, moved=1, preset=255),
    # the boost: first it only reads, then medium, then high, then off. The file has the values without it from the first step on
    'boost': scene(TRIED + do(6, (TONE, 0)) + do(11, (BOOST, 2)) + ' --exit-after 17', moves=[STEP, HOME], file=['tone 2 2 -1', BEGIN5], end=1, job=4, boost=2, toned=1, toneread=1, deaf=0,
                   tone=[6, 5], plain=[2, -1], car=START5, says=('sim: bass and subwoofer [6, 5]', 'bass 6, sub 5')),
    'boost-off': scene(TRIED + do(6, (BOOST, 3)) + do(12, (BOOST, 0)) + ' --exit-after 18', file=['tone 0 2 -1'], end=1, job=4, boost=0, tone=[2, -1], says=('sim: bass and subwoofer [8, 8]',)),
    'boost-back': scene(TRIED + do(6, *wish(FIVE), (SET, 0)) + do(9, (BOOST, 1)) + do(15, (BACK, 0)) + ' --exit-after 24', file=['tone 0 2 -1', BEGIN5], end=1, job=2, boost=0, tone=[2, -1], car=START5),
    'boost-no-sub': scene(TRIED + do(6, (BOOST, 2)) + ' --exit-after 19', 'no-sub', file=['tone 2 2 -1'], end=1, job=4, boost=2, deaf=2, tone=[6, -1]),
    'boost-too-early': scene(do(1, (READ, 0)) + do(4.5, (BOOST, 2)) + ' --exit-after 6', sent=2, moves=[], end=1, boost=0, toned=0),
    'preset': scene(TRIED + ' --exit-after 5', 'preset', moves=[], end=6, first=0, moved=0),
    # a try that fails, then the way back. deaf: the car takes the step and does nothing. breaks: the step works and then
    # the unit refuses the whole way home, so the car stands one step off until the person taps
    'deaf': scene(TRIED + do(10, (BACK, 0)) + ' --exit-after 16', 'deaf', car=START5, file=[BEGIN5, 'moved 0'], end=1, job=2, first=1, moved=0),
    'breaks': scene(TRIED + do(6, (BACK, 0)) + ' --exit-after 10', 'breaks', moves=[STEP, HOME], car=START5, file=[BEGIN5, 'moved 0'], end=1, job=2, first=1, moved=0,
                    says=('job 1 ended: 8',)),
    # the unit closes the app in the middle: the bands go back first
    'closed-in-try': scene(TRIED, 'close-at-move-1', moves=[STEP, HOME], car=START5, file=[BEGIN5], says=('[host] closed', 'nothing is left to do')),
    'closed-in-nine': scene(TRIED + do(9, *wish([-v if v else 1 for v in START9]), (SET, 0)), 'nine', 'slow', 'close-at-move-11', car=START9,
                            says=('[host] closed', 'nothing is left to do')),
    'twice': twice,
    'hidden': scene(TRIED + ' --state 2,2 --state 4,3 --exit-after 6.5', moves=[STEP, HOME], car=START5, end=1, moved=1),
}


def main():
    global SIM
    only = sys.argv[1:]
    SIM = Path(os.environ.get('SLINT') or HERE.parent / 'sensus-slint').expanduser().resolve() / 'sim/ihu-tile-sim.py'
    if not SIM.is_file(): sys.exit(f'the simulator is missing: {SIM}. SLINT=/path/to/a/clone/of/AYastrebov/sensus-slint')
    if [n for n in only if n not in SCENES]: sys.exit(f'the scenes are: {" ".join(SCENES)}')
    exe = HERE / 'build/unit/sound.exe'
    if not exe.exists(): sys.exit(f'there is no {exe}: make unit')
    for d in ('app', *(only or [d.name for d in OUT.glob('*')])): shutil.rmtree(OUT / d, ignore_errors=True)
    app = OUT / 'app'
    app.mkdir(parents=True)
    shutil.copy(exe, app); shutil.copytree(HERE / 'qml', app / 'qml'); shutil.copy(HERE / 'assets/tile_icon.png', app / 'tile.png')
    jobs = [n for n in SCENES if not only or n in only]

    def one(name):
        (OUT / name).mkdir(parents=True, exist_ok=True)
        try: return SCENES[name](name, app / exe.name)
        except Exception as e: return [f'the scene itself failed: {type(e).__name__}: {e}']
    with ThreadPoolExecutor(int(os.environ.get('SIM_JOBS', 6))) as pool: ended = dict(zip(jobs, pool.map(one, jobs)))
    for name, bad in ended.items():
        print('FAIL' if bad else 'PASS', name, *('\n        ' + b for b in bad), sep='  ')
    failed = sum(map(bool, ended.values()))
    print(f'{len(ended) - failed} of {len(ended)} passed; logs in build/sim/<scene>/log.txt')
    sys.exit(int(bool(failed)))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--as-sim']:
        path, how = sys.argv[2:4]
        sys.argv[:] = [path, *sys.argv[4:]]
        as_sim(path, how.split())
    else: main()
