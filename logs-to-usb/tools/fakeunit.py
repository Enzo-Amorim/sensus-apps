# SPDX-License-Identifier: MIT
"""A make-believe head unit for the app's logic on a PC: folders and files in memory, the way core/lg.h asks for them,
and the logic itself (build/pc/liblogs.so) behind a few plain methods. The tests, the preview and the screen tests
use it. Names are compared without regard to case, as the unit's disks do; "\\" separates.

    unit = Unit()
    unit.file(r'\\HDD3\\homebrew\\logs\\Weather\\view.log', b'...')
    unit.folder(r'\\UH10')
    app = Logic(unit)
    app.beat(shown=True); app.run()          # looks for logs
    app.command(1); app.run()                # saves
    app.state()                              # what the screen is told

Faults, all off at first:
    unit.open_error[path] = 32               the file cannot be opened
    unit.read_error[path] = (after, 23)      reading it fails after that many bytes
    unit.grows[path] = b'more'               it gets longer every time its end is reached (as a log that is written)
    unit.write_room = 5000                   bytes that the sticks still take; then error 112
    unit.write_error = 21                    every write fails with this error
    unit.create_error[path] = 5              this file or folder cannot be made
    unit.no_seek = True
    unit.flush_error = 1117                  every flush fails;  unit.flush_error_of[path] = 1117: that of one file
"""
import ctypes as C
import fnmatch
import os
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
LIB = HERE / 'build/pc/liblogs.so'
U16P = C.POINTER(C.c_uint16)
U32P = C.POINTER(C.c_uint32)


class Found(C.Structure):
    _fields_ = [('name', C.c_uint16 * 260), ('size', C.c_uint32), ('size_high', C.c_uint32), ('folder', C.c_int)]


class Env(C.Structure):
    _fields_ = [
        ('log', C.CFUNCTYPE(None, C.c_char_p)),
        ('find', C.CFUNCTYPE(C.c_void_p, U16P, C.POINTER(Found))),
        ('next', C.CFUNCTYPE(C.c_int, C.c_void_p, C.POINTER(Found))),
        ('find_end', C.CFUNCTYPE(None, C.c_void_p)),
        ('is_folder', C.CFUNCTYPE(C.c_int, U16P)),
        ('open', C.CFUNCTYPE(C.c_void_p, U16P, U32P, U32P, U32P)),
        ('seek', C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint32)),
        ('read', C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p, C.c_uint32, U32P, U32P)),
        ('create', C.CFUNCTYPE(C.c_void_p, U16P, U32P)),
        ('write', C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p, C.c_uint32, U32P)),
        ('flush', C.CFUNCTYPE(C.c_int, C.c_void_p, U32P)),
        ('close', C.CFUNCTYPE(None, C.c_void_p)),
        ('folder', C.CFUNCTYPE(C.c_int, U16P, U32P)),
        ('clock', C.CFUNCTYPE(C.c_uint32)),
    ]


def wide(p):
    """a 0-ended UTF-16 text at a pointer -> str; a half of a pair that stands alone stays what it is"""
    units = []
    for i in range(2000):
        if not p[i]: break
        units.append(p[i])
    return b''.join(u.to_bytes(2, 'little') for u in units).decode('utf-16-le', 'surrogatepass')


def units(text): return list(memoryview(text.encode('utf-16-le', 'surrogatepass')).cast('H'))


class Unit:
    def __init__(self, clock=1798422607):
        self.nodes = {'': ('', None)}                    # path in small letters -> (its name as written, bytes or None for a folder)
        self.order = ['']
        self.clock = clock
        self.handles, self.next_handle = {}, 16
        self.open_error, self.read_error, self.create_error, self.grows = {}, {}, {}, {}
        self.write_room, self.write_error, self.no_seek, self.flush_error = None, 0, False, 0
        self.flush_error_of = {}
        self.lines, self.made, self.read_opened, self.finds, self.broken = [], [], [], [], []
        self.written, self.nexts = 0, 0

    # ---- for the tests: what the unit holds
    def folder(self, path):
        parts = [p for p in path.split('\\') if p]
        for i in range(1, len(parts) + 1):
            p = '\\' + '\\'.join(parts[:i])
            if p.lower() not in self.nodes: self.nodes[p.lower()] = (parts[i - 1], None); self.order.append(p.lower())
        return self

    def file(self, path, data=b''):
        self.folder(path.rsplit('\\', 1)[0])
        if path.lower() not in self.nodes: self.order.append(path.lower())
        self.nodes[path.lower()] = (path.rsplit('\\', 1)[1], bytes(data))
        return self

    def is_dir(self, path): return path.lower() in self.nodes and self.nodes[path.lower()][1] is None
    def data(self, path): return self.nodes[path.lower()][1]
    def has(self, path): return path.lower() in self.nodes

    def below(self, path):
        """every path under a folder, as written"""
        low = path.lower().rstrip('\\') + '\\'
        return [self.real(p) for p in self.order if p.startswith(low)]

    def real(self, low):
        parts, out = [p for p in low.split('\\') if p], ''
        for i in range(1, len(parts) + 1): out += '\\' + self.nodes['\\' + '\\'.join(parts[:i])][0]
        return out

    def children(self, folder):
        low = folder.lower().rstrip('\\')
        return [p for p in self.order if p and p.rsplit('\\', 1)[0] == low]

    # ---- what core/lg.h asks for
    def handle(self, thing):
        self.next_handle += 8
        self.handles[self.next_handle] = thing
        return self.next_handle

    def put(self, found, low):
        name, data = self.nodes[low]
        u = units(name)[:259]
        for i, v in enumerate(u): found.contents.name[i] = v
        found.contents.name[len(u)] = 0
        size = len(data) if data is not None else 0
        found.contents.size, found.contents.size_high, found.contents.folder = size & 0xFFFFFFFF, size >> 32, int(data is None)

    def e_find(self, pattern, found):
        p = wide(pattern)
        self.finds.append(p)
        if '\\' not in p: self.broken.append(f'find({p!r}): no folder'); return None
        folder, mask = p.rsplit('\\', 1)
        if folder.lower() not in self.nodes or self.nodes[folder.lower()][1] is not None: return None
        left = [c for c in self.children(folder) if fnmatch.fnmatchcase(self.nodes[c][0].lower(), mask.lower().replace('[', '[[]'))]
        if not left: return None
        self.put(found, left.pop(0))
        return self.handle(['find', left])

    def e_next(self, h, found):
        self.nexts += 1
        left = self.handles[h][1]
        while left:
            low = left.pop(0)
            if low in self.nodes: self.put(found, low); return 1
        return 0

    def e_find_end(self, h):
        if self.handles.pop(h, None) is None: self.broken.append('find_end of something that is not open')

    def e_is_folder(self, path): return int(self.is_dir(wide(path)))

    def e_open(self, path, size, high, error):
        p = wide(path)
        self.read_opened.append(p)
        if p.lower() in {k.lower() for k in self.open_error}:
            error[0] = {k.lower(): v for k, v in self.open_error.items()}[p.lower()]
            return None
        if p.lower() not in self.nodes or self.nodes[p.lower()][1] is None: error[0] = 2; return None
        data = self.nodes[p.lower()][1]
        size[0], high[0] = len(data) & 0xFFFFFFFF, len(data) >> 32
        return self.handle(['read', p.lower(), 0])

    def e_seek(self, h, where):
        if self.no_seek: return 0
        self.handles[h][2] = where
        return 1

    def e_read(self, h, to, cap, got, error):
        _, low, at = self.handles[h]
        data = self.nodes[low][1]
        fault = {k.lower(): v for k, v in self.read_error.items()}.get(low)
        if fault and at >= fault[0]: error[0] = fault[1]; return 0
        if fault: cap = min(cap, fault[0] - at)
        if at >= len(data) and low in {k.lower() for k in self.grows}:
            data += {k.lower(): v for k, v in self.grows.items()}[low]
            self.nodes[low] = (self.nodes[low][0], data)
        part = data[at:at + cap]
        C.memmove(to, part, len(part))
        got[0] = len(part)
        self.handles[h][2] = at + len(part)
        return 1

    def refused(self, p):
        return {k.lower(): v for k, v in self.create_error.items()}.get(p.lower(), 0)

    def e_create(self, path, error):
        p = wide(path)
        up = p.rsplit('\\', 1)[0]
        if self.refused(p): error[0] = self.refused(p); return None
        if p.lower() in self.nodes: error[0] = 80; return None
        if not self.is_dir(up): error[0] = 3; return None
        if self.write_error: error[0] = self.write_error; return None
        self.made.append(('file', p))
        self.file(p, b'')
        return self.handle(['write', p.lower()])

    def e_write(self, h, data, n, error):
        thing = self.handles.get(h)
        if not thing or thing[0] != 'write': self.broken.append('write to something that is not open for it'); error[0] = 6; return 0
        if self.write_error: error[0] = self.write_error; return 0
        if self.write_room is not None and n > self.write_room: error[0] = 112; return 0
        if self.write_room is not None: self.write_room -= n
        low = thing[1]
        self.nodes[low] = (self.nodes[low][0], self.nodes[low][1] + C.string_at(data, n))
        self.written += n
        return 1

    def e_flush(self, h, error):
        thing = self.handles.get(h)
        if not thing or thing[0] != 'write': self.broken.append('flush of something that is not open for writing'); error[0] = 6; return 0
        if self.flush_error: error[0] = self.flush_error; return 0
        one = {k.lower(): v for k, v in self.flush_error_of.items()}.get(thing[1])
        if one: error[0] = one; return 0
        return 1

    def e_close(self, h):
        if self.handles.pop(h, None) is None: self.broken.append('close of something that is not open')

    def e_folder(self, path, error):
        p = wide(path)
        up = p.rsplit('\\', 1)[0]
        if self.refused(p): error[0] = self.refused(p); return 0
        if p.lower() in self.nodes: error[0] = 183; return 0
        if not self.is_dir(up): error[0] = 3; return 0
        if self.write_error: error[0] = self.write_error; return 0
        self.made.append(('folder', p))
        self.folder(p)
        return 1

    def env(self):
        fields = dict(Env._fields_)
        self.keep = Env(log=fields['log'](lambda line: self.lines.append(line.decode('utf-8', 'replace'))),
                        find=fields['find'](self.e_find), next=fields['next'](self.e_next), find_end=fields['find_end'](self.e_find_end),
                        is_folder=fields['is_folder'](self.e_is_folder), open=fields['open'](self.e_open), seek=fields['seek'](self.e_seek),
                        read=fields['read'](self.e_read), create=fields['create'](self.e_create), write=fields['write'](self.e_write),
                        flush=fields['flush'](self.e_flush), close=fields['close'](self.e_close), folder=fields['folder'](self.e_folder),
                        clock=fields['clock'](lambda: self.clock))
        return self.keep


class Logic:
    """the app's logic with a make-believe unit. One at a time: the logic keeps its state in the library."""
    def __init__(self, unit, lib=None):
        import json
        self.json = json
        self.unit = unit
        self.lib = C.CDLL(str(lib or os.environ.get('LOGS_LIB') or LIB))
        self.lib.lg_state_json.restype = C.c_char_p
        self.lib.lg_init(C.byref(unit.env()))
        self.steps = 0

    def beat(self, shown=True): self.lib.lg_beat(int(shown))
    def command(self, what, value=0): self.lib.lg_command(what, value)
    def busy(self): return bool(self.lib.lg_busy())
    def step(self): self.lib.lg_step(); self.steps += 1
    def text(self): return self.lib.lg_state_json().decode('utf-8')
    def state(self): return self.json.loads(self.text())

    def run(self, most=200000):
        """steps until the logic rests -> how many it took"""
        n = 0
        while self.busy():
            if n >= most: raise RuntimeError(f'the logic did not come to rest in {most} steps')
            self.step(); n += 1
        return n

    def save(self):
        self.command(1)
        self.run()
        return self.state()


def sample(unit=None):
    """a unit as the preview and the pictures show it"""
    u = unit or Unit()
    logs = '\\HDD3\\homebrew\\logs\\'
    for app, files in (('Homebrew', {'view.log': 23145, 'service.log': 28999, 'service.1.log': 51200}), ('Weather', {'view.log': 8200, 'view.1.log': 9100}),
                       ('IHUeMMCD', {'view.log': 448169}), ('LogsToUSB', {'view.log': 1900})):
        for name, size in files.items(): u.file(logs + app + '\\' + name, (name.encode() + b' line\r\n') * (size // (len(name) + 7) + 1))
    for n in (1, 2, 3): u.file(f'\\HDD3\\Qt\\0x000000B9\\data\\out\\view-000{n}.log', b'[car] line\r\n' * 900 * n)
    u.file('\\HDD3\\Qt\\0x000000C1\\data\\store.log', b'store\r\n' * 4000)
    u.file('\\HDD3\\Qt\\0x000000C1\\data\\view.log', b'view\r\n' * 3000)
    u.file('\\HDD3\\Qt\\0x000000C1\\app\\SPAppstore.exe', b'MZ')
    u.file('\\Temp\\SPAppstore.log', b'host\r\n' * 100)
    u.folder('\\UH10')
    return u
