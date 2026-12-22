"""Fixed-build, read-only adapter for ToME's Minimalist UI. No general memory API."""
import ctypes as c
from ctypes import wintypes as w
from functools import lru_cache
import hashlib
import math
import os
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / ".win/vanilla-run"
EXE = RUN / "t-engine.exe"
BUILD = "d6da7808503366ebb2a412f56c647b36e9f8aee85687ee672818851a0f67964d"
# Win32 1.7.6, main.c, L = lua_open(). For *this* image only.
MAIN_L = 0x498738
MASK = 0xffffffff


class Unavailable(Exception):
    """Fail closed on an absent field, a changed layout or a torn read."""


def require(cond):
    if not cond:
        raise Unavailable()


@lru_cache(64)
def _hash(key):
    # LuaJIT 2.0 lj_str.c. Look up only named keys, never enumerate the heap.
    def mix(x, y, n):
        return ((x ^ y) - ((y << n) | (y >> (32 - n)))) & MASK
    def word(i):
        return struct.unpack_from("<I", key, i)[0]
    n = len(key)
    if n >= 4:
        a, b = word(0), word(n // 2 - 2)
        h = mix(n ^ word(n - 4), b, 14)
        b = (b + word(n // 4 - 1)) & MASK
    else:
        a, b = key[0], key[n // 2]
        h = mix(n ^ key[-1], b, 14)
    return mix(h, mix(b, mix(a, h, 11), 25), 16)


def _u32(buf, offset=0):
    return struct.unpack_from("<I", buf, offset)[0]


def _rounded(n):
    return math.floor((n * 1e6 + 5e5) / 1e6) if n >= 0 else math.ceil((n * 1e6 - 5e5) / 1e6)


class _Frame:
    """GCtab/Node/TValue offsets from src/luajit2/src/lj_obj.h for x86."""

    def __init__(self, read):
        self.read = read
        self.tables = {}

    def _header(self, ptr, kind, size):
        data = self.read(ptr, size)
        require(data[5] == kind)
        return data

    def _field(self, ptr, key):
        if ptr not in self.tables:
            tab = self._header(ptr, 11, 32)
            base, mask = _u32(tab, 20), _u32(tab, 28)
            require(mask <= 65535 and mask & (mask + 1) == 0)
            self.tables[ptr] = base, mask
        base, mask = self.tables[ptr]
        h = _hash(key)
        node = base + (h & mask) * 24
        for _ in range(24):
            if not node:
                return None
            require(base <= node <= base + 24 * mask and (node - base) % 24 == 0)
            # Compare key metadata first. Never read the value of a colliding key.
            addr, tag, nxt = struct.unpack("<III", self.read(node + 8, 12))
            if tag == MASK - 4:
                # A removed mouse area can leave a dead string key in this
                # chain. Ignore that node if its key header is no longer a
                # string. The next pointer and the real key still need all
                # their checks. Never load the value of an unrelated node.
                s = self.read(addr, 16)
                if (s[5] == 4 and _u32(s, 8) == h and _u32(s, 12) == len(key)
                        and self.read(addr + 16, len(key)) == key):
                    val = self.read(node, 8)
                    return None if _u32(val, 4) == MASK else val
            node = nxt
        raise Unavailable()

    def _table(self, ptr, key):
        v = self._field(ptr, key)
        require(v is not None and _u32(v, 4) == MASK - 11)
        return _u32(v)

    def _text(self, ptr, key):
        v = self._field(ptr, key)
        require(v is not None and _u32(v, 4) == MASK - 4)
        a = _u32(v)
        n = _u32(self._header(a, 4, 16), 12)
        require(0 < n <= 160)
        s = self.read(a + 16, n).decode("utf-8")
        require(s.isprintable())
        return s

    def _number(self, ptr, key):
        v = self._field(ptr, key)
        require(v is not None and _u32(v, 4) <= MASK - 13)
        n = struct.unpack("<i" if _u32(v, 4) == MASK - 13 else "<d",
                          v[:4] if _u32(v, 4) == MASK - 13 else v)[0]
        require(math.isfinite(n) and abs(n) <= 1_000_000)
        return n

    def collect(self, image):
        state = _u32(self.read(image + MAIN_L, 4))
        require(self.read(state + 5, 1) == b"\x06")
        env = _u32(self.read(state + 36, 4))
        game = self._table(env, b"game")
        ui = self._table(game, b"uiset")
        hidden = self._field(ui, b"no_ui")
        require(hidden is None or _u32(hidden, 4) == MASK - 1)
        cache = self._table(ui, b"res")
        areas = self._table(self._table(game, b"mouse"), b"areas_name")

        def active(key):
            v = self._field(areas, b"res:" + key)
            return v is not None and _u32(v, 4) == MASK - 11

        # Minimalist.lua unregisters these mouse zones when a resource goes away.
        shield = active(b"shield")
        require(active(b"life") or shield)
        result = {
            "name": self._text(self._table(cache, b"pname"), b"vc"),
            "zone": self._text(game, b"old_zone_name"),
            "level": int(self._number(self._table(cache, b"plevel"), b"vc")),
            # The Windows build rounds the percentage shown by Minimalist.
            "xp": round(self._number(self._table(cache, b"exp"), b"vc") * 100),
        }
        require(1 <= result["level"] <= 100 and 0 <= result["xp"] <= 100)
        for key in (b"life", b"stamina", b"ammo", b"shield"):
            if key != b"life" and not active(key):
                continue
            entry = self._table(cache, key)
            fmt = _rounded if key == b"life" else int
            cur, cap = (fmt(self._number(entry, field)) for field in (b"vc", b"vm"))
            require(cap > 0 or key == b"ammo")
            result[key.decode()] = [cur, cap]
        return result


class _Process(c.Structure):
    _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD),
                ("heap", c.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
                ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD),
                ("name", w.WCHAR * 260)]


class _Module(c.Structure):
    _fields_ = [("size", w.DWORD), ("id", w.DWORD), ("pid", w.DWORD),
                ("global_refs", w.DWORD), ("refs", w.DWORD), ("base", c.c_void_p),
                ("length", w.DWORD), ("handle", w.HMODULE),
                ("name", w.WCHAR * 256), ("path", w.WCHAR * 260)]


def _bind():
    kernel = c.WinDLL("kernel32", use_last_error=True)
    def bind(name, *args, returns=w.BOOL):
        fn = getattr(kernel, name)
        fn.argtypes, fn.restype = args, returns
    bind("CreateToolhelp32Snapshot", w.DWORD, w.DWORD, returns=w.HANDLE)
    bind("Process32FirstW", w.HANDLE, c.POINTER(_Process))
    bind("Process32NextW", w.HANDLE, c.POINTER(_Process))
    bind("Module32FirstW", w.HANDLE, c.POINTER(_Module))
    bind("OpenProcess", w.DWORD, w.BOOL, w.DWORD, returns=w.HANDLE)
    bind("QueryFullProcessImageNameW", w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD))
    bind("ReadProcessMemory", w.HANDLE, c.c_void_p, c.c_void_p, c.c_size_t, c.POINTER(c.c_size_t))
    bind("GetExitCodeProcess", w.HANDLE, c.POINTER(w.DWORD))
    bind("CloseHandle", w.HANDLE)
    return kernel


class HUD:
    """Only the sandboxed original game's path and pinned build may supply HUD data."""

    def __init__(self, memory=True):
        self.k = _bind() if os.name == "nt" else None
        self.memory = memory
        self.handle = self.base = self.pid = None
        self.status = "offline"

    def close(self):
        if self.handle:
            self.k.CloseHandle(self.handle)
        self.handle = self.pid = self.base = None
        self.status = "offline"

    def _find(self):
        k = self.k
        snap = k.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
        if snap == c.c_void_p(-1).value:
            return
        try:
            p = _Process(c.sizeof(_Process))
            ok = k.Process32FirstW(snap, c.byref(p))
            while ok:
                if p.name.lower() == EXE.name:
                    yield p.pid
                ok = k.Process32NextW(snap, c.byref(p))
        finally:
            k.CloseHandle(snap)

    def _attach(self):
        k = self.k
        for pid in self._find():
            query = k.OpenProcess(0x1000, False, pid)
            if not query:
                continue
            try:
                path = c.create_unicode_buffer(1024)
                size = w.DWORD(len(path))
                if not k.QueryFullProcessImageNameW(query, 0, path, c.byref(size)) or Path(path.value) != EXE:
                    continue
                with EXE.open("rb") as f:
                    if hashlib.file_digest(f, "sha256").hexdigest() != BUILD:
                        self.status = "unsupported"
                        return
                self.pid = pid
                self.handle, query = query, None
                if not self.memory:
                    self.status = "disabled"
                    return
                self.status = "unavailable"
                snap = k.CreateToolhelp32Snapshot(0x18, pid)  # SNAPMODULE | SNAPMODULE32
                if snap == c.c_void_p(-1).value:
                    return
                try:
                    m = _Module(c.sizeof(_Module))
                    if not k.Module32FirstW(snap, c.byref(m)) or Path(m.path) != EXE:
                        return
                    h = k.OpenProcess(0x1000 | 0x10, False, pid)  # QUERY_LIMITED | VM_READ
                    if h:
                        k.CloseHandle(self.handle)
                        self.handle, self.base = h, m.base
                finally:
                    k.CloseHandle(snap)
                return
            finally:
                if query:
                    k.CloseHandle(query)

    def _read(self, addr, size):
        require(0x10000 <= addr < 0x100000000 - size and 1 <= size <= 160)
        data, n = c.create_string_buffer(size), c.c_size_t()
        require(self.k.ReadProcessMemory(self.handle, addr, data, size, c.byref(n)) and n.value == size)
        return data.raw

    def poll(self):
        try:
            if self.handle:
                code = w.DWORD()
                if not self.k.GetExitCodeProcess(self.handle, c.byref(code)) or code.value != 259:
                    self.close()
            if self.k and not self.handle:
                self._attach()
            if self.base:
                self.status = "waiting"
                a = _Frame(self._read).collect(self.base)
                require(a == _Frame(self._read).collect(self.base))
                self.status = "ok"
                return a
        except (Unavailable, OSError, UnicodeError, struct.error, ValueError):
            pass
        return None
