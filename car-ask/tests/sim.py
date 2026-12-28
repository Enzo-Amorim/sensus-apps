#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Runs build/unit/askthecar.exe, the real ARM program, in the simulator of AYastrebov's sensus-slint, scene by scene.

  python3 tests/sim.py                 all scenes; the exit code is 1 if one fails
  python3 tests/sim.py good silent     only these
  SLINT=/path/to/sensus-slint          where the simulator is. It is GPL: used where it lies, never copied.

The car is a make-believe one on this PC: Car, below. It writes down every byte that comes and fails the scene if one of
them is anything but the three messages and the two datagrams this app may send, or if the program leaves without a
goodbye. The simulator has no firewall rule for one address, no datagrams, no shutdown() and waits in whole seconds:
this file adds those four (--as-sim).

A pass here says nothing about a car: not that the module is there, that it answers, or that it passes a question on."""
import importlib.util
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / 'build/sim'
ID, MODULE, PORT = 0xAB, '198.18.32.1', 13400
OPEN = '--state 0.3,3'
ASK = OPEN + ' --signal 1.5,command,1,0'
WHO, LINES = bytes.fromhex('ff00000100000000'), bytes.fromhex('02fd400100000000')
CHASSIS = b'YV1TESTCHASSIS001'


def as_sim(path, port, wall):
    """the simulator with the three things it lacks. wall: open, program, any or shut: what the unit's firewall wants"""
    sys.path.insert(0, os.path.dirname(path))
    spec = importlib.util.spec_from_file_location('tilesim', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    T = m.TileSim
    rules = set()

    def add(self, engine, f, *_):
        flags, n, conds, action = (self.r32(f + i) for i in (24, 80, 84, 88))
        c = [self.rd(conds + 28 * i, 28) for i in range(n)]
        what = [(struct.unpack_from('<I', x, 20)[0], struct.unpack_from('<I', x, 24)[0]) for x in c]
        narrow = what[:3] in ([(1, 6), (2, PORT), (3, 0xC6122001)], [(1, 17), (2, PORT), (3, 0xC6122001)]) and n in (3, 4) and flags == 8 and action == 0x1002
        if not narrow or (n == 4 and what[3][0] != 12): self.problem(f'the permit is wider than one address and one port: {what}')
        rules.add((what[0][1], 'program' if n == 4 else 'any'))
        print(f'sim: a permit for {"this program" if n == 4 else "any program"}')
        return 0

    def end(self, *_): rules.clear(); print('sim: the permit is taken back'); return 0

    def gram(self, s): return self.socks[s].getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) == socket.SOCK_DGRAM

    def barred(proto): return wall != 'open' and (proto, wall) not in rules

    def make(self, family, kind, *_):
        s = socket.socket(type=socket.SOCK_DGRAM if kind == 2 else socket.SOCK_STREAM); s.setblocking(False); self.parts = 0
        self.socks[s.fileno()] = s
        return s.fileno()

    send_stream = T.n_send

    def send(self, s, p, n, *_):
        if gram(self, s) and barred(17): return self.fail(10013)
        return send_stream(self, s, p, n)

    def connect(self, s, a, n, *_):
        to = (socket.inet_ntoa(self.rd(a + 4, 4)), struct.unpack('>H', self.rd(a + 2, 2))[0])
        if to != (MODULE, PORT): self.problem(f'a connection to {to}')
        if gram(self, s): self.socks[s].connect(('127.0.0.1', port)); return 0
        if barred(6): return self.fail(10013)
        self.socks[s].connect_ex(('127.0.0.1', port))
        return self.fail(10035)

    def wait(self, _, r, w, x, t, *_a):
        sets = [[self.r32(p + 4 + 4 * i) for i in range(self.r32(p))] if p else [] for p in (r, w, x)]
        got = self.away(lambda: m.select.select(*sets, self.r32(t) + self.r32(t + 4) / 1e6))
        for p, g in zip((r, w, x), got):
            if p: self.wr(p, struct.pack(f'<{len(g) + 1}I', len(g), *g))
        return sum(map(len, got))

    def shutdown(self, s, how, *_):
        try: self.socks[s].shutdown(how)
        except OSError: return self.fail(10057)
        return 0
    T.n_socket, T.n_send = make, send
    T.n_FwpmFilterAdd0, T.n_FwpmEngineClose0, T.n_connect, T.n_select, T.n_shutdown = add, end, connect, wait, shutdown
    m.main()


class Car(threading.Thread):
    """the module and the engine's computer behind it; `how` changes what it does"""
    VALUES = {0xF40D: b'\0', 0xF40C: b'\x0c\x80', 0xF405: b'\x5a', 0xF40B: b'\x64', 0xF45B: b'\x80', 0xF442: b'\x38\x40'}

    def __init__(self, how, gate='free'):
        super().__init__(daemon=True)
        self.how, self.gate, self.bad, self.asked, self.goodbyes, self.visits, self.looks = how, gate, [], [], 0, 0, 0
        for _ in range(20):                                  # one port for both, as in a car
            self.door = socket.create_server(('127.0.0.1', 0))
            self.port = self.door.getsockname()[1]
            self.grams = socket.socket(type=socket.SOCK_DGRAM)
            try: self.grams.bind(('127.0.0.1', self.port)); break
            except OSError: self.door.close(); self.grams.close()
        if how == 'shut': self.door.close()
        threading.Thread(target=self.gateway, daemon=True).start()

    def gateway(self):
        while True:
            try: p, back = self.grams.recvfrom(4096)
            except OSError: return
            if p not in (WHO, LINES): self.bad.append(f'it may not send this datagram: {p.hex()}'); continue
            self.looks += p == WHO
            gate = self.gate
            if gate == 'busy-free': gate = 'busy' if self.looks < 4 else 'free'
            if gate == 'free-busy': gate = 'busy' if self.visits else 'free'
            if gate == 'silent': continue
            def say(kind, body): self.grams.sendto(b'\x02\xfd' + struct.pack('>HI', kind, len(body)) + body, back)
            busy = gate == 'busy'
            if gate == 'garbled':
                for junk in (b'', b'\x02\xfd\x00\x04', bytes(600), b'\x02\xfd\x00\x04\0\0\0\x21' + bytes(20) + b'\x12', b'\x55' * 41):
                    self.grams.sendto(junk, back)
            elif p == WHO: say(4, CHASSIS + b'\x10\x01' + b'\xe1' * 6 + b'\x91' * 6 + (b'\x12' if busy else b'\0') + b'\0')
            else: say(0x4002, bytes([0, 1, int(busy)]))

    def run(self):
        while self.how != 'shut':
            try: s, _ = self.door.accept()
            except OSError: return
            self.visits += 1
            try: self.hang_up(s) if self.how in ('closes', 'resets') else self.visit(s)
            except OSError as e: self.bad.append(f'the line broke: {e}')
            finally: s.close()

    def hang_up(self, s):
        """takes the first message and ends the line, cleanly or with a reset"""
        s.settimeout(30)
        s.recv(4096)
        time.sleep(0.1)
        if self.how == 'resets':
            s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
            self.goodbyes += 1                               # nothing of its goodbye can be seen after a reset
            return
        s.shutdown(socket.SHUT_WR)
        while s.recv(4096): pass
        self.goodbyes += 1

    def visit(self, s):
        have = b''
        s.settimeout(30)
        while True:
            got = s.recv(4096)
            if not got: self.goodbyes += 1; return
            have += got
            while len(have) >= 8 and len(have) >= 8 + struct.unpack('>I', have[4:8])[0]:
                n = struct.unpack('>I', have[4:8])[0]
                self.message(s, have[:4], have[8:8 + n])
                have = have[8 + n:]

    def message(self, s, head, p):
        def say(kind, body): s.sendall(b'\x02\xfd' + struct.pack('>HI', kind, len(body)) + body)
        if head == b'\x02\xfd\x00\x05' and p == b'\x0e\x80\0\0\0\0\0':
            if self.how == 'mute': return
            say(6, b'\x0e\x80\x10\x01' + (b'\0' if self.how == 'stranger' else b'\x10') + bytes(4))
        elif head == b'\x02\xfd\x80\x01' and len(p) == 7 and p[:5] == b'\x0e\x80\x16\x30\x22' and struct.unpack('>H', p[5:])[0] in self.VALUES:
            did = struct.unpack('>H', p[5:])[0]
            self.asked.append(did)
            if self.how == 'no-way': return say(0x8003, b'\x16\x30\x0e\x80\x03')
            say(0x8002, b'\x16\x30\x0e\x80\0')
            if self.how == 'refuses': return say(0x8001, b'\x16\x30\x0e\x80\x7f\x22\x31')
            if self.how == 'silent': return
            time.sleep(0.02)
            value = b'\x2a' if self.how == 'drives' and did == 0xF40D else self.VALUES[did]
            say(0x8001, b'\x16\x30\x0e\x80\x62' + p[5:] + value)
        else: self.bad.append(f'it may not send this: {(head + p).hex()}')


def run(name, exe, args, how='good', wall='program', most=110, gate='free'):
    root = OUT / name / 'root'
    (root / f'HDD3/Qt/0x{ID:08X}/data').mkdir(parents=True, exist_ok=True)
    car = Car(how, gate)
    car.start()
    cmd = [sys.executable, str(Path(__file__).resolve()), '--as-sim', str(SIM), str(car.port), wall, str(exe), '--id', hex(ID), '--root', str(root), *args.split()]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=most)
        log = p.stdout + p.stderr + f'exit code {p.returncode}\n'
    except subprocess.TimeoutExpired as e:
        log = (e.stdout or b'').decode(errors='replace') + (e.stderr or b'').decode(errors='replace') + f'the simulator did not end in {most} s\n'
    time.sleep(0.3)
    (OUT / name / 'log.txt').write_text(log)
    states = [json.loads(ln.split(' stateJson ', 1)[1]) for ln in log.splitlines() if ln.startswith('sim: main.qml gets stateJson ')]
    lines = [ln for ln in log.splitlines() if not ln.startswith('sim: main.qml gets')]
    car.grams.close()
    if CHASSIS.decode() in log or 'e1e1e1' in log.lower(): car.bad.append('the chassis number or an id is in the log')
    bad = car.bad + [ln[:200] for ln in lines if re.search('PROBLEM|ERROR|Traceback', ln)]
    if 'exit code 0\n' not in log: bad.append('it did not end well: ' + lines[-1][:160])
    if car.goodbyes != car.visits: bad.append(f'{car.visits} visits and {car.goodbyes} goodbyes')
    if log.count('sim: a permit for') > log.count('sim: the permit is taken back'): bad.append('a permit was not taken back')
    if not states: bad.append('main.qml was told nothing'); states = [{}]
    return car, states, log, bad


def scene(args, how='good', wall='program', visits=1, gate='free', logged=(), waits=None, **want):
    """want: what the last state must be; `asked`: how many questions the car got, at least one number or a (least, most)"""
    def go(name, exe):
        asked = want.get('questions')
        car, states, log, bad = run(name, exe, args, how, wall, gate=gate)
        bad += [f'no {s!r} in the log' for s in logged if s not in log]
        seen = sorted({s.get('wait', 0) for s in states} - {0})
        if waits is not None and seen != waits: bad.append(f'the screen was told it waits: {seen}, not {waits}')
        last = states[-1]
        for k, v in want.items():
            if k != 'questions' and last.get(k) != v: bad.append(f'{k} is {last.get(k)}, not {v}')
        if last.get('busy'): bad.append('still busy at the end')
        if asked and not asked[0] <= len(car.asked) <= asked[1]: bad.append(f'{len(car.asked)} questions, not {asked}')
        if car.visits != visits: bad.append(f'{car.visits} visits, not {visits}')
        return bad
    return go


def good(name, exe):
    car, states, log, bad = run(name, exe, ASK + ' --exit-after 13')
    last = states[-1]
    got = [(r['n'], r['has'], r['t']) for r in last.get('rows', [])]
    want = [('Speed', 1, 0), ('Engine speed', 1, 8000), ('Coolant', 1, 500), ('Manifold pressure', 1, 1000), ('Hybrid battery', 1, 501), ('12 V supply', 1, 144)]
    if got != want: bad.append(f'the values: {got}')
    if (last.get('end'), last.get('step'), last.get('way')) != (1, 6, 1): bad.append(f'the end: {last}')
    if '[ask] gateway before: free (0x00), lines open 0 of 1' not in log: bad.append('the gateway was not asked')
    if not 10 <= last.get('answers', 0) <= 125: bad.append(f'answers in five seconds: {last.get("answers")}')
    if car.asked[:6] != [0xF40D, 0xF40C, 0xF405, 0xF40B, 0xF45B, 0xF442]: bad.append(f'the order: {car.asked[:6]}')
    if states[0].get('asked') or states[0].get('busy'): bad.append('something was asked before the tap')
    return bad


def closed_waiting(name, exe):
    """the unit closes the app while it waits for a busy line: it ends at once and never connects"""
    car, _, log, bad = run(name, exe, ASK + ' --close-at 7', gate='busy')
    if car.visits or car.looks < 2: bad.append(f'{car.visits} visits, {car.looks} looks')
    return bad + [f'no {s!r} in the log' for s in ('[host] closed', '[ask] how it ended: 10') if s not in log]


def closed_early(name, exe):
    """the unit closes the app in the middle of the last part: the goodbye is still said, and the permit goes"""
    car, _, log, bad = run(name, exe, ASK + ' --close-at 4')
    if len(car.asked) < 7: bad.append(f'it was not in the last part: {len(car.asked)} questions')
    return bad + [f'no {s!r} in the log' for s in ('[host] closed', '[ask] how it ended: 10') if s not in log]


SCENES = {
    'untouched': scene(OPEN + ' --exit-after 4', visits=0, asked=0, busy=0),
    'good': good, 'a9': scene(ASK + ' --exit-after 13 --cpu a9', end=1),
    'own-rule': scene(ASK + ' --exit-after 13', wall='open', end=1, way=0), 'any-program': scene(ASK + ' --exit-after 13', wall='any', end=1, way=2),
    'firewall': scene(ASK + ' --exit-after 6', wall='nothing', visits=0, end=2, code=10013),
    'shut': scene(ASK + ' --exit-after 6', how='shut', visits=0, end=2, code=10061),
    'mute': scene(ASK + ' --exit-after 7', how='mute', end=3, step=2, questions=None), 'stranger': scene(ASK + ' --exit-after 6', how='stranger', end=4, code=0),
    'no-way': scene(ASK + ' --exit-after 6', how='no-way', end=5, code=3, questions=(1, 1)), 'refuses': scene(ASK + ' --exit-after 6', how='refuses', end=6, code=0x31),
    'silent': scene(ASK + ' --exit-after 7', how='silent', end=3, step=3, questions=(1, 1)), 'drives': scene(ASK + ' --exit-after 6', how='drives', end=9, questions=(1, 1)),
    'two-taps': scene(ASK + ' --signal 2,command,1,0 --signal 11,command,1,0 --exit-after 22', visits=2, end=1),
    'closed-early': closed_early, 'closed-waiting': closed_waiting,
    'gate-busy': scene(ASK + ' --exit-after 15', gate='busy', visits=0, end=11, waits=[1], logged=('gateway before: busy (0x12), lines open 1 of 1',)),
    'gate-busy-free': scene(ASK + ' --exit-after 21', gate='busy-free', end=1, waits=[1], logged=('gateway while waiting: free (0x00)', 'waited for the line')),
    'gate-silent': scene(ASK + ' --exit-after 17', gate='silent', end=1, logged=('gateway before: no answer',)),
    'gate-garbled': scene(ASK + ' --exit-after 17', gate='garbled', end=1, logged=('gateway before: no answer',)),
    'closes': scene(ASK + ' --exit-after 16', how='closes', visits=2, end=12, step=2, waits=[2],
                    logged=('closed before an answer, after ms: ', ', closed by the other side', 'gateway right after it was closed: free', 'gateway 10 s later: free')),
    'resets': scene(ASK + ' --exit-after 16', how='resets', visits=2, end=12, logged=(', reset, error 10054',)),
    'closes-busy': scene(ASK + ' --exit-after 16', how='closes', gate='free-busy', visits=2, end=11, logged=('gateway 10 s later: busy (0x12)',)),
    'closes-silent': scene(ASK + ' --exit-after 28', how='closes', gate='silent', visits=2, end=7, step=2, logged=('gateway 10 s later: no answer',)),
    'hidden': scene(ASK + ' --state 3,2 --state 5,3 --exit-after 13', end=1),
}


def main():
    global SIM
    only = sys.argv[1:]
    SIM = Path(os.environ.get('SLINT') or HERE.parent / 'sensus-slint').expanduser().resolve() / 'sim/ihu-tile-sim.py'
    if not SIM.is_file(): sys.exit(f'the simulator is missing: {SIM}. SLINT=/path/to/a/clone/of/AYastrebov/sensus-slint')
    if [n for n in only if n not in SCENES]: sys.exit(f'the scenes are: {" ".join(SCENES)}')
    exe = HERE / 'build/unit/askthecar.exe'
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
    with ThreadPoolExecutor(int(os.environ.get('SIM_JOBS', 3))) as pool: ended = dict(zip(jobs, pool.map(one, jobs)))
    for name, bad in ended.items():
        print('FAIL' if bad else 'PASS', name, *('\n        ' + b for b in bad), sep='  ')
    failed = sum(map(bool, ended.values()))
    print(f'{len(ended) - failed} of {len(ended)} passed; logs in build/sim/<scene>/log.txt')
    sys.exit(int(bool(failed)))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--as-sim']:
        path, port, wall = sys.argv[2:5]
        sys.argv[:] = [path, *sys.argv[5:]]
        as_sim(path, int(port), wall)
    else: main()
