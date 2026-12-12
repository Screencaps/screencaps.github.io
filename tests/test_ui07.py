"""UI07 regression checks without external network."""
import sys
import re
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import ui07_header as h
import ui05_site as ui
import test_ui05 as previous

def inspect(root):
    pages=[root/'index.html',root/'faq.html',root/'rights.html',root/'report.html',root/'404.html',root/'films/FTEST01.html',root/'episodes/STEST01-S01E01.html',root/'favorites.html',root/'history.html']
    for p in pages:
        s=p.read_text(encoding='utf-8')
        nav=re.search(r'<nav class="topnav sc-primary"[^>]*>(.*?)</nav>',s,re.S)
        assert nav,p
        links=h.NavLinks(nav.group()).links
        assert links[0]['href']=='https://vk.ru/screencaps',p
        assert links[0]['aria-label']=='Группа ВКонтакте',p
        assert [x['href'] for x in links[1:]]==[url for url,_ in h.LINKS],p
        assert len(re.findall(r'<nav class="sc-utility"',s))==1,p
        assert 'href="/assets/sc-header.css"' in s,p
        assert 'href="/updates.html"' in s,p
        assert "document.querySelector('header .topnav')?.append(b);" not in s,p
    assert 'id="recent"' in (root/'index.html').read_text(encoding='utf-8')
    assert (root/'assets/sc-header.css').is_file()
    js=(root/'sc-library.js').read_text(encoding='utf-8')
    assert 'header .sc-utility, header .topnav:not(.sc-primary)' in js
    assert 'sc_favorites_v1' in js and 'sc_history_v1' in js
    assert 'Случайное произведение' in js
    print('PASS: shared header, VK link, primary order, utility row, updates block, existing library keys')

def main():
    original=ui.apply_ui05
    def wrapped(root):
        original(root)
        inspect(root)
    with patch.object(ui,'apply_ui05',side_effect=wrapped):
        # previous.regression patches apply_ui05 on the baseline, then uses the wrapped function.
        previous.regression()

if __name__=='__main__':
    main()
