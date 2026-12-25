"""Regression coverage for bundled hero assets, native helpers and attribution."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/backend'))
sys.path.insert(0, str(ROOT / 'tools'))
import app
import release

ALIASES = {'d2amazonf': 'amazon', 'nexus2': 'nexushunter'}


def leaderboard_name(slug):
    return ALIASES.get(slug, slug)


class AssetTests(unittest.TestCase):
    def setUp(self):
        self.heroes = json.loads((ROOT / 'src/resources/hero-portraits.json').read_text(encoding='utf8'))
        self.attributes = json.loads((ROOT / 'src/resources/hero-attributes.json').read_text(encoding='utf8'))
        self.slugs = set(self.heroes.values())

    def test_every_hero_resolves_bundled_micro_and_leaderboard(self):
        micro = {p.stem for p in (ROOT / 'assets/heroes/micro').glob('*.png')}
        board = {p.stem for p in (ROOT / 'assets/heroes/leaderboard').glob('*.png')}
        self.assertEqual(micro, self.slugs)
        expected_board = {leaderboard_name(s) for s in self.slugs}
        expected_board |= {leaderboard_name(s) for s in self.attributes.values()}
        self.assertEqual(board, expected_board)
        self.assertIn('amazon', board)
        self.assertIn('nexushunter', board)

    def test_only_used_asset_sets_ship(self):
        kinds = {p.name for p in (ROOT / 'assets/heroes').iterdir() if p.is_dir()}
        self.assertEqual(kinds, {'micro', 'leaderboard'})
        packed = release.hero_assets()
        packed_kinds = {Path(key).parts[2] for key in packed}
        self.assertEqual(packed_kinds, {'micro', 'leaderboard'})
        self.assertEqual(len(packed), len(list((ROOT / 'assets/heroes').rglob('*.png'))))

    def test_web_and_overlay_use_micro_for_favorites(self):
        js = (ROOT / 'src/web/app.js').read_text(encoding='utf8')
        self.assertIn('/heroes/micro/\'+f.slug', js)
        self.assertIn('/heroes/leaderboard/\'+leaderboardSlug(slug)', js)
        self.assertNotIn('targetSlug', js)
        self.assertNotIn('/heroes/target/', js)
        cs = (ROOT / 'src/native/Overlay.cs').read_text(encoding='utf8')
        self.assertIn('AssetPath("micro",slug)', cs)
        self.assertNotIn('targetDirs', cs)
        self.assertNotIn('ui_targetportrait_hero', cs)
        self.assertNotIn('AssetPath("target"', cs)

    def test_overlay_keeps_english_game_counts(self):
        cs = (ROOT / 'src/native/Overlay.cs').read_text(encoding='utf8')
        self.assertNotIn('Replace(" games"', cs)
        self.assertNotIn('Replace(" game"', cs)
        en = json.loads((ROOT / 'src/resources/en.json').read_text(encoding='utf8'))
        self.assertEqual(en['我'], 'You')

    def test_web_router_serves_only_used_kinds(self):
        self.assertIsNotNone(app.HERO_ASSET.fullmatch('/heroes/micro/abathur.png'))
        self.assertIsNotNone(app.HERO_ASSET.fullmatch('/heroes/leaderboard/amazon.png'))
        self.assertIsNone(app.HERO_ASSET.fullmatch('/heroes/target/abathur.png'))
        self.assertIsNone(app.HERO_ASSET.fullmatch('/heroes/avatar/abathur.png'))

    def test_lobby_helper_exposes_hero_and_party(self):
        source = (ROOT / 'src/native/Lobby.cs').read_text(encoding='utf8')
        self.assertIn('hero=p.PlayerHero?.HeroAttributeId', source)
        self.assertIn('party=p.PartyValue', source)
        binary = (ROOT / 'vendor/HeroesDecode/tools/net10.0/any/Lobby.dll').read_bytes()
        for symbol in (b'get_hero', b'get_party'):
            self.assertIn(symbol, binary)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows native renderer')
    def test_overlay_keeps_each_missing_favorite(self):
        """一位常用英雄缺图时，不能连带丢掉另一位英雄的名字和出场数。"""
        abathur = dict(name='Abathur', slug='abathur', count=3)
        missing = dict(name='Unknown Hero', slug='missinghero', count=2)

        def render(favs):
            with tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / 'panel.bmp'
                panel = dict(title='Lineup', subtitle='All accounts', english=True, me=None, seconds=0,
                             rows=[dict(side='队友', name='Demo', tag='No tags', hasTag=False, fav='—',
                                        favs=favs, hero='', ally='—', enemy='—', party=None)])
                subprocess.run([ROOT / 'vendor/Overlay.exe', out], input=json.dumps(panel).encode() + b'\n',
                               check=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
                return out.read_bytes()

        one = render([abathur])
        # 缺图的那一位分别排在第一、第二位，两种情况都要画出名字和出场数。
        for slot in (0, 1):
            with self.subTest(missing_slot=slot):
                favs = [abathur, abathur]
                favs[slot] = missing
                changed = lambda **fields: render([dict(missing, **fields) if n == slot else item
                                                   for n, item in enumerate(favs)])
                panel = render(favs)
                self.assertNotEqual(panel, one, '缺图英雄被跳过，另一位也被挤掉')
                self.assertNotEqual(panel, changed(count=9), '出场数丢失')
                self.assertNotEqual(panel, changed(name='Another Hero'), '名字丢失')

    def test_asset_source_and_license_are_traceable(self):
        third = (ROOT / 'THIRD_PARTY.md').read_text(encoding='utf8')
        self.assertIn('HeroesToolChest/heroes-images', third)
        self.assertIn('779ff210fc75f5520ddc4064c4bc09771a1d2fa4', third)
        self.assertIn('HeroesDataParser', third)
        self.assertIn('Blizzard Entertainment', third)
        notice = (ROOT / 'licenses/heroes-images.txt').read_text(encoding='utf8')
        self.assertTrue(notice.startswith('MIT License'))
        self.assertIn('Kevin Oliva', notice)
        self.assertIn('licenses/heroes-images.txt', release.NOTICES)


if __name__ == '__main__':
    unittest.main()
