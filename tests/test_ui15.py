import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui15_collections as u

REG=[dict(slug='winter',title='Новый год & Рождество',kind='Праздники',description='Зимняя коллекция',href='/christmas.html',cover='/assets/winter.webp',theme='winter',counter=dict(type='json_records',source='christmas-data.json')),
     dict(slug='panem',title='Голодные игры',kind='Киновселенная',description='Все фильмы',href='/hunger-games.html',cover='/assets/panem.png',theme='panem',counter=dict(type='linked_cards',source='hunger-games.html'))]
PAGE='<html><head></head><body><header>Шапка</header><main><section class="hero"><h1>Коллекции</h1></section><section class="collection-grid"><a href="/christmas.html">Новый год</a><a href="/hunger-games.html">Панем</a></section></main><footer>Подвал</footer></body></html>'
PANEM='<article class="collection-card"><a class="collection-link" href="/films/F1.html">Открыть</a></article><article class="collection-card">Нет материалов</article>'
DATA=[dict(href='/films/F1.html'),dict(href='/episodes/E1.html'),dict(href='/films/F1.html#special-A')]
class TestUI15(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/'public'
        for folder in ('assets','films','episodes'):(self.root/folder).mkdir(parents=True,exist_ok=True)
        self.files={'collections.html':PAGE,'christmas.html':'christmas','christmas-data.json':json.dumps(DATA),'hunger-games.html':PANEM,'assets/winter.webp':'cover','assets/panem.png':'cover','films/F1.html':'film','episodes/E1.html':'episode','index.html':'home','updates.html':'updates','sitemap.xml':'sitemap'}
        for p,s in self.files.items():(self.root/p).write_text(s,encoding='utf-8')
    def test_counts_and_scope(self):
        cards=u.prepare(self.root,REG)
        self.assertEqual([(c['count'],c['total']) for c in cards],[(3,None),(1,2)])
        u.apply_collections(self.root,REG)
        new=(self.root/'collections.html').read_text(encoding='utf-8')
        self.assertIn('3 записей',new)
        self.assertIn('1 из 2 в каталоге',new)
        self.assertIn('Новый год &amp; Рождество',new)
        self.assertIn('<header>Шапка</header>',new)
        self.assertIn('<footer>Подвал</footer>',new)
        for p,s in self.files.items():
            if p!='collections.html':self.assertEqual((self.root/p).read_text(encoding='utf-8'),s)
        self.assertTrue((self.root/'assets/sc-collections.css').is_file())
    def test_dynamic_counts(self):
        (self.root/'christmas-data.json').write_text('[]')
        (self.root/'hunger-games.html').write_text(PANEM.replace('<a class="collection-link" href="/films/F1.html">Открыть</a>',''))
        self.assertEqual([(c['count'],c['total']) for c in u.prepare(self.root,REG)],[(0,None),(0,2)])
    def test_new_collection(self):
        (self.root/'new.html').write_text('new')
        reg=REG+[dict(REG[0],slug='new',href='/new.html',title='Новая')]
        self.assertIn('href="/new.html"',u.enhance(PAGE,u.prepare(self.root,reg)))
    def test_invalid(self):
        with self.assertRaises(ValueError):u.prepare(self.root,REG+[REG[0]])
        with self.assertRaises(ValueError):u.prepare(self.root,[dict(REG[0],cover='/assets/../winter.webp')])
        with self.assertRaises(ValueError):u.enhance(PAGE,u.prepare(self.root,REG[:1]))
        (self.root/'christmas-data.json').write_text(json.dumps(DATA+[DATA[0]]))
        with self.assertRaises(ValueError):u.prepare(self.root,REG)
    def test_missing_link_target(self):
        (self.root/'films/F1.html').unlink()
        with self.assertRaises(ValueError):u.prepare(self.root,REG)
if __name__=='__main__':unittest.main()
