"""UI15 full read-only data and browser regression after UI08–UI14."""
import hashlib,sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui15_collections as u
import check_ui14 as prior
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright

def digest(data):return hashlib.sha256(data).digest()

def main():
    original=u.apply_collections
    completed=[]
    def verify(root,registry):
        root=Path(root)
        before={p:digest(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
        pagepath=root/'collections.html'
        old=pagepath.read_text(encoding='utf-8')
        cards=u.prepare(root,registry)
        original(root,registry)
        new=pagepath.read_text(encoding='utf-8')
        assert set(p for p in root.rglob('*') if p.is_file())==set(before)|{root/'assets/sc-collections.css'}
        assert all(digest(p.read_bytes())==h for p,h in before.items() if p!=pagepath)
        assert new==u.enhance(old,cards)
        assert u.MAIN.sub(lambda m:m[1]+m[3],new).replace(u.LINK,'',1)==u.MAIN.sub(lambda m:m[1]+m[3],old)
        assert len(cards)>=2
        print('UI15 EXACT PASS: collection directory only; individual collections, data, all other files and links preserved',flush=True)
        with serve(root,b'') as origin,sync_playwright() as pw:
            browser=pw.chromium.launch()
            ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
            ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            page=ctx.new_page()
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            response=page.goto(origin+'/collections.html',wait_until='domcontentloaded',timeout=120000)
            assert response.status==200
            refuse=page.locator('#sc-refuse')
            if refuse.is_visible():refuse.click()
            assert page.locator('#sc-collections h1').inner_text()=='Коллекции'
            assert page.locator('#sc-collections .sc-collection-tile').count()==len(cards)
            for c in cards:
                tile=page.locator(f'[data-collection="{c["slug"]}"]')
                assert tile.count()==1 and tile.get_attribute('href')==c['href']
                assert int(tile.get_attribute('data-count'))==c['count']
                if c['total'] is not None:assert int(tile.get_attribute('data-total'))==c['total']
                assert tile.locator('h2').inner_text()==c['title']
                assert tile.locator('p').inner_text()==c['description']
                img=tile.locator('img')
                assert img.get_attribute('src')==c['cover']
                img.scroll_into_view_if_needed()
                page.wait_for_function('im=>im.complete && im.naturalWidth>0',arg=img.element_handle(),timeout=30000)
            for w in (320,390,768,1440):
                page.set_viewport_size({'width':w,'height':900})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),w
                grid=page.locator('.sc-collections-grid')
                cols=grid.evaluate("e=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
                assert cols==(1 if w<=700 else 2),w
                for c in cards:
                    tile=page.locator(f'[data-collection="{c["slug"]}"]')
                    assert tile.locator('.sc-collection-open').bounding_box()['height']>=44
            for c in cards:
                page.goto(origin+'/collections.html',wait_until='domcontentloaded')
                page.locator(f'[data-collection="{c["slug"]}"]').click()
                page.wait_for_url(origin+c['href'],wait_until='domcontentloaded',timeout=60000)
                if c['slug']=='christmas':
                    assert page.locator('.sc-christmas-banner').count()==1
                    assert page.locator('#snow-toggle').count()==1
                elif c['slug']=='panem':
                    assert page.locator('.collection-hero').count()==1
                    assert page.locator('.collection-card').count()==c['total']
                    assert page.locator('.collection-card .collection-link').count()==c['count']
            assert not errors,errors
            browser.close()
        print('UI15 BROWSER PASS: covers, exact counters, collection links, 4 widths, individual themes',flush=True)
        completed.append(True)
    with patch.object(u,'apply_collections',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)

if __name__=='__main__':sys.exit(main())
