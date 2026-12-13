"""UI13 full generated-site audit, after the complete UI12 regression suite."""
import hashlib,re,sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui13_related as u
import check_ui12 as prior
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright

def digest(data):return hashlib.sha256(data).digest()

def main():
    original=u.apply_related
    complete=[]
    def verify(root,rows,sheets,special_groups,material_ready,vk_urls,poster_for):
        root=Path(root)
        before={p:digest(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
        items=u.records(rows,sheets,special_groups,material_ready,vk_urls)
        expected=u.recommendations(items)
        paths={root/'films'/f'{ident}.html':ident for ident in items}
        assert expected==u.recommendations(dict(reversed(list(items.items()))))
        original(root,rows,sheets,special_groups,material_ready,vk_urls,poster_for)
        assert set(p for p in root.rglob('*') if p.is_file())==set(before)|{root/'assets/sc-related.css'}
        samples={}
        changed=links=0
        for p,h in before.items():
            raw=p.read_bytes()
            if digest(raw)==h:
                if p in paths:assert not expected[paths[p]],p
                continue
            assert p in paths,p
            ident=paths[p]
            s=raw.decode('utf-8')
            assert digest(u.restore(s).encode('utf-8'))==h,p
            assert len(raw)-len(u.restore(s).encode('utf-8'))<=16000
            block=s[s.index(u.START):s.index(u.END)+len(u.END)]
            ids=re.findall(r'<a class="sc-related-card" href="/films/([A-Za-z0-9_-]+)\.html">',block)
            assert ids==expected[ident] and 0<len(ids)<=6 and len(set(ids))==len(ids) and ident not in ids
            assert len({items[i]['identity'] for i in ids})==len(ids)
            for i in ids:
                assert u.similarity(items[ident],items[i]) is not None
                assert (root/'films'/f'{i}.html').is_file()
            assert block.count('loading="lazy" decoding="async"')==len(ids)
            assert '<script' not in block and 'href="https://vk' not in block
            samples.setdefault(items[ident]['category'],ident)
            changed+=1
            links+=len(ids)
        assert changed==sum(bool(x) for x in expected.values())
        assert len(samples)==5,samples
        print(f'UI13 EXACT PASS: {changed} canonical work pages, {links} unique-per-page related links; all previous pages recover exactly; all unrelated files unchanged',flush=True)
        with serve(root,b'') as origin,sync_playwright() as pw:
            browser=pw.chromium.launch()
            ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
            ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            page=ctx.new_page()
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            for category,ident in samples.items():
                target=origin+'/films/'+ident+'.html'
                page.goto(target,wait_until='domcontentloaded',timeout=120000)
                refuse=page.locator('#sc-refuse')
                if refuse.is_visible():refuse.click()
                block=page.locator('#detail .sc-related')
                assert block.count()==1 and block.get_by_role('heading',name='Похожие произведения').is_visible()
                assert page.locator('link[href="/assets/sc-work-card.css"]').count()==1
                if category in u.SERIES:assert page.locator('link[href="/assets/sc-seasons.css"]').count()==1
                cards=block.locator('a.sc-related-card')
                assert cards.count()==len(expected[ident])
                assert cards.evaluate_all("a=>a.map(e=>e.getAttribute('href'))")==[f'/films/{i}.html' for i in expected[ident]]
                for w in (320,390,768,1440):
                    page.set_viewport_size({'width':w,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(ident,w)
                    assert cards.first.bounding_box()['width']>0
                    assert block.locator('img[loading=lazy][decoding=async]').count()==cards.count()
                    if w<=600 and cards.count()>2:
                        assert block.locator('.sc-related-list').evaluate('e=>e.scrollWidth>e.clientWidth')
                first=cards.first
                image=first.locator('img')
                image.scroll_into_view_if_needed()
                page.wait_for_function('im=>im.complete && im.naturalWidth>0',arg=image.element_handle(),timeout=30000)
                href=first.get_attribute('href')
                first.click()
                page.wait_for_url(origin+href,wait_until='domcontentloaded',timeout=60000)
                assert page.locator('#detail article[data-sc-work-card] h2').is_visible()
                print('UI13 BROWSER PASS:',category,ident,'4 widths, posters, navigation',flush=True)
            assert not errors,errors
            browser.close()
        complete.append(True)
    with patch.object(u,'apply_related',side_effect=verify):
        status=prior.main()
    return status or (0 if complete==[True] else 1)

if __name__=='__main__':sys.exit(main())
