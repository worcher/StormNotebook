import ctypes
import json
import threading
import time
from contextlib import closing
import reader

DEFAULT = dict(enabled=False, width=352, opacity=90, x=24, y=120)


class Hud:
    def __init__(self, monitor):
        self.monitor = monitor
        self.lock = threading.RLock()
        self.cfg = DEFAULT.copy()
        self.until = 0
        with closing(reader.db()) as db:
            row = db.execute("SELECT value FROM settings WHERE id='score_hud'").fetchone()
        if row:
            try:
                self.cfg.update(self.validate(json.loads(row[0])))
            except (TypeError, ValueError):
                pass
        monitor.set_local(self.cfg['enabled'], 'hud')

    def validate(self, data):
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
        return (max(left, min(cfg['x'], left+width-w)),
                max(top, min(cfg['y'], top+height-h)))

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

        def refresh():
            nonlocal last

            self.desktop = tuple(user.GetSystemMetrics(i) for i in range(76, 80))
            cfg = self.command()
            edit = cfg['edit']
            root.after(16 if edit or time.monotonic() < getattr(self, 'draft_until', 0) else 80, refresh)
            status = self.monitor.local_snapshot()[0]
            frame = status.get('frame') if cfg['enabled'] and status['state']=='live' else None
            age = max(0, int(time.time()-status.get('updated', 0))) if frame else 0
            if not edit and not frame:
                cancel()
                if last:
                    root.withdraw()
                    last = None
                return
            if drag and edit:
                return
            cancel()
            if last == (cfg, frame, age):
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
            if (not last or prev['width'] != width or prev['edit'] != edit
                    or last[1:] != (frame, age)):
                draw(canvas, width/352, frame or [24,2,13,-4,33,72,47,35,0,0],
                     ('调整中' if frame else '示例') if edit else f'{age} 秒前')
            last = cfg, frame, age

        refresh()
        root.mainloop()


def draw(c, s, v, note):
    c.delete('all')
    blue, red, white, rail = '#55c7ff', '#ff727b', '#e7eef9', '#2b3546'

    def label(x,y,value,size,color=white):
        c.create_text(x*s,y*s,text=value,fill=color,font=('Microsoft YaHei UI',-round(size*s),'bold'))

    def bar(x,y,w,color,h=5):
        if w:
            c.create_rectangle(x*s,(y-h/2)*s,(x+w)*s,(y+h/2)*s,fill=color,outline='')

    bar(0,32,352,'#111d2c',64)
    label(176,14,'◉  综合局势',14)
    label(26,30,'蓝方',16,blue)
    label(324,30,'红方',16,red)
    label(322,7,note,8,'#ffd478')
    n = v[0]
    label(176,37,('« ' if n>0 else '')+str(abs(n))+(' »' if n<0 else ''),27,blue if n>0 else red if n else white)
    bar(12,58,328,rail,6)
    bar(176,58,-1.64*n,blue if n>0 else red,6)
    bar(175,58,2,white,10)
    for i,title in enumerate(['等级','建筑','兵线','资源','机制']):
        y = 77+i*20
        label(176,y,title,13)
        bar(42,y,109,rail)
        bar(201,y,109,rail)
        n = v[i+1]
        if n:
            color = blue if n>0 else red
            label(25 if n>0 else 327,y,abs(n),15,color)
            bar(151 if n>0 else 201,y,-1.09*n,color)
    for y in (169,202):
        bar(12,y,328,rail,1)
    label(176,185,'临场发挥',14)
    label(176,222,'终局威胁度',14)
    for i,color in enumerate((blue,red)):
        x,sign = (26,1) if not i else (326,-1)
        for j,y,length in [(6,185,62),(8,225,78)]:
            n = v[j+i]
            label(x,y if j==6 else 220,n if n is not None else '–',19,color)
            start = x+sign*(44 if j==6 else 25)
            bar(start,y,sign*length,rail)
            bar(start,y,sign*length*(n or 0)/100,color)
            if j==6:
                bar(start+sign*31,y,1,white,8)
                if n is not None:
                    label(x+sign*28,y,'↓↘→↗↑'[sum(n>=t for t in (36,45,56,65))],16,color)
