import ctypes
import json
import threading
import time
from contextlib import closing
import reader
import i18n
from .hud_renderer import Renderer

DEFAULT = dict(enabled=False, width=352, opacity=90, x=24, y=120)


def live_frame(status, now):
    if status.get('state') == 'live' and status.get('frame'):
        age = now - status['updated']
        if 0 <= age < 60:
            return status['frame'], int(age)
    return None, 0


def screens(user):
    from ctypes import wintypes
    rectangles = []
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
                                 ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    @callback
    def collect(monitor, dc, rect, data):
        r = rect.contents
        rectangles.append((r.left, r.top, r.right, r.bottom))
        return True

    user.EnumDisplayMonitors(None, None, collect, 0)
    return rectangles


def overlay_request(status, cfg, now, lang):
    frame, age = live_frame(status, now) if cfg['enabled'] else (None, 0)
    if not frame and not cfg['edit']:
        return None
    sample = not frame
    if sample and cfg['enabled'] and status.get('state') == 'live' and status.get('frame'):
        # Do not replace stale scores with fictitious ones during a live match.
        return None
    values = frame or [24, 2, 13, -4, 33, 72, 47, 35, 0, 0]
    notice = ('示例' if sample else '调整中') if cfg['edit'] else ''
    state = dict(frame=list(values), blueRight=bool(status.get('blueRight')),
                 updated=status['updated'] if frame else 0, notice=notice,
                 rev=status.get("rev") or json.dumps(values))
    # Keep the page's late-data caption current even on unchanged frames.
    return lang, cfg['width'], state, age if age >= 40 else 0


class Hud:

    def close(self):
        if self.renderer:
            self.renderer.close()

    def __init__(self, monitor):
        self.renderer = Renderer()
        self.monitor = monitor
        self.lock = threading.RLock()
        self.cfg = DEFAULT.copy()
        self.until = 0
        self.reload()

    def reload(self):
        with self.lock, closing(reader.db()) as db:
            row = db.execute("SELECT value FROM settings WHERE id='score_hud'").fetchone()
            cfg = DEFAULT.copy()
            if row:
                try:
                    cfg.update(self.validate(json.loads(row[0])))
                except (TypeError, ValueError):
                    pass
            self.cfg = cfg
            self.draft_until = 0
            self.monitor.set_local(cfg['enabled'], 'hud')

    @staticmethod
    def validate(data):
        if not isinstance(data, dict) or data.keys() - DEFAULT.keys():
            raise ValueError
        for key, val in data.items():
            low, high = {'width': (220, 704), 'opacity': (10, 100)}.get(key, (-65536, 65536))
            if key == 'enabled':
                if type(val) != bool:
                    raise ValueError
            elif type(val) != int or not low <= val <= high:
                raise ValueError
        return data

    def command(self, data=None):
        with self.lock:
            if data:
                if not isinstance(data, dict):
                    raise ValueError
                preview = data.pop('preview', False)
                if preview:
                    if set(data) != {'width','opacity'}:
                        raise ValueError
                    self.draft = self.validate(data.copy())
                    self.draft_until = time.monotonic()+5
                    if time.monotonic() < self.until:
                        self.until = time.monotonic()+120
                    data = {}
                edit = data.pop('edit', None)
                if data:
                    cfg = self.cfg | self.validate(data)
                    with closing(reader.db()) as db, db:
                        db.execute("INSERT OR REPLACE INTO settings VALUES ('score_hud',?)", (json.dumps(cfg),))
                    self.cfg = cfg
                    if 'width' in data or 'opacity' in data:
                        self.draft_until = 0
                    self.monitor.set_local(cfg['enabled'], 'hud')
                if edit is not None:
                    self.until = time.monotonic() + 120 if edit else 0
            result = dict(self.cfg, desktop=getattr(self, 'desktop', None),
                          edit=time.monotonic() < self.until)
            if time.monotonic() < getattr(self, 'draft_until', 0):
                result.update(self.draft)
            if result['desktop']:
                result['x'], result['y'] = self.position(result)
            result['renderFailed'] = bool(self.renderer and self.renderer.failed)
            return result

    def position(self, cfg):
        left, top, width, height = self.desktop
        w = cfg['width']
        h = round(w*240/352)
        x, y = cfg['x'], cfg['y']
        monitors = getattr(self, 'monitors', None) or [(left, top, left+width, top+height)]
        # Choose the smallest displacement that fits the window on a real screen.
        candidates = [(max(l, min(x, r-w)), max(t, min(y, b-h)))
                      for l, t, r, b in monitors]
        return min(candidates, key=lambda p: (p[0]-x)**2 + (p[1]-y)**2)

    def run(self):
        import tkinter as tk
        user = ctypes.windll.user32
        user.SetThreadDpiAwarenessContext(-4)
        root = tk.Tk()
        root.withdraw()
        root.overrideredirect(True)
        root.attributes('-topmost', True)
        canvas = tk.Canvas(root, highlightthickness=0, bg='#0d1420')
        canvas.pack(fill='both', expand=True)
        root.update_idletasks()
        hwnd = user.GetParent(root.winfo_id())
        image = None
        item = canvas.create_image(0, 0, anchor='nw')
        drag = []
        last = None
        waiting_since = None

        pending = None
        destination = None

        def move(x, y, width):
            user.SetWindowPos(hwnd, -1, x, y, width, round(width*240/352), 16)

        def press(e):
            if self.command()['edit']:
                drag[:] = [e.x, e.y]
                canvas.grab_set()

        def flush():
            nonlocal pending
            pending = None
            if drag:
                user.SetWindowPos(hwnd, 0, *destination, 0, 0, 0x15)

        def motion(e):
            nonlocal pending, destination
            if drag:
                destination = self.position(dict(width=canvas.winfo_width(),
                    x=e.x_root-drag[0], y=e.y_root-drag[1]))
                if pending is None:
                    pending = root.after(8, flush)

        def cancel():
            nonlocal pending
            if pending is not None:
                root.after_cancel(pending)
                pending = None
            if drag:
                canvas.grab_release()
                drag.clear()

        def release(e):
            nonlocal last
            if drag:
                motion(e)
                cancel()
                x, y = destination
                user.SetWindowPos(hwnd, 0, x, y, 0, 0, 0x15)
                self.command(dict(x=x, y=y, edit=True))
                # The native window is already in place. Avoid re-mapping on drop.
                if last:
                    last[0].update(x=x, y=y)

        canvas.bind('<Button-1>', press)
        canvas.bind('<B1-Motion>', motion)
        canvas.bind('<ButtonRelease-1>', release)
        canvas.bind('<Button-3>', lambda e: self.command(dict(edit=False)))

        next_check = 0
        lang = 'zh-CN'

        def refresh():
            nonlocal last, next_check, lang, image, waiting_since
            now = time.monotonic()
            if now >= next_check:
                next_check = now + 1
                lang = i18n.language()
                with self.lock:
                    self.desktop = tuple(user.GetSystemMetrics(i) for i in range(76, 80))
                    self.monitors = screens(user)
            cfg = self.command()
            edit = cfg['edit']
            root.after(16 if edit or time.monotonic() < getattr(self, 'draft_until', 0) else 80, refresh)
            status = self.monitor.local_snapshot()[0]
            request = overlay_request(status, cfg, time.time(), lang)
            renderer = self.renderer
            renderer.submit(request)
            result = renderer.result
            if drag and edit and request and not renderer.failed:
                return
            cancel()
            if not request or renderer.failed or not result or result[0] != request:
                # Keep the previous valid picture for short paint delays, never
                # across lock transitions or after expiry / end of the match.
                if waiting_since is None:
                    waiting_since = now
                if last and (not request or renderer.failed or last[0]['edit'] != edit
                             or now - waiting_since > 1):
                    root.withdraw()
                    last = None
                    image = None
                return
            waiting_since = None
            if last and last[0] == cfg and last[1] is result:
                return
            if not last or last[1] is not result:
                image = tk.PhotoImage(data=result[1], format='PPM')
                canvas.itemconfigure(item, image=image)
            prev = last[0] if last else {}
            if prev.get('opacity') != cfg['opacity']:
                root.attributes('-alpha', cfg['opacity']/100)
            if prev.get('edit') != edit:
                canvas.configure(cursor='fleur' if edit else '')
                style = user.GetWindowLongW(hwnd, -20) | 0x8080080
                user.SetWindowLongW(hwnd, -20, style & ~32 if edit else style | 32)
            width = cfg['width']
            if prev.get("width") != width:
                root.geometry(f"{width}x{round(width*240/352)}+{max(0,cfg['x'])}+{max(0,cfg['y'])}")
                root.update_idletasks()
            if not last:
                root.deiconify()
                root.update_idletasks()
            if any(prev.get(k) != cfg[k] for k in ('width','x','y')):
                move(cfg['x'], cfg['y'], width)
            last = cfg, result

        refresh()
        root.mainloop()
