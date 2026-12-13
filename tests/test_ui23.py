"""UI23 registry identity and generated markup tests."""
import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui23_themes as u
from ui18_share import TAG
ROOT=Path(__file__).resolve().parents[1]
class TestUI23(unittest.TestCase):
    def setUp(self):
        self.registry=json.loads((ROOT/'ui23-collections.json').read_text(encoding='utf-8'))
    def test_registry(self):
        self.assertEqual(len(self.registry),8)
        self.assertEqual(len({c['motif'] for c in self.registry}),8)
        rows=[]
        for ident,cat,title,year in self.registry[0]['members']:
            rows.append((cat,{'ID':ident,'Русское название':title,'Оригинальное название':title,'Год выпуска':year}))
        cards=u.resolve(rows,self.registry)
        self.assertEqual(len(cards[0][1]),len(rows))
        rows[0][1]['Год выпуска']='1900'
        cards=u.resolve(rows,self.registry)
        self.assertEqual(len(cards[0][1]),len(rows)-1)
        self.assertIn(rows[0][1]['ID'],cards[0][2])
    def test_pages(self):
        c=self.registry[0]
        template='<html><head><title>Коллекции — SCREENCAPS</title><meta name="description" content="old"><meta name="robots" content="index,follow"><meta property="og:title" content="old"><meta property="og:description" content="old"><meta property="og:url" content="https://screencaps.github.io/collections.html"><meta property="og:image:alt" content="old"><link rel="canonical" href="https://screencaps.github.io/collections.html">'+TAG+'</head><body><main id="sc-main-content" tabindex="-1">'+u.GRID+'OLD</section></main></body></html>'
        ident,cat,title,year=c['members'][0]
        rows=[(cat,{'ID':ident,'Русское название':'<script>','Оригинальное название':title,'Год выпуска':year})]
        p=u.page(template,c,rows,lambda r:'/assets/posters/placeholder.svg')
        self.assertIn('noindex,follow',p)
        self.assertIn('/collection-'+c['slug']+'.html',p)
        self.assertIn('/films/'+ident+'.html',p)
        self.assertIn('&lt;script&gt;',p)
        self.assertNotIn(TAG,p)
        self.assertIn('id="sc-main-content"',p)
        d=u.directory(template,[(c,rows,[])])
        self.assertIn('OLD',d)
        self.assertIn('data-count="1"',d)
        self.assertIn('href="/collection-'+c['slug']+'.html"',d)
        self.assertTrue(u.cover(c).startswith('<svg '))
if __name__=='__main__':unittest.main()
