"""UI20 source anchors, safe published metadata and actual JS algorithm fixtures."""
import json,subprocess,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui20_search as u
from ui05_site import SEARCH
ROOT=Path(__file__).resolve().parents[1]
JS=(ROOT/'ui20_search.js').read_text(encoding='utf-8')
class TestUI20(unittest.TestCase):
    def test_metadata(self):
        rows=[('Фильмы',{'ID':'F1','Альтернативные названия':'Другой заголовок','Актёры':'Имя Актёра','Секрет':'not indexed'}),('Фильмы',{'ID':'F2','Режиссёр':'Режиссёр'})]
        self.assertEqual(u.extras(rows),{'F1':{'aliases':['Другой заголовок'],'actors':['Имя Актёра']}})
        self.assertNotIn('not indexed',json.dumps(u.extras(rows)))
    def test_anchors_and_payload(self):
        s='</head>'+u.OLD+'\nfunction render(){navigation();scSyncFilters();&&scMatches(f,q)});let sort=scSuggestions(rows,q);$(\'count\').textContent=sort:$(\'sort\').value,readyOnly:function applyCatalog(state){if(!state)return;function clearFilters(){$(\'sc-ready-only\').checked=false;e.preventDefault();saveCatalog();const state=catalogState();options();scInitFilters();render();route();'
        new=u.enhance(s,{'F1':{'aliases':['</script><img src=x>']}},JS)
        self.assertIn(u.LINK,new)
        self.assertIn('sc20Find(rows,q,',new)
        self.assertIn('sc20Init();render();',new)
        self.assertNotIn('</script><img',new)
        self.assertIn('\\u003c/script>',new)
        self.assertRaises(ValueError,u.enhance,new,{},JS)
    def test_algorithm(self):
        extra={'F1':{'aliases':['Философский камень'],'actors':['Дэниел Рэдклифф']}}
        code=SEARCH+JS.replace('EXTRA_DATA',json.dumps(extra))+r"""
const assert=require('node:assert/strict');
const data=[
 {id:'F1',title:'Гарри Поттер',original:'Harry Potter',director:'Крис Коламбус',genres:'Фэнтези',country:'Великобритания',year:2001},
 {id:'F2',title:'Коламбус',original:'Columbus',director:'Другой режиссёр',year:2017},
 {id:'F3',title:'Ёлки',original:'Yolki',director:'Тимур Бекмамбетов',genres:'Комедия',year:2010}
];
const ids=(s,mode='smart',rows=data)=>sc20Find(rows,scSearchNorm(s),mode).map(x=>x.id);
assert.deepEqual(ids('Гарри Поттер'),['F1']);
assert.deepEqual(ids('Harry Potter'),['F1']);
assert.deepEqual(ids('Философский камень'),['F1']);
assert.deepEqual(ids('поттре'),['F1']);assert.equal(sc20Kind,'fuzzy');
assert.deepEqual(ids('елки'),['F3']);
assert.deepEqual(ids('Рэдклифф'),['F1']);assert.equal(sc20Kind,'metadata');
assert.deepEqual(ids('Коламбус'),['F2']);
assert.deepEqual(ids('Коламбус','all'),['F1','F2']);
assert.deepEqual(ids('2001','all'),['F1']);
assert.deepEqual(ids('Крис Коламбус'),['F1']);
assert.deepEqual(ids('Поттер','smart',[data[1]]),[]);
assert.deepEqual(ids('xx'),[]);
assert.deepEqual(ids(''),['F1','F2','F3']);
"""
        subprocess.run(['node','-e',code],check=True)
if __name__=='__main__':unittest.main()
