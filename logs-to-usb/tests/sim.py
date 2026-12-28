#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Runs build/unit/logstousb.exe, the real ARM program, in the simulator of AYastrebov's sensus-slint, scene by scene.

  python3 tests/sim.py                 all scenes; the exit code is 1 if one fails
  python3 tests/sim.py a9 save         only these
  python3 tests/sim.py --slint /path/to/sensus-slint ...
  SLINT=/path/to/sensus-slint          where the simulator is, if no --slint says so; without both: ../sensus-slint
                                       beside this project. It is GPL: used where it lies, never copied.

Each scene has a folder in build/sim with its log.txt and the files of its make-believe unit (root/): the logs that the
scene put on the unit, and what the program then wrote to the stick root/UH1. Needs xvfb-run or a display and the
Python packages unicorn and glfw. The scene `stick-full` also needs the right to mount a small disk in memory for the
stick (mount -t tmpfs); without it that scene says so and does not count as passed.

The simulator does not load QML: `--signal` plays what main.qml would ask for, and what the program tells main.qml is
printed. Its files are files of this PC: a log that another program holds open, a stick that is pulled out and a unit
that names its sticks otherwise are NOT played here (tests/test_core.py plays the first two against the logic alone).

A pass here says nothing about a car: not that a unit starts the program, shows its folders to it, or names a stick \\UH<n>."""
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / 'build/sim'
ID = 0xA8
LIFE = '--state 0.3,3 --signal 1,wantsFullScreen --state 2,3 --state 3,2 --state 4,3 --exit-after 6'
OPEN = '--state 0.3,3'                                    # the unit opens the tile
SAVE = '--signal 2,command,1,0'                           # LG_CMD_SAVE, two seconds after the start
CONF = (HERE / 'app.conf').read_text(encoding='utf-8') if (HERE / 'app.conf').exists() else ''
NAME = (re.findall(r'^ApplicationName *= *([^;\n]*[^; \n])', CONF, re.M) or ['Logs to USB'])[0]      # as Makefile.unit reads it: the name on the closed tile
AGAIN = []                                                # scenes of which a run was repeated
SIM = None                                                # the simulator's start, once slint() has found it
MB = 1024 * 1024

if sys.argv[1:2] == ['--as-sim']:
    # This file as the simulator's start, for the scene with a stick that runs full: a file of this PC that takes no
    # more bytes raises an error in Python, where a unit's WriteFile says how many bytes it took. The files that the
    # simulator opens are wrapped so that a full disk is a write of fewer bytes, which the simulator passes on.
    import builtins
    import errno
    import runpy
    plain = builtins.open

    class Full:
        def __init__(self, f): self.f = f
        def __getattr__(self, name): return getattr(self.f, name)

        def write(self, data):
            try: return self.f.write(data)
            except OSError as e:
                if e.errno != errno.ENOSPC: raise
                return 0

    def wrapped(file, mode='r', *a, **k):
        f = plain(file, mode, *a, **k)
        return Full(f) if 'b' in mode and k.get('buffering', a[0] if a else -1) == 0 and '/UH' in str(file) else f
    builtins.open = wrapped
    sim = sys.argv[2]
    sys.argv[:] = [sim, *sys.argv[3:]]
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
    shutil.copy(exe, app / 'logstousb.exe')
    shutil.copytree(HERE / 'qml', app / 'qml')
    shutil.copy(HERE / 'assets/tile_icon.png', app / 'tile.png')     # the picture of the closed tile, as the program names it
    return app / 'logstousb.exe'


LOGS = 'HDD3/homebrew/logs/'
UNIT = {LOGS + 'Weather/view.log': b'weather now\r\n' * 700, LOGS + 'Weather/view.1.log': b'weather before\r\n' * 300, LOGS + 'Weather/notes.txt': b'no log',
        LOGS + 'Homebrew/service.log': b'store\r\n' * 9000,
        'HDD3/Qt/0x000000B9/data/out/view-0001.log': b'[car] first run\r\n' * 400, 'HDD3/Qt/0x000000B9/data/out/view-0002.log': b'[car] the run that ended badly\r\n' * 900,
        'HDD3/Qt/0x000000B9/app/Lysview.exe': b'MZ not a log', 'HDD3/Qt/0x000000C1/data/store.log': b'homebrew store\r\n' * 2000,
        'Temp/SPAppstore.log': b'host\r\n' * 50}
COPIES = {LOGS + 'Weather/view.log': 'Weather/view.log', LOGS + 'Weather/view.1.log': 'Weather/view.1.log', LOGS + 'Homebrew/service.log': 'Homebrew/service.log',
          'HDD3/Qt/0x000000B9/data/out/view-0001.log': 'Qt-0x000000B9-data-out/view-0001.log', 'HDD3/Qt/0x000000B9/data/out/view-0002.log': 'Qt-0x000000B9-data-out/view-0002.log',
          'HDD3/Qt/0x000000C1/data/store.log': 'Qt-0x000000C1-data/store.log', 'Temp/SPAppstore.log': 'Temp/SPAppstore.log'}


def unit(scene, files=UNIT, stick=True):
    """the make-believe unit of a scene: these files, and a stick or none -> its root"""
    root = OUT / scene / 'root'
    for d in (f'HDD3/Qt/0x{ID:08X}/data', *(['UH1'] if stick else [])): (root / d).mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(data)
    return root


def run(scene, args, exe, part='', most=150, full=False):
    """one start of the program on the unit of this scene -> its log"""
    root = OUT / scene / 'root'
    root.mkdir(parents=True, exist_ok=True)
    sim = [sys.executable, str(Path(__file__).resolve()), '--as-sim', str(SIM)] if full else [sys.executable, str(SIM)]
    show = ['xvfb-run', '-a', '-s', '-screen 0 1024x1200x24'] if shutil.which('xvfb-run') else []
    for again in (False, True):
        try:
            p = subprocess.run([*show, *sim, str(exe), '--id', hex(ID), '--root', str(root), *args.split()], capture_output=True, text=True, timeout=most)
            log = p.stdout + p.stderr + f'exit code {p.returncode}\n'
        except subprocess.TimeoutExpired as e:
            log = (e.stdout or b'').decode(errors='replace') + (e.stderr or b'').decode(errors='replace') + f'the simulator did not end in {most} s\n'
        # sensus-slint's sim/README.md: a rare access violation in a second thread can be the emulator's own fault; run again before looking for a mistake
        if again or not re.search('a second thread stopped|access violation', log): break
        AGAIN.append(scene)
        with (OUT / scene / 'log-first-try.txt').open('a') as f: f.write(f'---- {part or "run"}\n{log}')
    with (OUT / scene / 'log.txt').open('a') as f: f.write(f'---- {part}\n{log}' if part else log)
    return log


def states(log): return [json.loads(ln.split(' stateJson ', 1)[1]) for ln in log.splitlines() if ln.startswith('sim: main.qml gets stateJson ')]


def faults(log, want=(), never=()):
    """what every run must keep to, and the texts this one must and must not have"""
    lines = [ln for ln in log.splitlines() if not ln.startswith('sim: main.qml gets stateJson ')]
    bad = [ln[:200] for ln in lines if re.search('PROBLEM|ERROR|NOT |REFUSED', ln)]
    if 'exit code 0\n' not in log: bad.append(([ln for ln in lines if ln.startswith(('exit code', 'the simulator did'))] or ['no exit code'])[-1])
    if not re.search(r'^sim: \d+ frames, 0 problems$', log, re.M): bad.append("no '0 problems' at the end")
    return bad + [f'no {t!r} in the log' for t in want if t not in log] + [f'{t!r} in the log' for t in never if t in log]


def expect(bad, what, got, good):
    if not good: bad.append(f'{what}: {got}')


def saved(root, n='0001', stick='UH1'): return root / stick / 'SensusLogs' / n
def on_stick(root, stick='UH1'): return sorted(str(f.relative_to(root / stick)) for f in (root / stick).rglob('*') if f.is_file()) if (root / stick).is_dir() else []
def unit_side(root): return {str(f.relative_to(root)): f.read_bytes() for f in root.rglob('*') if f.is_file() and not str(f.relative_to(root)).startswith(('UH', LOGS + 'LogsToUSB', f'HDD3/Qt/0x{ID:08X}'))}


def whole(bad, root, files=UNIT, copies=COPIES, n='0001'):
    """every copy has the bytes of its file, the unit's own files are untouched, and nothing else is on the stick"""
    there = saved(root, n)
    for src, to in copies.items():
        expect(bad, f'the copy {to}', 'missing or other bytes', (there / to).is_file() and (there / to).read_bytes() == files[src])
    expect(bad, 'the files of the unit', 'changed', unit_side(root) == files)
    extra = [f for f in on_stick(root) if f.startswith(f'SensusLogs/{n}/') and f[len(f'SensusLogs/{n}/'):] not in {*copies.values(), 'index.txt', 'LogsToUSB/view.log', 'LogsToUSB/view.1.log'}]
    expect(bad, 'on the stick beside the copies', extra, not extra)
    expect(bad, 'outside SensusLogs on the stick', on_stick(root), all(f.startswith('SensusLogs/') for f in on_stick(root)))


# ---- the scenes: each returns what is wrong ----

def life(cpu):
    def scene(name, exe):
        root = unit(name)
        log = run(name, f'{LIFE} --cpu {cpu}', exe)
        bad = faults(log, ['place 8,320 748 x 576, free from 8,499, state 3', 'asking for full screen', 'state 4', 'first frame', '[host] hidden', f"tile text '{NAME}'"])
        s = states(log)
        expect(bad, 'the first stateJson', s[:1], s and s[0]['folders'] == 0 and s[0]['phase'] == 0 and s[0]['said'] == '')
        expect(bad, 'the last stateJson', s[-1:], s and s[-1]['phase'] == 0 and s[-1]['stick'] == 1 and s[-1]['said'] == '' and
               sorted(g['n'] for g in s[-1]['groups']) == ['Homebrew', 'LogsToUSB', 'Qt-0x000000B9-data-out', 'Qt-0x000000C1-data', 'Temp', 'Weather'] and s[-1]['files'] == 8)
        expect(bad, 'the stick, which nobody asked to save to', on_stick(root), not on_stick(root))
        expect(bad, 'the files of the unit', 'changed', unit_side(root) == UNIT)
        return bad
    return scene


def no_hmi(name, exe):
    unit(name)
    log = run(name, '--without iviextension.dll --exit-after 3', exe)
    bad = faults(log, ['IVIExtension.dll: error', 'state 4', 'first frame'])
    expect(bad, 'stateJson', states(log)[-1:], states(log) and states(log)[-1]['files'] == 8)
    return bad


def save(cpu, args=''):
    def scene(name, exe):
        root = unit(name)
        log = run(name, f'{OPEN} {SAVE} --exit-after 5 --cpu {cpu} {args}', exe)
        bad = faults(log, ['the screen asks: 1, 0'])
        s = states(log)
        expect(bad, 'what the screen is told at the end', s[-1:], s and s[-1]['kind'] == 1 and s[-1]['phase'] == 0 and s[-1]['saving'] == 0 and
               re.fullmatch(r'8 files, \d+ KB saved to SensusLogs\\0001\. You can take the stick out\.', s[-1]['said']))
        whole(bad, root)
        text = (saved(root) / 'index.txt').read_bytes().decode('utf-8') if (saved(root) / 'index.txt').is_file() else ''
        expect(bad, 'the head of index.txt', text[:120], re.match(r'Logs to USB 0\.2\.0-beta\r\nsaved to SensusLogs\\0001 on \\UH1(, \d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC by the unit\'s clock)?\r\n', text))
        expect(bad, 'the index about Lysview\'s folder', text, '\r\n\\HDD3\\Qt\\0x000000B9\\data\\out  ->  Qt-0x000000B9-data-out\r\n    view-0001.log    6800 bytes\r\n    view-0002.log    28800 bytes\r\n' in text)
        expect(bad, 'the end of index.txt', text[-120:], re.search(r'\r\n8 files, \d+ bytes\. 0 could not be read, 0 are cut, 0 were left out\.\r\n$', text))
        expect(bad, 'the app\'s own log among the copies', on_stick(root), (saved(root) / 'LogsToUSB/view.log').is_file())
        return bad
    return scene


def save_twice(name, exe):
    root = unit(name)
    (root / 'UH1/SensusLogs/0007').mkdir(parents=True)
    (root / 'UH1/SensusLogs/0007/keep.txt').write_bytes(b'an older save')
    log = run(name, f'{OPEN} {SAVE} --signal 3.5,command,1,0 --exit-after 6', exe)
    bad = faults(log)
    s = states(log)
    expect(bad, 'the last stateJson', s[-1:], s and 'saved to SensusLogs\\0009' in s[-1]['said'])
    whole(bad, root, n='0008')
    whole(bad, root, n='0009')
    expect(bad, 'the older save', 'changed', (root / 'UH1/SensusLogs/0007/keep.txt').read_bytes() == b'an older save' and len(list((root / 'UH1/SensusLogs/0007').iterdir())) == 1)
    return bad


def restarts(name, exe):
    """the unit has records of its own restarts: the newest four are saved, of each what says what failed"""
    ring = 'HDD6/ScreenShots_log/'
    when = ('250_20261227231455_R', '003_20261228010203_R', '251_20261227231500_R', '120_20260601120000_R', '001_20261226080000_R', '252_20261228020000_DTC930086')
    files = {**UNIT, **{f'{ring}{w}/{n}': f'{w} {n}'.encode() for w in when for n in ('HL.TXT', 'Exception.log', 'IHUInfo.txt', 'FILEMGR.LOG', '040.bmp')}}
    root = unit(name, files)
    log = run(name, f'{OPEN} {SAVE} --exit-after 5', exe)
    bad = faults(log)
    s = states(log)
    expect(bad, 'the last stateJson', s[-1:], s and s[-1]['kind'] == 1 and 'saved to SensusLogs\\0001' in s[-1]['said'])
    got = sorted(str(f.relative_to(root / 'UH1/SensusLogs/0001')) for f in (root / 'UH1/SensusLogs/0001').rglob('*') if f.is_file() and 'Restart-' in str(f))
    want = sorted(f'Restart-{w[4:12]}-{w[12:18]}/{n}' for w in when[:3] + when[4:5] for n in ('HL.TXT', 'Exception.log'))
    expect(bad, 'the records on the stick', got, got == want)
    expect(bad, 'what is in one', '', got == want and (root / 'UH1/SensusLogs/0001/Restart-20261227-231455/HL.TXT').read_bytes() == b'250_20261227231455_R HL.TXT')
    expect(bad, 'the files of the unit', 'changed', unit_side(root) == files)
    return bad


def no_stick(name, exe):
    root = unit(name, stick=False)
    log = run(name, f'{OPEN} {SAVE} --exit-after 5', exe)
    bad = faults(log)
    s = states(log)
    expect(bad, 'the state before the tap', [x['stick'] for x in s], s and all(x['stick'] == 0 for x in s))
    expect(bad, 'the last stateJson', s[-1:], s and s[-1]['kind'] == 2 and s[-1]['said'] == 'No USB stick was found. Put one in and tap Save to USB again.')
    expect(bad, 'the files of the unit', 'changed', unit_side(root) == UNIT)
    expect(bad, 'a folder named like a stick', sorted(p.name for p in root.iterdir()), not any(p.name.upper().startswith('UH') for p in root.iterdir()))
    return bad


def write_failure(name, exe):
    """nothing on this unit can be written: neither the stick nor the app's own log"""
    root = unit(name)
    log = run(name, f'{OPEN} {SAVE} --fail disk --exit-after 5', exe)
    bad = [b for b in faults(log) if 'no log' not in b.lower()]
    s = states(log)
    expect(bad, 'the last stateJson', s[-1:], s and s[-1]['kind'] == 2 and s[-1]['said'] == 'The stick is full: nothing was saved.' and s[-1]['phase'] == 0)
    expect(bad, 'the stick', on_stick(root), not on_stick(root))
    expect(bad, 'the files of the unit', 'changed', unit_side(root) == UNIT)
    return bad


def stick_full(name, exe):
    """a stick of 256 KB, and more logs than that"""
    files = dict(UNIT)
    files[LOGS + 'Weather/view.log'] = b'a long log\r\n' * 30000              # 360 KB
    root = unit(name, files)
    stick = root / 'UH1'
    if subprocess.run(['mount', '-t', 'tmpfs', '-o', 'size=256k', 'tmpfs', str(stick)], capture_output=True).returncode:
        return ['this PC does not let the test mount a small disk for the stick (mount -t tmpfs): the scene was NOT played']
    try:
        log = run(name, f'{OPEN} {SAVE} --exit-after 5', exe, full=True)
        bad = faults(log)
        s = states(log)
        expect(bad, 'the last stateJson', s[-1:], s and s[-1]['kind'] == 2 and re.fullmatch(r'The stick is full: \d of 8 files are in SensusLogs\\0001\.', s[-1]['said']) and s[-1]['phase'] == 0)
        there = saved(root)
        expect(bad, 'the first copy, which had room', on_stick(root), (there / 'Homebrew/service.log').is_file() and (there / 'Homebrew/service.log').read_bytes() == UNIT[LOGS + 'Homebrew/service.log'])
        expect(bad, 'the copy that did not fit', 'whole', not (there / 'Weather/view.log').is_file() or (there / 'Weather/view.log').stat().st_size < len(files[LOGS + 'Weather/view.log']))
        expect(bad, 'the files of the unit', 'changed', unit_side(root) == files)
        for f in sorted(stick.rglob('*')): (OUT / name / 'stick.txt').open('a').write(f'{f.relative_to(stick)} {f.stat().st_size if f.is_file() else ""}\n')
        return bad
    finally:
        subprocess.run(['umount', str(stick)], capture_output=True)


def big_file(name, exe):
    """of a log over 4 MB the end is copied; a name in other letters comes through"""
    big = bytes(range(256)) * (5 * MB // 256) + b'THE END OF THE LOG\r\n'
    files = {LOGS + 'Großes Protokoll 日本/vïew.log': big, LOGS + 'Small/view.log': b'small\r\n'}
    root = unit(name, files)
    log = run(name, f'{OPEN} {SAVE} --exit-after 6', exe)
    bad = faults(log)
    s = states(log)
    expect(bad, 'the last stateJson', s[-1:], s and s[-1]['kind'] == 2 and '1 is cut.' in s[-1]['said'] and 'saved to SensusLogs\\0001' in s[-1]['said'])
    expect(bad, 'the name in the list', [g['n'] for g in s[-1]['groups']] if s else '', s and 'Großes Protokoll 日本' in [g['n'] for g in s[-1]['groups']])
    copy = saved(root) / 'Großes Protokoll 日本/vïew.log'
    expect(bad, 'the copy of the long log', copy.stat().st_size if copy.is_file() else 'missing', copy.is_file() and copy.read_bytes() == big[-4 * MB:])
    text = (saved(root) / 'index.txt').read_bytes().decode('utf-8') if (saved(root) / 'index.txt').is_file() else ''
    expect(bad, 'the index about it', text, f'    vïew.log    4194304 bytes, THE END of {len(big)}\r\n' in text and '\\HDD3\\homebrew\\logs\\Großes Protokoll 日本  ->  Großes Protokoll 日本\r\n' in text)
    return bad


def hidden(name, exe):
    """the tile is closed right after the tap: the save still ends"""
    root = unit(name)
    log = run(name, f'{OPEN} {SAVE} --state 2.02,2 --exit-after 5', exe)
    bad = faults(log, ['[host] hidden'])
    whole(bad, root)
    return bad


def closing(name, exe):
    """the unit closes the app in good order"""
    root = unit(name)
    log = run(name, f'{OPEN} {SAVE} --close-at 4', exe)
    bad = faults(log, ['[host] closed'])
    whole(bad, root)
    return bad


def trouble(fail, want):
    def scene(name, exe):
        root = unit(name)
        log = run(name, f'{OPEN} {SAVE} --fail {fail} --exit-after 6', exe)
        bad = faults(log, want)
        s = states(log)
        expect(bad, 'the last stateJson', s[-1:], s and s[-1]['phase'] == 0)
        if s and s[-1]['kind'] == 1: whole(bad, root)
        return bad
    return scene


def no_qml(name, exe):
    """the package lost its qml folder: the program must go on and say so"""
    app = OUT / name / 'app'
    app.mkdir(parents=True)
    for f in ('logstousb.exe', 'tile.png'): shutil.copy(exe.parent / f, app / f)
    unit(name)
    log = run(name, '--exit-after 3', app / 'logstousb.exe')
    bad = [b for b in faults(log, ['main.qml did not load', '[host] running']) if 'NOT FOUND beside the exe' not in b]      # the simulator's word for this very case
    expect(bad, 'the simulator found main.qml', '', 'NOT FOUND beside the exe' in log)
    return bad


def guard(name, exe):
    """starts that end early right after the unit's own: after three the app stays out of the way (vendor's guard.h)"""
    unit(name)
    logs = [run(name, '--uptime 80 --exit-after 2', exe, part=f'start {i + 1}') for i in range(4)]
    bad = [b for log in logs for b in faults(log)]
    got = [('[host] running' in log, 'staying out of the way' in log) for log in logs]
    expect(bad, 'four starts that end early (runs, holds back)', got, got == [(True, False)] * 3 + [(False, True)])
    later = run(name, '--uptime 400 --exit-after 2', exe, part='opened later')
    expect(bad, 'opened later by a person', 'it does not start', '[host] running' in later and not faults(later))
    return bad


SCENES = {
    'a15': life('a15'), 'a9': life('a9'), 'no-hmi': no_hmi,
    'save': save('a9'), 'save-a15': save('a15'), 'save-twice': save_twice, 'restarts': restarts, 'no-stick': no_stick, 'write-failure': write_failure, 'stick-full': stick_full,
    'big-file': big_file, 'hidden': hidden, 'closing': closing, 'guard': guard, 'no-qml': no_qml,
    'no-memory': trouble('memory', []), 'no-paint': trouble('paint', ['showing the window again', 'first frame']), 'qt-talks': trouble('message', ['[qt 1] something of Qt']),
}


def contract():
    """what host/host.cpp sets and connects must be in qml/main.qml: the simulator checks the signals only"""
    text = (HERE / 'qml/main.qml').read_text(encoding='utf-8')
    bad = [f'main.qml has no `property {kind} {name}`' for kind, names in (('int', 'placeX placeY placeWidth placeHeight banner full'), ('string', 'stateJson'))
           for name in names.split() if not re.search(rf'^\s*property {kind} {name}\b', text, re.M)]
    return bad + [f'main.qml has no `signal {s}`' for s in ('wantsFullScreen()', 'command(int what, int value)') if f'signal {s}' not in text]


def main():
    global SIM
    only = sys.argv[1:]
    SIM = slint(only)
    unknown = [n for n in only if n not in {**SCENES, 'contract': 0}]
    if unknown: sys.exit(f'no scene {unknown}; there are: contract {" ".join(SCENES)}')
    exe = HERE / 'build/unit/logstousb.exe'
    if not exe.exists(): sys.exit(f'there is no {exe}: make -f Makefile.unit')
    if not shutil.which('xvfb-run') and not os.environ.get('DISPLAY') and sys.platform != 'darwin': sys.exit('the simulator needs a display: install xvfb-run')
    for d in ('app', *(only or [d.name for d in OUT.glob('*')])):
        subprocess.run(['umount', str(OUT / d / 'root/UH1')], capture_output=True)       # a stick that an earlier run left mounted
        shutil.rmtree(OUT / d, ignore_errors=True)
    results = {'contract': contract()} if not only or 'contract' in only else {}
    app = stage('app', exe)
    jobs = {n: f for n, f in SCENES.items() if not only or n in only}

    def one(name):
        (OUT / name).mkdir(parents=True, exist_ok=True)
        try: return jobs[name](name, app)
        except Exception as e: return [f'the scene itself failed: {type(e).__name__}: {e}']      # a scene that cannot be judged has not passed
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        ended = dict(zip(jobs, pool.map(one, jobs)))
    results.update(ended)
    failed = 0
    for name, bad in results.items():
        failed += bool(bad)
        print('FAIL' if bad else 'PASS', f'{name:24}', sep='  ')
        for b in bad: print(f'        {b}')
    if AGAIN: print(f'run a second time after a fault of the emulator (the first log is log-first-try.txt): {" ".join(AGAIN)}')
    print(f'{len(results) - failed} of {len(results)} passed; logs in {OUT.relative_to(HERE)}/<scene>/log.txt')
    sys.exit(int(bool(failed)))


if __name__ == '__main__':
    main()
