import sys,tempfile,unittest
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui14_updates as u

ROWS=[('Сериалы',{'ID':'S1','Русское название':'Олимпо'}),('Сериалы',{'ID':'S2','Русское название':'Олимпо'}),('Фильмы',{'ID':'F1','Русское название':'Кино & другое'})]
EPS=[{'ID серии':f'E{i}','ID произведения':parent,'Сезон':str(season)} for i,parent,season in [(1,'S1',1),(2,'S1',1),(3,'S1',2),(4,'S2',1),(5,'S1',1),(6,'S1',1)]]
PAGES={ep['ID серии']:'/episodes/'+ep['ID серии']+'.html' for ep in EPS}
PAGES['E6']=PAGES['E5']
def item(href,label,date='13.12.2026',kind='episode',cat='Сериалы'):
    return dict(date=date,kind=kind,category=cat,href=href,label=label)
ITEMS=[item('/episodes/E2.html','Олимпо — сезон 1, серия 8'),
       item('/episodes/E1.html','Олимпо — сезон 1, серия 5'),
       item('/episodes/E3.html','Олимпо — сезон 2, серия 1'),
       item('/episodes/E4.html','Олимпо — сезон 1, серия 2'),
       item('/episodes/E5.html','Олимпо — сезон 1, серии 6–7'),
       item('/episodes/E5.html','Олимпо — сезон 1, серия 7'),
       item('/episodes/E1.html','Олимпо — сезон 1, серия 5','12.12.2026'),
       item('/films/F1.html','Кино & другое (2026)','12.12.2026','work','Фильмы')]
HOME='<html><head></head><body><main><section id="sc-home"><div id="sc-home-work"></div><div id="sc-home-episode"></div></section><section class="panel recent" id="recent" hidden><h2>Последние обновления</h2><div id="recentItems"></div><button id="showRecent"></button></section></main><script>\nconst scUpdates=[];function recent(){if(true){document.getElementById("recentItems")}}\nfunction parseCSV(s){}\n</script></body></html>'
def old_page(items):
    days={}
    for i in items:days.setdefault(i['date'],[]).append(i)
    body=''
    for day,entries in days.items():
        body+='<section class="panel update-day"><h3>'+u.esc(day)+'</h3>'
        for i in entries:
            body+=f'<article class="update-row" data-kind="{u.esc(i["kind"])}" data-category="{u.esc(i["category"])}"><small>Обновление</small><a href="{u.esc(i["href"])}">{u.esc(i["label"])}</a></article>'
        body+='</section>'
    return '<html><head></head><body><main><div class="panel update-controls"></div>'+u.OLD_COUNT+body+u.OLD_EMPTY+'Нет обновлений</p></main><script>function filterUpdates(){}</script></body></html>'
class TestUI14(unittest.TestCase):
    def test_group_scope_and_history(self):
        days=u.group_updates(ROWS,EPS,PAGES,ITEMS)
        self.assertEqual(len(days),2)
        self.assertEqual(len(days['13.12.2026']),3)
        self.assertEqual(len(days['13.12.2026'][('episode','S1',1)]['entries']),4)
        new=u.enhance_updates(old_page(ITEMS),days,{},ITEMS)
        self.assertEqual(u.new_signatures(new),Counter(u.signature(i) for i in ITEMS))
        self.assertIn('Серии 6–7</a>',new)
        self.assertIn('Кино &amp; другое (2026)</a>',new)
        self.assertEqual(new.count('data-sc-update-entry="1"'),len(ITEMS))
        self.assertIn('loading="lazy" decoding="async"',new)
    def test_empty(self):
        new=u.enhance_updates(old_page([]),{}, {},[])
        self.assertEqual(u.new_signatures(new),Counter())
    def test_conflicts(self):
        with self.assertRaises(ValueError):u.group_updates(ROWS,EPS,PAGES,[item('/episodes/E1.html','Олимпо — сезон 2, серия 5')])
        with self.assertRaises(ValueError):u.enhance_updates(old_page(ITEMS[:-1]),u.group_updates(ROWS,EPS,PAGES,ITEMS),{},ITEMS)
        with self.assertRaises(ValueError):u.remove_recent('<html></html>')
    def test_home(self):
        result=u.remove_recent(HOME)
        self.assertIn('id="sc-home-work"',result)
        self.assertIn('id="sc-home-episode"',result)
        self.assertIn('function recent(){}',result)
        self.assertNotIn('id="recent"',result)
        self.assertNotIn('recentItems',result)
    def test_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public'
            for folder in ('films','episodes','assets'):(root/folder).mkdir(parents=True,exist_ok=True)
            data={'index.html':HOME,'updates.html':old_page(ITEMS),'christmas.html':'christmas','hunger-games.html':'panem','sitemap.xml':'sitemap','films/S1.html':'series','films/S2.html':'series','films/F1.html':'film'}
            data.update({p.lstrip('/'):'episode' for p in PAGES.values()})
            for p,s in data.items():(root/p).write_text(s,encoding='utf-8')
            u.apply_updates(root,ROWS,EPS,PAGES,ITEMS,lambda r:'javascript:bad')
            for p,s in data.items():
                if p not in ('index.html','updates.html'):self.assertEqual((root/p).read_text(encoding='utf-8'),s)
            self.assertTrue((root/'assets/sc-updates.css').is_file())
            self.assertTrue((root/'assets/sc-updates.js').is_file())
            self.assertNotIn('javascript:',(root/'updates.html').read_text(encoding='utf-8'))
if __name__=='__main__':unittest.main()
