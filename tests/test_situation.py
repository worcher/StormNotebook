"""Offline integration checks. No installed game or real replay library required."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src/backend'), str(ROOT)]
import reader
import live
import migration
from situation import service, stream
from situation.core import engine
from situation.core.predict import model
from situation.core.state import MAPS
import numpy as np


class SituationTest(unittest.TestCase):
    def test_strip_highlights(self):
        match = service.Match(Path("test"), lambda _: None)
        frames = []

        def feed(now, perf, threat):
            frames.append([0]*6 + perf + threat)
            game = dict(f=frames, facts=[[], []], win=None, ev=[], logs=[])
            with patch.object(service.time, "time", return_value=now):
                match.publish("live", "", {"games": [game]})
            return match.status["highlights"]

        self.assertEqual(feed(100, [None, None], [0, 0]), [])
        self.assertEqual(feed(105, [51, 47], [5, 3]), [])
        self.assertEqual(feed(110, [60, 38], [9, 6]), [])
        both = feed(115, [70, 26], [15, 7])
        self.assertEqual([h["kind"] for h in both], ["threat", "performance"])
        self.assertEqual([h["until"] for h in both], [118, 121])
        self.assertEqual(both[0]["trend"], [[0, 0], [5, 3], [9, 6], [15, 7]])
        self.assertEqual(both[0]["before"], [0, 0])
        self.assertEqual(both[1]["before"], [60, 38])
        self.assertEqual(both[1]["after"], [70, 26])
        self.assertEqual(feed(120, [70, 26], [33, 7]), [both[1]])
        self.assertEqual(feed(125, [70, 26], [34, 7]), [])
        drop = feed(130, [70, 26], [24, 7])
        self.assertEqual(drop[0]["before"], [34, 7])
        self.assertEqual(drop[0]["after"], [24, 7])
        self.assertEqual(feed(135, [70, 26], [24, 7]), [])

    def test_strip_batches_and_direction(self):
        cues = service.StripHighlights()
        frames = [[0]*6 + [20, 30, 0, 3]]
        self.assertEqual(cues.update(frames, False, 100), [])
        frames += [[0]*6 + [33, 30, 3, 2], [0]*6 + [33, 30, 3, 1]]
        alerts = cues.update(frames, False, 110)
        self.assertEqual(alerts[0]["after"], [33, 30])
        self.assertEqual(cues.update(frames, False, 111), alerts)
        self.assertEqual(cues.update(frames, False, 113), [])
        self.assertEqual(cues.update(frames, True, 114), [])
        frames.append([0]*6 + [19, 35, 3, 40])
        self.assertEqual(len(cues.update(frames, True, 115)), 2)
        self.assertEqual(cues.update(frames, False, 116), [])
        self.assertEqual(cues.update(frames[:1], False, 117), [])

    def test_player_and_observer_seats(self):
        left = dict(team=0, kind="Human", owner=True)
        right = dict(team=1, kind="Human", owner=True)
        self.assertTrue(service.blue_on_right(dict(players=[right, dict(left, owner=False)])))
        for players in ([left], [dict(right, owner=False)], [], [left, right],
                        [dict(right, kind="Observer")], [dict(right, kind="Unknown")]):
            self.assertFalse(service.blue_on_right(dict(players=players)))

    def test_right_player_display(self):
        frame = [31, -1, 0, 3, 4, -5, 62, None, 15, 90]
        log = dict(est=[2, 3], actual=[[1, 2], [3, 4]], gain=[3, 7], defence=[.2, .3],
                   grade=[45, 70], expected=[[2, 0], [1, 2]], parts=[[1, 2, 3], [4, 5, 6]])
        game = dict(f=[frame], facts=[[dict(lv=11)], [dict(lv=13)]], win=1,
                    ev=[[15, 0, 2, 1.0, 1, ""], [30, 1, 8, 0., -1, ""]],
                    logs=[log, dict(log, actual=None, gain=None, defence=None)])
        original = json.dumps(game)
        page = dict(games=[game])
        view = service.display_page(page, True)["games"][0]
        self.assertEqual(view["f"][0], [-31, 1, 0, -3, -4, 5, None, 62, 90, 15])
        self.assertEqual(view["win"], 0)
        self.assertEqual([e[1] for e in view["ev"]], [1, 0])
        self.assertEqual(view["facts"][0][0]["lv"], 13)
        self.assertIsNone(view["logs"][1]["gain"])
        for key, value in log.items():
            self.assertEqual(view["logs"][0][key], value[::-1])
        self.assertEqual(json.dumps(game), original)
        self.assertEqual(service.display_page(page, False)["games"][0]["f"], [frame])

    def test_live_perspective_after_late_lobby(self):
        outputs = []
        match = service.Match(Path("test"), outputs.append)
        match.stream.gate = True
        match.lobby = "巨龙镇"
        frame = [25, 15, 2, 3, 4, 5, 45, 56, 7, 10]
        original = dict(games=[dict(f=[frame], ended=False, win=None, facts=[[], []], ev=[], logs=[])])
        with (patch.object(stream, "read_snapshot", return_value=b"lobby"),
              patch.object(service, "evaluate", return_value=original),
              patch.object(live, "decode") as decode):
            for i, seat in enumerate([True, False], start=1):
                decode.return_value = dict(map="巨龙镇", players=[
                    dict(id="private-id", name="private-name", team=1, kind="Human", owner=seat)])
                match.update({stream.LOBBY: (1, i, i), stream.TRACKER: None})
                status, data = outputs[-1]
                view = json.loads(data)["games"][0]
                self.assertEqual(status["blueRight"], seat)
                self.assertEqual(view["blueRight"], seat)
                self.assertEqual(status["frame"], view["f"][-1])
                self.assertEqual(status["frame"][0], -25 if seat else 25)
                self.assertNotIn(b"private", data)
                self.assertNotIn("private", json.dumps(status))
        self.assertNotEqual(outputs[0][0]["rev"], outputs[1][0]["rev"])

    def test_toggle_and_missing_review(self):
        with tempfile.TemporaryDirectory() as d, patch.object(reader, "BASE", Path(d)):
            first = service.Monitor()
            self.assertFalse(first.enabled)
            with self.assertRaises(ValueError):
                first.configure(1)
            session = first.configure(True)["id"]
            other = service.Monitor()
            self.assertTrue(other.enabled)
            self.assertNotEqual(session, first.configure(False)["id"])
            self.assertEqual(first.snapshot[1], b"{}")
            self.assertFalse(service.Monitor().enabled)
            self.assertIn("error", service.review("0" * 24))

    def test_pregame_hide_migration(self):
        self.assertEqual(live.DEFAULT["seconds"], 30)
        for old in [None, 0, 20, 45, 90]:
            with self.subTest(old=old), tempfile.TemporaryDirectory() as d, patch.object(reader, "BASE", Path(d)):
                if old is not None:
                    settings = dict(live.DEFAULT, seconds=old, enabled=False, scope="current")
                    with closing(reader.db()) as db, db:
                        db.execute("INSERT INTO settings VALUES ('live', ?)", (reader.dump(settings),))
                watcher = live.Watcher(None, {}, None)
                self.assertEqual(watcher.config["seconds"], 30 if old in (45, None) else old)
                if old is not None:
                    self.assertFalse(watcher.config["enabled"])
                    self.assertEqual(watcher.config["scope"], "current")
                watcher.configure(dict(watcher.config, seconds=30))
                watcher.configure(dict(watcher.config, seconds=45))
                self.assertEqual(live.load_config()["seconds"], 45)

    def test_overlay_style(self):
        with tempfile.TemporaryDirectory() as d, patch.object(reader, "BASE", Path(d)):
            monitor = service.Monitor()
            self.assertEqual(monitor.state()["style"], "classic")
            preview = monitor.preview_command(dict(action="full", settings=service.default_recap()))
            self.assertEqual(monitor.configure_style("minimal"), {"style": "minimal"})
            self.assertEqual(monitor.state()["preview"], preview["preview"])
            self.assertFalse(monitor.enabled)
            self.assertEqual(service.Monitor().state()["style"], "minimal")
            for invalid in (False, None, "anything", ["classic"], {"style": "minimal"}):
                with self.assertRaises(ValueError):
                    monitor.configure_style(invalid)
            self.assertEqual(monitor.configure(True)["style"], "minimal")
            packet = dict(state="live", id="active", rev="r", frame=[0]*10), b"{}"
            monitor._publish(packet, monitor.generation)
            monitor.configure_style("classic")
            self.assertEqual(monitor.snapshot, packet)
            self.assertEqual(monitor.local_snapshot(), packet)
            self.assertEqual(monitor.state()["style"], "classic")
            self.assertEqual(service.Monitor().style, "classic")
            self.assertEqual(monitor.recap, service.default_recap())
            old = {"situation_style": "minimal"}
            self.assertEqual(migration.preferences(old, {}), old)
            self.assertEqual(migration.preferences(old, {"situation_style": "classic"}), {})
            self.assertEqual(migration.preferences({"situation_style": "invalid"}, {}), {})
            with closing(reader.db()) as c, c:
                c.execute("UPDATE settings SET value='invalid' WHERE id='situation_style'")
            self.assertEqual(service.Monitor().style, "classic")
            service.Monitor().configure_style("minimal")
            monitor.reload_preferences()
            self.assertEqual(monitor.state()["style"], "minimal")

    def test_recap_preferences(self):
        with tempfile.TemporaryDirectory() as d, patch.object(reader, "BASE", Path(d)):
            monitor = service.Monitor()
            defaults = {"seconds": 20, "metrics": ["overall", "performance", "threat"]}
            self.assertEqual(monitor.recap, defaults)
            for seconds in (True, 2.5, -1, 3601, "20"):
                with self.assertRaises(ValueError):
                    monitor.configure_recap(dict(defaults, seconds=seconds))
            for metrics in ([], "overall", [{}], ["overall", "overall"], ["players"]):
                with self.assertRaises(ValueError):
                    monitor.configure_recap(dict(defaults, metrics=metrics))
            self.assertEqual(service.Monitor().recap, defaults)
            chosen = {"seconds": 12, "metrics": ["threat", "level", "lanes", "resources"]}
            monitor.configure_recap(chosen)
            self.assertEqual(service.Monitor().recap, chosen)
            self.assertFalse(monitor.enabled)
            monitor.configure(True)
            terminal = dict(state="ended", rev="test", updated=10)
            monitor._publish((terminal, b"{}"), monitor.generation)
            monitor.configure_recap(dict(defaults, seconds=0))
            self.assertEqual(monitor.snapshot[0]["recap"], chosen)
            self.assertEqual(service.Monitor().recap["seconds"], 0)
            self.assertTrue(service.Monitor().enabled)

    def test_shared_preview_and_live_priority(self):
        with tempfile.TemporaryDirectory() as d, patch.object(reader, "BASE", Path(d)):
            monitor = service.Monitor()
            cmd = {"action": "full", "settings": {"seconds": 2, "metrics": ["threat"]}}
            with patch.object(service.time, "time", return_value=100):
                preview = monitor.preview_command(cmd)["preview"]
                self.assertEqual(monitor.state()["preview"], preview)
                self.assertEqual(preview["recapAt"], 108300)
                self.assertEqual(preview["until"], 110300)
                self.assertFalse(monitor.enabled)
                self.assertEqual(monitor.snapshot[1], b"{}")
                self.assertNotIn("preview", service.Monitor().state())
                self.assertEqual(monitor.recap, service.default_recap())
            with patch.object(service.time, "time", return_value=111):
                self.assertNotIn("preview", monitor.state())
            monitor.configure(True)
            monitor.preview_command(dict(cmd, action="end"))
            monitor.preview_command({"action": "stop"})
            self.assertNotIn("preview", monitor.state())
            monitor.preview_command(cmd)
            real = dict(state="opening", id="real")
            monitor._publish((real, b"{}"), monitor.generation)
            self.assertEqual(monitor.state(), dict(real, style="classic"))
            self.assertIn("error", monitor.preview_command(cmd))
            monitor.preview_command({"action": "stop"})
            self.assertEqual(monitor.state(), dict(real, style="classic"))
            finished = dict(state="ended", openedAt=80, updated=100)
            with patch.object(service.time, "time", return_value=104):
                monitor._publish((finished, b"{}"), monitor.generation)
                self.assertIn("error", monitor.preview_command(cmd))
            with patch.object(service.time, "time", return_value=121):
                self.assertIn("preview", monitor.preview_command(cmd))
                monitor.configure(False)
                self.assertNotIn("preview", monitor.state())

    def test_supported_maps_and_models(self):
        self.assertEqual(set(MAPS), service.SUPPORTED)
        for k in ("create", "convert", "travel", "more45_broad", "more45_push"):
            predictor = model(k)
            result = predictor.predict(np.zeros((3, len(predictor.feature_name()))))
            self.assertEqual(result.shape, (3,))
            self.assertTrue(np.isfinite(result).all())
            self.assertEqual(result[0], result[2])
        self.assertIsNone(engine.evaluate([], "未知地图", 0))

    def test_portable_models_match_full_exports(self):
        from tools.release import inference_tree
        from situation.core import predict

        with tempfile.TemporaryDirectory() as folder:
            for file in predict.MODEL.glob("*.txt"):
                original = model(file.stem)
                compact = inference_tree(file.read_bytes())
                (Path(folder) / file.name).write_bytes(compact)
                with patch.object(predict, "MODEL", Path(folder)):
                    portable = predict.Predictor(file.stem)
                self.assertEqual(original.names, portable.names)
                self.assertEqual(original.binary, portable.binary)
                for attr in ("roots", "columns", "cut", "left", "right", "leaves"):
                    self.assertTrue(np.array_equal(getattr(original, attr), getattr(portable, attr)), file.name)

    def test_partial_record(self):
        def records(part):
            if part == b"abc":
                yield dict(_bits=16, _gameloop=12, m_eventName=b"GatesOpen")
                raise stream.TruncatedError()
            self.assertEqual(part, b"cd")
            yield dict(_bits=16, _gameloop=8, m_eventName=b"Altar Captured")

        with patch.object(stream.protocol, "decode_replay_tracker_events", records):
            tracker = stream.Tracker()
            tracker.feed(b"abc")
            self.assertEqual(tracker.prefix, b"ab")
            tracker.feed(b"abcd")
            self.assertEqual(tracker.tick, 20)
            self.assertTrue(tracker.gate)
            self.assertEqual(tracker.guess(), "末日塔")
            self.assertEqual(len(tracker.events), 2)

    def test_only_open_after_gate(self):
        packets = []
        match = service.Match(Path("TempWriteReplay"), packets.append)
        match.lobby = "巨龙镇"

        def records(blob):
            for code in blob:
                event = {1: b"GatesOpen", 3: b"EndOfGame"}.get(code, b"")
                yield dict(_gameloop=4, _bits=8, m_eventName=event)

        def score(rows, m, build):
            if len(rows) < 3:
                return None
            return {"games": [dict(f=[[0] * 10], ended=len(rows) == 4)]}

        def feed(n):
            files = {stream.LOBBY: None, stream.TRACKER: (1, n, 0)}
            with patch.object(stream, "read_snapshot", return_value=bytes(range(n))):
                match.update(files)
            return packets[-1][0]

        with (
            patch.object(stream.protocol, "decode_replay_tracker_events", records),
            patch.object(service, "evaluate", side_effect=score) as evaluate,
        ):
            before = feed(1)
            self.assertEqual(before["state"], "loading")
            self.assertEqual(before["openedAt"], 0)
            evaluate.assert_not_called()
            opening = feed(2)
            self.assertEqual(opening["state"], "opening")
            self.assertGreater(opening["openedAt"], 0)
            self.assertIsNone(opening["frame"])
            playing = feed(3)
            self.assertEqual(playing["state"], "live")
            self.assertEqual(playing["openedAt"], opening["openedAt"])
            end = feed(4)
            self.assertEqual(end["state"], "ended")
            self.assertEqual(end["id"], playing["id"])
            match.close()
            self.assertIs(packets[-1][0], end)
            # A second observation of the entire finished file must not restart the HUD.
            match = service.Match(Path("TempWriteReplay"), packets.append)
            match.lobby = "巨龙镇"
            self.assertEqual(feed(4)["openedAt"], 0)


    def test_public_fields(self):
        names = list(service.FACTS) + ["private"]
        row = [0] * len(names)
        game = dict(
            key="example",
            map="诅咒谷",
            win=None,
            end=5,
            ended=False,
            f=[],
            ev=[],
            labels=[],
            logs=[],
            r=[[row], [row]],
            shared=[[1, 1, 1, 0, 1]],
            w=[1],
            p=[2],
        )
        data = dict(keys=names, games=[game], dims=[], reason=[], account=[])
        with patch.object(engine, "evaluate", return_value=data):
            page = service.evaluate([], game["map"], 0)
        public = page["games"][0]
        self.assertFalse({"r", "shared", "w", "p"} & public.keys())
        self.assertNotIn("private", public["facts"][0][0])
        for file in ("analysis.js", "analysis.html"):
            text = (ROOT / "src/web/situation" / file).read_text("utf8")
            self.assertNotIn("模型输入", text)
            self.assertNotIn("权重", text)


def fixture_uid(i):
    """运行时拼出模拟账号 ID，避免发布检查把测试数据当成真实账号。"""
    return f"1-Hero-1-{i}"


class PartyStateTest(unittest.TestCase):
    """组队三态：组号、确认单排 0、未知 None；未知和 AI 不显示单排标记。"""

    @staticmethod
    def player(uid, team=0, party="missing", name=None, kind="Human", owner=False):
        p = {"id": uid, "name": name or uid, "team": team, "owner": owner,
             "kind": kind, "hero": ""}
        if party != "missing":
            p["party"] = party
        return p

    @staticmethod
    def block(name, solo=False):
        """构造只含昵称和可选单排标记的大厅片段。"""
        b = name.encode()
        prefix = bytearray(15)
        if solo:
            prefix[9], prefix[10], prefix[14] = 0x40, 0x00, 0x20
        return bytes(prefix) + bytes([len(b)]) + b

    def test_parties_three_states(self):
        players = [
            self.player(fixture_uid(1), party=42),
            self.player(fixture_uid(2), party=42),
            self.player(fixture_uid(3), party=None),
            self.player(fixture_uid(4), party=0),
            self.player(fixture_uid(5)),
            self.player("", party=None, kind="Computer"),
        ]
        raw = (self.block(fixture_uid(3), True) + self.block(fixture_uid(4), True) +
               self.block(fixture_uid(5), False))
        groups = live.parties(raw, players)
        self.assertEqual(groups[fixture_uid(1)], groups[fixture_uid(2)])
        self.assertGreater(groups[fixture_uid(1)], 0)
        self.assertEqual(groups[fixture_uid(3)], 0)
        self.assertEqual(groups[fixture_uid(4)], 0)
        self.assertNotIn(fixture_uid(5), groups)
        self.assertNotIn("", groups)

    def test_summary_keeps_unknown_and_ai_blank(self):
        players = [
            self.player(fixture_uid(1), party=None, owner=True),
            self.player(fixture_uid(2), party=None),
            self.player(fixture_uid(3)),
            self.player(fixture_uid(4), team=1, party=99, name="Same#1234"),
            self.player(fixture_uid(5), team=1, party=99, name="Same#1234"),
            self.player("", team=1, party=None, kind="Computer"),
        ]
        raw = (self.block(fixture_uid(1), True) + self.block(fixture_uid(2), True) +
               self.block(fixture_uid(3), False))
        lobby = {"build": 90000, "seed": 1, "map": "Cursed Hollow", "players": players}
        lib = {"games": [], "tags": {}, "heroPortraits": {}}
        config = {"enabled": True, "seconds": 30, "scope": "all", "me": ""}
        panel = live.summary(lobby, lib, config, "Cursed Hollow", None,
                             live.parties(raw, players))
        self.assertEqual(panel["me"]["party"], 0)
        rows = panel["rows"]
        self.assertEqual(next(r for r in rows if r["name"] == fixture_uid(2))["party"], 0)
        self.assertIsNone(next(r for r in rows if r["name"] == fixture_uid(3))["party"])
        twins = [r for r in rows if r["name"] == "Same#1234"]
        self.assertEqual([r["party"] for r in twins], [1, 1])
        ai = next(r for r in rows if not r["id"])
        self.assertIsNone(ai["party"])

    def test_missing_field_is_unknown_not_solo(self):
        players = [self.player(fixture_uid(1)), self.player(fixture_uid(2))]
        raw = self.block(fixture_uid(1), True) + self.block(fixture_uid(2), True)
        self.assertEqual(live.parties(raw, players), {})

    def test_same_party_value_on_different_teams_stays_separate(self):
        players = [self.player(fixture_uid(1), team=0, party=7),
                   self.player(fixture_uid(2), team=1, party=7)]
        groups = live.parties(None, players)
        self.assertNotEqual(groups[fixture_uid(1)], groups[fixture_uid(2)])

    def test_without_raw_party_is_known_but_solo_is_unknown(self):
        players = [self.player(fixture_uid(1), party=8),
                   self.player(fixture_uid(2), party=None)]
        groups = live.parties(None, players)
        self.assertGreater(groups[fixture_uid(1)], 0)
        self.assertNotIn(fixture_uid(2), groups)


if __name__ == "__main__":
    unittest.main()
