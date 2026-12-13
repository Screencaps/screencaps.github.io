import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui11_detail as ui

def fixture(poster=True,series=False):
    return '<html><head><title>Карточка</title></head><body><main><section id="detail"><a href="/" data-sc-back>Назад</a><article class="panel">'+('<div class="poster"><img src="/assets/posters/placeholder.svg" onerror="test()" alt="Тест"></div>' if poster else '')+'<h2>Название &amp; текст</h2><p></p><div class="detailmeta"><a class="chip" href="/?year=2020">2020</a></div><p>Страна</p><h3>Описание</h3><p>Длинный текст &lt;html&gt;</p>'+('<h3 style="clear:both">Сезоны и серии</h3><p>Добавлено 1 из 1 серий</p><details open><summary>Сезон 1</summary><article class="episode-card"><a class="vk" href="https://vk.ru/album-1_2">Альбом</a></article></details>' if series else '<h3>Материалы ВКонтакте</h3><a class="vk" href="https://vk.ru/album-1_2">Альбом</a>')+'<p><a class="vk" id="orderFilm" href="https://vk.me/screencaps">Заказать кадры</a></p><p><button>Скопировать ссылку на карточку</button></p></article></section></main></body></html>'

class TestUI11(unittest.TestCase):
    def test_roundtrip(self):
        for poster in (True,False):
            for series in (True,False):
                old=fixture(poster,series)
                new=ui.enhance(old)
                self.assertEqual(ui.restore(new),old)
                self.assertIn(ui.OVERVIEW if poster else ui.NO_POSTER,new)
                self.assertEqual(new.count(ui.LINK),1)
    def test_reject_duplicate(self):
        with self.assertRaises(ValueError):ui.enhance(ui.enhance(fixture()))
    def test_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public';(root/'films').mkdir(parents=True);(root/'assets').mkdir();(root/'episodes').mkdir()
            (root/'films/F1.html').write_text(fixture(),encoding='utf-8')
            (root/'films/old.html').write_text('redirect',encoding='utf-8')
            (root/'episodes/E1.html').write_text('episode',encoding='utf-8')
            (root/'index.html').write_text('home',encoding='utf-8')
            ui.apply_detail(root,[('Фильмы',{'ID':'F1'})])
            self.assertEqual(ui.restore((root/'films/F1.html').read_text(encoding='utf-8')),fixture())
            for name,value in [('films/old.html','redirect'),('episodes/E1.html','episode'),('index.html','home')]:
                self.assertEqual((root/name).read_text(encoding='utf-8'),value)
            self.assertTrue((root/'assets/sc-work-card.css').is_file())

if __name__=='__main__':unittest.main()
