import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui16_filters as u

SAMPLE='<html><head></head><body>'+u.OLD+'''<script>
function catalogState(){return {sort:$('sort').value,scroll:window.scrollY}}
function applyCatalog(state){if(!state)return;}
function clearFilters(){category=letter='Все';}
function render(){navigation();return(category==='Все'||f.type===category)}
options();render();route();$('status').textContent='Загрузка каталога…';
</script></body></html>'''
ROWS=[('Фильмы',dict(ID='F1',**{'Русское название':'Фильм','Альбом ВК':'valid'})),('Фильмы',dict(ID='F2',**{'Русское название':'Без кадров'})),('Сериалы',dict(ID='S1',**{'Русское название':'Сериал'})),('Дорамы',dict(ID='D1',**{'Русское название':'Дорама'}))]
SHEETS={'Серии':[{'ID произведения':'S1','ready':True},{'ID произведения':'D1','ready':False}]}
SPECIAL={'D1':{'special':[{'Пост ВК':'valid'}]}}
class TestUI16(unittest.TestCase):
    def test_enhance(self):
        new=u.enhance(SAMPLE,{'F1','D1'})
        self.assertIn('const scReadyIds=new Set(["D1", "F1"])',new)
        for id in ('genres','from','to','country','reset','sc-ready-only','sc-filter-panel'):
            self.assertEqual(new.count('id="'+id+'"'),1)
        self.assertIn("readyOnly:$('sc-ready-only').checked",new)
        self.assertIn("state.readyOnly===true",new)
        self.assertIn("return(!$('sc-ready-only').checked||scHasFrames(f))",new)
        self.assertIn("scInitFilters();render()",new)
        self.assertNotIn('Ctrl для нескольких',new)
        with self.assertRaises(ValueError):u.enhance(new,set())
        with self.assertRaises(ValueError):u.enhance('<html></html>',set())
    def test_scope_and_ready(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public';(root/'assets').mkdir(parents=True)
            data={'index.html':SAMPLE,'collections.html':'collections','updates.html':'updates','christmas.html':'christmas','assets/catalog-index-a.json':'snapshot','sitemap.xml':'sitemap'}
            for p,s in data.items():(root/p).write_text(s,encoding='utf-8')
            u.apply_filters(root,ROWS,SHEETS,SPECIAL,lambda e:e['ready'],lambda v:[v] if v=='valid' else [])
            new=(root/'index.html').read_text(encoding='utf-8')
            self.assertIn('const scReadyIds=new Set(["D1", "F1", "S1"])',new)
            self.assertTrue((root/'assets/sc-filters.css').is_file())
            for p,s in data.items():
                if p!='index.html':self.assertEqual((root/p).read_text(encoding='utf-8'),s)
if __name__=='__main__':unittest.main()
