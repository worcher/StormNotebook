"""Regression coverage for the local overlay without opening native windows."""
from contextlib import closing
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/backend'))
import app
import migration
import reader
from situation import hud, service

FRAME = [35, 28, -12, 9, 40, -3, 68, 42, 14, 3]


class HudTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = patch.object(reader, 'BASE', Path(folder.name))
        base.start()
        self.addCleanup(base.stop)
        self.monitor = service.Monitor()
        self.panel = hud.Hud(self.monitor)

    def test_spawn_sides_preserve_blue_values(self):
        for right in (False, True):
            canvas = Mock()
            hud.draw(canvas, 1, FRAME, '', right)
            labels = {c.kwargs['text']: c for c in canvas.create_text.call_args_list}
            for label in ('蓝方', 28, 68, 14):
                self.assertEqual(labels[label].args[0] > 176, right)
            for label in ('红方', 12, 42, 3):
                self.assertEqual(labels[label].args[0] < 176, right)
            self.assertIn(35, labels)
            self.assertEqual(canvas.create_polygon.call_count, 2)
            for arrow in canvas.create_polygon.call_args_list:
                self.assertEqual(arrow.args[0] > 176, right)
            bar = canvas.create_rectangle.call_args_list[2]
            self.assertEqual(bar.args[2] > 176, right)
            self.assertEqual(bar.kwargs['fill'], labels['蓝方'].kwargs['fill'])

    def test_rounding_and_lead_chevrons(self):
        for value, rounded, count in ((-100, -100, 5), (-20.5, -20, 1), (-0.5, 0, 0),
                                      (0.5, 1, 1), (20.5, 21, 2), (57.6, 58, 3),
                                      (61, 61, 4), (100, 100, 5)):
            for right in (False, True):
                with self.subTest(value=value, right=right):
                    frame = [value] + FRAME[1:]
                    frame[6] = None
                    before = frame.copy()
                    canvas = Mock()
                    hud.draw(canvas, 1, frame, '', right)
                    self.assertEqual(frame, before)
                    labels = [c.kwargs['text'] for c in canvas.create_text.call_args_list]
                    self.assertIn(abs(rounded), labels)
                    self.assertIn('–', labels)
                    self.assertEqual(canvas.create_polygon.call_count, count)
                    for arrow in canvas.create_polygon.call_args_list:
                        self.assertEqual(arrow.args[0] > 176, (rounded < 0) != right)

    def test_age_note_and_preview(self):
        self.assertEqual(hud.board_note(False, FRAME, 39, 'en'), '')
        self.assertEqual(hud.board_note(False, FRAME, 40, 'en'), '40 sec ago')
        self.assertEqual(hud.board_note(False, FRAME, 59, 'zh-CN'), '59 秒前')
        self.assertEqual(hud.board_note(True, None, 0, 'zh-CN'), '示例')
        self.assertEqual(hud.board_note(True, FRAME, 45, 'zh-CN'), '调整中')

    def test_english_board(self):
        canvas = Mock()
        hud.draw(canvas, 1, FRAME, 'Sample', lang='en')
        labels = {c.kwargs['text'] for c in canvas.create_text.call_args_list}
        self.assertTrue({'Blue', 'Red', 'Level', 'Performance', 'Core threat'} <= labels)

    def test_expiry_and_recovery(self):
        status = dict(frame=FRAME, state='live', updated=100)
        for now in (99.9, 160, 220):
            self.assertIsNone(hud.live_frame(status, now)[0])
        self.assertEqual(hud.live_frame(status, 159.9), (FRAME, 59))
        status.update(updated=220)
        self.assertEqual(hud.live_frame(status, 221), (FRAME, 1))
        status.update(state='ended')
        self.assertIsNone(hud.live_frame(status, 221)[0])

    def test_independent_consumers(self):
        for close_hud_first in (True, False):
            self.monitor.set_local(True)
            self.panel.command(dict(enabled=True))
            generation = self.monitor.generation
            if close_hud_first:
                self.panel.command(dict(enabled=False))
            else:
                self.monitor.set_local(False)
            self.assertTrue(self.monitor.local)
            self.assertEqual(generation, self.monitor.generation)
            self.monitor.set_local(False)
            self.panel.command(dict(enabled=False))
            self.assertFalse(self.monitor.local)

    def test_migration_preserves_existing_and_rejects_invalid(self):
        old = dict(score_hud=json.dumps(dict(hud.DEFAULT, enabled=True)))
        self.assertTrue(json.loads(migration.preferences(old, {})['score_hud'])['enabled'])
        self.assertEqual(migration.preferences(old, {'score_hud': '{}'}), {})
        for bad in ('null', '{"width":0}', '{"enabled":1}', '{"edit":true}'):
            self.assertEqual(migration.preferences({'score_hud': bad}, {}), {})

    def test_merge_reloads_monitor(self):
        with closing(reader.db()) as db, db:
            db.execute("INSERT INTO settings VALUES ('score_hud',?)",
                       (json.dumps(dict(hud.DEFAULT, enabled=True, width=420)),))
        result = dict(backup='test', settings=['score_hud'])
        with patch.object(app, 'hud', self.panel), patch.object(migration, 'merge', return_value=result):
            app.merge_library('test', 'token')
        self.assertTrue(self.monitor.local)
        self.assertEqual(self.panel.command()['width'], 420)

    def test_screen_gap_and_unplug(self):
        self.panel.desktop = (-3840, 0, 5760, 2160)
        self.panel.monitors = [(-3840, 0, 0, 2160), (0, 0, 1920, 1080)]
        config = dict(x=1200, y=1500, width=352)
        self.assertEqual(self.panel.position(config), (1200, 840))
        config.update(x=-500)
        self.assertEqual(self.panel.position(config), (-500, 1500))
        self.panel.monitors.pop(0)
        self.assertEqual(self.panel.position(config), (0, 840))
