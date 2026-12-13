import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui13_related as u

def row(ident,title,genres='',year='2020',country='США',director='',ready=False,cat='Фильмы',original=''):
    return cat,{'ID':ident,'Русское название':title,'Оригинальное название':original,'Жанры':genres,'Год выпуска':year,'Страна':country,'Режиссёр':director,'Альбом ВК':'https://vk.ru/album-1_2' if ready else ''}

def vk(value):return [value] if str(value).startswith('https://vk.ru/') else []
def ep_ready(ep):return ep.get('Статус')=='опубликовано' and bool(vk(ep.get('Альбом ВК','')) or vk(ep.get('Пост ВК','')))
def records(rows,sheets=None,specials=None):return u.records(rows,sheets or {},specials or {},ep_ready,vk)
BASE='<html><head></head><body><main><section id="detail"><article data-sc-work-card><h2>Название</h2>'+u.ANCHOR+'<p class="panel"><a data-sc-ui04-report href="/report.html?page=%2Ffilms%2FF1.html">Сообщить об ошибке</a></p></main></body></html>'

class TestUI13(unittest.TestCase):
    def test_rank_and_dedup(self):
        rows=[row('F1','Оригинал','Драма, фантастика'),row('F2','Лучшее','фантастика; драма',ready=True),
              row('F3','Без кадров','драма, фантастика'),row('F4','Только драма','драма'),
              row('F5','Не подходит','комедия'),row('S1','Другая категория','драма',cat='Сериалы'),
              row('F6','Лучшее (дубль)','драма, фантастика',original='Лучшее'),
              row('F7','Оригинал','драма, фантастика',ready=True)]
        items=records(rows)
        rec=u.recommendations(items)
        self.assertEqual(rec['F1'],['F2','F3','F4'])
        self.assertEqual(rec,u.recommendations(records(list(reversed(rows)))))
        self.assertNotIn('F1',rec['F1'])
        self.assertEqual(rec['S1'],[])
        self.assertEqual(rec['F5'],[])
    def test_director_and_missing_fields(self):
        items=records([row('F1','A',director='Режиссёр',year=''),
                       row('F2','B',director='РЕЖИССЕР',year=''),
                       row('F3','C',year=''),
                       row('F4','D','драма',year='')])
        self.assertEqual(u.recommendations(items)['F1'],['F2'])
        self.assertEqual(u.recommendations(items)['F3'],[])
        self.assertIsNone(u.year_of('2020–2021'))
    def test_availability(self):
        rows=[row('S1','A','драма',cat='Сериалы'),row('S2','B','драма',cat='Сериалы'),row('S3','C','драма',cat='Сериалы')]
        sheets={'Серии':[{'ID произведения':'S1','Статус':'опубликовано','Альбом ВК':'https://vk.ru/album-1_2'},
                         {'ID произведения':'S2','Статус':'ожидается','Альбом ВК':'https://vk.ru/album-1_2'}]}
        specials={'S3':{1:[{'Пост ВК':'https://vk.ru/wall-1_2'}]}}
        items=records(rows,sheets,specials)
        self.assertTrue(items['S1']['ready'])
        self.assertFalse(items['S2']['ready'])
        self.assertTrue(items['S3']['ready'])
    def test_limit(self):
        rows=[row(f'F{i:02}',f'Фильм {i}','драма') for i in range(10)]
        rec=u.recommendations(records(rows))
        self.assertTrue(all(len(ids)==6 and k not in ids and len(set(ids))==6 for k,ids in rec.items()))
    def test_render_and_restore(self):
        items=records([row('F1','A','драма'),row('F2','<script>"B"</script>','драма',ready=True)])
        block=u.render(['F2'],items,{'F2':'/assets/posters/placeholder.svg'})
        self.assertIn('&lt;script&gt;&quot;B&quot;&lt;/script&gt;',block)
        self.assertIn('loading="lazy" decoding="async"',block)
        self.assertIn('Кадры добавлены',block)
        self.assertNotIn('<script>',block)
        new=u.enhance(BASE,block)
        self.assertEqual(u.restore(new),BASE)
        self.assertIn(u.END+'</section><p class="panel"><a data-sc-ui04-report',new)
        self.assertEqual(new.count('data-sc-ui04-report'),1)
        self.assertEqual(u.enhance(BASE,''),BASE)
        with self.assertRaises(ValueError):u.enhance(new,block)
    def test_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public'
            for folder in ('films','episodes','assets'):(root/folder).mkdir(parents=True,exist_ok=True)
            data={'films/F1.html':BASE,'films/F2.html':BASE,'films/F3.html':BASE,'films/old.html':'redirect','episodes/E1.html':'episode','christmas.html':'collection','hunger-games.html':'collection','index.html':'home','sitemap.xml':'sitemap'}
            for p,s in data.items():(root/p).write_text(s,encoding='utf-8')
            rows=[row('F1','A','драма'),row('F2','B','драма'),row('F3','C')]
            u.apply_related(root,rows,{}, {},ep_ready,vk,lambda r:'javascript:bad')
            for p,s in data.items():
                new=(root/p).read_text(encoding='utf-8')
                if p in ('films/F1.html','films/F2.html'):
                    self.assertIn(u.LINK,new)
                    self.assertIn(u.PLACEHOLDER,new)
                    self.assertNotIn('javascript:',new)
                    self.assertEqual(u.restore(new),s)
                else:self.assertEqual(new,s)
            self.assertTrue((root/'assets/sc-related.css').is_file())

if __name__=='__main__':unittest.main()
