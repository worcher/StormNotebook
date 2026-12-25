"""Offline checks for bilingual display, isolation and portable packaging."""
from contextlib import closing
from html.parser import HTMLParser
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src/backend'), str(ROOT)]
import app
import i18n
import live
import reader
from situation import brief, service, stream
from tools import release


class StaticLabels(HTMLParser):
    def __init__(self):
        super().__init__()
        self.labels = set()
        self.skip = False

    def handle_starttag(self, tag, attrs):
        self.skip = tag in ('script', 'style')
        self.labels.update(v for k, v in attrs if k in ('title','aria-label','placeholder','alt') and v)

    def handle_endtag(self, tag):
        self.skip = False

    def handle_data(self, data):
        if not self.skip:
            self.labels.add(data.strip())


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(reader, 'BASE', self.root))
        self.enterContext(patch.object(i18n, 'preference', return_value=self.root/'data'/'language.txt'))

    def test_language_api(self):
        server = self.enterContext(app.LocalServer(('127.0.0.1',0),app.Handler))
        self.enterContext(patch.object(app, 'host', '127.0.0.1:'+str(server.server_port)))
        self.enterContext(patch.object(app, 'url', 'http://'+app.host))
        worker = threading.Thread(target=server.serve_forever, args=(.05,), daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)

        def request(path, value=None, origin=app.url):
            with closing(HTTPConnection(app.host,timeout=5)) as c:
                if value is None:
                    c.request('GET',path)
                else:
                    c.request('POST',path,json.dumps(value),{'Origin':origin})
                r = c.getresponse()
                return r.status, r.read()

        for lang in ('en','zh-CN'):
            self.assertEqual(request('/language',lang)[0],200)
            self.assertEqual(json.loads(request('/language')[1]),lang)
            self.assertEqual(i18n.preference().read_text('ascii'),lang)
            status, script = request('/i18n.js')
            self.assertEqual(status,200)
            self.assertEqual(b'Match History' in script, lang=='en')
            self.assertEqual(request('/language','en','http://example.org')[0],403)
            for invalid in ('fr','../en',True,['en'],{'code':'en'},'a'*64):
                self.assertEqual(request('/language',invalid)[0],400)
            self.assertEqual(i18n.language(),lang)
        self.assertFalse(reader.database_paths()[1].exists())

    def test_catalog(self):
        parser = StaticLabels()
        for f, source in release.PROGRAM.items():
            if f.endswith('.html'):
                html = (ROOT/source).read_text('utf8')
                self.assertIn('src="/i18n.js"',html)
                parser.feed(html)
            elif f.endswith('.js') and f not in ('obs-tracks.js','obs-scenes.js'):
                for literal in re.findall(r'\btr\(("(?:[^"\\]|\\.)*")\)',(ROOT/source).read_text('utf8')):
                    parser.labels.add(json.loads(literal))
        parser.labels.discard('简体中文')
        for group in (app.modes,app.maps,app.heroes,service.RECAP_LABELS,stream.MAPS):
            parser.labels.update(group.values())
        missing = sorted(k for k in parser.labels if re.search('[一-鿿]',i18n.translate(k,'en')))
        self.assertEqual(missing,[])
        for key in parser.labels:
            self.assertEqual(i18n.translate(key,'zh-CN'),key)

    def test_names_and_private_data(self):
        ids = ['1'+'-Hero-1-'+str(n) for n in (1,2)]
        people = [dict(id=uid,team=i,kind='Human',name='地图',owner=i==0) for i,uid in enumerate(ids)]
        game = dict(id='fixture',sources=[[ids[0],'private-path']],valid=True,date='2026',map='鬼灵矿',
                    players=[[uid,'地图','阿巴瑟',i,i+1] for i,uid in enumerate(ids)])
        library = dict(games=[game],tags={ids[1]:'无标签'})
        panel = live.summary(dict(players=people,build=1,seed=1),library,dict(live.DEFAULT,seconds=0),'鬼灵矿')
        i18n.save('en')
        translated = live.display_panel(panel)
        self.assertEqual(translated['rows'][0]['name'],'地图')
        self.assertEqual(translated['rows'][0]['tag'],'无标签')
        self.assertIn('Abathur',translated['rows'][0]['fav'])
        self.assertIn('Haunted Mines',translated['title'])
        public = live.obs_state(translated)['overlay']
        self.assertEqual(public['map'],'鬼灵矿')
        self.assertEqual(set(public['rows'][0]),{'side','name','fav','favs','ally','enemy'})
        for private in (*ids,'无标签','private-path'):
            self.assertNotIn(private,reader.dump(public))
        i18n.save('zh-CN')
        self.assertIs(live.display_panel(panel),panel)
        self.assertIn('阿巴瑟',panel['rows'][0]['fav'])

    def test_obs_self_row_keeps_avatars_and_tags(self):
        ids = ['1'+'-Hero-1-'+str(n) for n in (1,2)]
        people = [dict(id=uid,team=i,kind='Human',name='地图',owner=i==0) for i,uid in enumerate(ids)]
        game = dict(id='fixture',sources=[[ids[0],'private-path']],valid=True,date='2026',map='鬼灵矿',
                    players=[[uid,'地图','阿巴瑟',i,i+1] for i,uid in enumerate(ids)])
        library = dict(games=[game],tags={},heroPortraits={'阿巴瑟':'abathur'})
        lobby = dict(players=people,build=1,seed=1)
        avatars = [dict(name='Abathur',slug='abathur',count=1)]
        i18n.save('en')
        try:
            panel = live.summary(lobby,library,dict(live.DEFAULT,seconds=0),'鬼灵矿')
            translated = live.display_panel(panel)
            self.assertEqual(translated['rows'][0]['favs'],avatars)
            self.assertEqual(translated['personal']['favs'],avatars)
            self.assertEqual(translated['me']['favs'],avatars)
            self.assertEqual(translated['me']['tag'],'No tags')
            overlay = live.obs_state(translated)['overlay']
            self.assertEqual(overlay['personal']['favs'],avatars)
            self.assertNotIn('无标签',reader.dump(overlay))
            # 用户自定义标签原样保留，只有未标注时才换成英文默认文案。
            tagged = live.summary(lobby,dict(library,tags={ids[0]:'开团果断'}),
                                  dict(live.DEFAULT,seconds=0),'鬼灵矿')
            self.assertEqual(live.display_panel(tagged)['me']['tag'],'开团果断')
        finally:
            i18n.save('zh-CN')
        self.assertEqual(live.summary(lobby,dict(library,tags={ids[0]:'开团果断'}),
                                      dict(live.DEFAULT,seconds=0),'鬼灵矿')['me']['tag'],'开团果断')

    def test_brief_preserves_score(self):
        original = brief.example(5)
        for lang in ('en','zh-CN'):
            i18n.save(lang)
            proc = SimpleNamespace(stdin=BytesIO())
            brief.Controller._send(SimpleNamespace(proc=proc),original)
            data = json.loads(proc.stdin.getvalue())
            self.assertEqual(data['map'],'Garden of Terror' if lang=='en' else '恐魔园')
            self.assertEqual(data['frame'],original['frame'])
            self.assertEqual(data.get('english',False),lang=='en')
        self.assertEqual(original['map'],'恐魔园')

    def test_packaging(self):
        for f in ('README.en.md','docs/User-Guide.md','Start Storm Notebook.cmd','tests/test_i18n.py'):
            self.assertIn(f,release.SOURCE)
            self.assertTrue((ROOT/f).is_file())
        for f in ('i18n.py','i18n.js','en.json'):
            self.assertIn(f,release.PROGRAM)
        for name, digest in release.PREVIEWS.items():
            release.audit(name, (ROOT/name).read_bytes())
        self.assertEqual((ROOT/'Start Storm Notebook.cmd').read_text(),(ROOT/'启动风暴小本本.cmd').read_text())


if __name__=='__main__':
    unittest.main()
