"""Offline regression for UI05. Run: python tests/test_ui05.py (requires Pillow)."""
import importlib.util
import re
import shutil
import sys
import tempfile
import types
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ui05_site as ui


def work(ident, title, original, poster=''):
    return {'ID': ident, 'Русское название': title, 'Оригинальное название': original,
            'Год выпуска': '2020', 'Статус': 'Опубликовано', 'Постер': poster,
            'Описание': 'Тестовые данные', 'Жанры': 'драма'}


def episode(parent, season, n, ready, material):
    return {'ID серии': f'{parent}-S{season:02d}E{n:02d}', 'ID произведения': parent,
            'Сезон': str(season), 'Номер серии': str(n),
            'Статус': 'Опубликовано' if ready else 'Ожидается',
            'Альбом ВК': f'https://vk.ru/album-1_{material}' if ready else '',
            'Пост ВК': f'https://vk.ru/wall-1_{material}' if ready else '',
            'Дата обновления материалов': '2026-12-01' if ready else ''}


def regression():
    with tempfile.TemporaryDirectory(prefix='sc-ui05-test-') as tmp:
        workspace = Path(tmp)
        for p in ROOT.iterdir():
            if p.is_file() and p.suffix in {'.html', '.txt', '.xml', '.js', '.svg', '.css'}:
                shutil.copy2(p, workspace/p.name)
        # No production data, poster downloads or deployment. All inputs are synthetic.
        spec = importlib.util.spec_from_file_location('fixture_generator', ROOT/'generate_catalog.py')
        gen = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'download_posters': types.SimpleNamespace(prepare_posters=lambda rows, root: {})}):
            spec.loader.exec_module(gen)
        gen.ROOT, gen.OUT = workspace, workspace/'public'
        sheets = {k: [] for k in gen.SHEETS}
        sheets['Фильмы'] = [work('FTEST01', 'Голодные игры', 'The Hunger Games'),
                           work('FTEST02', 'Ёлки', 'Christmas Trees', 'https://example.invalid/poster.jpg')]
        # Existing generator requires these 43 targets for its historic redirects.
        sheets['Мультсериалы'] = [work('MS00058', 'Тестовый сериал', 'Test series')]
        sheets['Сериалы'] = [work('STEST01', 'Тест объединений', 'Test combined')]
        sheets['Серии'] = [episode('MS00058', 2, i, i<44, i) for i in range(1,45)] + [
            episode('STEST01', 1, 1, True, 101), episode('STEST01', 1, 2, False, 102),
            episode('STEST01', 1, 3, True, 103)]
        sheets['Объединённые серии'] = [{'ID произведения': 'STEST01', 'Сезон': '1',
            'Первая серия': '1', 'Последняя серия': '2', 'Основная серия': '1', 'Статус': 'Подтверждено'}]
        sheets['Специальные выпуски'] = [{'ID спецвыпуска': 'STEST01-SP01', 'ID произведения': 'STEST01',
            'Русское название': 'Тестовый спецвыпуск', 'Привязка к сезону': '1', 'Порядок': '1',
            'Исходный ID серии': 'STEST01-S01E03', 'Альбом ВК': 'https://vk.ru/album-1_103',
            'Пост ВК': 'https://vk.ru/wall-1_103', 'Статус': 'Опубликовано'}]
        template = (workspace/'index.html').read_text(encoding='utf-8')
        with patch('urllib.request.urlopen', side_effect=AssertionError('Network is forbidden in test')):
            with patch.object(ui, 'apply_ui05', lambda root: None):
                gen.build(sheets, template)
            before = {p.relative_to(gen.OUT).as_posix():p.read_bytes() for p in gen.OUT.rglob('*') if p.is_file()}
            gen.build(sheets, template)
        out = gen.OUT
        redirects = [name for name, value in before.items() if name.endswith('.html') and ui.head(value.decode('utf-8')).redirect]
        assert len(redirects) == 46, redirects
        assert all((out/name).read_bytes() == before[name] for name in redirects)
        assert (out/'robots.txt').read_bytes() == before['robots.txt']
        assert (out/'sc-library.js').read_bytes() == before['sc-library.js']
        for name in ('films/FTEST01.html', 'films/FTEST02.html', 'films/STEST01.html', 'episodes/STEST01-S01E01.html'):
            s = (out/name).read_text(encoding='utf-8')
            assert s.count('data-sc-ui04-report') == 1, name
            href = re.search(r'data-sc-ui04-report href="([^"]+)"', s).group(1)
            assert parse_qs(urlsplit(href).query)['page'] == ['/'+name], name
            assert 'sc-library.js' in s
            # Existing VK links must not disappear or change.
            vk = lambda text: re.findall(r'href="https://vk\.(?:ru|com)/[^\"]+"', text)
            assert vk(s) == vk(before[name].decode('utf-8')), name
        assert 'STEST01-SP01' in (out/'films/STEST01.html').read_text(encoding='utf-8')
        assert ui.head((out/'films/FTEST01.html').read_text(encoding='utf-8')).meta['og:image'] == [ui.SHARE]
        assert ui.head((out/'films/FTEST02.html').read_text(encoding='utf-8')).meta['og:image'] == ['https://example.invalid/poster.jpg']
        locs = [x.text for x in ET.parse(out/'sitemap.xml').getroot().findall('.//{*}loc')]
        assert len(locs) == len(set(locs))
        for url in locs:
            name = url.removeprefix(ui.SITE+'/') or 'index.html'
            h = ui.head((out/name).read_text(encoding='utf-8'))
            assert h.canonical == [url], name
            assert h.meta['og:url'] == [url], name
            assert len(h.meta['og:image']) == 1 and h.meta['og:image'][0].startswith('https://'), name
            assert not any('noindex' in v for v in h.meta.get('robots', [])), name
        for name in ('faq.html','rights.html','collections.html','christmas.html'):
            assert ui.SITE+'/'+name in locs
        for name in ('404.html','report.html','episodes/MS00058-S02E44.html',*redirects):
            assert ui.SITE+'/'+name not in locs
        assert not (out/'popular.html').exists()
        for name in before:
            if re.fullmatch(r'(?:index \(\d+\)|google[^/]+|yandex_[^/]+)\.html', name):
                assert (out/name).read_bytes() == before[name], name
        print(f'PASS: {len(locs)} indexable URLs; {len(redirects)} unchanged redirects; combined episodes and specials, VK links, robots, favorites, metadata preserved; no fake ranking')


if __name__ == '__main__':
    regression()
