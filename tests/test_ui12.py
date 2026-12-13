import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui12_episodes as u

def card(label,status='Добавлена',eid='1'):
    cls='episode-ready' if status=='Добавлена' else ''
    return f'<a class="episode-card" href="/episodes/{eid}.html"><strong>{label}</strong><small class="{cls}">{status}</small></a>'

def season(n,body,open_=False):
    return f'<details{" open" if open_ else ""}><summary>Сезон {n} · серии</summary><div class="episode-grid">{body}</div></details>'

SPECIAL='<details id="specials-0"><summary>Специальные выпуски · 1 вып.</summary><div class="episode-grid"><article class="episode-card" id="special-X"><strong>Бонус</strong><div><a class="vk" href="https://vk.ru/album-1_2">Фотоальбом ВКонтакте</a></div></article></div></details>'
EPISODE='<html><head></head><body><main><section id="detail"><article class="panel"><nav class="episode-nav" style="clear:both"><a href="/films/S1.html">Все сезоны</a></nav></article></section></main></body></html>'
def fixture(ready=3,total=5,body=None):
    if body is None:
        body=SPECIAL+season(1,card('Серия 0 — Бонусная серия')+card('Серии 1–2 — объединённый эпизод',eid='2')+card('Серия 3','Ожидается','3'),True)+season(2,card('Серия 1','Ожидается','4'))
    return '<html><head></head><body><section id="detail"><article data-sc-work-card>'+u.HEADING+f'<p>Добавлено {ready} из {total} серий</p>'+body+u.ACTIONS+'<p>Заказать кадры</p></div></article></section></body></html>'

class TestUI12(unittest.TestCase):
    def test_roundtrip(self):
        old=fixture()
        new=u.enhance_series(old)
        self.assertEqual(u.restore(new),old)
        self.assertIn('Добавлено 3 из 4</span>',new)
        self.assertIn('Добавлено 0 из 1</span>',new)
        self.assertIn('value="3" max="4"',new)
        self.assertIn('href="#sc-ui12-season-2"',new)
        self.assertIn('<details open id="sc-ui12-season-1">',new)
        self.assertIn(SPECIAL,new)
        self.assertEqual(new.count(u.LINK),1)
    def test_empty_and_special_only(self):
        for body in ('<p>Серии пока не добавлены.</p>',SPECIAL+'<p>Серии пока не добавлены.</p>'):
            old=fixture(0,0,body)
            new=u.enhance_series(old)
            self.assertEqual(u.restore(new),old)
            self.assertNotIn('<progress',new)
    def test_conflicts(self):
        with self.assertRaises(ValueError):u.enhance_series(fixture(4,5))
        with self.assertRaises(ValueError):u.enhance_series(u.enhance_series(fixture()))
        with self.assertRaises(ValueError):u.enhance_series(fixture().replace('episode-ready','',1))
    def test_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public'
            for folder in ('films','episodes','assets'): (root/folder).mkdir(parents=True,exist_ok=True)
            data={'films/S1.html':fixture(),'films/F1.html':'film','films/old.html':'redirect','episodes/E1.html':EPISODE,'episodes/old.html':'redirect','christmas.html':'collection','hunger-games.html':'collection','sitemap.xml':'sitemap'}
            for p,s in data.items(): (root/p).write_text(s,encoding='utf-8')
            u.apply_episodes(root,[('Сериалы',{'ID':'S1'}),('Фильмы',{'ID':'F1'})])
            for p,s in data.items():
                new=(root/p).read_text(encoding='utf-8')
                self.assertEqual(u.restore(new) if p in ('films/S1.html','episodes/E1.html') else new,s)
            self.assertTrue((root/'assets/sc-seasons.css').is_file())

if __name__=='__main__':unittest.main()
