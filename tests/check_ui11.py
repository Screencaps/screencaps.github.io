"""Run full UI08–10 verification, then check UI11 on generated real data."""
import sys,hashlib,time,statistics
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui11_detail as ui
import check_ui10 as prior
import check_published_ui05 as audit
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright

def digest(p):
    return hashlib.sha256(p.read_bytes()).digest()

def main():
    original=ui.apply_detail
    checked=[]
    def verify(root,rows):
        paths={root/'films'/f'{r["ID"]}.html' for _,r in rows}
        before={p:p.read_text(encoding='utf-8') for p in paths}
        protected={p:digest(p) for p in root.rglob('*') if p.is_file() and p not in paths}
        links=audit.snapshot(root)
        original(root,rows)
        assert all(ui.restore(p.read_text(encoding='utf-8'))==old for p,old in before.items())
        assert {p:digest(p) for p in root.rglob('*') if p.is_file() and p not in paths and p!=root/'assets/sc-work-card.css'}==protected
        assert audit.snapshot(root)==links
        print('UI11 EXACT CONTENT PASS:',len(paths),'canonical cards;',len(protected),'other files byte-identical; all VK links and redirects preserved',flush=True)
        samples={}
        for cat,r in rows:samples.setdefault(cat,r['ID'])
        assert samples
        with serve(root,b'') as origin,sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block',permissions=['clipboard-read','clipboard-write'])
            ctx.route(lambda u:urlsplit(u).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            page=ctx.new_page()
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            for cat,ident in samples.items():
                target=origin+'/films/'+ident+'.html'
                page.goto(target,wait_until='domcontentloaded',timeout=120000)
                card=page.locator('#detail article[data-sc-work-card]')
                assert card.count()==1 and card.locator('h2').is_visible()
                assert page.locator('link[href="/assets/sc-work-card.css"]').count()==1
                assert page.locator('body').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(15, 23, 34)'
                assert card.locator('.sc-work-overview').evaluate("e=>getComputedStyle(e).display")=='grid'
                assert page.locator('.sc-vk-logo').evaluate("e=>getComputedStyle(e).color")=='rgb(142, 197, 255)'
                assert page.locator('.sc-utility').evaluate("e=>getComputedStyle(e).borderTopColor")=='rgb(51, 65, 85)'
                refuse=page.locator('#sc-refuse')
                if refuse.is_visible():refuse.click()
                for w in (320,390,768,1440):
                    page.set_viewport_size({'width':w,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(cat,w)
                    box=card.locator('.sc-work-info').bounding_box()
                    assert box and box['width']>0
                    poster=card.locator('.sc-work-overview>.poster')
                    if poster.count():
                        pb=poster.bounding_box()
                        assert pb and pb['width']<=201 and pb['x']+pb['width']<=box['x']+1
                    assert card.locator('#orderFilm').is_visible()
                assert card.locator('.sc-work-description h3').inner_text()=='Описание'
                fav=card.locator('[data-sc-fav]')
                fav.wait_for()
                pressed=fav.get_attribute('aria-pressed')
                fav.click()
                assert fav.get_attribute('aria-pressed')!=pressed
                fav.click()
                assert fav.get_attribute('aria-pressed')==pressed
                button=card.get_by_role('button',name='Скопировать ссылку на карточку')
                button.click()
                assert button.inner_text()=='Ссылка скопирована' or page.evaluate('navigator.clipboard.readText()')==target
                assert page.evaluate("id=>JSON.parse(localStorage.getItem('sc_history_v1')||'[]').some(x=>x.id===id)",ident)
                print('UI11 BROWSER PASS:',cat,ident,'4 widths, favorite, copy and winter theme',flush=True)
            page.goto(origin+'/christmas.html',wait_until='domcontentloaded')
            banner=page.locator('.sc-christmas-banner')
            page.wait_for_function("im=>im.complete && im.naturalWidth===1600",arg=banner.element_handle(),timeout=30000)
            assert banner.bounding_box()['width']<=680
            assert page.locator('.sc-vk-logo').evaluate("e=>getComputedStyle(e).color")=='rgb(142, 197, 255)'
            page.wait_for_function("document.querySelectorAll('#items .item').length>0",timeout=30000)
            print('UI11 compatible with compact Christmas banner and winter header PASS',flush=True)
            assert not errors,errors
            # Verify actual episode pages keep the original layout.
            assert all(ui.LINK not in p.read_text(encoding='utf-8') for p in list((root/'episodes').glob('*.html'))[:10])
            ctx.close()
            browser.close()
        checked.append(True)
    with patch.object(ui,'apply_detail',side_effect=verify):
        status=prior.main()
    return status or (0 if checked==[True] else 1)

if __name__=='__main__':sys.exit(main())
