import tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui10_home as u

class TestHome(unittest.TestCase):
    def test_theme(self):
        raw='<html><head><link rel="stylesheet" href="/assets/hunger-games/theme.css"><script>old theme</script><script>preserved()</script></head></html>'
        s=u.winter_theme(raw)
        self.assertIn(u.WINTER_LINK,s)
        self.assertIn('<script>preserved()</script>',s)
        self.assertNotIn('old theme',s)
        self.assertNotIn('hunger-games/theme.css',s)
    def test_home(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public';root.mkdir()
            for folder in ('films','episodes'):(root/folder).mkdir()
            (root/'films/F1.html').write_text('film')
            (root/'episodes/E1.html').write_text('ep')
            rank='<section class="panel" id="sc-popularity"><details><summary>ТОП</summary></details></section>'
            theme='<section class="panem-hero"><h2>Panem</h2></section>'
            before='<html><head></head><body><section id="catalog">'+theme+'<input id="search">'+rank+'</section></body></html>'
            (root/'index.html').write_text(before,encoding='utf-8')
            rows=[('Фильмы',{'ID':'F1','Русское название':'Test & <film>'})]
            sheets={'Серии':[{'ID серии':'E1','ID произведения':'F1'}]}
            updates=[{'kind':'work','href':'/films/F1.html','date':'13.12.2026'},{'kind':'episode','href':'/episodes/E1.html','label':'Test & <film> — сезон 1, серия 2'},{'kind':'episode','href':'/episodes/E1.html','label':'duplicate'},{'kind':'work','href':'/films/MISSING.html'}]
            u.apply_home(root,rows,sheets,{'E1':'/episodes/E1.html'},updates)
            s=(root/'index.html').read_text(encoding='utf-8')
            self.assertEqual(s.count(rank),1)
            self.assertNotIn(theme,s)
            self.assertLess(s.index(rank),s.index('id="search"'))
            self.assertIn('Test &amp; &lt;film&gt;',s)
            self.assertEqual(s.count('href="/episodes/E1.html"'),1)
            self.assertNotIn('MISSING.html',s)
            self.assertIn('loading="lazy"',s)
            self.assertIn('href="#search"',s)
            self.assertIn('href="/christmas.html"',s)
            self.assertEqual(s.count('href="/hunger-games.html"'),1)
            self.assertEqual((root/'films/F1.html').read_text(),'film')
    def test_empty(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public';root.mkdir()
            (root/'index.html').write_text('<head></head><section id="catalog"><section class="panem-hero"></section><input id="search"></section>')
            u.apply_home(root,[],{}, {},[])
            s=(root/'index.html').read_text()
            self.assertNotIn('id="sc-home-work"',s)
            self.assertNotIn('id="sc-home-episode"',s)
            self.assertNotIn('id="sc-popularity"',s)
if __name__=='__main__':unittest.main(verbosity=2)
