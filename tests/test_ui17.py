import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui17_library as u

LEGACY="(function(){'use strict';\nconst keys={favorites:'sc_favorites_v1',history:'sc_history_v1'};\n})();\n"
PAGE='<html><head><title>Избранное — SCREENCAPS</title><meta name="robots" content="noindex,follow"></head><body><header>Навигация</header><main><div id="sc-library-grid"></div></main><footer>Подвал</footer></body></html>'
EXT=(Path(__file__).resolve().parents[1]/'ui17_library.js').read_text(encoding='utf-8')
class TestUI17(unittest.TestCase):
    def test_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public';(root/'assets').mkdir(parents=True)
            data={'sc-library.js':LEGACY,'favorites.html':PAGE,'history.html':'old history','index.html':'home','sitemap.xml':'sitemap','christmas.html':'christmas'}
            for p,s in data.items():(root/p).write_text(s,encoding='utf-8')
            u.apply_library(root,EXT)
            new=(root/'sc-library.js').read_text(encoding='utf-8')
            self.assertEqual(new,u.enhance_script(LEGACY,EXT))
            self.assertTrue(new.startswith(LEGACY[:-len('\n})();\n')]))
            self.assertIn('sc_library_v2',new)
            self.assertIn("sc_favorites_v1",new)
            self.assertIn("sc_history_v1",new)
            page=(root/'library.html').read_text(encoding='utf-8')
            self.assertIn('noindex,follow',page)
            self.assertIn('/favorites.html',page);self.assertIn('/history.html',page)
            self.assertIn('Моя библиотека — SCREENCAPS',page)
            self.assertIn('<header>Навигация</header>',page)
            self.assertIn('<footer>Подвал</footer>',page)
            self.assertTrue((root/'assets/sc-library-v2.css').is_file())
            for p,s in data.items():
                if p!='sc-library.js':self.assertEqual((root/p).read_text(encoding='utf-8'),s)
            with self.assertRaises(ValueError):u.apply_library(root,EXT)
    def test_anchors(self):
        with self.assertRaises(ValueError):u.enhance_script('unexpected',EXT)
        with self.assertRaises(ValueError):u.render_page('<html></html>')
if __name__=='__main__':unittest.main()
