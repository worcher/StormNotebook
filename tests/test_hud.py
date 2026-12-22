"""Regression coverage for the local overlay without opening native windows."""
from contextlib import closing
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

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
        cfg = dict(hud.DEFAULT, enabled=True, edit=False)
        for right in (False, True):
            status = dict(state='live', updated=100, frame=FRAME, blueRight=right,
                          players=['private'], preview={'id': 'OBS'})
            request = hud.overlay_request(status, cfg, 101, 'en')
            state = request[2]
            self.assertEqual(state['frame'], FRAME)
            self.assertIsNot(state['frame'], FRAME)
            self.assertEqual(state['blueRight'], right)
            self.assertNotIn('players', state)
            self.assertNotIn('preview', state)

    def test_only_visible_changes_trigger_capture(self):
        status = dict(state='live', updated=100, frame=FRAME)
        cfg = dict(hud.DEFAULT, enabled=True, edit=False)
        req = hud.overlay_request(status, cfg, 101, 'en')
        cfg.update(x=120, y=200, opacity=20)
        self.assertEqual(req, hud.overlay_request(status, cfg, 139, 'en'))
        self.assertNotEqual(req, hud.overlay_request(status, cfg, 140, 'en'))
        self.assertNotEqual(req, hud.overlay_request(status, cfg, 101, 'zh-CN'))
        cfg.update(width=704)
        self.assertNotEqual(req, hud.overlay_request(status, cfg, 101, 'en'))

    def test_preview_never_replaces_expired_live_frame(self):
        cfg = dict(hud.DEFAULT, edit=True, enabled=True)
        status = dict(state='live', updated=100, frame=FRAME)
        self.assertIsNone(hud.overlay_request(status, cfg, 160, 'en'))
        self.assertIsNone(hud.overlay_request(status, cfg, 99, 'en'))
        status.update(state='waiting')
        self.assertEqual(hud.overlay_request(status, cfg, 160, 'en')[2]['notice'], '示例')
        cfg.update(edit=False)
        self.assertIsNone(hud.overlay_request(status, cfg, 160, 'en'))

    def test_one_tab_per_frame_and_stale_uploads(self):
        renderer = self.panel.renderer
        req = ('en', 220, {'frame': FRAME}, 0)
        renderer.submit(req)
        first = renderer.next_frame(0)
        self.assertNotIn('ticket', renderer.next_frame(0))
        renderer.submit(('en', 352, {'frame': FRAME}, 0))
        second = renderer.next_frame(0)
        self.assertFalse(renderer.accept(first['ticket'], b''))
        self.assertIsNone(renderer.result)
        with self.assertRaises(ValueError):
            renderer.accept(second['ticket'], b'short')
        pixels = bytes(352*240*3)
        self.assertTrue(renderer.accept(second['ticket'], pixels))
        self.assertEqual(renderer.result[1], b'P6\n352 240\n255\n' + pixels)
        self.assertFalse(renderer.accept(second['ticket'], pixels))
        renderer.submit(None)
        self.assertIsNone(renderer.result)
        self.assertTrue(renderer.next_frame(0)['idle'])

    def test_tab_timeout_and_recovery(self):
        renderer = self.panel.renderer
        with patch('time.monotonic', return_value=100):
            renderer.submit(('en', 220, {'frame': FRAME}, 0))
            ticket = renderer.next_frame(0)['ticket']
        with patch('time.monotonic', return_value=110):
            self.assertTrue(renderer.failed)
            new = renderer.next_frame(0)['ticket']
            self.assertNotEqual(ticket, new)
            self.assertTrue(renderer.accept(new, bytes(220*150*3)))
            self.assertFalse(renderer.failed)
        with patch('time.monotonic', return_value=120):
            self.assertTrue(renderer.failed)
            renderer.next_frame(0)
            self.assertFalse(renderer.failed)

    def test_frame_endpoints(self):
        import threading
        from http.client import HTTPConnection
        server = self.enterContext(app.LocalServer(('127.0.0.1', 0), app.Handler))
        host = f'127.0.0.1:{server.server_port}'
        self.enterContext(patch.object(app, 'host', host))
        self.enterContext(patch.object(app, 'url', 'http://'+host))
        self.enterContext(patch.object(app, 'hud', self.panel))
        worker = threading.Thread(target=server.serve_forever, args=(.05,), daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)
        self.panel.renderer.submit(('en', 220, {'frame': FRAME}, 0))
        with closing(HTTPConnection(host, timeout=4)) as client:
            headers = {'Origin': 'http://'+host}
            client.request('POST', '/hud/render', b'{}')
            self.assertEqual(client.getresponse().status, 403)
            client.request('POST', '/hud/render', b'{}', headers)
            job = json.loads(client.getresponse().read())
            self.assertEqual(job['state']['frame'], FRAME)
            client.request('POST', '/hud/frame/'+job['ticket'], bytes(220*150*3), headers)
            self.assertTrue(json.loads(client.getresponse().read()))
            for path in ('/situation/overlay', '/situation/overlay?game'):
                client.request('GET', path)
                response = client.getresponse()
                csp = response.getheader('Content-Security-Policy')
                self.assertEqual('blob:' in csp, path.endswith('?game'))
                response.read()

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
