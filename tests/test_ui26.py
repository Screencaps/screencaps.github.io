"""UI26 tests: exact names, separate roles, missing data, safe HTML, no empty pages."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui26_people as u
class TestUI26(unittest.TestCase):
    def test_names(self):
        self.assertEqual(u.names(' Джон М. Чу, Джон М. Чу; John M. Chu\nДэмиен О’Доннелл')[0],['John M. Chu','Джон М. Чу','Дэмиен О’Доннелл'])
        self.assertEqual(u.names('не указано; <script>; 123; —')[0],[])
        self.assertEqual(len(u.names('не указано; <script>; 123; —')[1]),4)
        self.assertNotEqual(u.person_id('director','John Smith'),u.person_id('actor','John Smith'))
    def test_index(self):
        rows=[('Фильмы',{'ID':'F1','Русское название':'<Тест>','Режиссёр':'Иван Иванов, John Smith','Актёры':'John Smith'}),
              ('Мультфильмы',{'ID':'M1','Русское название':'Тест 2','Режиссёр':'Иван Иванов, Иван Иванов'}),
              ('Сериалы',{'ID':'S1','Русское название':'Тест 3'}),
              ('Дорамы',{'ID':'D1','Русское название':'Тест 4','В ролях':'—'})]
        people,by,coverage,bad=u.index(rows)
        self.assertEqual(len(people),3)
        self.assertEqual(len(by),2)
        self.assertEqual(len(people[u.person_id('director','Иван Иванов')]['works']),2)
        self.assertEqual(len(people[u.person_id('actor','John Smith')]['works']),1)
        self.assertEqual(coverage['Фильмы'],{'total':1,'director':1,'actor':1})
        self.assertEqual(coverage['Сериалы'],{'total':1,'director':0,'actor':0})
        self.assertEqual(len(bad),1)
        body=u.person_body(people[u.person_id('director','Иван Иванов')],lambda r:'')
        self.assertIn('&lt;Тест&gt;',body)
        self.assertNotIn('<Тест>',body)
        self.assertIn('/films/F1.html',body)
        self.assertIn('/films/M1.html',body)
        self.assertNotIn('/films/S1.html',body)
        self.assertIn('Одноимённые',body)
        self.assertIn('Записей имён: 3',u.directory_body(people,coverage))
        self.assertEqual(u.index([])[0],{})
if __name__=='__main__':unittest.main()
