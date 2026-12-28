#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Runs build/unit/nearby.exe, the real ARM program, in the simulator of AYastrebov's sensus-slint, scene by scene.

  python3 tests/sim.py                 all scenes; the exit code is 1 if one fails
  python3 tests/sim.py a9 answer       only these
  python3 tests/sim.py --slint /path/to/sensus-slint ...
  SLINT=/path/to/sensus-slint          where the simulator is, if no --slint says so; without both: ../sensus-slint
                                       beside this project. It is GPL: used where it lies, never copied.

Each scene has a folder in build/sim with its log.txt and the files of its make-believe unit. Needs xvfb-run or a
display, the Python packages unicorn and glfw, and for the scenes with an answer make and openssl.

The simulator does not load QML: `--signal` plays what main.qml would ask for, and what the program tells main.qml is
printed. This PC has no Wikipedia either. The scenes `answer...`, `net-wide`, `net-names`, `net-half` and `wrong-date`
play one on this PC, with a certificate from a root made up for the run, and use the same program linked with that root
instead of the real ones (build/unit/test/nearby.exe, see Makefile.unit). Only `online-gps-unit` asks the real
Wikipedia, and passes without it: its line and the last line say whether a real answer came.

The simulator prints nothing when a firewall session is opened or closed. Every run is started with its `--trace`,
which names each call of the program to the unit; of those lines log.txt keeps FwpmEngineOpen0 and FwpmEngineClose0,
and every scene fails if a session stays open (see sessions()). All the calls are in trace.txt.

A pass here says nothing about a car: not that a unit starts the program, gives it a position, or lets it out."""
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / 'build/sim'
ID = 0xA7
LIFE = '--state 0.3,3 --signal 1,wantsFullScreen --state 2,3 --state 3,2 --state 4,3 --exit-after 6'
HOME = '--gps=-22.8959,-43.1240'                          # Niterói
ONLINE = '--signal 1,command,1,1'                         # NB_CMD_ONLINE
BEFORE = 'the run before'.encode('utf-16-le')
CONF = (HERE / 'app.conf').read_text(encoding='utf-8') if (HERE / 'app.conf').exists() else ''
NAME = (re.findall(r'^ApplicationName *= *([^;\n]*[^; \n])', CONF, re.M) or ['Nearby'])[0]      # as Makefile.unit reads it: the name on the closed tile
AGAIN = []                                                # scenes of which a run was repeated
REAL = []                                                 # scenes in which the real Wikipedia answered
SIM = None                                                # the simulator's start, once slint() has found it

if sys.argv[1:2] == ['--as-sim']:
    # This file as the simulator's start: the PC's name lookup and connections go to the play Wikipedia of the scene.
    # The simulator still sees the program ask the unit, open the firewall and connect to port 443.
    import runpy
    port, sim, direct = int(sys.argv[2]), sys.argv[3], socket.socket.connect_ex
    socket.gethostbyname_ex = lambda host: (host, [], ['127.0.0.1'])
    socket.socket.connect_ex = lambda self, where: direct(self, ('127.0.0.1', port))
    sys.argv[:] = [sim, *sys.argv[4:]]
    runpy.run_path(sim, run_name='__main__')
    sys.exit(0)


def slint(argv):
    """the clone of AYastrebov/sensus-slint: --slint PATH, else SLINT of the environment, else ../sensus-slint beside
    the project -> the simulator's start in it; argv loses the option"""
    said = 'the folder beside this project: neither --slint nor SLINT names another'
    where = HERE.parent / 'sensus-slint'
    if os.environ.get('SLINT'): said, where = 'what SLINT of the environment names', Path(os.environ['SLINT'])
    for i, a in enumerate(argv):
        if a == '--slint' or a.startswith('--slint='):
            value = argv[i + 1:i + 2] if a == '--slint' else [a.split('=', 1)[1]]
            if not value or not value[0]: sys.exit('--slint needs the path of a clone of AYastrebov/sensus-slint')
            said, where = 'what --slint names', Path(value[0])
            del argv[i:i + (2 if a == '--slint' else 1)]
            break
    sim = where.expanduser().resolve() / 'sim/ihu-tile-sim.py'
    if not sim.is_file():
        sys.exit(f'The simulator is missing: there is no {sim}.\n'
                 f'It was looked for in {where}, {said}' + ('' if where.is_dir() else '; there is no such folder') + '.\n'
                 'It is part of https://github.com/AYastrebov/sensus-slint: clone that, and give the clone as\n'
                 '  python3 tests/sim.py --slint /path/to/sensus-slint     or     SLINT=/path/to/sensus-slint python3 tests/sim.py')
    return sim


def stage(name, exe):
    """the program with what lies beside it in the package -> its path"""
    app = OUT / name
    app.mkdir(parents=True)
    shutil.copy(exe, app / 'nearby.exe')
    shutil.copytree(HERE / 'qml', app / 'qml')
    shutil.copy(HERE / 'assets/tile_icon.png', app / 'tile.png')     # the picture of the closed tile, as the program names it
    return app / 'nearby.exe'


TRACE = re.compile(r'sim: (\S+)\(([0-9a-f]+(?:, [0-9a-f]+)*)?\) = (\S+)$')     # a line of --trace: a call of the program to the unit


def run(scene, args, exe, port=None, part='', most=150):
    """one start of the program on the unit of this scene -> its log, with the firewall sessions of --trace and none of its other lines"""
    root = OUT / scene / 'root'
    for d in ('UH1', 'HDD3/homebrew/logs/NearbyWiki', f'HDD3/Qt/0x{ID:08X}/data'): (root / d).mkdir(parents=True, exist_ok=True)
    sim = [sys.executable, str(Path(__file__).resolve()), '--as-sim', str(port), str(SIM)] if port else [sys.executable, str(SIM)]
    show = ['xvfb-run', '-a', '-s', '-screen 0 1024x1200x24'] if shutil.which('xvfb-run') else []
    for again in (False, True):
        try:
            p = subprocess.run([*show, *sim, str(exe), '--id', hex(ID), '--root', str(root), '--trace', *args.split()], capture_output=True, text=True, timeout=most)
            all_of_it = p.stdout + p.stderr + f'exit code {p.returncode}\n'
        except subprocess.TimeoutExpired as e:
            all_of_it = (e.stdout or b'').decode(errors='replace') + (e.stderr or b'').decode(errors='replace') + f'the simulator did not end in {most} s\n'
        with (OUT / scene / 'trace.txt').open('a') as f: f.write(f'---- {part or "run"}\n{all_of_it}')
        calls = [(ln, TRACE.match(ln)) for ln in all_of_it.splitlines()]
        log = ''.join(ln + '\n' for ln, call in calls if not call or call[1] in ('FwpmEngineOpen0', 'FwpmEngineClose0'))
        if not any(call for _, call in calls): log += 'the simulator traced no call: the firewall sessions cannot be seen\n'
        # sensus-slint's sim/README.md: a rare access violation in a second thread can be the emulator's own fault; run again before looking for a mistake
        if again or not re.search('a second thread stopped|access violation', log): break
        AGAIN.append(scene)
        with (OUT / scene / 'log-first-try.txt').open('a') as f: f.write(f'---- {part or "run"}\n{log}')
        log = ''
    with (OUT / scene / 'log.txt').open('a') as f: f.write(f'---- {part}\n{log}' if part else log)
    return log


def texts(log, name): return [json.loads(ln.split(f' {name} ', 1)[1]) for ln in log.splitlines() if ln.startswith(f'sim: main.qml gets {name} ')]
def states(log): return texts(log, 'stateJson')
def answers(log): return [n for n in texts(log, 'nearbyJson') if n.get('data') is not None]


def sessions(log):
    """The firewall sessions of one run -> (what is wrong, how many were opened, how many are open at the end).

    A session is the program's permit to get out, or all programs': it must not outlive the request it was opened for.
      * No second one is opened while one is open: the first would be lost, and stay.
      * None is open when a request is done. "[net] done" is the GUI thread's line, at most half a second after the
        second thread has ended, so this is the request's end and the second after it.
      * One may be open when the run ends only if a request is out at that moment: the unit closed the app, or the
        run was cut as by a crash, and the session goes with the process."""
    bad, open_, opened, out = [], 0, 0, 0
    for ln in log.splitlines():
        call = TRACE.match(ln)
        if call and call[1] == 'FwpmEngineOpen0' and call[3] == '0':
            if open_: bad.append('a firewall session was opened while another was open, and so is lost')
            open_, opened = open_ + 1, opened + 1
        elif call and call[1] == 'FwpmEngineClose0':
            if not open_: bad.append('a firewall session was closed that was not open')
            elif call[3] != '0': bad.append(f'closing a firewall session failed: {call[3]}')
            else: open_ -= 1
        elif '[net] the unit is asked:' in ln: out = 1
        elif '[net] done:' in ln:
            out = 0
            if open_: bad.append(f'{open_} firewall session(s) still open when the request was done')
    if open_ and not out: bad.append(f'{open_} firewall session(s) still open at the end, and no request out')
    if 'the simulator traced no call' in log: bad.append('no trace: the firewall sessions were not seen')
    return list(dict.fromkeys(bad)), opened, open_


def faults(log, want=(), never=()):
    """what every run must keep to, and the texts this one must and must not have"""
    lines = [ln for ln in log.splitlines() if not ln.startswith('sim: main.qml gets nearbyJson ')]      # Wikipedia's text is no line of the program
    bad = [ln[:200] for ln in lines if re.search('PROBLEM|ERROR|NOT ', ln)]
    if 'exit code 0\n' not in log: bad.append(([ln for ln in lines if ln.startswith(('exit code', 'the simulator did'))] or ['no exit code'])[-1])
    if not re.search(r'^sim: \d+ frames, 0 problems$', log, re.M): bad.append("no '0 problems' at the end")
    return bad + sessions(log)[0] + [f'no {t!r} in the log' for t in want if t not in log] + [f'{t!r} in the log' for t in never if t in log]


def expect(bad, what, got, good):
    if not good: bad.append(f'{what}: {got}')


# ---- the scenes: each returns what is wrong, and may add a word for the table ----

def life(cpu):
    def scene(name, exe):
        log_folder = OUT / name / 'root/HDD3/homebrew/logs/NearbyWiki'
        log_folder.mkdir(parents=True)
        (log_folder / 'view.log').write_bytes(BEFORE)
        log = run(name, f'{LIFE} --cpu {cpu}', exe)
        bad = faults(log, ['place 8,320 748 x 576, free from 8,499, state 3', 'asking for full screen', 'state 4', 'first frame', '[host] hidden', f"tile text '{NAME}'"])
        s = states(log)
        expect(bad, 'stateJson', s[-1:], s and all(x['online'] is False and x['pos']['state'] == 'off' for x in s))
        expect(bad, 'the first nearbyJson', texts(log, 'nearbyJson')[:1], [n.get('data', 0) for n in texts(log, 'nearbyJson')] == [None])
        stick = OUT / name / 'root/UH1'
        expect(bad, 'the log on the USB stick', sorted(f.name for f in stick.iterdir()), (stick / 'NearbyWiki.log').exists())
        expect(bad, 'the log of the run before', 'lost', (stick / 'NearbyWiki-before.log').exists() and (stick / 'NearbyWiki-before.log').read_bytes() == BEFORE)
        return bad
    return scene


def no_hmi(name, exe):
    log = run(name, '--without iviextension.dll --exit-after 3', exe)
    bad = faults(log, ['IVIExtension.dll: error', 'state 4', 'first frame'])
    expect(bad, 'stateJson', states(log)[-1:], states(log) and states(log)[-1]['online'] is False)
    return bad


def online_no_gps(name, exe):
    log = run(name, f'{ONLINE} --exit-after 5', exe)
    bad = faults(log, ['sim: the position is wanted'], ['is asked for'])       # no position: Wikipedia is not asked
    s = states(log)
    expect(bad, 'the last stateJson', s[-1:], s and s[-1]['online'] is True and s[-1]['pos']['state'] == 'asked')
    return bad


def fix_of(bad, s):
    fix = [x['pos'] for x in s if x['pos']['state'] == 'fix']
    expect(bad, 'the position in stateJson', fix[-1:] or 'none', fix and all(abs(p['lat'] + 22.8959) < 2e-6 and abs(p['lon'] + 43.1240) < 2e-6 and p['at'] > 1.7e9 for p in fix))


def failing(net, word):
    def scene(name, exe):
        log = run(name, f'{HOME} --net {net} {ONLINE} --exit-after 12', exe)
        bad = faults(log, ['is asked for', 'is given back'])
        s = states(log)
        fix_of(bad, s)
        expect(bad, 'the last stateJson', s[-1:], s and s[-1]['error'] != '' and word in s[-1]['error'] and s[-1]['tries'] >= 1 and s[-1]['busy'] == '')
        expect(bad, 'nearbyJson with data', 'came', not answers(log))
        return bad
    return scene


def online_unit(name, exe):
    """The PC's own internet, and the only scene that may reach the real Wikipedia. With it Wikipedia answers; without
    it the lookup of its name fails, and the scene passes on the error alone: its line says which of the two it was."""
    log = run(name, f'{HOME} --net unit {ONLINE} --exit-after 30', exe)
    bad = faults(log, ['is asked for', 'is given back'])
    s = states(log)
    fix_of(bad, s)
    if answers(log):
        if not bad: REAL.append(name)
        return bad, f'A REAL ANSWER from the real Wikipedia: {len(json.dumps(answers(log)[-1]))} characters'
    expect(bad, 'neither an answer nor an error', s[-1:], s and s[-1]['error'] != '' and s[-1]['tries'] >= 1)
    return bad, f'NO ANSWER: this PC did not reach Wikipedia, and the app said {s[-1]["error"]!r}. Only that it says so was checked' if s else ''


def settings_kept(name, exe):
    first = run(name, '--signal 1,command,2,2 --signal 1.2,command,3,5000 --close-at 3', exe, part='first run')       # español and 5 km: neither is what a new app has
    bad = faults(first, ['[host] closed', 'sim: the unit closes the app'])
    s = states(first)
    expect(bad, 'a new app', s[:1], s and (s[0]['lang'], s[0]['radius'], s[0]['online']) == ('en', 10000, False))
    second = run(name, '--exit-after 3', exe, part='second run')
    bad += faults(second)
    s = states(second)
    expect(bad, 'the first stateJson of the second run', s[:1], s and (s[0]['lang'], s[0]['radius'], s[0]['online']) == ('es', 5000, False))
    return bad


def online_kept(name, exe):
    first = run(name, f'{HOME} --net offline {ONLINE} --close-at 4', exe, part='first run')
    bad = faults(first, ['sim: nobody waits for the position', '[host] closed'])
    second = run(name, f'{HOME} --net offline --exit-after 4', exe, part='second run')
    bad += faults(second, ['sim: the position is wanted'])
    s = states(second)
    expect(bad, 'the first stateJson of the second run', s[:1], s and s[0]['online'] is True)
    return bad


def ended_while_asking(name, exe):
    """a run that ends as in a crash right after it asked the unit for the position: the next start must not ask by itself"""
    data = OUT / name / f'root/HDD3/Qt/0x{ID:08X}/data'
    first = run(name, f'{HOME} --net offline {ONLINE} --exit-after 4', exe, part='first run')
    bad = faults(first, ['sim: the position is wanted'])
    expect(bad, 'the mark on the disk after the first run', sorted(f.name for f in data.iterdir()), (data / 'asking').exists())
    second = run(name, f'{HOME} --net offline --exit-after 4', exe, part='second run')
    bad += faults(second, ['offline until it is switched on again'], ['the position is wanted', 'is asked for'])
    s = states(second)
    expect(bad, 'stateJson of the second run', s[-1:], s and all(x['online'] is False for x in s))
    expect(bad, 'the mark on the disk after the second run', 'still there', not (data / 'asking').exists())
    third = run(name, f'{HOME} --net offline {ONLINE} --exit-after 4', exe, part='third run')
    bad += faults(third, ['sim: the position is wanted'])                 # the user may switch it on again
    return bad


def closing(name, exe):
    """The unit closes the app while a request is out: the position is stopped and the way out is given back. The
    second thread is deep in the download and cannot be told to end: its firewall session is the one that the program
    leaves open, to end with the process (glue_end says why it must not be closed from the first thread)."""
    log = run(name, f'{HOME} --net silent {ONLINE} --close-at 8', exe)
    bad = faults(log, ['[net] address 1 of 1: 0', '[host] closed', 'sim: nobody waits for the position', '[net] closed while a request was out', 'is given back'], ['[net] done:'])
    _, opened, left = sessions(log)
    expect(bad, 'firewall sessions (opened, open at the end)', (opened, left), (opened, left) == (1, 1))
    return bad, 'as it must be here, 1 firewall session is left to end with the process'


def hidden(name, exe):
    """off the screen the car is not asked where it is; back on it, it is asked again"""
    log = run(name, f'{HOME} --net offline --state 0.3,3 {ONLINE} --state 3,2 --state 5,3 --exit-after 8', exe)
    bad = faults(log, ['[host] hidden'])
    order = [ln for ln in log.splitlines() if ln in ('sim: the position is wanted', 'sim: nobody waits for the position')]
    expect(bad, 'asking for the position', order, order == ['sim: the position is wanted', 'sim: nobody waits for the position', 'sim: the position is wanted'])
    return bad


def mark_after_hiding(name, exe):
    """"online" is saved. The next run comes to the screen, leaves it before the mark's twenty seconds are over, and
    comes back: the unit is asked for the position a second time. If the program ends then, as in a crash, the mark
    must be on the disk, and the start after it must be offline."""
    data = OUT / name / f'root/HDD3/Qt/0x{ID:08X}/data'
    first = run(name, f'{ONLINE} --close-at 3', exe, part='online is saved')
    bad = faults(first, ['sim: the position is wanted', '[host] closed'])
    expect(bad, 'the mark on the disk after a run that was closed in good order', 'still there', not (data / 'asking').exists())
    second = run(name, '--state 0.3,3 --state 3,2 --state 5,3 --exit-after 7', exe, part='shown, hidden, shown, and ended as in a crash')
    bad += faults(second, ['[host] hidden'])
    order = [ln for ln in second.splitlines() if ln in ('sim: the position is wanted', 'sim: nobody waits for the position')]
    expect(bad, 'asking for the position', order, order == ['sim: the position is wanted', 'sim: nobody waits for the position', 'sim: the position is wanted'])
    expect(bad, 'the mark on the disk after the run that ended while the position was asked for the second time', sorted(f.name for f in data.iterdir()), (data / 'asking').exists())
    third = run(name, '--exit-after 4', exe, part='the start after it')
    bad += faults(third, ['offline until it is switched on again'], ['the position is wanted', 'is asked for'])
    s = states(third)
    expect(bad, 'stateJson of the start after it', s[-1:], s and all(x['online'] is False for x in s))
    expect(bad, 'the mark on the disk after the start that found it', 'still there', not (data / 'asking').exists())
    return bad


def mark_proven(name, exe):
    """The good path: online and on the screen for more than twenty seconds, with a position and a request that fails
    in peace. Then the mark is gone, even though the program ends as in a crash, and the next start is online by itself."""
    data = OUT / name / f'root/HDD3/Qt/0x{ID:08X}/data'
    first = run(name, f'{HOME} --net offline {ONLINE} --exit-after 26', exe, part='26 s on the screen, then ended as in a crash')
    bad = faults(first, ['sim: the position is wanted', 'is asked for', '[net] done:'], ['[host] hidden'])
    expect(bad, 'the mark on the disk after 26 s on the screen', 'still there', not (data / 'asking').exists())
    second = run(name, f'{HOME} --net offline --exit-after 4', exe, part='the start after it')
    bad += faults(second, ['sim: the position is wanted'], ['offline until it is switched on again'])
    s = states(second)
    expect(bad, 'stateJson of the start after it', s[:1], s and all(x['online'] is True for x in s))
    return bad


def at(log, text):
    """the seconds after the start at which the program's lines with this text were written"""
    return [float(ln.split()[0]) for ln in log.splitlines() if text in ln and re.match(r' *\d+\.\d+ \[', ln)]


def back_off(name, exe):
    """103 s without a connection: the logic waits 20 s after the first failure, then 40, then 80, so there are three
    requests where there were five. In the same run: the log goes to the USB stick a second after the start and then
    every thirty seconds, no longer every ten. The copy is on the first thread, so what counts is how often it is
    made; the simulator's trace has the calls, and FindFirstFileW is made once to look for a stick and once more to
    copy to it."""
    log = run(name, f'{HOME} --net offline {ONLINE} --exit-after 103', exe, most=260)
    bad = faults(log, ['is asked for', 'is given back'])
    asked, done, s = at(log, '[net] the unit is asked:'), at(log, '[net] done:'), states(log)
    expect(bad, 'requests in 103 s, at most 3', f'{len(asked)}, at {asked}', len(asked) <= 3)
    waits = [round(a - d, 1) for d, a in zip(done, asked[1:])]
    expect(bad, 'the waits after the first and the second failure, 20 s and 40 s', waits, len(waits) == 2 and 19 <= waits[0] <= 25 and 39 <= waits[1] <= 45)
    expect(bad, 'the last stateJson', s[-1:], s and s[-1]['error'] != '' and s[-1]['tries'] == len(done) and s[-1]['online'] is True)
    expect(bad, 'nearbyJson with data', 'came', not answers(log))
    trace = (OUT / name / 'trace.txt').read_text(errors='replace')
    looks = len(re.findall(r'^sim: FindFirstFileW\(', trace, re.M))
    stick = OUT / name / 'root/UH1/NearbyWiki.log'
    copy = stick.read_text(errors='replace') if stick.exists() else ''
    expect(bad, 'looking for a USB stick and copying to it in 103 s: 3 or 4 times each at most, which every ten seconds would exceed', f'{looks} calls of FindFirstFileW', 4 <= looks <= 8)
    expect(bad, 'the log on the USB stick', 'has nothing later than the first second: no second copy was made', '[net] done:' in copy)
    return bad, f'{len(asked)} requests, at {" ".join(f"{t:.0f}" for t in asked)} s; the stick was looked for or written {looks} times'


def slow_names(name, exe):
    """the lookup of Wikipedia's name does not come back (--net slow: it takes a minute): the program gives it ten
    seconds under each of the two firewall rules, then says that there is no connection, and both sessions are closed"""
    log = run(name, f'{HOME} --net slow {ONLINE} --exit-after 30', exe)
    bad = faults(log, ['is asked for', '[net] firewall for this program: 0x0', '[net] firewall for all programs: 0x0', 'is given back'])
    done, s = re.findall(r'\[net\] done: (.*)', log), states(log)
    expect(bad, "'[net] the lookup does not end' in the log", f'{log.count("[net] the lookup does not end")} times', log.count('[net] the lookup does not end') == 2)
    expect(bad, "the request's end in the log", done, len(done) == 1 and done[0].endswith('firewall 0x0 for all programs, address 0 of 0, socket -2, tls 0, 0 bytes'))
    took = [round(d - a) for a, d in zip(at(log, '[net] the unit is asked:'), at(log, '[net] done:'))]
    expect(bad, 'how long the request took, about 22 s', took, took and 20 <= took[0] <= 26)
    expect(bad, 'the last stateJson', s[-1:], s and s[-1]['error'] == 'no connection (2)' and s[-1]['tries'] == 1 and s[-1]['busy'] == '')
    expect(bad, 'nearbyJson with data', 'came', not answers(log))
    expect(bad, 'firewall sessions opened', sessions(log)[1], sessions(log)[1] == 2)
    return bad, repr(s[-1]['error']) if s else ''


def trouble(fail, args, want, word=None):
    def scene(name, exe):
        log = run(name, f'--fail {fail} {args}', exe)
        bad = faults(log, want)
        s = states(log)
        expect(bad, 'the last stateJson', s[-1:], s and (word is None or word in s[-1]['error']))
        return bad
    return scene


def no_qml(name, exe):
    """the package lost its qml folder: the program must go on and say so"""
    app = OUT / name / 'app'
    app.mkdir(parents=True)
    for f in ('nearby.exe', 'tile.png'): shutil.copy(exe.parent / f, app / f)
    log = run(name, '--exit-after 3', app / 'nearby.exe')
    bad = [b for b in faults(log, ['main.qml did not load', '[host] running']) if 'NOT FOUND beside the exe' not in b]      # the simulator's word for this very case
    expect(bad, 'the simulator found main.qml', '', 'NOT FOUND beside the exe' in log)
    return bad


def guard(name, exe):
    """starts that end early right after the unit's own: after three the app stays out of the way (vendor's guard.h)"""
    logs = [run(name, '--uptime 80 --exit-after 2', exe, part=f'start {i + 1}') for i in range(4)]
    bad = [b for log in logs for b in faults(log)]
    got = [('[host] running' in log, 'staying out of the way' in log) for log in logs]
    expect(bad, 'four starts that end early (runs, holds back)', got, got == [(True, False)] * 3 + [(False, True)])
    later = run(name, '--uptime 400 --exit-after 2', exe, part='opened later')
    expect(bad, 'opened later by a person', 'it does not start', '[host] running' in later and not faults(later))
    return bad


# ---- a play Wikipedia ----

FILL = 'Às margens da baía, o lugar é citado em crónicas desde o século XVI — „teste“, 東京, Ελληνικά, עברית. '
PAGES = {'batchcomplete': True, 'query': {'pages': [
    {'pageid': 900000 + i, 'ns': 0, 'title': f'Lugar {i} de Niterói 🌉' if i % 2 else f'Praça nº {i} \\ "aspas"', 'index': i - 10,
     'coordinates': [{'lat': -22.8959 + i / 1000, 'lon': -43.124 - i / 1000, 'primary': True, 'globe': 'earth'}],
     'description': 'descrição com acentos: ação, coração, 𝄞', 'extract': FILL * 60} for i in range(20)]}}
BODY = json.dumps(PAGES, ensure_ascii=False).encode()


def http(body, chunked):
    head = b'HTTP/1.1 200 OK\r\nContent-Type: application/json; charset=utf-8\r\nConnection: close\r\n'
    if not chunked: return head + f'Content-Length: {len(body)}\r\n\r\n'.encode() + body
    parts = [body[i:i + 7001] for i in range(0, len(body), 7001)]
    return head + b'Transfer-Encoding: chunked\r\n\r\n' + b''.join(f'{len(p):x}\r\n'.encode() + p + b'\r\n' for p in parts) + b'0\r\n\r\n'


def play_keys():
    """a root and a certificate of en.wikipedia.org signed by it, both for two days, and the program that trusts this root -> what is wrong"""
    d = OUT / 'play'
    d.mkdir()
    (d / 'names.txt').write_text('subjectAltName=DNS:en.wikipedia.org,DNS:pt.wikipedia.org,DNS:es.wikipedia.org\n')
    steps = [f'openssl ecparam -name prime256v1 -genkey -noout -out {d}/root.key',
             f'openssl req -x509 -new -key {d}/root.key -sha256 -days 2 -subj /CN=Nearby-on-Wikipedia-test-root -out {d}/root.pem',
             f'openssl ecparam -name prime256v1 -genkey -noout -out {d}/site.key',
             f'openssl req -new -key {d}/site.key -subj /CN=en.wikipedia.org -out {d}/site.csr',
             f'openssl x509 -req -in {d}/site.csr -CA {d}/root.pem -CAkey {d}/root.key -CAcreateserial -days 2 -sha256 -extfile {d}/names.txt -out {d}/site.pem',
             f'make -f Makefile.unit build/unit/test/nearby.exe TEST_ROOT={d.relative_to(HERE)}/root.pem']
    for s in steps:
        try: p = subprocess.run(s.split(), cwd=HERE, capture_output=True, text=True)
        except OSError as e: return [f'{s.split()[0]}: {e}']
        (d / 'log.txt').open('a').write(f'$ {s}\n{p.stdout}{p.stderr}')
        if p.returncode: return [f'`{s}` failed, see {d}/log.txt']
    return []


class Play:
    """answers one request after the other with the same bytes, and keeps what was asked"""
    def __init__(self, answer, goodbye):
        self.answer, self.goodbye, self.asked, self.said = answer, goodbye, [], []
        self.keys = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.keys.load_cert_chain(OUT / 'play/site.pem', OUT / 'play/site.key')
        self.door = socket.create_server(('127.0.0.1', 0))
        self.port = self.door.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            try: plain, _ = self.door.accept()
            except OSError: return
            plain.settimeout(30)
            line = plain
            try:
                line = self.keys.wrap_socket(plain, server_side=True)        # takes the socket over
                asked, version = b'', line.version()
                while b'\r\n\r\n' not in asked and len(asked) < 8000:
                    more = line.recv(4096)
                    if not more: break
                    asked += more
                self.asked.append(asked.decode('latin-1'))
                line.sendall(self.answer)
                if self.goodbye: line.unwrap()                  # TLS's goodbye; without it the line is simply closed, as some servers do
                self.said.append(f'answered with {version}')
            except (OSError, ssl.SSLError) as e:
                self.said.append(f'{type(e).__name__}: {e}')
            finally:
                line.close()


def asked_right(bad, play):
    a = play.asked[0] if play.asked else ''
    first, _, head = a.partition('\r\n')
    fields = dict(ln.split(': ', 1) for ln in head.split('\r\n') if ': ' in ln)
    path = first.split(' ')[1] if first.count(' ') == 2 else ''
    expect(bad, 'the request', first, first.startswith('GET /w/api.php?') and first.endswith(' HTTP/1.1') and 'ggscoord=-22.896%7C-43.124&' in path and 'ggsradius=10000&' in path and 'generator=geosearch' in path)
    expect(bad, 'its head', fields, fields.get('Host') == 'en.wikipedia.org' and fields.get('User-Agent', '').startswith('SensusNearby/') and fields.get('Connection') == 'close' and fields.get('Accept-Encoding') == 'identity')
    return path


def answer(cpu, chunked, goodbye):
    def scene(name, exe):
        play = Play(http(BODY, chunked), goodbye)
        log = run(name, f'{HOME} --net unit {ONLINE} --cpu {cpu} --exit-after 25', exe, play.port)
        bad = faults(log, ['sim: a rule for one program', 'is given back'], ['sim: a rule for all programs'])
        asked_right(bad, play)
        expect(bad, 'requests in 25 s', len(play.asked), len(play.asked) == 1)        # one answer is enough until the car has moved
        got, s = answers(log), states(log)
        expect(bad, 'nearbyJson with data', f'{len(got)} times', len(got) == 1)
        if got:
            expect(bad, 'where and how it was asked', {k: v for k, v in got[0].items() if k != 'data'}, (got[0]['lat'], got[0]['lon'], got[0]['lang'], got[0]['radius']) == (-22.896, -43.124, 'en', 10000) and got[0]['at'] > 1.7e9)
            expect(bad, "Wikipedia's answer in nearbyJson", 'is not what was sent', got[0]['data'] == PAGES)
        expect(bad, 'the last stateJson', s[-1:], s and s[-1]['error'] == '' and s[-1]['busy'] == '' and s[-1]['tries'] == 1 and got and s[-1]['stamp'] == got[0]['stamp'])
        expect(bad, 'firewall sessions opened', sessions(log)[1], sessions(log)[1] == 1)
        return bad, f'{len(BODY)} bytes of JSON came through; the play Wikipedia {play.said[-1] if play.said else "saw nobody"}'
    return scene


def answer_half(name, exe):
    play = Play(http(BODY, True)[:60000], False)
    log = run(name, f'{HOME} --net unit {ONLINE} --exit-after 25', exe, play.port)
    bad = faults(log, ['is given back'])
    asked_right(bad, play)
    s = states(log)
    expect(bad, 'the last stateJson', s[-1:], s and s[-1]['error'] != '' and s[-1]['tries'] >= 1)
    expect(bad, 'nearbyJson with data', 'came', not answers(log))
    return bad, repr(s[-1]['error']) if s else ''


def through_all(net, tried, why):
    """The unit does not go by a firewall rule for this program alone: the program must find that out, close that
    session, open one for all programs, and get its answer through it."""
    def scene(name, exe):
        play = Play(http(BODY, True), True)
        log = run(name, f'{HOME} --net {net} {ONLINE} --exit-after 15', exe, play.port)
        bad = faults(log, ['[net] firewall for this program: 0x0', '[net] firewall for all programs: 0x0', 'sim: a rule for all programs', 'is given back'])
        addresses = re.findall(r'\[net\] address (\d+ of \d+: \d+)', log)
        expect(bad, f'the addresses that were tried, and how it went ({why})', addresses, len(addresses) == len(tried) and all(re.fullmatch(t, a) for t, a in zip(tried, addresses)))
        done = re.findall(r'\[net\] done: (.*)', log)
        expect(bad, "the request's end in the log", done, len(done) == 1 and re.fullmatch(r'permission -?\d+, firewall 0x0 for all programs, address 1 of \d, socket 0, tls 0, \d+ bytes', done[0]))
        order = [log.find(t) for t in ('[net] firewall for this program: 0x0', '[net] firewall for all programs: 0x0', 'sim: a rule for all programs', '[net] done:')]
        expect(bad, 'the order: this program, then all programs, then the end', order, -1 < order[0] < order[1] and -1 < order[2] < order[3])
        asked_right(bad, play)
        expect(bad, 'requests in 15 s', len(play.asked), len(play.asked) == 1)
        got, s = answers(log), states(log)
        expect(bad, 'nearbyJson with data', f'{len(got)} times', len(got) == 1)
        if got: expect(bad, "Wikipedia's answer in nearbyJson", 'is not what was sent', got[0]['data'] == PAGES)
        expect(bad, 'the last stateJson', s[-1:], s and s[-1]['error'] == '' and s[-1]['busy'] == '' and s[-1]['tries'] == 1 and s[-1]['online'] is True and got and s[-1]['stamp'] == got[0]['stamp'])
        expect(bad, 'firewall sessions opened: one for this program, one for all', sessions(log)[1], sessions(log)[1] == 2)
        return bad, f'the answer came through the rule for all programs, after {why}'
    return scene


def wrong_date(name, exe):
    """the unit's date is years off: the certificate is refused, and the reason has the word that main.qml looks for"""
    play = Play(http(BODY, True), True)
    log = run(name, f'{HOME} --net unit {ONLINE} --date 2020-01-01 --exit-after 25', exe, play.port)
    bad = faults(log, ['is given back'])
    s = states(log)
    expect(bad, 'the last stateJson', s[-1:], s and 'clock' in s[-1]['error'] and s[-1]['tries'] >= 1)
    expect(bad, 'nearbyJson with data', 'came', not answers(log))
    expect(bad, 'the request', 'was sent to a server that is not trusted', not play.asked)
    return bad, repr(s[-1]['error']) if s else ''


def maths(name, exe):
    """what the screens found out about their engine reaches the log: every answer as the screens would send it, with
    the square root as an engine that answers 0 would give it, and one place of a list. The simulator shows no screens,
    so the commands are sent in their place."""
    table = [(q, int(good)) for q, good in re.findall(r'^  \{ "(.*)", (-?\d+) \},$', (HERE / 'core/probe.c').read_text(encoding='utf-8'), re.M)]
    sent = ' '.join(f'--signal {1 + i * 0.02:.2f},command,{100 + i},{0 if i == 10 else good}' for i, (_, good) in enumerate(table))
    log = run(name, f'{sent} --signal 2.2,command,200,75047002 --signal 2.3,command,99,1 --exit-after 4', exe)
    bad = faults(log, ['[maths] 00 Math.sin(0.001), asked first = 0.001000000 expected 0.001000000 ok',
                       '[maths] 08 Math.cos(-0.4) = 0.921060994 expected 0.921060994 ok',
                       '[maths] 10 Math.sqrt(2) = 0.000000000 expected 1.414213562 WRONG',
                       '[maths] 17 Math.atan2(-1, -1) / 2 = -1.178097245 expected -1.178097245 ok',
                       f"[maths] {len(table)} of {len(table)} questions answered, 1 WRONG: this engine's own arithmetic cannot be relied on",
                       '[maths] place 1 of a list, over 5 km away: the 0.2.0 distance is 75 % of the shown one, its direction 47 degrees off'])
    lines = [ln for ln in log.splitlines() if '[maths] ' in ln]
    expect(bad, 'the lines about the engine', len(lines), len(table) >= 30 and len(lines) == len(table) + 2)
    expect(bad, 'the lines that say ok', sum(ln.endswith(' ok') for ln in lines), sum(ln.endswith(' ok') for ln in lines) == len(table) - 1)
    s = states(log)
    expect(bad, 'the state after them', s[-1:], s and s[-1]['online'] is False and s[-1]['error'] == '')
    return bad, f'{len(lines)} lines about the engine in the log'


SCENES = {
    'maths': maths,
    'a15': life('a15'), 'a9': life('a9'), 'no-hmi': no_hmi,
    'online-no-gps': online_no_gps, 'online-gps-offline': failing('offline', 'no connection'), 'online-gps-blocked': failing('blocked', '10013'), 'online-gps-unit': online_unit,
    'settings-kept': settings_kept,
    # more than was asked for
    'online-kept': online_kept, 'ended-while-asking': ended_while_asking, 'mark-after-hiding': mark_after_hiding, 'mark-proven': mark_proven,
    'closing': closing, 'hidden': hidden, 'guard': guard, 'no-qml': no_qml, 'net-slow': slow_names, 'back-off': back_off,
    'no-thread': trouble('thread', f'{HOME} {ONLINE} --exit-after 8', ['is asked for', 'is given back'], 'no second thread'),
    'no-memory': trouble('memory', f'{HOME} {ONLINE} --exit-after 8', ['sim: the position is wanted'], 'not enough memory'),
    'no-disk': trouble('disk', '--signal 1,command,2,2 --exit-after 4', ['settings.txt not written', '[nearby] the settings could not be saved']),
    'no-paint': trouble('paint', '--state 0.3,3 --exit-after 4', ['showing the window again', 'first frame']),
    'qt-talks': trouble('message', '--exit-after 4', ['[qt 1] something of Qt']),
}
PLAYED = {'answer': answer('a9', True, True), 'answer-a15-line-closed': answer('a15', False, False), 'answer-half': answer_half, 'wrong-date': wrong_date,
          'net-wide': through_all('wide', ['1 of 1: 10013', '1 of 1: 0'], 'the connection was refused under the rule for this program'),
          'net-names': through_all('names', ['1 of 1: 0'], "the lookup of the name failed under the rule for this program"),
          'net-half': through_all('half', ['1 of 2: 10013', '2 of 2: [1-9][0-9]*', '1 of 2: 0'], 'one address was refused and the other dead under the rule for this program')}
LONG = ('back-off',)                                      # started first, so that the others run beside them


def contract():
    """what host/host.cpp sets and connects must be in qml/main.qml: the simulator checks the signals only"""
    text = (HERE / 'qml/main.qml').read_text(encoding='utf-8')
    bad = [f'main.qml has no `property {kind} {name}`' for kind, names in (('int', 'placeX placeY placeWidth placeHeight banner full'), ('string', 'stateJson nearbyJson'))
           for name in names.split() if not re.search(rf'^\s*property {kind} {name}\b', text, re.M)]
    return bad + [f'main.qml has no `signal {s}`' for s in ('wantsFullScreen()', 'command(int what, int value)') if f'signal {s}' not in text]


def main():
    global SIM
    only = sys.argv[1:]
    SIM = slint(only)
    unknown = [n for n in only if n not in {**SCENES, **PLAYED, 'contract': 0}]
    if unknown: sys.exit(f'no scene {unknown}; there are: contract {" ".join({**SCENES, **PLAYED})}')
    exe = HERE / 'build/unit/nearby.exe'
    if not exe.exists(): sys.exit(f'there is no {exe}: make -f Makefile.unit')
    if not shutil.which('xvfb-run') and not os.environ.get('DISPLAY') and sys.platform != 'darwin': sys.exit('the simulator needs a display: install xvfb-run')
    for d in ('app', 'app-test', 'play', *(only or [d.name for d in OUT.glob('*')])): shutil.rmtree(OUT / d, ignore_errors=True)
    results = {'contract': contract()} if not only or 'contract' in only else {}
    app = stage('app', exe)
    jobs = {n: (f, app) for n, f in SCENES.items() if not only or n in only}
    played = {n: f for n, f in PLAYED.items() if not only or n in only}
    if played:
        trouble_with_keys = play_keys()
        if trouble_with_keys: results.update({n: trouble_with_keys for n in played})
        else:
            app = stage('app-test', HERE / 'build/unit/test/nearby.exe')
            jobs.update({n: (f, app) for n, f in played.items()})

    def one(name):
        (OUT / name).mkdir(parents=True, exist_ok=True)
        try: return jobs[name][0](name, jobs[name][1])
        except Exception as e: return [f'the scene itself failed: {type(e).__name__}: {e}']      # a scene that cannot be judged has not passed
    first = sorted(jobs, key=lambda n: n not in LONG)
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        ended = dict(zip(first, pool.map(one, first)))
    results.update({n: ended[n] for n in jobs})
    failed = 0
    for name, r in results.items():
        bad, note = r if isinstance(r, tuple) else (r, '')
        failed += bool(bad)
        print('FAIL' if bad else 'PASS', f'{name:24}', note if not bad else '', sep='  ')
        for b in bad: print(f'        {b}')
    if AGAIN: print(f'run a second time after a fault of the emulator (the first log is log-first-try.txt): {" ".join(AGAIN)}')
    real = f'{len(REAL)} of them with a real answer from the real Wikipedia' + (f' ({" ".join(REAL)})' if REAL else ': what it sends was seen by no scene of this run')
    print(f'{len(results) - failed} of {len(results)} passed, {real}; logs in {OUT.relative_to(HERE)}/<scene>/log.txt')
    sys.exit(int(bool(failed)))


if __name__ == '__main__':
    main()
