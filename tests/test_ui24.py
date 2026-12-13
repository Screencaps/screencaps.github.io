"""UI24: independent small fixtures and template safety."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui24_statistics as u
from generate_catalog import vk_urls,material_ready
class UI24Tests(unittest.TestCase):
    def test_counts(self):
        def row(id,title,genre,country,year,album=''):
            return {'ID':id,'Русское название':title,'Жанры':genre,'Страна':country,'Год выпуска':year,'Альбом ВК':album}
        rows=[('Фильмы',row('F1','Фильм','драма, Драма; комедия','Россия; Россия','2020','https://vk.ru/album-1_2')),
              ('Сериалы',row('S1','<script>','драма','Россия','2022')),
              ('Сериалы',row('S2','Нет серий','','','')),
              ('Мультфильмы',row('M1','Мультфильм','','','2020','https://vk.com/album-1_2'))]
        def ep(id,status,album='',post=''):
            return {'ID серии':id,'ID произведения':'S1','Статус':status,'Альбом ВК':album,'Пост ВК':post}
        eps=[ep('E1','Опубликовано','https://vk.com/album-1_3'),ep('E2','Ожидается'),ep('E3','Ожидается'),ep('E4','Опубликовано','','https://vk.ru/wall-1_3')]
        mapping={'E1':'/episodes/E1.html','E2':'/episodes/E1.html','E3':'/episodes/E3.html','E4':'/episodes/E4.html'}
        specials={'S1':{0:[{'Альбом ВК':'https://vk.ru/album-1_4'}]}}
        updates=[{'date':'13.12.2026','category':'Сериалы','kind':'episode'},{'date':'14.12.2026','category':'Фильмы','kind':'work'}]
        d=u.calculate(rows,eps,mapping,{'E2':'E1'},specials,updates,vk_urls,material_ready,[])
        v=d['views'][''];self.assertEqual((v['works'],v['pages'],v['readyPages'],v['episodeSlots'],v['readySlots'],v['albums'],v['specials'],v['events']),(4,3,2,4,3,3,1,2))
        self.assertEqual(dict(v['genres']),{'драма':2,'комедия':1,'Не указано':2})
        self.assertEqual(dict(v['countries']),{'россия':2,'Не указано':2})
        self.assertEqual(dict(v['years']),{'2020':2,'2022':1,'Не указано':1})
        self.assertEqual(dict(v['fill'])['Нет списка серий'],1)
        self.assertEqual(v['history']['week-all'],[['2026-12-07',1],['2026-12-14',1]])
        self.assertEqual(v['history']['month-work'],[['2026-12',1]])
        self.assertEqual(d['views']['Фильмы']['albums'],1)
        self.assertEqual(d['views']['Мультфильмы']['albums'],1)
        self.assertEqual(d['views']['Сериалы']['albums'],2)
        self.assertIn('&lt;script&gt;',u.content(d))
        self.assertNotIn('<script>',u.content(d))
        self.assertEqual(u.percent(0,0),'—')
        self.assertEqual(u.percent(3,4),'75,0%')
        self.assertEqual(u.tags('драма, Драма; комедия'),{'драма','комедия'})
        with self.assertRaises(ValueError):u.calculate(rows,eps,mapping|{'X':'/episodes/X.html'},{'E2':'E1'},specials,updates,vk_urls,material_ready,[])
if __name__=='__main__':unittest.main()
