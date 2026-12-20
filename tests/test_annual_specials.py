import unittest
from generate_catalog import special_plan, special_section, vk_urls, material_ready
from ui13_related import records
from ui24_statistics import calculate
from ui25_orders import build_data
from ui08_speed import snapshot

class AnnualSpecialTests(unittest.TestCase):
    def setUp(self):
        self.parent = {'ID':'F99990','Русское название':'Евровидение','Оригинальное название':'Eurovision Song Contest','Статус':'Опубликовано'}
        self.rows = [('Фильмы',self.parent)]
        self.entry = {'ID спецвыпуска':'F99990-SP0-01','ID произведения':'F99990','Русское название':'2016 — Финал','Оригинальное название':'Eurovision Song Contest 2016: Final','Тип материала':'Ежегодный выпуск','Привязка к сезону':'0','Порядок':'1','Альбом ВК':'https://vk.ru/album-1_2\nhttps://vk.ru/album-1_3','Пост ВК':'https://vk.ru/wall-1_4','Статус':'Опубликовано'}
        self.sheets = {'Серии':[],'Специальные выпуски':[self.entry],'Жанры':[]}
    def test_annual_film_and_materials(self):
        groups,transferred=special_plan(self.sheets,self.rows)
        self.assertEqual(transferred,{})
        self.assertEqual(groups['F99990'][0],[self.entry])
        html=special_section('F99990',0,groups['F99990'][0])
        for token in ('2016 — Финал','album-1_2','album-1_3','wall-1_4'):
            self.assertIn(token,html)
        self.assertTrue(records(self.rows,self.sheets,groups,material_ready,vk_urls)['F99990']['ready'])
        stats=calculate(self.rows,[],{}, {},groups,[],vk_urls,material_ready,[])['views']['Фильмы']
        self.assertEqual((stats['works'],stats['specials'],stats['albums']),(1,1,2))
        self.assertTrue(build_data(self.rows,[],{}, {},groups,vk_urls,material_ready,[])['works'][0]['ready'])
        self.assertEqual(dict(snapshot(self.rows,self.sheets,vk_urls)['stats'])['Фотоальбомов'],2)
    def test_wrong_parent(self):
        self.parent['Русское название']='Другой фильм'
        with self.assertRaises(ValueError): special_plan(self.sheets,self.rows)
    def test_collision(self):
        self.parent['Альбом ВК']='https://vk.com/album-1_2'
        with self.assertRaises(ValueError): special_plan(self.sheets,self.rows)
    def test_wrong_kind(self):
        self.entry['Тип материала']='Короткометражка'
        with self.assertRaises(ValueError): special_plan(self.sheets,self.rows)
    def test_wrong_season(self):
        self.entry['Привязка к сезону']='1'
        with self.assertRaises(ValueError): special_plan(self.sheets,self.rows)
    def test_oscar(self):
        self.parent.update({'Русское название':'Оскар','Оригинальное название':'The Academy Awards'})
        self.assertEqual(len(special_plan(self.sheets,self.rows)[0]),1)
    def test_serial_unchanged(self):
        self.rows=[('Сериалы',self.parent)]
        self.entry.update({'Тип материала':'Документальный выпуск','Привязка к сезону':'2'})
        self.assertEqual(len(special_plan(self.sheets,self.rows)[0]['F99990'][2]),1)
