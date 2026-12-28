#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Runs build/unit/dash.exe, the real ARM program, in the simulator of AYastrebov's sensus-slint with the driver
display that its DIM Test plays (apps/dim-test/tests/dim_sim.py), scene by scene.

  python3 tests/sim.py                 all scenes; the exit code is 1 if one fails
  python3 tests/sim.py run stuck       only these
  SLINT=/path/to/sensus-slint          where the simulator is; without it: ../sensus-slint beside this project.
                                       The simulator is GPL: it is run where it lies and never copied.

Each scene has a folder in build/sim with its log.txt, the files of its make-believe unit (root/) and the pictures
that the played driver display took (dim/). Needs xvfb-run or a display and the Python packages unicorn and glfw.

The simulator does not load QML: `--signal` plays what main.qml would ask for, and what the program tells main.qml is
printed. The driver display here is a stand-in that answers as its authors read the unit's code: two buffers, a
layer that a flip switches on, and EGL calls that succeed or fail on request.

Three things that Dash asks for since 0.2.1 are not in that simulator: the copy of the layer's memory
(CeSafeCopyMemory) and the car's speed and record (QVICIFCarStat, QVICIFCarSignal). It then answers that there is no
such function, and Dash has to do without. LATER below names them: only for these is that answer no fault, it is
counted, and the scenes that need them are told as not run. A simulator that has them runs every scene.

A pass says that the program takes, draws, wipes and gives back in the order we mean, on an ARM that is emulated. It
says NOTHING about a car: not that a real unit hands out surface 1, shows our frames on the 12.3-inch display, keeps
its navigation and its own display process alive beside us, or survives the swap."""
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
START = '--signal 2,command,1,0'                          # RUN_CMD_START, two seconds after the start
CAR_MARK = f'HDD3/Qt/0x{ID:08X}/data/car.on'
LATER = re.compile(r"stand-in has no (CeSafeCopyMemory|\?\w+@QVICIFCar(Stat|Signal)@@\S+)$")
AGAIN, WITHOUT = [], set()


class NotRun(Exception): pass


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


def run(scene, args, exe, part='', most=120, fail='', nav=0, car=''):
    """one start of the program on the unit of this scene -> its log"""
    root = OUT / scene / 'root'
    env = dict(os.environ, DIM_OUT=str(OUT / scene / 'dim'), DIM_FAIL=fail, DIM_NAV=str(nav), DIM_CAR=car)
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
    later = [ln for ln in lines if ln.startswith('sim: PROBLEM') and LATER.search(ln)]
    WITHOUT.update(LATER.search(ln)[1] for ln in later)
    bad = [ln[:200] for ln in lines if re.search('PROBLEM|problem:|Traceback|access violation', ln) and ln not in later]
    if 'exit code 0\n' not in log: bad.append(([ln for ln in lines if ln.startswith(('exit code', 'the simulator did'))] or ['no exit code'])[-1])
    if not re.search(rf'^sim: \d+ frames, {len(later)} problems$', log, re.M): bad.append(f"no '{len(later)} problems' at the end")
    if re.search(r'lat|lon(?!g)|position (is|at)|\d+\.\d{4,}', '\n'.join(ln for ln in lines if '[dim]' in ln or '[run]' in ln or '[car]' in ln)): bad.append('something like a place in the log of the run')
    return bad + [f'no {t!r} in the log' for t in want if t not in log] + [f'{t!r} in the log' for t in never if t in log]


def expect(bad, what, got, good):
    if not good: bad.append(f'{what}: {got}')


def can_copy(log): return 'has no CeSafeCopyMemory' not in log
def has_car(log): return not re.search('has no .*QVICIFCar', log)


def given_back(bad, scene, log, drew=True, wiped=True, back=True):
    """after a run: the map that was there before is on both buffers again (back; else they are see-through), the surface
    is given back, and the mark is gone. wiped False: the navigation has drawn into its buffers since (they are its own),
    or the scene is about a wipe that fails."""
    d = display(log)
    want = 'with the map from before' if not drew or (back and can_copy(log)) else 'transparent'
    expect(bad, 'the driver display at the end', d, 'surface given back' in d and (f'buffers {want}' in d or not wiped or (not drew and 'buffers transparent' in d)))
    if drew: expect(bad, 'our frames', d, frames(log) > 0)
    if drew and wiped: expect(bad, 'what the screen is told about the map', states(log)[-1].get('restored'), states(log)[-1].get('restored') == int('with the map from before' in d))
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

def drive(cpu, nav=0, fail=''):
    def scene(name, exe):
        log = run(name, f'{OPEN} {START} --signal 22,command,2,0 --close-at 27 --cpu {cpu}', exe, nav=nav, fail=fail)
        bad = faults(log, ['the screen asks: 1, 0', 'a run begins', 'start, until it is asked to stop', 'surface 1: 640 x 480', 'step 12 draw', 'first frame given', 'Stop was tapped',
                           'all that was taken is given back', 'the run is over: stopped'], never=['plain boxes', 'failed at step', 'GraphicsLib.dll is loaded before Start'])
        s = states(log)
        expect(bad, 'before Start', s[:1], s and s[0]['phase'] == 'idle' and s[0]['locked'] == 0 and s[0]['page'] == 0)
        last = s[-1] if s else {}
        expect(bad, 'the end of the run', last, last.get('phase') == 'stopped' and last.get('released') == 1 and last.get('markKept') == 0
               and last.get('plain') == 0 and last.get('error') == 0 and (last.get('w'), last.get('h')) == (640, 480))
        expect(bad, 'frames a second (12 are wanted; the emulator may be slower)', (last.get('frames'), last.get('secs')), last.get('secs', 0) >= 14 and 5 <= last.get('frames', 0) / max(1, last['secs']) <= (13.5 if not nav else 18))
        if nav:   # the navigation flips the same two buffers: it must be noticed, counted and drawn over
            expect(bad, 'the navigation, seen drawing in the second before', last.get('before'), last.get('before', 0) >= 2)
            expect(bad, 'the navigation, noticed while we draw (it draws %d times a second)' % nav, last.get('others'), 3 <= last.get('others', 0) <= nav * (last.get('secs', 0) + 2))     # the emulator paints longer than a frame lasts, and what is drawn meanwhile is covered uncounted
        else:
            expect(bad, 'frames seen on the display', (last.get('seen'), last.get('frames')), last.get('seen', 0) >= last.get('frames', 0) - 2)
            expect(bad, 'a layer that nobody else draws on', (last.get('before'), last.get('others')), last.get('before') == 0 and last.get('others') == 0)
        ends = 3 if fail == 'nocopy' or not can_copy(log) else 6         # three wipes; or three of the known picture, then three of the map (or wipes)
        expect(bad, 'frames the display counted, with those at the end', (frames(log), last.get('frames'), ends), frames(log) == last.get('frames', 0) + ends)
        seconds = re.findall(r'second (\d+): (\d+) frames', log)
        expect(bad, 'a line for each of the first ten seconds', len(seconds), len(seconds) == 10)
        expect(bad, 'the navigation beside us', display(log), (nav > 0) == (not re.search(r' 0 of the navigation', display(log))))
        expect(bad, 'the slowest swap', last.get('swapMs'), 0 < last.get('swapMs', 0) < 500)
        if fail == 'nocopy': bad += faults(log, ['could not be copied: it will not be put back'])
        given_back(bad, name, log, wiped=not nav, back=fail != 'nocopy')
        return bad
    return scene


def again(name, exe):
    log = run(name, f'{OPEN} {START} --signal 7,command,2,0 --signal 11,command,1,0 --signal 17,command,2,0 --close-at 21', exe)
    bad = faults(log, ['Stop was tapped', 'the run is over: stopped'], never=['failed at step'])
    s = states(log)
    ends = [a for a, b in zip(s, s[1:] + [{}]) if a['phase'] == 'stopped' and b.get('phase') != 'stopped']
    expect(bad, 'two runs that were stopped', len(ends), len(ends) == 2 and all(x['released'] == 1 and x['markKept'] == 0 for x in ends) and log.count('a run begins') == 2)
    given_back(bad, name, log)
    return bad


def never_started(name, exe):
    log = run(name, f'{OPEN} --signal 1,command,3,1 --signal 2,command,3,2 --signal 2.5,command,3,3 --signal 3,command,3,0 --state 4,2 --state 5,3 --close-at 7', exe)
    bad = faults(log, never=['begins', 'surface 1', 'step 1 library', '[dim]', '[car]', 'the position is wanted'])
    s = states(log)
    expect(bad, 'the pages that were chosen', sorted({x['page'] for x in s}), sorted({x['page'] for x in s}) == [0, 1, 2, 3])
    expect(bad, 'a start in which Start was never tapped', display(log), frames(log) == 0 and 'layer off' in display(log) and all(x['phase'] == 'idle' for x in s))
    expect(bad, 'the mark', 'there', not mark(name))
    return bad


def frame(name, exe):
    log = run(name, f'{OPEN} --signal 1,command,3,4 {START} --signal 7,command,2,0 --close-at 11', exe)
    bad = faults(log, ['the run is over: stopped'], never=['plain boxes', 'failed at step', '[car]', 'the position is wanted'])
    is_frame_page(bad, name)                              # red, green, blue and yellow corners: neither the colours nor the picture are turned round
    given_back(bad, name, log)
    return bad


def page(n, words):
    def scene(name, exe):
        log = run(name, f'{OPEN} {START} --signal 5,command,3,{n} --signal 14,command,2,0 --close-at 18', exe)       # changed while it draws
        bad = faults(log, ['the run is over: stopped', 'the position is wanted', 'the position is not wanted'], never=['plain boxes', 'failed at step'])
        im = picture(name, 60)
        if im is None: bad.append('no picture of the 60th frame')
        else:
            small = im.resize((64, 48))
            lit = sum(1 for y in range(48) for x in range(64) if max(small.getpixel((x, y))[:3]) > 60)
            expect(bad, f'something is drawn on the {words} page', lit, lit > 20)
            outside = [(x, y) for x, y in ((4, 240), (635, 240), (320, 30), (320, 470), (100, 240), (540, 240)) if max(im.getpixel((x, y))[:3]) > 90]
            expect(bad, f'nothing of the {words} page under the dials', outside, not outside)
        given_back(bad, name, log)
        return bad
    return scene


def hidden(name, exe):
    log = run(name, f'{OPEN} {START} --state 8,2 --signal 16,command,2,0 --close-at 20', exe)
    bad = faults(log, ['the run is over: stopped', 'Stop was tapped'], never=['failed at step'])
    s = [x for x in states(log) if x['phase'] in ('running', 'stopped')]
    expect(bad, 'on the home screen it draws on', s[-1:], s and s[-1]['secs'] >= 9)
    given_back(bad, name, log)
    return bad


def app_closed(name, exe):
    log = run(name, f'{OPEN} {START} --close-at 8', exe)
    bad = faults(log, ['the app is closed: asking the run to end', 'all that was taken is given back'], never=['failed at step'])
    d = display(log)
    expect(bad, 'the display when the app is gone', d, 'surface given back' in d and ('with the map from before' if can_copy(log) else 'transparent') in d)
    expect(bad, 'the mark at the end', 'still there', not mark(name))
    return bad


def crash_then_locked(name, exe):
    log = run(name, f'{OPEN} {START} --exit-after 8', exe, part='a run, and the program ends as in a crash')
    bad = faults(log, ['step 12 draw'])
    expect(bad, 'the mark after the crash', 'gone', mark(name))
    log = run(name, f'{OPEN} {START} --close-at 6', exe, part='the next start')
    bad += faults(log, ['the mark of a run is on the unit'], never=['a run begins', 'step 1 library', 'surface 1'])
    s = states(log)
    expect(bad, 'the next start', s[-1:], s and all(x['locked'] == 1 and x['phase'] == 'idle' for x in s) and 'Locked' in s[-1]['why'])
    expect(bad, 'the driver display in a locked start', display(log), frames(log) == 0)
    expect(bad, 'the mark in a locked start', 'gone', mark(name))
    log = run(name, f'{OPEN} --signal 2,command,4,0 --signal 3,command,1,0 --signal 8,command,2,0 --close-at 12', exe, part='the lock is cleared by hand')
    bad += faults(log, ['the lock was cleared by hand', 'a run begins', 'the run is over: stopped'])
    given_back(bad, name, log)
    return bad


def cut_off(name, exe):
    log = run(name, f'{OPEN} {START} --exit-after 72', exe, part='a run of more than a minute, and the unit is turned off')
    bad = faults(log, ['step 12 draw'])
    f = OUT / name / 'root' / MARK
    expect(bad, 'the mark after a minute', f.read_text() if f.is_file() else 'gone', f.is_file() and f.read_text().startswith('well'))
    log = run(name, f'{OPEN} {START} --signal 6,command,2,0 --close-at 10', exe, part='the next start')
    bad += faults(log, ['it was cut off. Not locked', 'a run begins', 'the run is over: stopped'])
    s = states(log)
    expect(bad, 'the next start', s[:1], s and s[0]['locked'] == 0 and 'cut off' in s[0]['why'])
    given_back(bad, name, log)
    return bad


def car(name, exe):
    log = run(name, f'{OPEN} {START} --signal 22,command,2,0 --close-at 26', exe)
    if not has_car(log): raise NotRun
    bad = faults(log, ['[car] asked: 3', '[car] a speed came', 'range 412 (0)', 'the speed is wanted', 'the speed is not wanted', 'nobody listens for the speed', 'the run is over: stopped'], never=['failed at step'])
    expect(bad, 'the record in the log: a line when it changes, not one a second', log.count('[car] doors'), log.count('[car] doors') == 2)
    expect(bad, 'the mark of the first questions, after they went well', 'still there', not (OUT / name / 'root' / CAR_MARK).is_file())
    im = picture(name, 60)
    if im is None: bad.append('no picture of the 60th frame')
    else:
        green = sum(1 for x in range(0, 640, 2) for y in range(80, 404, 2) if im.getpixel((x, y))[:3] == (0x97, 0xff, 0x4a))
        expect(bad, 'the speed becomes light, green points on the sport page', green, green > 100)
    given_back(bad, name, log)
    return bad


def car_ends_it(name, exe):
    log = run(name, f'{OPEN} {START} --close-at 12', exe, part="the car's record ends the program", car='dies')
    if not has_car(log): raise NotRun
    bad = [] if 'the car record ends the app' in log else ['the record was never read']
    expect(bad, 'the mark of the question', 'gone', (OUT / name / 'root' / CAR_MARK).is_file())
    log = run(name, f'{OPEN} --signal 2,command,4,0 --signal 3,command,1,0 --signal 10,command,2,0 --close-at 14', exe, part='the next start does without', car='dies')
    bad += faults(log, ['not asked in this start', 'the position is wanted', 'the run is over: stopped'], never=['[car] asked', 'the car record ends the app'])
    given_back(bad, name, log)
    return bad


FAILS = {'library': 'library', 'function': 'library', 'size': 'surface', 'same': 'surface', 'context': 'context', 'surface': 'window', 'current': 'current', 'swap': 'draw'}


def failing(kind):
    def scene(name, exe):
        log = run(name, f'{OPEN} {START} --close-at 11', exe, fail=kind)
        bad = faults(log, ['the run is over: failed', f'failed at step'])
        s = states(log)
        f = [x for x in s if x['phase'] == 'failed']
        expect(bad, 'the step that is named', f[-1:], f and f[-1]['failedAt'] == FAILS[kind] and f[-1]['released'] == 1 and f[-1]['markKept'] == 0)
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
    expect(bad, 'a swap that never returns', s[-1:], s and s[-1]['phase'] == 'stuck' and s[-1]['markKept'] == 1)
    expect(bad, 'the mark', 'gone', mark(name))
    log = run(name, f'{OPEN} {START} --close-at 5', exe, part='the next start')
    bad += faults(log, ['the mark of a run is on the unit'], never=['a run begins', 'step 1 library'])
    expect(bad, 'the next start', states(log)[-1:], states(log) and states(log)[-1]['locked'] == 1 and frames(log) == 0)
    return bad


SCENES = {'cut-off': cut_off, 'run': drive('a15'), 'run-a9': drive('a9'), 'navigation': drive('a15', nav=3), 'no-copy': drive('a15', fail='nocopy'), 'again': again,
          'never-started': never_started, 'frame': frame, 'range': page(1, 'range'), 'trip': page(2, 'trip'), 'compass': page(3, 'compass'), 'hidden': hidden, 'app-closed': app_closed,
          'car': car, 'car-ends-it': car_ends_it, 'crash-then-locked': crash_then_locked, **{'fail-' + k: failing(k) for k in FAILS}, 'noflip': noflip, 'stuck': stuck}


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
        except NotRun: return n, None
        except Exception as e:                              # a scene that cannot be judged has not passed
            return n, [f'the scene itself failed: {e!r}']
    with ThreadPoolExecutor(int(os.environ.get('SIM_JOBS', 3))) as pool:
        many = dict(pool.map(one, [n for n in names if n != 'navigation']))
    # by itself: it counts what is seen between two frames, and an emulator that shares the processor has no time left there
    results = [(n, one(n)[1] if n == 'navigation' else many[n]) for n in names]
    failed = left = 0
    for n, bad in results:
        if bad is None: left += 1; print('--    ' + n + ': NOT RUN, this simulator has no stand-in for what it is about'); continue
        print(('ok    ' if not bad else 'FAIL  ') + n + (' (run twice: the first try ended in the emulator)' if n in AGAIN else ''))
        for b in bad: print('        ' + b)
        failed += bool(bad)
    if WITHOUT: print('\nThis simulator has no ' + ', '.join(sorted(WITHOUT)) + ': Dash did without.')
    print(f'\n{len(results) - failed - left} of {len(results)} scenes pass' + (f', {left} not run' if left else '') + ('' if failed else '. This is an emulated ARM and a played driver display: it says nothing about a car.'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
