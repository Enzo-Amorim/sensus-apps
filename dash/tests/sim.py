#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Runs build/unit/dash.exe, the real ARM program, in the simulator of AYastrebov's sensus-slint with the driver
display that its DIM Test plays (apps/dim-test/tests/dim_sim.py), scene by scene.

  python3 tests/sim.py                 all scenes; the exit code is 1 if one fails
  python3 tests/sim.py test stop       only these
  SLINT=/path/to/sensus-slint          where the simulator is; without it: ../sensus-slint beside this project.
                                       The simulator is GPL: it is run where it lies and never copied.

Each scene has a folder in build/sim with its log.txt, the files of its make-believe unit (root/) and the pictures
that the played driver display took (dim/). Needs xvfb-run or a display and the Python packages unicorn and glfw.

The simulator does not load QML: `--signal` plays what main.qml would ask for, and what the program tells main.qml is
printed. The driver display here is a stand-in that answers as its authors read the unit's code: two buffers, a
layer that a flip switches on, and EGL calls that succeed or fail on request.

A pass says that the program takes, draws, wipes and gives back in the order we mean, on an ARM that is emulated. It
says NOTHING about a car: not that a real unit hands out surface 1, shows our frames on the 12.3-inch display, keeps
its navigation and its own display process alive beside us, or survives the swap. That is what the parked test is for."""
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
ID = 0xA9
MARK = f'HDD3/Qt/0x{ID:08X}/data/output.on'
OPEN = '--state 0.3,3'                                    # the unit opens the tile
START = '--signal 2,command,1,0'                          # RUN_CMD_START, the short test, two seconds after the start
AGAIN = []
SIM = None


def slint():
    where = Path(os.environ['SLINT']) if os.environ.get('SLINT') else HERE.parent / 'sensus-slint'
    sim = where.expanduser().resolve() / 'apps/dim-test/tests/dim_sim.py'
    if not sim.is_file() or not (sim.parents[3] / 'sim/ihu-tile-sim.py').is_file():
        sys.exit(f'The simulator is missing: there is no {sim}.\nIt is part of https://github.com/AYastrebov/sensus-slint: clone that, and name the clone:\n'
                 '  SLINT=/path/to/sensus-slint python3 tests/sim.py')
    return sim


def stage(name, exe):
    """the program with what lies beside it in the package -> its path"""
    app = OUT / name / 'app'
    app.mkdir(parents=True)
    shutil.copy(exe, app / 'dash.exe')
    shutil.copytree(HERE / 'qml', app / 'qml')
    shutil.copy(HERE / 'assets/tile_icon.png', app / 'tile.png')
    (OUT / name / 'root' / f'HDD3/Qt/0x{ID:08X}').mkdir(parents=True)      # the unit makes this folder when it installs the app
    (OUT / name / 'dim').mkdir()
    return app / 'dash.exe'


def run(scene, args, exe, part='', most=120, fail='', nav=0):
    """one start of the program on the unit of this scene -> its log"""
    root = OUT / scene / 'root'
    env = dict(os.environ, DIM_OUT=str(OUT / scene / 'dim'), DIM_FAIL=fail, DIM_NAV=str(nav))
    show = ['xvfb-run', '-a', '-s', '-screen 0 1024x1200x24'] if shutil.which('xvfb-run') else []
    for again in (False, True):
        try:
            p = subprocess.run([*show, sys.executable, str(SIM), str(exe), '--id', hex(ID), '--root', str(root), *args.split()], capture_output=True, text=True, timeout=most, env=env)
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
def display(log): return (re.findall(r'^sim: driver display: (.*)$', log, re.M) or ['no report of the driver display'])[-1]
def frames(log): return int((re.findall(r'(\d+) frames of ours', log) or ['-1'])[-1])
def mark(scene): return (OUT / scene / 'root' / MARK).is_file()


def faults(log, want=(), never=(), crash=False):
    """what every run must keep to, and the texts this one must and must not have"""
    lines = [ln for ln in log.splitlines() if not ln.startswith('sim: main.qml gets stateJson ')]
    bad = [ln[:200] for ln in lines if re.search('PROBLEM|problem:|Traceback|access violation', ln)]
    if 'exit code 0\n' not in log: bad.append(([ln for ln in lines if ln.startswith(('exit code', 'the simulator did'))] or ['no exit code'])[-1])
    if not re.search(r'^sim: \d+ frames, 0 problems$', log, re.M): bad.append("no '0 problems' at the end")
    if re.search(r'lat|lon(?!g)|position (is|at)|\d+\.\d{4,}', '\n'.join(ln for ln in lines if '[dim]' in ln or '[run]' in ln)): bad.append('something like a place in the log of the run')
    return bad + [f'no {t!r} in the log' for t in want if t not in log] + [f'{t!r} in the log' for t in never if t in log]


def expect(bad, what, got, good):
    if not good: bad.append(f'{what}: {got}')


def given_back(bad, scene, log, drew=True, wiped=True):
    """after a run: the buffers are see-through again, the surface is given back, and the mark is gone. wiped False:
    the navigation has drawn into its buffers since (they are its own), or the scene is about a wipe that fails."""
    d = display(log)
    expect(bad, 'the driver display at the end', d, 'surface given back' in d and ('buffers transparent' in d or not wiped))
    if drew: expect(bad, 'our frames', d, frames(log) > 0)
    expect(bad, 'the mark at the end', 'still there', not mark(scene))


def picture(scene, n=1):
    """the n-th frame as the played display got it -> rows of (r, g, b, a) from the top, or None"""
    f = OUT / scene / 'dim' / f'dim-{n}.png'
    if not f.is_file(): return None
    from PIL import Image
    im = Image.open(f).convert('RGBA')
    return im if im.size == (640, 480) else None


CORNERS = {'top left red': ((11, 11), (255, 107, 87)), 'top right green': ((628, 11), (74, 222, 128)), 'bottom left blue': ((11, 468), (90, 162, 255)),
           'bottom right yellow': ((628, 468), (255, 225, 74))}


def is_frame_page(bad, scene):
    im = picture(scene)
    if im is None: bad.append('no picture of the first frame'); return
    for what, ((x, y), rgb) in CORNERS.items():
        got = im.getpixel((x, y))[:3]
        expect(bad, f'the calibration frame, {what} at {x},{y}', got, max(abs(a - b) for a, b in zip(got, rgb)) <= 3)
    expect(bad, 'the outer line of the frame', im.getpixel((320, 1))[:3], im.getpixel((320, 1))[:3] == (255, 255, 255) and im.getpixel((1, 240))[:3] == (255, 255, 255))


# ---- the scenes: each returns what is wrong ----

def test(cpu, nav=0):
    def scene(name, exe):
        log = run(name, f'{OPEN} {START} --close-at 28 --cpu {cpu}', exe, nav=nav)
        bad = faults(log, ['the screen asks: 1, 0', 'the short test begins', 'start, for 20 s at the most', 'surface 1: 640 x 480', 'step 12 draw', 'first frame given',
                           'all that was taken is given back', 'the run is over: done'], never=['plain boxes', 'failed at step', 'GraphicsLib.dll is loaded before Start'])
        s = states(log)
        expect(bad, 'before Start', s[:1], s and s[0]['phase'] == 'idle' and s[0]['locked'] == 0 and s[0]['longOffered'] == 0 and s[0]['page'] == 0)
        last = s[-1] if s else {}
        expect(bad, 'the end of the test', last, last.get('phase') == 'done' and last.get('released') == 1 and last.get('markKept') == 0 and last.get('longOffered') == 1
               and last.get('plain') == 0 and last.get('error') == 0 and (last.get('w'), last.get('h')) == (640, 480))
        expect(bad, 'frames in 20 seconds (5 to 10 a second)', last.get('frames'), 100 <= last.get('frames', 0) <= 200)
        if nav:   # the navigation flips the same two buffers: what is on display when we look is often its picture, and the program must have noticed it beforehand
            expect(bad, 'the navigation, seen drawing in the second before', (last.get('before'), last.get('after')), last.get('before', 0) >= 2 and last.get('after', 0) >= 2)
            expect(bad, 'frames seen on the display beside a navigation', (last.get('seen'), last.get('frames')), 0 < last.get('seen', 0) < last.get('frames', 0))
        else:
            expect(bad, 'frames seen on the display', (last.get('seen'), last.get('frames')), last.get('seen', 0) >= last.get('frames', 0) - 2)
            expect(bad, 'a layer that nobody else draws on', (last.get('before'), last.get('after')), last.get('before') == 0 and last.get('after') == 0)
        expect(bad, 'frames the display counted, with three wipes', (frames(log), last.get('frames')), frames(log) == last.get('frames', 0) + 3)
        seconds = re.findall(r'second (\d+): (\d+) frames', log)
        expect(bad, 'a line for each second', len(seconds), 18 <= len(seconds) <= 20)
        expect(bad, 'the navigation beside us', display(log), (nav > 0) == (not re.search(r' 0 of the navigation', display(log))))
        expect(bad, 'the slowest swap', last.get('swapMs'), 0 < last.get('swapMs', 0) < 500)
        is_frame_page(bad, name)
        given_back(bad, name, log, wiped=not nav)
        return bad
    return scene


def stop_then_long(name, exe):
    log = run(name, f'{OPEN} {START} --signal 7,command,2,0 --signal 11,command,1,1 --signal 17,command,2,0 --close-at 21', exe)
    bad = faults(log, ['Stop was tapped', 'the run is over: stopped', 'the longer run begins', 'start, for 120 s at the most'], never=['failed at step'])
    s = states(log)
    stops = [x for x in s if x['phase'] == 'stopped']
    expect(bad, 'two runs that were stopped', len(stops), len(stops) >= 2 and all(x['released'] == 1 and x['markKept'] == 0 and x['longOffered'] == 1 for x in stops))
    expect(bad, 'the longer run under way', [x['left'] for x in s if x['long'] == 1][:3], any(x['long'] == 1 and x['phase'] == 'running' and x['left'] > 100 for x in s))
    expect(bad, 'stopped long before its time', frames(log), 0 < frames(log) < 120)
    given_back(bad, name, log)
    return bad


def long_first(name, exe):
    log = run(name, f'{OPEN} --signal 2,command,1,1 --close-at 5', exe)
    bad = faults(log, ['the screen asks: 1, 1'], never=['begins', 'surface 1', 'step 1 library'])
    s = states(log)
    expect(bad, 'the longer run asked for first', s[-1:], s and s[-1]['phase'] == 'idle' and 'only after a test that ended cleanly' in s[-1]['why'])
    expect(bad, 'the driver display, which nobody may touch', display(log), frames(log) == 0 and 'layer off' in display(log))
    expect(bad, 'the mark', 'there', not mark(name))
    return bad


def never_started(name, exe):
    log = run(name, f'{OPEN} --signal 1,command,3,1 --signal 2,command,3,2 --signal 2.5,command,3,3 --signal 3,command,3,0 --state 4,2 --state 5,3 --close-at 7', exe)
    bad = faults(log, never=['begins', 'surface 1', 'step 1 library', '[dim]'])
    s = states(log)
    expect(bad, 'the pages that were chosen', sorted({x['page'] for x in s}), sorted({x['page'] for x in s}) == [0, 1, 2, 3])
    expect(bad, 'a start in which Start was never tapped', display(log), frames(log) == 0 and 'layer off' in display(log) and all(x['phase'] == 'idle' for x in s))
    expect(bad, 'the mark', 'there', not mark(name))
    return bad


def page(n, words):
    def scene(name, exe):
        log = run(name, f'{OPEN} --signal 1,command,3,{n} {START} --signal 8,command,2,0 --close-at 12', exe)
        bad = faults(log, ['the run is over: stopped'], never=['plain boxes', 'failed at step'])
        im = picture(name)
        if im is None: bad.append('no picture of the first frame')
        else:
            expect(bad, f'the {words} page is not the calibration frame', im.getpixel((11, 11))[:3], im.getpixel((11, 11))[:3] != (255, 107, 87))
            small = im.resize((64, 48))
            lit = sum(1 for y in range(48) for x in range(64) if max(small.getpixel((x, y))[:3]) > 60)
            expect(bad, f'something is drawn on the {words} page', lit, lit > 20)
        given_back(bad, name, log)
        return bad
    return scene


def tile_closed(name, exe):
    log = run(name, f'{OPEN} {START} --state 8,2 --close-at 13', exe)
    bad = faults(log, ['the tile was closed', 'the run is over: stopped'], never=['failed at step'])
    given_back(bad, name, log)
    return bad


def app_closed(name, exe):
    log = run(name, f'{OPEN} {START} --close-at 8', exe)
    bad = faults(log, ['the app is closed: asking the run to end', 'all that was taken is given back'], never=['failed at step'])
    given_back(bad, name, log)
    return bad


def crash_then_locked(name, exe):
    log = run(name, f'{OPEN} {START} --exit-after 8', exe, part='a run, and the program ends as in a crash')
    bad = faults(log, ['step 12 draw'])
    expect(bad, 'the mark after the crash', 'gone', mark(name))
    log = run(name, f'{OPEN} {START} --signal 3,command,1,1 --close-at 6', exe, part='the next start')
    bad += faults(log, ['the mark of a run is on the unit'], never=['begins', 'step 1 library', 'surface 1'])
    s = states(log)
    expect(bad, 'the next start', s[-1:], s and all(x['locked'] == 1 and x['phase'] == 'idle' and x['longOffered'] == 0 for x in s) and 'Locked' in s[-1]['why'])
    expect(bad, 'the driver display in a locked start', display(log), frames(log) == 0)
    expect(bad, 'the mark in a locked start', 'gone', mark(name))
    log = run(name, f'{OPEN} --signal 2,command,4,0 --signal 3,command,1,0 --signal 8,command,2,0 --close-at 12', exe, part='the lock is cleared by hand')
    bad += faults(log, ['the lock was cleared by hand', 'the short test begins', 'the run is over: stopped'])
    given_back(bad, name, log)
    return bad


FAILS = {'library': 'library', 'function': 'library', 'size': 'surface', 'same': 'surface', 'context': 'context', 'surface': 'window', 'current': 'current', 'swap': 'draw'}


def failing(kind):
    def scene(name, exe):
        log = run(name, f'{OPEN} {START} --signal 9,command,1,1 --close-at 11', exe, fail=kind)
        bad = faults(log, ['the run is over: failed', f'failed at step'], never=['the longer run begins'])
        s = states(log)
        f = [x for x in s if x['phase'] == 'failed']
        expect(bad, 'the step that is named', f[-1:], f and f[-1]['failedAt'] == FAILS[kind] and f[-1]['released'] == 1 and f[-1]['markKept'] == 0 and f[-1]['longOffered'] == 0)
        if kind in ('context', 'surface', 'current', 'swap'): expect(bad, 'the error that is named', f[-1:], f and f[-1]['error'] == 0x3003)
        if kind in ('library', 'function', 'size', 'same', 'context', 'surface', 'current'): expect(bad, 'frames on a display that was never ours', frames(log), frames(log) == 0)
        expect(bad, 'the layer', display(log), ('layer on' in display(log)) == (kind == 'swap'))
        # a swap that fails for good cannot wipe either: the program must say that its picture may still be there
        expect(bad, 'what it says about its picture', f[-1:], f and f[-1]['unwiped'] == (1 if kind == 'swap' else 0))
        expect(bad, 'the picture, which only a swap can wipe', display(log), ('buffers with a picture' in display(log)) == (kind == 'swap'))
        given_back(bad, name, log, drew=False, wiped=kind != 'swap')
        return bad
    return scene


def noflip(name, exe):
    log = run(name, f'{OPEN} {START} --signal 9,command,2,0 --close-at 13', exe, fail='noflip')
    bad = faults(log, ['the run is over: stopped'])
    s = [x for x in states(log) if x['phase'] == 'stopped']
    expect(bad, 'frames that never reach the display are counted as given, not as seen', s[-1:], s and s[-1]['frames'] > 20 and s[-1]['seen'] == 0)
    given_back(bad, name, log)
    return bad


def stuck(name, exe):
    log = run(name, f'{OPEN} {START} --exit-after 16', exe, fail='stuck')
    bad = faults(log, ['no frame for three seconds', 'the run does not end'])
    s = states(log)
    expect(bad, 'a swap that never returns', s[-1:], s and s[-1]['phase'] == 'stuck' and s[-1]['markKept'] == 1 and s[-1]['longOffered'] == 0)
    expect(bad, 'the mark', 'gone', mark(name))
    log = run(name, f'{OPEN} {START} --close-at 5', exe, part='the next start')
    bad += faults(log, ['the mark of a run is on the unit'], never=['begins', 'step 1 library'])
    expect(bad, 'the next start', states(log)[-1:], states(log) and states(log)[-1]['locked'] == 1 and frames(log) == 0)
    return bad


SCENES = {'test': test('a15'), 'test-a9': test('a9'), 'test-navigation': test('a15', nav=3), 'stop-then-long': stop_then_long, 'long-first': long_first,
          'never-started': never_started, 'compass': page(1, 'compass'), 'trip': page(2, 'trip'), 'sport': page(3, 'sport'), 'tile-closed': tile_closed, 'app-closed': app_closed,
          'crash-then-locked': crash_then_locked, **{'fail-' + k: failing(k) for k in FAILS}, 'noflip': noflip, 'stuck': stuck}


def main():
    global SIM
    SIM = slint()
    exe = HERE / 'build/unit/dash.exe'
    if not exe.is_file(): sys.exit('build the program for the unit first: make unit')
    names = [a for a in sys.argv[1:] if not a.startswith('-')] or list(SCENES)
    unknown = [n for n in names if n not in SCENES]
    if unknown: sys.exit(f'no such scene: {", ".join(unknown)}; there are: {", ".join(SCENES)}')
    for n in names:
        shutil.rmtree(OUT / n, ignore_errors=True)
        stage(n, exe)

    def one(n):
        try: return n, SCENES[n](n, OUT / n / 'app' / 'dash.exe')
        except Exception as e:                              # a scene that cannot be judged has not passed
            return n, [f'the scene itself failed: {e!r}']
    with ThreadPoolExecutor(int(os.environ.get('SIM_JOBS', 3))) as pool:
        results = list(pool.map(one, names))
    failed = 0
    for n, bad in results:
        print(('ok    ' if not bad else 'FAIL  ') + n + (' (run twice: the first try ended in the emulator)' if n in AGAIN else ''))
        for b in bad: print('        ' + b)
        failed += bool(bad)
    print(f'\n{len(results) - failed} of {len(results)} scenes pass' + ('' if failed else '. This is an emulated ARM and a played driver display: it says nothing about a car.'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
