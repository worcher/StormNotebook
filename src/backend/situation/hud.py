import ctypes
import math
import json
import threading
import time
from contextlib import closing
import reader
import i18n

DEFAULT = dict(enabled=False, width=352, opacity=90, x=24, y=120)


def live_frame(status, now):
    if status.get('state') == 'live' and status.get('frame'):
        age = now - status['updated']
        if 0 <= age < 60:
            return status['frame'], int(age)
    return None, 0


def board_note(edit, frame, age, lang):
    if edit:
        return i18n.translate('调整中' if frame else '示例', lang)
    return f"{age} {i18n.translate('秒前', lang)}" if age >= 40 else ''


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


class Hud:
    def __init__(self, monitor):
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
        drag = []
        last = None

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
            nonlocal last, next_check, lang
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
            frame, age = live_frame(status, time.time()) if cfg['enabled'] else (None, 0)
            right = bool(status.get('blueRight'))
            expired = bool(cfg['enabled'] and status.get('state') == 'live'
                           and status.get('frame') and not frame)
            note = board_note(edit, frame, age, lang)
            view = (frame, note, right, lang, expired)
            if not edit and not frame:
                cancel()
                if last:
                    root.withdraw()
                    last = None
                return
            if drag and edit:
                if not expired or (last and last[1:] == view):
                    return
            else:
                cancel()
            if last == (cfg, *view):
                return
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
            if expired:
                canvas.delete('all')
                canvas.create_text(width/2, width*120/352, width=width*.85, justify='center',
                                   fill='#e7eef9', font=('Microsoft YaHei UI', -round(width/24)),
                                   text=i18n.translate('数据已过期，等待游戏继续写入', lang))
            elif (not last or prev['width'] != width or prev['edit'] != edit
                    or last[1:] != view):
                draw(canvas, width/352, frame or [24,2,13,-4,33,72,47,35,0,0],
                     note, right, lang)
            last = cfg, *view

        refresh()
        root.mainloop()


def draw(c, s, v, note, blue_right=False, lang='zh-CN'):
    def tr(key):
        return i18n.translate(key, lang)

    # Values are always in blue/red order. Mirror geometry only.
    def screen_x(x):
        return (352-x if blue_right else x)*s

    # Match Math.round in widget.js without mutating the shared snapshot.
    v = [None if value is None else math.floor(value + 0.5) for value in v]
    c.delete('all')
    blue, red, white, rail = '#55c7ff', '#ff727b', '#e7eef9', '#2b3546'

    def label(x,y,value,size,color=white):
        family = 'Bahnschrift' if isinstance(value, int) else 'Microsoft YaHei UI'
        c.create_text(screen_x(x),y*s,text=value,fill=color,font=(family,-round(size*s),'bold'))

    def bar(x,y,w,color,h=5):
        if w:
            c.create_rectangle(screen_x(x),(y-h/2)*s,screen_x(x+w),(y+h/2)*s,fill=color,outline='')

    bar(0,32,352,'#111c2c',64)
    # Keep the title and age fixed when the teams swap sides.
    c.create_text(176*s,11*s,text='◉  '+tr('综合局势'),fill=white,
                  font=('Microsoft YaHei UI',-round(13*s),'bold'))
    label(30,30,tr('蓝方'),16,blue)
    label(322,30,tr('红方'),16,red)
    if note:
        c.create_text(350*s,6*s,text=note,anchor='e',fill='#ffd478',
                      font=('Microsoft YaHei UI',-round(8*s),'bold'))
    n = v[0]
    magnitude = abs(n)
    tone = blue if n>0 else red if n else white
    label(176,38,magnitude,28,tone)
    edge = 144 if magnitude == 100 else 151 if magnitude > 9 else 158
    for j in range(math.ceil(magnitude/20)):
        center = edge - j*10
        points = []
        for dx,dy in ((4,-9),(-1,-9),(-7,0),(-1,9),(4,9),(-2,0)):
            x = center+dx
            points.extend((screen_x(x if n>0 else 352-x), (38+dy)*s))
        c.create_polygon(*points,fill=tone,outline='')
    bar(12,58,328,rail,6)
    bar(176,58,-1.64*n,blue if n>0 else red,6)
    bar(175,58,2,white,10)
    for i,title in enumerate(['等级','建筑','兵线','资源','机制']):
        y = 77+i*20
        label(176,y,tr(title),11 if lang=='en' else 13)
        bar(42,y,109,rail)
        bar(201,y,109,rail)
        n = v[i+1]
        if n:
            color = blue if n>0 else red
            label(25 if n>0 else 327,y,abs(n),16,color)
            bar(151 if n>0 else 201,y,-1.09*n,color)
    for y in (169,202):
        bar(12,y,328,rail,1)
    label(176,185,tr('临场发挥'),11 if lang=='en' else 14)
    label(176,222,tr('终局威胁度'),12 if lang=='en' else 14)
    for i,color in enumerate((blue,red)):
        x,sign = (26,1) if not i else (326,-1)
        for j,y,length in [(6,185,62),(8,225,78)]:
            n = v[j+i]
            size = (21 if j==6 else 25) - (2 if n==100 else 0)
            label(x,y if j==6 else 220,n if n is not None else '–',
                  size,color if n is not None else '#718098')
            start = x+sign*(44 if j==6 else 25)
            bar(start,y,sign*length,rail)
            bar(start,y,sign*length*(n or 0)/100,color)
            if j==6:
                bar(start+sign*31,y,1,white,8)
                if n is not None:
                    grade = sum(n>=t for t in (36,45,56,65))
                    label(x+sign*28,y,'↓↘→↗↑'[grade],16,'#9ba9ba' if grade==2 else color)
