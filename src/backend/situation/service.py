"""One application owns the monitor. Historical reviews never publish into the live channel."""

from contextlib import closing
from functools import lru_cache
from pathlib import Path
import json
import os
import subprocess
import threading
import time
import uuid

import reader
import i18n
from . import stream

# The inference buffers are shared by all evaluations, never by HTTP readers.
_evaluation = threading.Lock()
_reviews = threading.Lock()
FACTS = (
    "lv",
    "alive",
    "lastReturn",
    "knownChip",
    "sixSec",
    "fortLoss",
    "keepLoss",
    "opening",
    "merc",
    "boss",
    "wave",
    "eta15",
    "advSpan15",
    "spare15",
    "recover3",
    "recover4",
)
SUPPORTED = set(stream.MAPS.values()) - {"经典恐魔园"}


def blue_on_right(lobby):
    # Lobby.cs enumerates StormPlayers, excluding observers. A spectator can
    # share a custom lobby with a right-side player who also has local replays.
    # Only trust the recording owner's seat, never a configured or familiar ID.
    owners = [p for p in lobby.get("players", ()) if p.get("owner") is True]
    return (len(owners) == 1 and owners[0].get("kind") == "Human"
            and owners[0].get("team") == 1)


def display_page(page, blue_right):
    """Convert map order to blue/red order once, after the model has scored."""
    game = page["games"][0]
    view = dict(game, blueRight=blue_right)
    if blue_right:
        # The first six scores are signed. Performance and threat are pairs.
        view["f"] = [[*(-v for v in f[:6]), f[7], f[6], f[9], f[8]] for f in game["f"]]
        view["facts"] = game["facts"][::-1]
        view["win"] = None if game["win"] is None else 1 - game["win"]
        view["ev"] = [[t, 1 - side, *rest] for t, side, *rest in game["ev"]]
        pairs = ("est", "gain", "grade", "expected", "actual", "defence", "parts")
        view["logs"] = [
            {**row, **{k: row[k][::-1] for k in pairs if row.get(k) is not None}}
            for row in game["logs"]
        ]
    return dict(page, games=[view])


def evaluate(rows, name, version):
    with _evaluation:
        from .core.engine import evaluate as score

        page = score(rows, name, version)
        if not page:
            return None
        game = page["games"][0]
        # Never send input matrices, intermediate predictors or weights to the browser.
        index = {key: page["keys"].index(key) for key in FACTS}
        facts = [[{k: row[i] for k, i in index.items()} for row in team] for team in game["r"]]
        output = {k: game[k] for k in ("key", "map", "win", "end", "ended", "f", "ev", "labels", "logs")}
        output.update(facts=facts, phases=[r[3] for r in game["shared"]])
        return dict(games=[output], dims=page["dims"], reason=page["reason"], account=page["account"])


@lru_cache(maxsize=6)
def _read(path, stamp, title, build, date, indexed_right=False):
    # Read a tracker only from the previously indexed source, never an HTTP path.
    with open(path, "rb") as f:
        if reader.stamp_of(os.fstat(f.fileno())) != stamp:
            raise OSError("录像已更改")
        archive = reader.mpyq.MPQArchive(f, listfile=False)
        blob = archive.read_file("replay.tracker.events")
        # A copied replay may be stored under someone else's account folder.
        # Use the indexed seat only if the original lobby cannot be decoded.
        from live import decode
        blue_right = indexed_right
        try:
            lobby = archive.read_file(stream.LOBBY)
            if lobby:
                blue_right = blue_on_right(decode(lobby))
        except (ValueError, OSError, KeyError, subprocess.SubprocessError):
            pass
    if not blob or len(blob) > 32000000:
        raise ValueError("缺少有效事件记录")
    rows = list(reader.protocol.decode_replay_tracker_events(blob))
    page = evaluate(rows, title, build)
    if not page or reader.stamp_of(os.stat(path)) != stamp:
        raise ValueError("无法核对该局事件")
    page["date"] = date
    return display_page(page, blue_right)


def review(uid):
    with closing(reader.db()) as c:
        sources = c.execute(
            "SELECT path,stamp,payload,owner FROM files WHERE uid=? AND error='' ORDER BY path", (uid,)
        ).fetchall()
    if not sources:
        return {"error": "没有找到该局录像", "hint": "请刷新对局记录。"}
    valid = False
    best = None
    with _reviews:
        for path, stamp, payload, owner in sources:
            date, title, mode, players, build = json.loads(payload)
            name = stream.MAPS.get(title, title)
            if name not in SUPPORTED:
                return {
                    "error": "该地图暂不支持局势分析",
                    "hint": "目前支持快速和联赛地图，乱斗和训练场暂不支持。",
                }
            try:
                if Path(path).suffix.lower() != ".stormreplay" or reader.stamp_of(os.stat(path)) != stamp:
                    continue
                valid = True
                seats = [p[3] for p in players if owner and p[0] == owner]
                page = _read(path, stamp, name, build, date, seats == [1])
                if page["games"][0]["ended"]:
                    return page
                if not best or page["games"][0]["end"] > best["games"][0]["end"]:
                    best = page
            except (ImportError, OSError) as exc:
                if isinstance(exc, ImportError) or getattr(exc, "winerror", 0) in (126, 127, 193):
                    return {
                        "error": "局势组件未能加载",
                        "hint": "请确认程序已经完整解压，使用 64 位版本启动。",
                    }
            except Exception as exc:
                print(i18n.translate("录像分析未完成", i18n.language()), type(exc).__name__, flush=True)
    if best:
        return best
    if valid:
        return {"error": "这局缺少可用的局势事件", "hint": "请检查录像是否完整，或尝试另一场对局。"}
    return {"error": "原录像已移动、修改或删除", "hint": "请在录像管理中检查目录并重新扫描。"}


def idle(enabled):
    return (
        dict(
            enabled=enabled,
            id=uuid.uuid4().hex,
            state="waiting" if enabled else "off",
            label="等待新对局" if enabled else "局势直播已关闭",
            map="",
            frame=None,
            rev="",
            updated=0,
        ),
        b"{}",
    )


class StripHighlights:
    """Short, shared on-air intervals. Frames are five game seconds apart."""
    def __init__(self):
        self.index = None
        self.right = False
        self.last = {}
        self.queue = []

    def update(self, frames, right, now):
        end = len(frames) - 1
        previous = self.index
        self.index = end
        if previous is None or end < previous or right != self.right:
            self.right = right
            self.last.clear()
            self.queue = []
            return []
        self.queue = [item for item in self.queue if item["until"] > now]
        # The game can flush several samples at once. Keep only a recent
        # settlement per metric, and never treat missing values as zero.
        for kind, col in (("threat", 8), ("performance", 6)):
            for i in range(end, max(previous, end - 3), -1):
                after = frames[i][col:col + 2]
                before = frames[i - 1][col:col + 2]
                if None in after or None in before:
                    continue
                delta = [b - a for a, b in zip(before, after)]
                if max(map(abs, delta)) < 10:
                    if col != 8 or i < 3:
                        continue
                    before = frames[i - 3][8:10]
                    if any(None in row[8:10] for row in frames[i - 3:i]):
                        continue
                    change = [b - a for a, b in zip(before, after)]
                    if not any(abs(d) >= 15 and step * d > 0 for d, step in zip(change, delta)):
                        continue
                    delta = change
                side = max(range(2), key=lambda s: abs(delta[s]))
                direction = (side, delta[side] > 0)
                prior = self.last.get(kind)
                if prior and i - prior[0] < 3 and prior[1] == direction:
                    break
                self.last[kind] = (i, direction)
                start = max(now, self.queue[-1]["until"] if self.queue else now)
                event = dict(kind=kind, before=before, after=after, until=start + 3)
                if col == 8:
                    event["trend"] = [r[8:10] for r in frames[max(0, i - 4):i + 1]]
                if not any(item["kind"] == kind for item in self.queue):
                    self.queue.append(event)
                break
        return self.queue.copy()


class Match:
    def __init__(self, folder, emit, finish_local=None):
        self.folder = folder
        self.emit = emit
        self.finish_local = finish_local
        self.local_finished = self.unscored = False
        self.stream = stream.Tracker()
        self.stamps = {}
        self.lobby = self.name = ""
        self.version = 0
        self.blue_right = False
        self.missing = None
        self.payload = b"{}"
        self.highlights = StripHighlights()
        self.status = dict(idle(True)[0], openedAt=0)
        self.publish("loading", "正在读取对局")

    def publish(self, state, label, page=None):
        self.status = dict(self.status, state=state, label=label, map=self.name, blueRight=self.blue_right)
        if page:
            page = display_page(page, self.blue_right)
            g = page["games"][0]
            page["rev"] = uuid.uuid4().hex
            self.payload = reader.dump(page).encode("utf8")
            self.status.update(
                updated=time.time(), rev=page["rev"], frame=g["f"][-1], sec=(len(g["f"]) - 1) * 5
            )
            if state == "live":
                self.status["highlights"] = self.highlights.update(g["f"], self.blue_right, self.status["updated"])
            else:
                self.status.pop("highlights", None)
        self.emit((self.status, self.payload))

    def close(self):
        if self.status["state"] != "ended":
            self.publish("closed", "临时记录已关闭" if self.status["frame"] else "等待新对局")

    def update(self, files, score=True):
        from live import decode

        dirty = score and self.unscored
        v = files[stream.LOBBY]
        if score and v and v[1] and self.stamps.get(stream.LOBBY) != v:
            raw = stream.read_snapshot(self.folder, stream.LOBBY, v)
            try:
                info = decode(raw)
                title = info.get("map", "")
                self.lobby = stream.MAPS.get(title, title)
                self.version = int(info.get("build") or 0)
                self.blue_right = blue_on_right(info)
                dirty = True
            except Exception:
                pass  # Some older lobbies are not supported. Fall back to map events.
            self.stamps[stream.LOBBY] = v
        t = files[stream.TRACKER]
        if t and t[1] and self.stamps.get(stream.TRACKER) != t:
            raw = stream.read_snapshot(self.folder, stream.TRACKER, t)
            if not raw.startswith(self.stream.prefix):
                self.__init__(self.folder, self.emit, self.finish_local)
                return
            self.stamps[stream.TRACKER] = t
            dirty = self.stream.feed(raw) or dirty
        # Stop the local windows before final scoring. OBS still receives its
        # normal final batch and independently timed recap.
        if not self.local_finished and (self.stream.done or self.stream.core_destroyed or
                (self.stream.gate and stream.finalized(self.folder, files))):
            self.local_finished = True
            if self.finish_local:
                self.finish_local(self.status["id"])
        if not dirty:
            return
        # Ctrl+F7 alone needs the match boundary, not continuous model inference.
        self.unscored = not score
        if not score:
            if self.stream.gate and not self.local_finished and not self.status["openedAt"]:
                self.status = dict(self.status, openedAt=time.time())
                self.publish("opening", "已开门，等待首批局势数据")
            return
        m = self.lobby or self.stream.guess()
        if not m:
            return self.publish("loading", "等待识别地图")
        if m not in SUPPORTED:
            return self.publish("unsupported", "当前地图暂不支持局势直播")
        self.name = m
        if not self.stream.gate:
            return self.publish("loading", m + " · 等待开门")
        # A batch may end precisely on GatesOpen. Announce it independently
        # of scoring, which needs at least one later tick. A completed file
        # reappearing after cleanup cannot start a second broadcast.
        if not self.status["openedAt"] and not self.stream.done:
            self.status = dict(self.status, openedAt=time.time())
        page = evaluate(self.stream.events, m, self.version)
        if not page:
            phase = "opening" if self.status["openedAt"] else "loading"
            return self.publish(phase, m + " · 等待完整事件")
        if page["games"][0]["ended"]:
            self.publish("ended", "对局已结束", page)
        else:
            self.publish("live", "局中更新", page)


# Stored independently of the live switch. Never expose the rest of the local settings.
RECAP_LABELS = {
    "overall": "综合局势",
    "performance": "临场发挥",
    "threat": "终局威胁度",
    "level": "等级优势",
    "structures": "建筑优势",
    "lanes": "兵线优势",
    "resources": "资源优势",
    "objective": "机制优势",
}
MAX_RECAP_SECONDS = 3600


def validate_style(value):
    if value not in ("classic", "minimal"):
        raise ValueError("无效的直播样式")
    return value


def load_style(c):
    row = c.execute("SELECT value FROM settings WHERE id='situation_style'").fetchone()
    return "minimal" if row and row[0] == "minimal" else "classic"


def default_recap():
    return {"seconds": 20, "metrics": ["overall", "performance", "threat"]}


def validate_recap(value):
    if not isinstance(value, dict) or set(value) != {"seconds", "metrics"}:
        raise ValueError("回顾设置格式错误")
    seconds, metrics = value["seconds"], value["metrics"]
    if type(seconds) is not int or not 0 <= seconds <= MAX_RECAP_SECONDS:
        raise ValueError("请输入有效秒数")
    if (
        not isinstance(metrics, list)
        or not 1 <= len(metrics) <= len(RECAP_LABELS)
        or not all(isinstance(metric, str) and metric in RECAP_LABELS for metric in metrics)
        or len(metrics) != len(set(metrics))
    ):
        raise ValueError("请选择回顾项目")
    return {"seconds": seconds, "metrics": [key for key in RECAP_LABELS if key in metrics]}


def load_recap(c):
    row = c.execute("SELECT value FROM settings WHERE id='situation_recap'").fetchone()
    if row:
        try:
            return validate_recap(json.loads(row[0]))
        except (ValueError, TypeError):
            pass
    return default_recap()


class Monitor:
    def __init__(self):
        with closing(reader.db()) as c:
            row = c.execute("SELECT value FROM settings WHERE id='situation_live'").fetchone()
            self.recap = load_recap(c)
            self.style = load_style(c)
        self.preview = None
        self.lock = threading.Lock()
        self.changed = threading.Event()
        # Separate event: waking the HUD must not restart the tracker.
        self.local_changed = threading.Event()
        self.finished_id = None
        self.generation = 0
        self.enabled = bool(row and row[0] == "1")
        self.local = False
        self.local_users = set()
        self.snapshot = idle(self.enabled)
        self._latest = self.snapshot

    @staticmethod
    def _match_on_air(status, now):
        if status["state"] == "ended":
            duration = status.get("recap", {}).get("seconds", 0)
            return bool(status.get("openedAt")) and now < status["updated"] + duration
        return status["state"] in ("opening", "live") or (
            status["state"] == "retry" and status.get("frame") is not None
        )

    def state(self):
        with self.lock:
            status = dict(self.snapshot[0], style=self.style)
            if self.preview and time.time() * 1000 >= self.preview["until"]:
                self.preview = None
            # The preview is separate from real scores and never becomes a game.
            return dict(status, preview=self.preview) if self.preview else status

    def configure_style(self, value):
        # Presentation only. Keep the current game, preview and recap clocks intact.
        style = validate_style(value)
        with self.lock:
            with closing(reader.db()) as c, c:
                c.execute("INSERT OR REPLACE INTO settings VALUES ('situation_style',?)", (style,))
            self.style = style
            return {"style": style}

    def preview_command(self, command):
        if not isinstance(command, dict):
            raise ValueError("无效预览指令")
        action = command.get("action")
        with self.lock:
            if action == "stop":
                self.preview = None
                return {"preview": None}
            if action not in ("end", "full"):
                raise ValueError("无效预览指令")
            settings = validate_recap(command.get("settings"))
            if action == "end" and not settings["seconds"]:
                raise ValueError("请先设置回顾时长")
            now = time.time()
            if self._match_on_air(self.snapshot[0], now):
                return {"error": "正在展示真实对局，暂时无法测试"}
            start = round(now * 1000)
            recap_at = start + (8300 if action == "full" else 0)
            self.preview = dict(
                id=uuid.uuid4().hex, start=start, recapAt=recap_at,
                until=recap_at + settings["seconds"] * 1000, settings=settings,
            )
            return {"preview": self.preview}

    def recap_settings(self):
        return dict(settings=self.recap, defaults=default_recap(), labels=RECAP_LABELS, maxSeconds=MAX_RECAP_SECONDS)

    def configure_recap(self, value):
        settings = validate_recap(value)
        with self.lock:
            with closing(reader.db()) as c, c:
                c.execute(
                    "INSERT OR REPLACE INTO settings VALUES ('situation_recap',?)", (reader.dump(settings),)
                )
            self.recap = settings
            return settings

    def _publish(self, pair, generation):
        with self.lock:
            if not (self.enabled or self.local) or self.generation != generation:
                return
            status, payload = pair
            # A saved change applies to the next finish. Do not re-open a completed
            # match or restart an on-air timer when settings change or OBS reloads.
            if status["state"] == "ended":
                status = dict(status, recap=self.recap)
            self._latest = status, payload
            if self.local_users.intersection(('hud', 'hud-key')):
                self.local_changed.set()
            if self.enabled:
                if self._match_on_air(status, time.time()):
                    self.preview = None
                self.snapshot = self._latest

    def local_snapshot(self):
        with self.lock:
            status = self._latest[0]
            if (self.finished_id and status.get("id") == self.finished_id
                    and status["state"] not in ("ended", "closed")):
                return dict(status, state="closed", frame=None), b"{}"
            return self._latest

    def finish_local(self, match_id):
        with self.lock:
            if match_id == self._latest[0].get("id"):
                self.finished_id = match_id
                self.local_changed.set()

    def _update_watch(self, was_active):
        # Both outputs consume a single tracker. Toggling one must not reset
        # the other one's game, clock or partial event buffer.
        active = self.enabled or self.local
        if active != was_active:
            self.generation += 1
            self._latest = idle(active)
            self.local_changed.set()
            self.changed.set()

    def set_local(self, value, source="brief"):
        with self.lock:
            was_active = self.enabled or self.local
            (self.local_users.add if value else self.local_users.discard)(source)
            self.local = bool(self.local_users)
            self._update_watch(was_active)

    def configure(self, value):
        if type(value) is not bool:
            raise ValueError("开关只接受布尔值")
        with self.lock:
            with closing(reader.db()) as c, c:
                c.execute(
                    "INSERT OR REPLACE INTO settings VALUES ('situation_live',?)", ("1" if value else "0",)
                )
            self._set_enabled(value)
            return dict(self.snapshot[0], style=self.style)

    def _set_enabled(self, value):
        if self.enabled != value:
            was_active = self.enabled or self.local
            self.preview = None
            self.enabled = value
            self._update_watch(was_active)
            self.snapshot = self._latest if value else idle(False)

    def reload_preferences(self):
        with self.lock, closing(reader.db()) as c:
            self.recap = load_recap(c)
            self.style = load_style(c)
            self._set_enabled(c.execute("SELECT value FROM settings WHERE id='situation_live'").fetchone() == ('1',))

    def run(self):
        while True:
            with self.lock:
                self.changed.clear()
                generation, enabled = self.generation, self.enabled or self.local
            if not enabled:
                self.changed.wait()
                continue

            def publish(pair):
                self._publish(pair, generation)

            try:
                self.watch(publish)
            except Exception as exc:
                print(i18n.translate("局势监控重试", i18n.language()), type(exc).__name__, flush=True)
                publish((dict(idle(True)[0], state="retry", label="等待游戏写入临时记录"), b"{}"))
                self.changed.wait(2)

    def watch(self, publish):
        active = None
        problem = ""
        previous = stream.inventory(stream.TEMP)
        while not self.changed.is_set():
            slots = stream.inventory(stream.TEMP)
            for path, files in slots.items():
                old = previous.get(path, {})
                if not any(files[k] and files[k] != old.get(k) for k in files):
                    continue
                t = files[stream.TRACKER]
                a = old.get(stream.TRACKER)
                if a and t and a[:2] == t[:2] and files[stream.LOBBY] == old.get(stream.LOBBY):
                    continue
                replaced = a and t and (a[0] != t[0] or t[1] < a[1])
                if active is None or active.folder != path or replaced or active.missing is not None:
                    active = Match(path, publish, self.finish_local)
                elif (
                    (active.status["state"] == "ended" or active.local_finished)
                    and files[stream.LOBBY]
                    and old.get(stream.LOBBY) != files[stream.LOBBY]
                ):
                    active = Match(path, publish, self.finish_local)
            previous = slots
            if active:
                files = slots.get(active.folder)
                if files and (files[stream.TRACKER] or stream.TRACKER not in active.stamps):
                    active.missing = None
                    if active.status["state"] != "ended":
                        try:
                            with self.lock:
                                score = self.enabled or self.local_users != {"hud-key"}
                            active.update(files, score=score)
                            problem = ""
                        except OSError:
                            pass
                        except Exception as exc:
                            active.publish("retry", "等待下一批完整事件")
                            note = i18n.translate("局势事件读取中断", i18n.language())+f" {type(exc).__name__}: {exc}"
                            if note != problem:
                                problem = note
                                print(note, flush=True)
                elif active.missing is None:
                    active.missing = time.monotonic()
                elif time.monotonic() - active.missing > 2:
                    active.close()
                    active = None
            self.changed.wait(0.12 if active else 0.35)
