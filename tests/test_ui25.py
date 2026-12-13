"""UI25: source tariffs, identity and confirmed episode positions."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui25_orders as u
from generate_catalog import vk_urls,material_ready
ROOT=Path(__file__).resolve().parents[1]
class TestUI25(unittest.TestCase):
    def test_terms(self):
        cards=u.terms((ROOT/'services.html').read_text(encoding='utf-8'))
        self.assertEqual(len(cards),12)
        self.assertTrue(all(c['href']==u.DEST for c in cards))
        self.assertIn(('До 24 серий','1 750 ₽'),[(c['description'],c['price']) for c in cards])
        self.assertIn(('До 2 часов','220 ₽'),[(c['description'],c['price']) for c in cards])
    def test_data(self):
        rows=[('Фильмы',{'ID':'F1','Русское название':'<фильм>','Альбом ВК':'https://vk.ru/album-1_2'}),('Сериалы',{'ID':'S1','Русское название':'Сериал'})]
        eps=[{'ID серии':e,'ID произведения':'S1','Сезон':'1','Номер серии':str(i),'Статус':'Опубликовано' if i==1 else 'Ожидается','Пост ВК':'https://vk.ru/wall-1_2' if i==1 else ''} for i,e in enumerate(['E1','E2','E3'],1)]
        pages={'E1':'/episodes/E1.html','E2':'/episodes/E1.html','E3':'/episodes/E3.html'}
        d=u.build_data(rows,eps,pages,{'E2':'E1'},{'S1':{0:[{}]}},vk_urls,material_ready,[])
        w={w['id']:w for w in d['works']}
        self.assertTrue(w['F1']['ready'])
        self.assertEqual(w['S1']['episodes'],[[1,1,True,'/episodes/E1.html'],[1,2,True,'/episodes/E1.html'],[1,3,False,'/episodes/E3.html']])
        self.assertEqual(w['S1']['specials'],1)
        self.assertIsNone(w['S1']['ready'])
        self.assertEqual(d['destination'],u.DEST)
        with self.assertRaises(ValueError):u.build_data(rows,eps,pages|{'missing':'/episodes/X.html'},{}, {},vk_urls,material_ready,[])
        self.assertIn('самостоятельно',u.body())
        self.assertNotIn('<form',u.body())
if __name__=='__main__':unittest.main()
