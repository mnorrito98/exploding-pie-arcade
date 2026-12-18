import importlib.util
from pathlib import Path
import unittest
import tempfile

path=Path(__file__).resolve().parents[1]/'tools'/'sync_itch.py'
spec=importlib.util.spec_from_file_location('sync_itch',path)
sync=importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)

def card(slug,title,id='1',web=True,owner='explodingpiestudios'):
    return f'''<div class="game_cell" data-game_id="{id}"><a class="thumb_link" href="https://{owner}.itch.io/{slug}"><img src="placeholder.gif" data-lazy_src="https://img.itch.zone/cover.png"></a><div class="game_cell_data"><div class="game_title"><a class="game_link" href="https://{owner}.itch.io/{slug}">{title}</a></div><div class="game_text">A new adventure &amp; fun.</div><div class="game_genre">Action</div>{'<div class="web_flag">Play in browser</div>' if web else ''}</div></div>'''

class SyncTests(unittest.TestCase):
    def test_new_title_dedup_and_foreign(self):
        existing=card('wish','Wish', '1')
        new=card('new-adventure','New &amp; Fun','2',False)
        foreign=card('other','Other Creator','3',owner='elsewhere')
        games=sync.parse_profile(existing+new+new+foreign)
        self.assertEqual(len(games),2)
        self.assertEqual(games[1]['title'],'New & Fun')
        self.assertEqual(games[1]['art'],'https://img.itch.zone/cover.png')
        self.assertTrue(games[0]['web'])
        self.assertFalse(games[1]['web'])
        self.assertEqual(games[1]['description'],'A new adventure & fun.')
        self.assertEqual(games[1]['color'],sync.parse_profile(new)[0]['color'])
    def test_empty_fails(self):
        with self.assertRaises(ValueError): sync.parse_profile('<html>Blocked</html>')
    def test_bad_own_cell_fails(self):
        with self.assertRaises(ValueError): sync.parse_profile(card('wish','Wish')+'<div class="game_cell"><a href="/unknown"></a></div>')
    def test_url_security(self):
        self.assertIsNone(sync.project_url('https://explodingpiestudios.itch.io.evil.com/game'))
        self.assertIsNone(sync.artwork('javascript:alert(1)'))
        self.assertEqual(sync.project_url('/my-game?foo=1'),'https://explodingpiestudios.itch.io/my-game')
    def test_web_title_attribute(self):
        html=card('wish','Wish',web=False).replace('</div></div>', '<span title="Play in browser"></span></div></div>')
        self.assertTrue(sync.parse_profile(html)[0]['web'])

if __name__=='__main__': unittest.main()
