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
    def test_precise_timestamps(self):
        import io
        from datetime import datetime
        from openpyxl import Workbook
        from home_timestamps import attach,FIELD
        def rows(category,entries):
            wb=Workbook();ws=wb.active;ws.title=category
            ws.append(['ID','Русское название','Дата добавления','Статус'])
            result=[]
            for ident,dt in entries:
                ws.append([ident,ident,dt,'Опубликовано'])
                ws.cell(ws.max_row,3).number_format='dd.mm.yyyy'
                result.append({'ID':ident,'Русское название':ident,'Дата добавления':dt.strftime('%d.%m.%Y'),'Статус':'Опубликовано'})
            buf=io.BytesIO();wb.save(buf)
            attach(result,buf.getvalue(),category)
            renamed=[dict(r,**{'Русское название':'Renamed in CSV'}) for r in result]
            attach(renamed,buf.getvalue(),category)
            self.assertTrue(all(r['Русское название']=='Renamed in CSV' for r in renamed))
            self.assertEqual([r[FIELD] for r in renamed],[r[FIELD] for r in result])
            wrong=[dict(r,**{'Дата добавления':'01.01.2000'}) for r in result]
            with self.assertRaises(ValueError):attach(wrong,buf.getvalue(),category)
            with self.assertRaises(ValueError):attach(result[:-1],buf.getvalue(),category)
            return [(category,r) for r in result]
        works=rows('Фильмы',[(f'F{i}',datetime(2026,12,13,23,33,0,i*1000)) for i in range(1,9)])
        works+=rows('Сериалы',[('S999',datetime(2026,12,13,17,13)),('S1',datetime(2026,12,14,0,0))])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'films').mkdir();(root/'episodes').mkdir()
            for _,r in works:(root/'films'/f'{r["ID"]}.html').write_text('')
            for ident in ('E1','E2'):(root/'episodes'/f'{ident}.html').write_text('')
            updates=[{'kind':'work','href':'/films/'+r['ID']+'.html','date':r['Дата добавления'],'key':r['Дата добавления']} for _,r in reversed(works)]
            updates += [{'kind':'episode','href':'/episodes/'+i+'.html','label':'S1 — '+i} for i in ('E2','E1')]
            chosen=u.choose(root,works,{'Серии':[{'ID серии':i,'ID произведения':'S1'} for i in ('E1','E2')]},{i:'/episodes/'+i+'.html' for i in ('E1','E2')},updates)
            self.assertEqual([x[1] for x in chosen['work']],['S1','F8','F7','F6','F5','F4','F3','F2'])
            self.assertEqual([x[0] for x in chosen['episode']],['/episodes/E2.html','/episodes/E1.html'])
            self.assertTrue(works[0][1][FIELD].endswith('.001000'))
    def test_legacy_display_dates(self):
        import io
        from datetime import datetime
        from openpyxl import Workbook
        from home_timestamps import attach,FIELD,matches_display
        exact=datetime(2026,11,25,23,1,7,915000)
        self.assertTrue(matches_display('25.11',exact))
        self.assertTrue(matches_display('25 ноября 2026',exact))
        self.assertTrue(matches_display('25.11.2026 23:01',exact))
        self.assertFalse(matches_display('25 ноября 2016',exact))
        self.assertFalse(matches_display('26.11',exact))
        self.assertFalse(matches_display('25.11.2026 23:01:06',exact))
        wb=Workbook();ws=wb.active;ws.title='Фильмы'
        ws.append(['ID','Русское название','Дата добавления','Статус'])
        ws.append(['F1','Film',exact,'Опубликовано']);ws['C2'].number_format='dd.mm'
        buf=io.BytesIO();wb.save(buf)
        rows=[{'ID':'F1','Русское название':'Film','Дата добавления':'25.11','Статус':'Опубликовано'}]
        attach(rows,buf.getvalue(),'Фильмы')
        self.assertEqual(rows[0][FIELD],exact.isoformat(timespec='microseconds'))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'films').mkdir();(root/'films/F1.html').write_text('')
            chosen=u.choose(root,[('Фильмы',rows[0])],{}, {},[])
            self.assertEqual(chosen['work'],[('/films/F1.html','F1','Film','25.11.2026')])
if __name__=='__main__':unittest.main(verbosity=2)
