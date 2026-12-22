"""Loopback-only dashboard, isolated from the game input helper."""
from ctypes import wintypes as w
import ctypes as c
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
import time
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen
import webbrowser
from recordings import IMAGES
from runner import URL, WORK, Monitor, dump

HERE = Path(__file__).resolve().parent
HOST = urlsplit(URL)
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css"), "/mark.svg": ("mark.svg", "image/svg+xml")}


def capture(pid):
    """One game-only image on user request. No desktop fallback or file writes."""
    from PIL import Image
    if not pid:
        return
    u, g = c.windll.user32, c.windll.gdi32
    windows = []

    @c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def visit(hwnd, _):
        p, box = w.DWORD(), w.RECT()
        u.GetWindowThreadProcessId(hwnd, c.byref(p))
        if p.value == pid and u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd):
            u.GetClientRect(hwnd, c.byref(box))
            if 800 <= box.right <= 4096 and 480 <= box.bottom <= 2400:
                windows.append((hwnd, box.right, box.bottom))
        return True

    u.EnumWindows(visit, 0)
    if len(windows) != 1:
        return
    hwnd, width, height = windows[0]
    dc = u.GetDC(hwnd)
    mem = g.CreateCompatibleDC(dc)
    bm = g.CreateCompatibleBitmap(dc, width, height)
    orig = g.SelectObject(mem, bm)
    try:
        p = w.DWORD()
        u.GetWindowThreadProcessId(hwnd, c.byref(p))
        if p.value != pid or not bm or not u.PrintWindow(hwnd, mem, 3):
            return
        buf = c.create_string_buffer(width * height * 4)
        if g.GetBitmapBits(bm, len(buf), buf) != len(buf):
            return
        img = Image.frombuffer("RGB", (width, height), buf.raw, "raw", "BGRX", 0, 1)
        if not img.getbbox():
            return
        dst = io.BytesIO()
        img.save(dst, "PNG", compress_level=1)
        return dst.getvalue()
    finally:
        g.SelectObject(mem, orig)
        g.DeleteObject(bm)
        g.DeleteDC(mem)
        u.ReleaseDC(hwnd, dc)


class Cache:
    def __init__(self, monitor):
        self.cv = threading.Condition()
        self.camera = threading.Lock()
        self.monitor = monitor
        self.frame = None
        self.frame_pid = None
        self.frame_time = self.last = 0
        self.pid = None
        self.cursor = ""
        self.refresh()

    def refresh(self):
        monitor = self.monitor
        # The monitor only mutates on this thread. Hand HTTP workers immutable bytes.
        if monitor.cursor != self.cursor:
            panel = dump(monitor.panel()).encode()
            live = dump(monitor.observe()).encode()
            with self.cv:
                self.panel, self.live = panel, live
                self.cursor = monitor.cursor
                self.pid = monitor.connected
                self.last = time.monotonic()
                self.cv.notify_all()
        else:
            self.last = time.monotonic()

    def read(self, live, after):
        with self.cv:
            if after and after == self.cursor:
                self.cv.wait_for(lambda: self.cursor != after, timeout=1.5)
            if time.monotonic() - self.last > 3:
                return 503, b"{}"
            if not live and self.cursor == after:
                return 204, b""
            return 200, self.live if live else self.panel

    def picture(self):
        with self.camera:
            pid = self.pid
            if not pid or time.monotonic() - self.last > 3:
                return
            if time.monotonic() - self.frame_time >= .9 or self.frame_pid != pid:
                try:
                    self.frame = capture(pid)
                except (OSError, ImportError, ValueError):
                    self.frame = None
                self.frame_time, self.frame_pid = time.monotonic(), pid
            if self.pid == pid:
                return self.frame


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, code, data=b"", mime="text/plain"):
        try:
            self.send_response(code)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", mime + ("; charset=utf-8" if mime.startswith("text/") else ""))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                             "img-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            if data:
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_GET(self):
        if (self.headers.get("Host") != HOST.netloc or self.headers.get("Origin", URL) != URL
                or self.headers.get("Sec-Fetch-Site") == "cross-site" and self.path != "/"):
            return self.send(403)
        path = urlsplit(self.path)
        cache = self.server.cache
        if path.path in ASSETS:
            name, mime = ASSETS[path.path]
            return self.send(200, (HERE / name).read_bytes(), mime)
        if path.path == "/health":
            return self.send(200, b"tome-observer-v1")
        if path.path in ("/api/panel", "/api/live"):
            after = parse_qs(path.query).get("after", [""])[0]
            code, data = cache.read(path.path == "/api/live", after)
            return self.send(code, data, "application/json")
        if path.path in IMAGES:
            return self.send(200, IMAGES[path.path].read_bytes(), "image/png")
        if path.path == "/frame":
            frame = cache.picture()
            return self.send(200 if frame else 204, frame or b"", "image/png")
        self.send(404)


def serve(open_browser, memory):
    if open_browser:
        try:
            with urlopen(URL + "/health", timeout=.6) as f:
                if f.read(32) == b"tome-observer-v1":
                    webbrowser.open(URL)
                    return
        except OSError:
            pass
    WORK.mkdir(exist_ok=True, parents=True)
    stop = WORK / "stop"
    with ThreadingHTTPServer((HOST.hostname, HOST.port), Endpoint) as server:
        stop.unlink(missing_ok=True)
        monitor = Monitor(memory=memory)
        monitor.step()
        server.cache = Cache(monitor)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        if open_browser:
            webbrowser.open(URL)
        try:
            while not stop.exists():
                monitor.step()
                server.cache.refresh()
                time.sleep(.1)
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            monitor.close()
