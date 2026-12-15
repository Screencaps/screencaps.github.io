"""Run the existing real UI09 checks, then verify UI10 on the same generated site."""
import re,sys,time,statistics
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui10_home as home
import check_metrika_ui09 as old
import check_published_ui05 as audit
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright

def main():
    original=home.apply_home
    checked=[]
    def verify(root,rows,sheets,episode_pages,updates,poster_for=None):
        path=root/'index.html'
        before=path.read_bytes()
        protection=audit.snapshot(root)
        sitemap=(root/'sitemap.xml').read_bytes()
        assets={p.name:p.read_bytes() for p in (root/'assets').glob('*.json')}
        collection=(root/'hunger-games.html').read_bytes()
        christmas=(root/'christmas.html').read_bytes()
        import json
        records=json.loads((root/'christmas-data.json').read_text(encoding='utf-8'))
        assert len(records)>0 and len({r['href'] for r in records})==len(records)
        assert all((root/r['href'].split('#')[0].lstrip('/')).is_file() for r in records)
        expected=home.choose(root,rows,sheets,episode_pages,updates)
        from home_timestamps import FIELD
        # Reconcile the shelf independently against the precise timestamps of every dated work.
        by_id={r['ID']:r for _,r in rows}
        dated=[x for x in updates if x['kind']=='work']
        assert all(FIELD in by_id[x['href'][7:-5]] for x in dated)
        order=sorted(dated,key=lambda x:(by_id[x['href'][7:-5]][FIELD],x['href']),reverse=True)[:8]
        assert [x[0] for x in expected['work']]==[x['href'] for x in order]
        print('HOME EXACT TIMESTAMP PASS:',[(x['href'],by_id[x['href'][7:-5]][FIELD]) for x in order],flush=True)
        original(root,rows,sheets,episode_pages,updates,poster_for)
        after=path.read_bytes()
        assert audit.snapshot(root)==protection
        assert (root/'sitemap.xml').read_bytes()==sitemap
        assert {p.name:p.read_bytes() for p in (root/'assets').glob('*.json')}==assets
        assert (root/'hunger-games.html').read_bytes()==collection and (root/'christmas.html').read_bytes()==christmas
        rank=re.search(rb'<section class="panel" id="sc-popularity".*?</section>',before,re.S)
        assert rank and after.count(rank.group(0))==1 and after.index(rank.group(0))<after.index(b'id="search"')
        assert b'/assets/hunger-games/theme.css' not in after and b'panem-hero' not in after
        assert home.WINTER_LINK.encode() in after
        timings={False:[],True:[]}
        with serve(root,before) as origin,sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for i in range(3):
                states=[]
                for enabled in (False,True):
                    ctx=browser.new_context(viewport={'width':1440,'height':900},extra_http_headers={'X-SC-Test-Variant':'ui09' if enabled else 'ui08'},service_workers='block')
                    ctx.route(lambda u:urlsplit(u).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
                    page=ctx.new_page()
                    requests=[];errors=[]
                    page.on('request',lambda r:requests.append(r.url))
                    page.on('pageerror',lambda e:errors.append(type(e).__name__))
                    start=time.monotonic()
                    page.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
                    assert page.locator('body').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(15, 23, 34)'
                    page.wait_for_function("typeof loading!=='undefined' && !loading && scSnapshotActive && !!document.querySelector('#cards .movie')",timeout=120000)
                    timings[enabled].append(round((time.monotonic()-start)*1000))
                    states.append(page.evaluate("""()=>({works:data.map(x=>[x.id,x.title,x.type]),cards:[...document.querySelectorAll('#cards .movie')].map(a=>a.getAttribute('href')),count:document.querySelector('#count').innerText,stats:document.querySelector('#sc-numbers-grid').innerText})"""))
                    assert sum('/assets/catalog-index-' in u for u in requests)==1
                    assert not any('/assets/episode-pages-' in u or 'docs.google.com' in u or 'api-metrika.yandex' in u for u in requests)
                    if enabled and i==0:
                        refuse=page.locator('#sc-refuse')
                        if refuse.is_visible():refuse.click()
                        assert page.locator('#sc-home').count()==1
                        assert page.locator('#sc-home #sc-popularity details').count()==6
                        assert page.locator('#sc-home #sc-popularity details[open]').count()==0
                        assert page.locator('#sc-winter-title').is_visible()
                        assert page.locator('#sc-home .sc-home-collection a[href="/hunger-games.html"]').count()==1
                        for kind,items in expected.items():
                            shelf=page.locator('#sc-home-'+kind)
                            assert shelf.count()==bool(items)
                            if not items:continue
                            got=shelf.locator('a.sc-home-card').evaluate_all("(a)=>a.map(e=>[e.getAttribute('href'),e.querySelector('span').textContent,e.querySelector('small').textContent])")
                            assert got==[[href,title,sub] for href,_,title,sub in items]
                            assert shelf.locator('img[loading=lazy][decoding=async]').count()==len(items)
                            im=shelf.locator('img').first
                            im.scroll_into_view_if_needed()
                            page.wait_for_function("im=>im.complete && im.naturalWidth>0",arg=im.element_handle(),timeout=20000)
                        for width in (320,390,768,1440):
                            page.set_viewport_size({'width':width,'height':900})
                            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                            page.locator('#sc-popularity summary').first.click()
                            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                            page.locator('#sc-popularity summary').first.click()
                        page.locator('#sc-home a[href="#search"]').click()
                        assert urlsplit(page.url).fragment=='search'
                        name=states[-1]['works'][0][1]
                        page.locator('#search').fill(name)
                        assert page.locator('#cards .movie').count()>0
                        page.locator('#search').fill('')
                        first=page.locator('#sc-home a.sc-home-card').first
                        target=first.get_attribute('href')
                        with page.expect_response(lambda r:r.request.is_navigation_request() and r.url==origin+target,timeout=60000) as nav:first.click()
                        assert nav.value.status==200
                        page.wait_for_url(origin+target,wait_until='domcontentloaded')
                        page.locator('#detail h2').wait_for()
                        assert page.locator('link[href="/assets/sc-winter.css"]').count()==1
                        print('UI10 winter, mobile, exact update cards, rank, search and card navigation PASS',flush=True)
                        page.goto(origin+'/christmas.html',wait_until='domcontentloaded')
                        assert page.locator('.tree').count()==0
                        banner=page.locator('.sc-christmas-banner')
                        assert banner.count()==1
                        page.wait_for_function("im=>im.complete && im.naturalWidth===1600 && im.naturalHeight===800",arg=banner.element_handle(),timeout=30000)
                        assert page.locator('body').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(15, 23, 34)'
                        print('CHRISTMAS CINEMATIC BANNER and snow-blue palette PASS',flush=True)
                        page.wait_for_function("document.querySelector('#total').textContent!=='—' && document.querySelectorAll('#items .item').length>0",timeout=30000)
                        assert int(page.locator('#total').inner_text())==len(records)
                        assert page.locator('#items .item').count()==len(records)
                        for width in (320,390,768,1440):
                            page.set_viewport_size({'width':width,'height':900})
                            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                        page.locator('#search').fill(records[0]['title'])
                        assert page.locator('#items .item').count()>0
                        page.locator('#search').fill('')
                        assert page.locator('#items .item').count()==len(records)
                        page.locator('#snow-toggle').click()
                        assert page.locator('#hero').evaluate("el=>el.classList.contains('snow-off')") or page.locator('#snow-toggle').get_attribute('aria-pressed')=='false'
                        print('CHRISTMAS BROWSER PASS: records, filters, snow toggle and mobile',len(records),flush=True)
                    assert not errors
                    page.close()
                    ctx.unroute_all(behavior='wait')
                    ctx.close()
                assert states[0]==states[1]
            browser.close()
        a=statistics.median(timings[False]);b=statistics.median(timings[True])
        print('UI10 timings before/after:',timings,'median',a,b,flush=True)
        assert b<=a*1.5+100
        print('UI10 PASS: home only, collections unchanged, UI08/UI09 preserved',flush=True)
        checked.append(True)
    with patch.object(home,'apply_home',side_effect=verify):
        status=old.main()
    return status or (0 if checked==[True] else 1)
if __name__=='__main__':sys.exit(main())
