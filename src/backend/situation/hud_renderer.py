"""Latest-only exchange between the notebook page and the native image window."""
import secrets
import threading
import time


class Renderer:
    def __init__(self):
        self.changed = threading.Condition()
        self.request = self.result = self.ticket = None
        self.deadline = self.started = self.contact = 0
        self.stopped = False

    @property
    def failed(self):
        with self.changed:
            now = time.monotonic()
            return bool(self.request and (now - max(self.started, self.contact) > 6
                        or (self.result is None and now - self.started > 6)))

    def submit(self, request):
        with self.changed:
            if request == self.request:
                return
            self.request = request
            self.started = time.monotonic()
            self.result = self.ticket = None
            self.changed.notify_all()

    def next_frame(self, timeout=3):
        """Only one tab paints each revision. Reassign stalled work after 2s."""
        with self.changed:
            end = time.monotonic() + timeout
            while not self.stopped:
                now = self.contact = time.monotonic()
                if self.request and self.result is None:
                    if not self.ticket or now >= self.deadline:
                        self.ticket = secrets.token_hex(16)
                        self.deadline = now + 2
                        lang, width, state, _ = self.request
                        return dict(ticket=self.ticket, lang=lang, width=width,
                                    height=round(width*240/352), state=state)
                remaining = end - now
                if remaining <= 0:
                    return dict(idle=not self.request)
                self.changed.wait(remaining)
            return dict(idle=True)

    def accept(self, ticket, pixels):
        with self.changed:
            if not self.request or not self.ticket or ticket != self.ticket:
                return False
            width = self.request[1]
            height = round(width*240/352)
            if len(pixels) != width*height*3:
                raise ValueError('Invalid frame size')
            # Never decode an arbitrary user-supplied image format in Tk.
            header = f'P6\n{width} {height}\n255\n'.encode('ascii')
            self.result = self.request, header + pixels
            self.ticket = None
            self.contact = time.monotonic()
            return True

    def close(self):
        with self.changed:
            self.stopped = True
            self.changed.notify_all()
