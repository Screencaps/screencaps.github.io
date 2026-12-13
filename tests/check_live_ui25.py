"""Read-only public-site UI09 measurements after deployment. No writes or deploys."""
import json
import hashlib
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import re
import statistics
import calendar
from collections import Counter
from datetime import date,datetime,timedelta
import ui14_updates as history_feed
import ui23_themes as u
import ui24_statistics as stats
import ui25_orders as orders
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit,quote,parse_qs
from xml.etree import ElementTree as ET
from playwright.sync_api import sync_playwright, expect

SITE='https://screencaps.github.io'
def get(path):
    # A temporary gateway/service failure is not proof of a broken catalogue link.
    # Require a real HTTP 200 on the same origin; never skip any target.
    start=time.monotonic()
    delays=(2,4,8,16)
    for attempt in range(len(delays)+1):
        try:
            with urllib.request.urlopen(urllib.request.Request(SITE+path,headers={'User-Agent':'SCREENCAPS UI16 read-only check','Cache-Control':'no-cache'}),timeout=30) as r:
                body=r.read()
                assert r.status==200 and urlsplit(r.geturl()).hostname=='screencaps.github.io'
            if attempt:print('LIVE HTTP RECOVERED:',path,'attempt',attempt+1,'HTTP 200',flush=True)
            return body,round((time.monotonic()-start)*1000)
        except urllib.error.HTTPError as e:
            print('LIVE HTTP ERROR:',e.code,path,'attempt',attempt+1,flush=True)
            if e.code not in (502,503,504) or attempt==len(delays):raise
            e.close()
            time.sleep(delays[attempt])
        except (urllib.error.URLError,TimeoutError) as e:
            print('LIVE NETWORK ERROR:',path,type(e).__name__,'attempt',attempt+1,flush=True)
            if attempt==len(delays):raise
            time.sleep(delays[attempt])

def current_snapshot():
    """Read a fresh HTML/index pair, retry only a version transition, never hide a missing current index."""
    for attempt in range(6):
        home,ms=get('/?sc-audit='+str(time.time_ns()))
        path=re.search(rb'const scFastPath="(/assets/catalog-index-[a-f0-9]{20}\.json)"',home)
        assert path,'Snapshot URL missing'
        snapshot_path=path.group(1).decode()
        try:
            raw,_=get(snapshot_path)
        except urllib.error.HTTPError as e:
            if e.code!=404 or attempt==5:raise
            e.close()
            print('LIVE SNAPSHOT RECHECK: index 404; re-read current home',snapshot_path,flush=True)
            time.sleep(3*(attempt+1))
            continue
        assert hashlib.sha256(raw).hexdigest()[:20]==snapshot_path.rsplit('-',1)[1][:-5],'Snapshot digest mismatch'
        latest,_=get('/?sc-audit='+str(time.time_ns()))
        if path.group(1) not in latest:
            print('LIVE SNAPSHOT RECHECK: deployment changed during read',flush=True)
            if attempt==5:raise AssertionError('Unstable deployed snapshot')
            time.sleep(3*(attempt+1))
            continue
        if attempt:print('LIVE SNAPSHOT RECOVERED:',snapshot_path,flush=True)
        return latest,ms,snapshot_path,raw,json.loads(raw)
    raise AssertionError('Current snapshot unavailable')

def parts(s):return [v.strip().lower() for v in re.split(r'[,;]+',s or '') if v.strip()]

def main():
    # Allow the separate production workflow to complete before measuring.
    for i in range(60):
        try:
            home,ms=get('/')
            if b'scSnapshotActive' in home and b'catalog-index-' in home and b'id="sc-popularity-style"' in home and b'class="sc-pop-card"' in home and b'id="sc-home"' in home and b'id="sc-winter-title"' in home:
                css,_=get('/assets/sc-winter.css')
                data,_=get('/christmas-data.json')
                records=json.loads(data)
                if b'body{background:#0F1722;' in css and isinstance(records,list) and records:
                    winter,_=get('/christmas.html')
                    header_css,_=get('/assets/sc-header.css')
                    if b'Winter palette: ordinary pages only.' in header_css and b'class="sc-christmas-banner"' in winter and b'/assets/sc-christmas-banner.webp' in winter and b'.hero{width:100%;max-width:680px;' in winter:
                        detail,_=get('/films/F00001.html')
                        if b'data-sc-work-card' in detail and b'/assets/sc-work-card.css' in detail:
                            work_css,_=get('/assets/sc-work-card.css')
                            if b'.sc-work-overview' in work_css:
                                series,_=get('/films/S00331.html')
                                season_css,_=get('/assets/sc-seasons.css')
                                if b'sc-season-section' in series and b'sc-ui12-progress' in series and b'.sc-season-progress' in season_css:
                                    related,_=get('/films/F00268.html')
                                    related_css,_=get('/assets/sc-related.css')
                                    if b'class="sc-related"' in related and b'.sc-related-list' in related_css and b'id="recent"' not in home and b'recentItems' not in home:
                                        feed,_=get('/updates.html')
                                        update_css,_=get('/assets/sc-updates.css')
                                        update_js,_=get('/assets/sc-updates.js')
                                        if b'id="sc-update-feed"' in feed and b'.sc-update-group' in update_css and b'pageSize=40' in update_js:
                                            directory,_=get('/collections.html')
                                            collection_css,_=get('/assets/sc-collections.css')
                                            if b'id="sc-collections"' in directory and b'.sc-collection-tile' in collection_css and b'id="sc-filter-panel"' in home:
                                                filter_css,_=get('/assets/sc-filters.css')
                                                if b'#sc-active-filters' in filter_css:
                                                    library,_=get('/library.html')
                                                    library_js,_=get('/sc-library.js')
                                                    library_css,_=get('/assets/sc-library-v2.css')
                                                    if b'id="sc-lib"' in library and b'sc_library_v2' in library_js and b'#sc-lib-grid' in library_css and b'/assets/sc-share-menu.js' in home:
                                                        share_js,_=get('/assets/sc-share-menu.js')
                                                        qr_js,_=get('/assets/sc-qr.js')
                                                        share_css,_=get('/assets/sc-share-menu.css')
                                                        if b'scQrMatrix' in qr_js and b'sc-share-dialog' in share_js and b'.sc-share-dialog' in share_css and b'class="sc-skip"' in home:
                                                            quality_css,_=get('/assets/sc-quality.css')
                                                            rights,_=get('/rights.html')
                                                            if b'sc-support-layout' in rights and b'.sc-skip' in quality_css and b'id="sc-smart-wrap"' in home:
                                                                smart_css,_=get('/assets/sc-smart-search.css')
                                                                if b'#sc-smart-popup' in smart_css and b'sc20Find' in home and b'id="sc-calendar"' in feed and b'calRowDate' in update_js:
                                                                    calendar_css,_=get('/assets/sc-calendar.css')
                                                                    if b'#sc-cal-grid' in calendar_css and b'id="sc-subscriptions"' in library and b'const subKey=' in library_js:
                                                                        sub_css,_=get('/assets/sc-subscriptions.css')
                                                                        sub_data,_=get('/assets/sc-subscription-feed.json')
                                                                        if b'#sc-subscriptions' in sub_css and json.loads(sub_data).get('schema')==1 and directory.count(b'data-theme="curated"')==8:
                                                                            theme_css,_=get('/assets/sc-themes.css')
                                                                            theme_js,_=get('/assets/sc-themes.js')
                                                                            theme_page,_=get('/collection-harry-potter.html')
                                                                            if b'#sc-theme' in theme_css and b'sc-theme-count' in theme_js and b'data-theme-slug="harry-potter"' in theme_page and b'data-sc-stat-link' in home:
                                                                                stat_page,_=get('/statistics.html')
                                                                                stat_js,_=get('/assets/sc-statistics.js')
                                                                                stat_css,_=get('/assets/sc-statistics.css')
                                                                                if b'id="sc-stat-data"' in stat_page and b'sc-stat-category' in stat_js and b'#sc-statistics' in stat_css and b'data-sc-order-link' in home:
                                                                                    order_page,_=get('/orders.html')
                                                                                    order_js,_=get('/assets/sc-orders.js')
                                                                                    order_css,_=get('/assets/sc-orders.css')
                                                                                    if b'id="sc-order-data"' in order_page and b'sc-order-' in order_js and b'#sc-orders' in order_css:break
        except Exception as e:print('Waiting for deployment:',str(e),flush=True)
        time.sleep(10)
    else:raise AssertionError('UI25 not visible on public site')
    assert b'/assets/hunger-games/theme.css' not in home
    assert b'/assets/sc-winter.css' in home
    get('/assets/sc-winter.css')
    panem,_=get('/hunger-games.html')
    winter,_=get('/christmas.html')
    assert b'/assets/hunger-games/theme.css' in panem
    assert b'id="snow-toggle"' in winter
    assert b'class="tree"' not in winter
    banner_data,_=get('/assets/sc-christmas-banner.webp')
    assert banner_data[:4]==b'RIFF' and banner_data[8:12]==b'WEBP' and len(banner_data)<350000
    print('LIVE CHRISTMAS banner bytes:',len(banner_data),flush=True)
    assert len(records)==len({r['href'] for r in records})
    assert all(r.get('title') and r.get('category') for r in records)
    print('LIVE CHRISTMAS DATA count:',len(records),flush=True)
    print('LIVE UI10 separate collections PASS',flush=True)
    home,ms,snapshot_path,raw,manifest=current_snapshot()
    assert manifest['schema']==1 and len(manifest['works'])>100
    print('LIVE HTML bytes:',len(home),'snapshot bytes:',len(raw),'works:',len(manifest['works']),'generatedAt:',manifest['generatedAt'],flush=True)
    sm,_=get('/sitemap.xml')
    urls=[x.text for x in ET.fromstring(sm).findall('.//{*}loc')]
    assert len(urls)==len(set(urls)) and len(urls)>100
    for p in ('/faq.html','/rights.html','/collections.html','/christmas.html','/updates.html'):
        assert SITE+p in urls
        get(p)
    print('LIVE sitemap unique URLs:',len(urls),flush=True)
    samples=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        for i in range(3):
            ctx=browser.new_context(viewport={'width':1440,'height':900})
            ctx.route(lambda u:urlsplit(u).hostname!='screencaps.github.io',lambda r:r.abort())
            page=ctx.new_page()
            errors=[]
            requests=[]
            page.on('pageerror',lambda e: errors.append(str(e)))
            page.on('request',lambda r:requests.append(r.url))
            start=time.monotonic()
            page.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
            page.wait_for_selector('#cards .movie',timeout=180000)
            elapsed=round((time.monotonic()-start)*1000)
            samples.append(elapsed)
            assert page.evaluate('scSnapshotActive && !loading')
            assert page.evaluate('data.length')==len(manifest['works'])
            assert not any('docs.google.com/spreadsheets' in u for u in requests),requests
            nav=page.evaluate("""()=>{const n=performance.getEntriesByType('navigation')[0];return {ttfb:Math.round(n.responseStart),domContentLoaded:Math.round(n.domContentLoadedEventEnd),transferSize:n.transferSize,decodedBodySize:n.decodedBodySize}}""")
            print('LIVE first card ms:',elapsed,'navigation:',json.dumps(nav),'Google Sheets requests: 0',flush=True)
            assert not any('api-metrika.yandex' in u for u in requests)
            if i==0:
                refuse=page.locator('#sc-refuse')
                if refuse.is_visible():refuse.click()
                assert page.locator('body').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(15, 23, 34)'
                assert page.locator('#sc-popularity').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(26, 35, 50)'
                assert page.locator('header .brand').first.evaluate("e=>getComputedStyle(e).color")=='rgb(234, 242, 255)'
                assert page.locator('header .brand span').first.evaluate("e=>getComputedStyle(e).color")=='rgb(142, 197, 255)'
                print('LIVE UI10 snow-blue colors PASS',flush=True)
                def header_check(p,panem=False):
                    assert p.locator('.sc-primary a').count()==7
                    assert p.locator('.sc-vk-logo').evaluate("e=>getComputedStyle(e).color")==('rgb(239, 184, 102)' if panem else 'rgb(142, 197, 255)')
                    if not panem:
                        assert p.locator('.sc-utility').evaluate("e=>getComputedStyle(e).borderTopColor")=='rgb(51, 65, 85)'
                        assert p.locator('.sc-primary a[href="/about.html"]').evaluate("e=>getComputedStyle(e).color")=='rgb(175, 192, 214)'
                    for width in (320,390,768,1440):
                        p.set_viewport_size({'width':width,'height':900})
                        assert p.locator('header').evaluate('e=>e.scrollWidth<=e.clientWidth+1'),width
                    print('LIVE WINTER HEADER PASS:',urlsplit(p.url).path,'Panem' if panem else 'snow-blue',flush=True)
                page.locator('.sc-utility button').wait_for()
                assert page.locator('.sc-utility button').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(32, 45, 64)'
                assert page.locator('.sc-primary a[aria-current="page"]').evaluate("e=>getComputedStyle(e).color")=='rgb(234, 242, 255)'
                header_check(page)
                extra=ctx.new_page()
                extra.goto(SITE+'/hunger-games.html',wait_until='domcontentloaded',timeout=60000)
                extra.evaluate("document.documentElement.dataset.scTheme='panem'")
                header_check(extra,True)
                extra.close()
                showcase=page.locator('#sc-home')
                assert showcase.count()==1
                assert showcase.locator('#sc-winter-title').is_visible()
                assert showcase.locator('a[href="/christmas.html"]').count()==2
                assert showcase.locator('.sc-home-collection a[href="/hunger-games.html"]').count()==1
                for kind in ('work','episode'):
                    shelf=showcase.locator('#sc-home-'+kind)
                    assert shelf.count()==1
                    cards=shelf.locator('a.sc-home-card')
                    assert 0<cards.count()<=8
                    links=cards.evaluate_all("(a)=>a.map(e=>e.getAttribute('href'))")
                    assert len(links)==len(set(links))
                    for link in links:
                        assert link.startswith('/films/' if kind=='work' else '/episodes/')
                        get(link)
                    assert cards.locator('img[loading=lazy][decoding=async]').count()==cards.count()
                    im=cards.locator('img').first
                    im.scroll_into_view_if_needed()
                    page.wait_for_function("im=>im.complete && im.naturalWidth>0",arg=im.element_handle(),timeout=30000)
                    print('LIVE UI10 shelf:',kind,cards.count(),flush=True)
                assert showcase.locator('#sc-popularity').count()==1
                panel=page.locator('#sc-popularity')
                assert panel.count()==1
                groups=panel.locator('details')
                assert groups.count()==6
                assert panel.locator('details[open]').count()==0
                assert 'Метрик' not in panel.inner_text() and 'просмотров' not in panel.inner_text()
                totals=[]
                for g in groups.all():
                    g.locator('summary').click()
                    items=g.locator('li')
                    assert items.count()<=20
                    links=g.locator('li a').evaluate_all('(a)=>a.map(e=>e.getAttribute("href"))')
                    assert len(links)==len(set(links)) and all(re.fullmatch(r'/films/[A-Za-z0-9_-]+\.html',u) for u in links)
                    assert items.count()==g.locator('a.sc-pop-card img[loading=lazy][decoding=async]').count()
                    assert items.count()==g.locator('a.sc-pop-card span').count()
                    assert all(t.strip() for t in g.locator('a.sc-pop-card span').all_text_contents())
                    assert 'просмотров' not in g.inner_text() and 'Метрик' not in g.inner_text()
                    images=g.locator('a.sc-pop-card img')
                    if items.count():
                        im=images.first
                        im.scroll_into_view_if_needed()
                        page.wait_for_function("img=>img.complete && img.naturalWidth>0",arg=im.element_handle(),timeout=30000)
                        assert im.bounding_box()['width']<=105
                    totals.append({'positions':items.count()})
                    g.locator('summary').click()
                assert totals[0]['positions']>0
                print('LIVE UI09 poster groups:',json.dumps(totals),flush=True)
                print('LIVE UI09 compact posters, hidden metrics, titles and lazy loading PASS',flush=True)
                target=groups.first.locator('li a').first.get_attribute('href')
                target_title=groups.first.locator('a.sc-pop-card span').first.text_content().strip()
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    groups.first.locator('summary').click()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                    assert groups.first.locator('a.sc-pop-card img').first.bounding_box()['width']<=105
                    groups.first.locator('summary').click()
                print('LIVE UI09 expanded mobile panels PASS',flush=True)
                showcase.locator('a[href="#search"]').click()
                assert urlsplit(page.url).fragment=='search'
                print('LIVE UI10 winter showcase, mobile shelves and catalog jump PASS',flush=True)
                name=page.locator('#cards .movie .info strong').first.inner_text()
                start=time.monotonic()
                page.locator('#search').fill(name)
                page.wait_for_function("(name)=>Array.from(document.querySelectorAll('#cards .movie .info strong')).some(e=>e.textContent===name)",arg=name,timeout=20000)
                print('LIVE search ms:',round((time.monotonic()-start)*1000),flush=True)
                page.locator('#search').fill('')
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                print('LIVE responsive, search, stats, snapshot PASS',flush=True)
                groups.first.locator('summary').click()
                with page.expect_response(lambda r:r.request.is_navigation_request() and r.url==SITE+target,timeout=60000) as nav:
                    groups.first.locator('a.sc-pop-card img').first.click()
                assert nav.value.status==200
                page.wait_for_url(SITE+target,wait_until='domcontentloaded',timeout=60000)
                page.locator('#detail h2').wait_for()
                assert page.locator('#detail h2').inner_text().strip()==target_title
                assert page.locator('link[href="/assets/sc-winter.css"]').count()==1
                assert page.locator('body').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(15, 23, 34)'
                print('LIVE UI09 ranked work link HTTP 200 and UI10 snow-blue detail PASS',flush=True)
                ctx.grant_permissions(['clipboard-read','clipboard-write'],origin=SITE)
                for category,ident in [('Фильмы','F00001'),('Сериалы','S00001'),('Мультфильмы','M00001'),('Дорамы','D00001'),('Мультсериалы','MS00001')]:
                    work_url=SITE+'/films/'+ident+'.html'
                    response=page.goto(work_url,wait_until='domcontentloaded',timeout=60000)
                    assert response.status==200
                    card=page.locator('#detail article[data-sc-work-card]')
                    assert card.count()==1 and card.locator('h2').is_visible()
                    assert page.locator('link[href="/assets/sc-work-card.css"]').count()==1
                    assert card.locator('.sc-work-overview').evaluate("e=>getComputedStyle(e).display")=='grid'
                    assert card.locator('.sc-work-description h3').inner_text()=='Описание'
                    assert card.locator('#orderFilm').get_attribute('href')=='https://vk.me/screencaps'
                    for width in (320,390,768,1440):
                        page.set_viewport_size({'width':width,'height':900})
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(ident,width)
                        info=card.locator('.sc-work-info').bounding_box()
                        poster=card.locator('.sc-work-overview>.poster')
                        assert info and info['width']>0
                        if poster.count():
                            pb=poster.bounding_box()
                            assert pb and pb['width']<=201 and pb['x']+pb['width']<=info['x']+1
                    fav=card.locator('[data-sc-fav]')
                    fav.wait_for()
                    state=fav.get_attribute('aria-pressed')
                    fav.click()
                    assert fav.get_attribute('aria-pressed')!=state
                    fav.click()
                    assert fav.get_attribute('aria-pressed')==state
                    assert page.evaluate("id=>JSON.parse(localStorage.getItem('sc_history_v1')||'[]').some(x=>x.id===id)",ident)
                    card.get_by_role('button',name='Скопировать ссылку на карточку').click()
                    page.wait_for_function("()=>navigator.clipboard.readText().then(s=>s===location.origin+location.pathname)",timeout=10000)
                    header_check(page)
                    print('LIVE UI11 BROWSER PASS:',category,ident,'4 widths, favorite, history, copy, header',flush=True)
                print('LIVE UI11 FIVE CATEGORIES PASS',flush=True)
                episode_url=None
                for kind,ident in [('series','S00572'),('mixed','MS00016'),('dorama','D00012'),('special','D00032'),('combined','S00331')]:
                    url=SITE+'/films/'+ident+'.html'
                    response=page.goto(url,wait_until='domcontentloaded',timeout=60000)
                    assert response.status==200
                    section=page.locator('#detail .sc-season-section')
                    assert section.count()==1
                    assert page.locator('link[href="/assets/sc-seasons.css"]').count()==1
                    assert page.locator('link[href="/assets/sc-work-card.css"]').count()==1
                    season=section.locator('details[id^="sc-ui12-season-"]').first
                    assert season.count()==1
                    summary=season.locator('summary')
                    state=season.evaluate('e=>e.open')
                    summary.click()
                    assert season.evaluate('e=>e.open')!=state
                    summary.click()
                    assert season.evaluate('e=>e.open')==state
                    section.locator('details').evaluate_all("ds=>ds.forEach(d=>d.open=true)")
                    progress=section.locator('progress')
                    counts=progress.evaluate_all("ps=>ps.map(p=>[p.value,p.max])")
                    total=section.locator(':scope > p').first.inner_text()
                    match=re.fullmatch(r'Добавлено (\d+) из (\d+) серий',total)
                    assert match and [sum(c[0] for c in counts),sum(c[1] for c in counts)]==[int(match[1]),int(match[2])],(ident,counts,total)
                    for width in (320,390,768,1440):
                        page.set_viewport_size({'width':width,'height':900})
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(ident,width)
                        assert progress.first.is_visible()
                        assert summary.bounding_box()['height']>=44
                    if kind=='mixed':
                        assert section.locator('a.episode-card:has(.episode-ready)').count()>0
                        assert section.locator('a.episode-card:not(:has(.episode-ready))').count()>0
                        jump=section.locator('.sc-season-jump a').last
                        target=jump.get_attribute('href')
                        jump.click()
                        assert urlsplit(page.url).fragment==target[1:] and page.locator(target).count()==1
                    if kind=='special':
                        assert section.locator('details[id^="specials-"] article.episode-card a.vk').count()>0
                    if kind=='combined':
                        assert section.get_by_text('объединённый эпизод',exact=False).count()>0
                    if episode_url is None:episode_url=section.locator('a.episode-card').first.get_attribute('href')
                    print('LIVE UI12 PASS:',kind,ident,counts,'4 widths',flush=True)
                assert episode_url
                response=page.goto(SITE+episode_url,wait_until='domcontentloaded',timeout=60000)
                assert response.status==200
                assert page.locator('link[href="/assets/sc-seasons.css"]').count()==1
                nav=page.locator('#detail .episode-nav')
                all_seasons=nav.get_by_text('Все сезоны',exact=True)
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                    assert all_seasons.is_visible() and all_seasons.bounding_box()['height']>=44
                print('LIVE UI12 EPISODE NAV PASS',flush=True)
                for category,ident in [('Фильмы','F00268'),('Сериалы','S00572'),('Мультфильмы','M00218'),('Мультсериалы','MS00016'),('Дорамы','D00050')]:
                    response=page.goto(SITE+'/films/'+ident+'.html',wait_until='domcontentloaded',timeout=60000)
                    assert response.status==200
                    block=page.locator('#detail .sc-related')
                    assert block.count()==1 and block.get_by_role('heading',name='Похожие произведения').is_visible()
                    assert page.locator('link[href="/assets/sc-related.css"]').count()==1
                    assert page.locator('link[href="/assets/sc-work-card.css"]').count()==1
                    if category in ('Сериалы','Мультсериалы','Дорамы'):
                        assert page.locator('link[href="/assets/sc-seasons.css"]').count()==1
                    cards=block.locator('a.sc-related-card')
                    hrefs=cards.evaluate_all("a=>a.map(e=>e.getAttribute('href'))")
                    assert 0<len(hrefs)<=6 and len(hrefs)==len(set(hrefs))
                    assert '/films/'+ident+'.html' not in hrefs
                    assert all(re.fullmatch(r'/films/[A-Za-z0-9_-]+\.html',h) for h in hrefs)
                    assert block.locator('img[loading=lazy][decoding=async]').count()==len(hrefs)
                    assert page.locator('[data-sc-ui04-report]').count()==1
                    for width in (320,390,768,1440):
                        page.set_viewport_size({'width':width,'height':900})
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(ident,width)
                        if width<=600 and len(hrefs)>2:
                            assert block.locator('.sc-related-list').evaluate('e=>e.scrollWidth>e.clientWidth')
                    image=cards.first.locator('img')
                    image.scroll_into_view_if_needed()
                    page.wait_for_function('im=>im.complete && im.naturalWidth>0',arg=image.element_handle(),timeout=30000)
                    for h in hrefs:get(h)
                    with page.expect_response(lambda r:r.request.is_navigation_request() and r.url==SITE+hrefs[0],timeout=60000) as response:
                        cards.first.click()
                    assert response.value.status==200
                    page.wait_for_url(SITE+hrefs[0],wait_until='domcontentloaded',timeout=60000)
                    assert page.locator('#detail article[data-sc-work-card] h2').is_visible()
                    print('LIVE UI13 PASS:',category,ident,len(hrefs),'links, posters, 4 widths and navigation',flush=True)
                page.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
                page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
                assert page.locator('#recent').count()==0
                assert page.locator('#sc-home-work a.sc-home-card').count()>0
                assert page.locator('#sc-home-episode a.sc-home-card').count()>0
                print('LIVE UI14 HOME PASS: old block removed, both UI10 shelves preserved',flush=True)
                response=page.goto(SITE+'/updates.html',wait_until='domcontentloaded',timeout=120000)
                assert response.status==200
                feed=page.locator('#sc-update-feed')
                groups=feed.locator('.sc-update-group')
                entries=feed.locator('[data-sc-update-entry]')
                total=entries.count()
                n_groups=groups.count()
                n_days=feed.locator('.update-day').count()
                meta=groups.evaluate_all("rs=>rs.map(r=>[r.dataset.kind,r.dataset.category,Number(r.dataset.count),r.querySelectorAll('[data-sc-update-entry]').length])")
                assert total==sum(r[2] for r in meta) and all(r[2]==r[3] for r in meta)
                assert n_groups>40 and total>n_groups and n_days>0
                assert page.locator('#updateCount').inner_text()==f'Обновлений: {total} · Групп: {n_groups}'
                assert feed.locator('img[loading=lazy][decoding=async]').count()==n_groups
                assert entries.evaluate_all("es=>es.every(e=>/^\\/(films|episodes)\\/[A-Za-z0-9_-]+\\.html$/.test(e.getAttribute('href'))&&e.getAttribute('aria-label'))")
                visible=feed.locator('.sc-update-group:visible')
                assert visible.count()==40
                first=visible.first.locator('[data-sc-update-entry]').first.get_attribute('href')
                page.locator('#sc-update-next').click()
                assert page.locator('#sc-update-page').inner_text().startswith('Страница 2 из ')
                assert visible.count()==40
                page.locator('#sc-update-prev').click()
                assert visible.first.locator('[data-sc-update-entry]').first.get_attribute('href')==first
                for kind in ('','work','episode'):
                    page.locator('#updateKind').select_option(kind)
                    for category in ('','Фильмы','Сериалы','Мультфильмы','Мультсериалы','Дорамы'):
                        page.locator('#updateCategory').select_option(category)
                        matched=[r for r in meta if (not kind or r[0]==kind) and (not category or r[1]==category)]
                        assert page.locator('#updateCount').inner_text()==f'Обновлений: {sum(r[2] for r in matched)} · Групп: {len(matched)}'
                        assert visible.count()==min(40,len(matched))
                        assert page.locator('#updateEmpty').is_visible()==(not matched)
                page.locator('#updateKind').select_option('episode')
                page.locator('#updateCategory').select_option('')
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                    assert visible.first.locator('[data-sc-update-entry]').first.bounding_box()['height']>=44
                image=visible.first.locator('img')
                image.scroll_into_view_if_needed()
                page.wait_for_function('im=>im.complete && im.naturalWidth>0',arg=image.element_handle(),timeout=30000)
                href=visible.first.locator('[data-sc-update-entry]').first.get_attribute('href')
                visible.first.locator('[data-sc-update-entry]').first.click()
                page.wait_for_url(SITE+href,wait_until='domcontentloaded',timeout=60000)
                assert page.locator('#detail .episode-nav').count()==1
                print('LIVE UI14 PASS:',total,'entries',n_groups,'groups',n_days,'dates; all filter combinations, pagination, poster, episode link, 4 widths',flush=True)
                nojs=browser.new_context(java_script_enabled=False)
                nojs.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
                p=nojs.new_page()
                p.goto(SITE+'/updates.html',wait_until='domcontentloaded',timeout=120000)
                assert p.locator('#sc-update-feed [data-sc-update-entry]').count()==total
                assert p.locator('#sc-update-feed .sc-update-group[hidden]').count()==0
                nojs.close()
                print('LIVE UI14 NO JS PASS: complete history accessible',flush=True)
                response=page.goto(SITE+'/collections.html',wait_until='domcontentloaded',timeout=60000)
                assert response.status==200
                header_check(page)
                tiles=page.locator('#sc-collections .sc-collection-tile')
                assert tiles.count()>=2
                assert page.locator('#sc-collections h1').inner_text()=='Коллекции'
                assert tiles.evaluate_all("ts=>new Set(ts.map(t=>t.dataset.collection)).size===ts.length")
                for slug,href,cover in [('christmas','/christmas.html','/assets/sc-christmas-banner.webp'),('panem','/hunger-games.html','/assets/hunger-games/banner.png')]:
                    tile=page.locator(f'[data-collection="{slug}"]')
                    assert tile.count()==1 and tile.get_attribute('href')==href
                    assert tile.locator('h2').inner_text().strip() and tile.locator('p').inner_text().strip()
                    img=tile.locator('img.sc-cover')
                    assert img.get_attribute('src')==cover
                    get(cover)
                    img.scroll_into_view_if_needed()
                    page.wait_for_function('im=>im.complete && im.naturalWidth>0',arg=img.element_handle(),timeout=30000)
                assert int(page.locator('[data-collection="christmas"]').get_attribute('data-count'))==len(records)
                panem_tile=page.locator('[data-collection="panem"]')
                panem_count=int(panem_tile.get_attribute('data-count'))
                panem_total=int(panem_tile.get_attribute('data-total'))
                assert 0<=panem_count<=panem_total and panem_total>0
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                    assert page.locator('.sc-collections-grid').evaluate("e=>getComputedStyle(e).gridTemplateColumns.split(' ').length")==(1 if width<=700 else 2)
                    assert tiles.first.locator('.sc-collection-open').bounding_box()['height']>=44
                for slug,href in [('christmas','/christmas.html'),('panem','/hunger-games.html')]:
                    page.goto(SITE+'/collections.html',wait_until='domcontentloaded',timeout=60000)
                    page.locator(f'[data-collection="{slug}"]').click()
                    page.wait_for_url(SITE+href,wait_until='domcontentloaded',timeout=60000)
                    if slug=='panem':
                        assert page.locator('html').get_attribute('data-sc-theme')=='panem', 'Panem theme must activate naturally on navigation'
                    header_check(page,panem=(slug=='panem'))
                    if slug=='christmas':
                        assert page.locator('.sc-christmas-banner').count()==1
                        assert page.locator('#snow-toggle').count()==1
                    else:
                        assert page.locator('.collection-hero').count()==1
                        assert page.locator('.collection-card').count()==panem_total
                        links=page.locator('.collection-card .collection-link')
                        assert links.count()==panem_count
                        for h in links.evaluate_all("xs=>xs.map(x=>x.getAttribute('href'))"):get(h)
                print('LIVE UI15 PASS: Christmas',len(records),'Panem',panem_count,'/',panem_total,'covers, counters, links, 4 widths and themes',flush=True)
                page.goto(SITE+'/christmas.html',wait_until='domcontentloaded',timeout=60000)
                header_check(page)
                banner=page.locator('.sc-christmas-banner')
                assert banner.count()==1 and page.locator('.tree').count()==0
                page.wait_for_function("im=>im.complete && im.naturalWidth===1600 && im.naturalHeight===800",arg=banner.element_handle(),timeout=30000)
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    box=banner.bounding_box()
                    assert box and abs(box['width']/box['height']-2)<0.02
                    assert box['width']<=680 and box['height']<=340
                    assert abs(box['x']+box['width']/2-width/2)<2
                    if width>=768: assert 675<=box['width']<=680
                    if width<=650: assert box['width']>=width-32
                    print(f"LIVE COMPACT BANNER {width}px: {box['width']:.0f} × {box['height']:.0f}",flush=True)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                print('LIVE CHRISTMAS cinematic banner, dimensions, full image and responsive PASS',flush=True)
                page.wait_for_function("document.querySelectorAll('#items .item').length>0",timeout=60000)
                assert int(page.locator('#total').inner_text())==len(records)
                assert page.locator('#items .item').count()==len(records)
                assert page.locator('body').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(15, 23, 34)'
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                page.locator('#search').fill(records[0]['title'])
                assert 0<page.locator('#items .item').count()<=len(records)
                page.locator('#search').fill('')
                assert page.locator('#items .item').count()==len(records)
                before=page.locator('#snow-toggle').get_attribute('aria-pressed')
                page.locator('#snow-toggle').click()
                assert page.locator('#snow-toggle').get_attribute('aria-pressed')!=before
                first=page.locator('#items .item').first
                href=first.get_attribute('href')
                get(href.split('#')[0])
                im=first.locator('img')
                im.scroll_into_view_if_needed()
                page.wait_for_function("im=>im.complete && im.naturalWidth>0",arg=im.element_handle(),timeout=30000)
                print('LIVE CHRISTMAS populated cards, filters, mobile, snow, poster and link PASS:',len(records),flush=True)
                page.set_viewport_size({'width':1440,'height':900})
                page.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
                page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
                refuse=page.locator('#sc-refuse')
                if refuse.is_visible():refuse.click()
                ready=set(page.evaluate('Array.from(scReadyIds)'))
                assert ready<=set(w['id'] for w in manifest['works'])
                data=page.evaluate('data')
                count=page.locator('#count')
                assert count.inner_text()==f'Найдено: {len(data)}'
                assert page.locator('#sc-filter-panel').get_attribute('open') is not None
                assert page.locator('#genres').is_hidden()
                page.locator('#sc-ready-only').check()
                assert count.inner_text()==f'Найдено: {len(ready)}'
                assert all(h.rsplit('/',1)[-1].removesuffix('.html') in ready for h in page.locator('#cards .movie').evaluate_all("xs=>xs.map(x=>x.getAttribute('href'))"))
                page.locator('[data-filter="ready"]').click()
                assert not page.locator('#sc-ready-only').is_checked()
                assert count.inner_text()==f'Найдено: {len(data)}'
                opts=page.locator('#genres option').evaluate_all('xs=>xs.map(x=>x.value)')
                bylower={x.lower():x for x in opts}
                f=next(f for f in data if f['id'] in ready and len(set(parts(f['genres'])))>=2 and all(g in bylower for g in parts(f['genres'])[:2]) and f['year'] and parts(f['country']) and re.match(r'[А-ЯЁ]',f['title'].upper()))
                gs=[bylower[g] for g in list(dict.fromkeys(parts(f['genres'])))[:2]]
                assert len(gs)==2
                page.locator('#sc-genre-menu summary').click()
                for g in gs:page.locator('#sc-genre-options input').nth(opts.index(g)).check()
                assert page.locator('#genres').evaluate('e=>Array.from(e.selectedOptions,o=>o.value)')==[g for g in opts if g in gs]
                filtered=[x for x in data if all(g.lower() in parts(x['genres']) for g in gs)]
                assert count.inner_text()==f'Найдено: {len(filtered)}'
                page.locator('#sc-ready-only').check()
                filtered=[x for x in filtered if x['id'] in ready]
                assert count.inner_text()==f'Найдено: {len(filtered)}'
                page.locator('#categories button').get_by_text(f['type'],exact=True).click()
                filtered=[x for x in filtered if x['type']==f['type']]
                country_opts=page.locator('#country option').evaluate_all('xs=>xs.map(x=>x.value)')
                country=next(x for x in country_opts if x.lower()==parts(f['country'])[0])
                page.locator('#country').select_option(country)
                filtered=[x for x in filtered if country.lower() in parts(x['country'])]
                year=str(f['year'])
                page.locator('#from').select_option(year)
                page.locator('#to').select_option(year)
                filtered=[x for x in filtered if str(x['year'])==year]
                letter=f['title'][0].upper()
                page.locator('#ru button').get_by_text(letter,exact=True).click()
                filtered=[x for x in filtered if re.sub(r'^[^\w]+','',x['title'].strip()).upper().startswith(letter)]
                assert count.inner_text()==f'Найдено: {len(filtered)}'
                page.locator('#search').fill(f['title'])
                filtered=[x for x in filtered if f['title'].lower() in (x['title']+' '+x['original']).lower()]
                assert count.inner_text()==f'Найдено: {len(filtered)}' and filtered
                page.locator('#sort').select_option('new')
                state=page.evaluate('catalogState()')
                assert state['readyOnly'] and state['letter']==letter and state['category']==f['type']
                assert page.locator('#sc-active-filters button').count()>=8
                page.locator('#sc-genre-menu summary').click()
                page.locator('#sc-filter-panel summary').first.click()
                target=page.locator('#cards .movie').first
                href=target.get_attribute('href')
                target.click()
                page.wait_for_url(SITE+href+'?scBack=*',timeout=60000)
                back=page.locator('[data-sc-back]')
                assert 'scReturn=' in back.get_attribute('href')
                # The detail document has no catalogue globals. Wait for navigation
                # before evaluating them, then guard against an incompletely parsed home.
                token=urlsplit(page.url).query.split('scBack=',1)[1]
                saved=page.evaluate("token=>JSON.parse(sessionStorage.getItem('scCatalogV1:'+token)||'null')",token)
                assert saved and saved['readyOnly'] and saved['filterOpen'] is False
                with page.expect_navigation(wait_until='domcontentloaded',timeout=60000) as navigation:
                    back.click()
                assert navigation.value is not None and navigation.value.status==200
                assert urlsplit(page.url).path=='/'
                page.wait_for_function("typeof scSnapshotActive!=='undefined' && typeof loading!=='undefined' && typeof restoring!=='undefined' && scSnapshotActive && !loading && !restoring",timeout=120000)
                returned=page.evaluate('catalogState()')
                assert returned['filterOpen']==saved['filterOpen']
                assert abs(returned['scroll']-saved['scroll'])<=2,(returned['scroll'],saved['scroll'])
                print('LIVE UI16 RETURN PASS: saved token, home navigation, restored scroll and panel state',flush=True)
                for k in ('category','letter','page','search','from','to','country','genres','sort','readyOnly'):
                    assert state[k]==returned[k],k
                assert returned['filterOpen'] is False
                assert page.locator('#cards .movie').first.get_attribute('href')==href
                assert count.inner_text()==f'Найдено: {len(filtered)}'
                page.locator('[data-filter="genre:'+gs[0]+'"]').click()
                assert not page.locator('#sc-genre-options input').nth(opts.index(gs[0])).is_checked()
                assert page.locator('#genres').evaluate('e=>Array.from(e.selectedOptions,o=>o.value)')==[gs[1]]
                page.locator('#reset').click()
                assert count.inner_text()==f'Найдено: {len(data)}'
                assert page.locator('#sc-active-filters button').count()==0
                assert not page.locator('#sc-ready-only').is_checked()
                assert page.locator('#ru button.active').inner_text()=='Все'
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    page.locator('#sc-filter-panel').evaluate('e=>e.open=true')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                    page.locator('#sc-genre-menu').evaluate('e=>e.open=true')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                    assert page.locator('#sc-genre-options label').first.bounding_box()['height']>=44
                    page.locator('#sc-genre-menu').evaluate('e=>e.open=false')
                times=[]
                for _ in range(3):
                    start=time.monotonic();page.locator('#search').fill(f['title'][:3]);assert count.inner_text().startswith('Найдено: ');times.append(round((time.monotonic()-start)*1000))
                    page.locator('#search').fill('')
                assert not any('docs.google.com/spreadsheets' in x for x in requests)
                assert not errors,errors
                print('LIVE UI16 BROWSER PASS: multiple genres, ready counts, combined filters, alphabet, return state, remove/reset, 4 widths; search median',statistics.median(times),'ms; no Google Sheets requests',flush=True)
                mobile=browser.new_context(viewport={'width':320,'height':800},service_workers='block')
                mobile.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
                p=mobile.new_page()
                p.goto(SITE+'/?category='+quote(f['type'])+'&genre='+quote(gs[0])+'#search',wait_until='domcontentloaded',timeout=120000)
                p.wait_for_function('scSnapshotActive && !loading',timeout=120000)
                assert p.evaluate('catalogState().category')==f['type']
                assert p.evaluate('catalogState().genres')==[gs[0]]
                assert p.locator('#sc-filter-panel').get_attribute('open') is None
                assert p.locator('#sc-active-filters button').count()>=2
                assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                mobile.close()

            assert not errors,errors
            page.close()
            ctx.unroute_all(behavior='wait')
            ctx.close()
        browser.close()
    print('LIVE median first card ms:',statistics.median(samples),'samples:',samples,flush=True)
    print('UI10 LIVE PASS',flush=True)
    print('UI11 LIVE PASS',flush=True)
    print('UI12 LIVE PASS',flush=True)
    print('UI13 LIVE PASS',flush=True)
    print('UI14 LIVE PASS',flush=True)
    print('UI15 LIVE PASS',flush=True)
    print('UI16 LIVE PASS',flush=True)

def check_library():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True,service_workers='block')
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        requests=[];errors=[]
        ctx.on('request',lambda r:requests.append(r.url))
        page=ctx.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
        page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
        refuse=page.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        assert page.locator('header a[href="/library.html"]').count()==1
        works=page.evaluate('data')
        f=next(x for x in works if x['type']=='Фильмы')
        s=next(x for x in works if x['type']=='Сериалы')
        ids={f['id'],s['id']};missing='ZZ_UI17_NOT_IN_CATALOG'
        assert missing not in {x['id'] for x in works}
        seed={'sc_favorites_v1':[{'id':f['id'],'at':100},{'id':missing,'at':50}],'sc_history_v1':[{'id':s['id'],'at':200}]}
        page.evaluate('(seed)=>Object.entries(seed).forEach(([k,v])=>localStorage.setItem(k,JSON.stringify(v)))',seed)
        page.locator('header a[href="/library.html"]').click()
        page.wait_for_url(SITE+'/library.html',wait_until='domcontentloaded')
        count=page.locator('#sc-lib-count')
        assert count.inner_text()=='Найдено: 1'
        assert page.locator('#sc-lib-missing').inner_text().endswith(': 1')
        assert page.locator('#sc-lib-grid a.movie').first.get_attribute('href')=='/films/'+f['id']+'.html'
        assert page.evaluate("(seed)=>Object.entries(seed).every(([k,v])=>localStorage.getItem(k)===JSON.stringify(v))",seed)
        def tab(k):page.locator('[data-sc-lib-tab="'+k+'"]').click()
        tab('history');assert count.inner_text()=='Найдено: 1'
        tab('watch');assert count.inner_text()=='Найдено: 0'
        tab('groups');assert count.inner_text()=='Найдено: 0'
        page.once('dialog',lambda d:d.accept('Моя подборка'))
        page.locator('#sc-lib-create').click()
        assert page.locator('#sc-lib-group').input_value()=='Моя подборка'
        tab('favorites')
        page.locator('#sc-lib-grid [data-sc-watch]').click()
        page.locator('#sc-lib-grid .sc-lib-choose select').select_option('Моя подборка')
        page.locator('#sc-lib-grid .sc-lib-choose button').first.click()
        tab('watch');assert count.inner_text()=='Найдено: 1'
        tab('groups');assert count.inner_text()=='Найдено: 1'
        page.locator('#sc-lib-search').fill('zzzzznotfound');assert count.inner_text()=='Найдено: 0'
        page.locator('#sc-lib-search').fill(f['title']);assert count.inner_text()=='Найдено: 1'
        page.locator('#sc-lib-category').select_option('Сериалы');assert count.inner_text()=='Найдено: 0'
        page.locator('#sc-lib-category').select_option('');page.locator('#sc-lib-search').fill('')
        page.locator('#sc-lib-sort').select_option('az');assert count.inner_text()=='Найдено: 1'
        for width in (320,390,768,1440):
            page.set_viewport_size({'width':width,'height':900})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
            assert page.locator('#sc-lib-grid [data-sc-watch]').bounding_box()['height']>=44
        with page.expect_download() as download:
            page.locator('#sc-lib-export').click()
        exported=json.loads(Path(download.value.path()).read_text(encoding='utf-8'))
        assert exported['format']=='SCREENCAPS_LIBRARY' and exported['version']==2
        assert {r['id'] for r in exported['favorites']}=={f['id'],missing}
        assert exported['watch'][0]['id']==f['id']
        assert exported['groups'][0]['entries'][0]['id']==f['id']
        def snapshot():return page.evaluate("()=>['sc_favorites_v1','sc_history_v1','sc_library_v2'].map(k=>localStorage.getItem(k))")
        before_import=snapshot()
        bad={**exported,'watch':[{'id':'javascript:alert(1)','at':1}]}
        def upload(obj):
            page.locator('#sc-lib-import').set_input_files({'name':'test.json','mimeType':'application/json','buffer':json.dumps(obj).encode()})
        upload(bad)
        page.wait_for_function("document.getElementById('sc-lib-status').textContent.startsWith('Импорт не выполнен')")
        assert snapshot()==before_import
        # A declined merge must not write anything.
        incoming={**exported,'favorites':[{'id':s['id'],'at':300}],'watch':[{'id':s['id'],'at':400}], 'groups':[{'name':'Моя подборка','entries':[{'id':s['id'],'at':400}]},{'name':'<img src=x onerror=alert(1)>','entries':[]}]}
        page.once('dialog',lambda d:d.dismiss())
        upload(incoming)
        page.wait_for_function("document.getElementById('sc-lib-import').value===''")
        assert snapshot()==before_import
        page.once('dialog',lambda d:d.accept())
        upload(incoming)
        page.wait_for_function("document.getElementById('sc-lib-status').textContent.startsWith('Импорт завершён')")
        tab('favorites');assert count.inner_text()=='Найдено: 2'
        assert {r['id'] for r in json.loads(snapshot()[0])}==ids|{missing}
        tab('watch');assert count.inner_text()=='Найдено: 2'
        tab('groups');assert count.inner_text()=='Найдено: 2'
        assert page.locator('#sc-lib-group option').get_by_text('<img src=x onerror=alert(1)>',exact=True).count()==1
        assert page.locator('#sc-lib-group img').count()==0
        page.reload(wait_until='domcontentloaded')
        tab('watch');assert count.inner_text()=='Найдено: 2'
        page.goto(SITE+'/favorites.html',wait_until='domcontentloaded');assert page.locator('#sc-library-count').inner_text()=='Найдено: 2'
        page.goto(SITE+'/history.html',wait_until='domcontentloaded');assert page.locator('#sc-library-count').inner_text()=='Найдено: 1'
        page.goto(SITE+'/films/'+f['id']+'.html',wait_until='domcontentloaded')
        assert page.locator('[data-sc-fav]').count()==1
        watch=page.locator('[data-sc-watch]');assert watch.count()==1 and watch.get_attribute('aria-pressed')=='true'
        watch.click();assert watch.get_attribute('aria-pressed')=='false'
        for width in (320,390,768,1440):
            page.set_viewport_size({'width':width,'height':900})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
        page.goto(SITE+'/library.html',wait_until='domcontentloaded')
        tab('watch');assert count.inner_text()=='Найдено: 1'
        tab('groups');assert count.inner_text()=='Найдено: 2'
        page.once('dialog',lambda d:d.accept())
        page.locator('#sc-lib-delete').click()
        assert page.locator('#sc-lib-group').input_value()=='<img src=x onerror=alert(1)>'
        tab('favorites');assert count.inner_text()=='Найдено: 2'
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in x for x in requests)
        print('LIVE UI17 BROWSER PASS: old keys/links, watchlist, groups, search/filter/sort, JSON merge and rejection, persistence, 4 widths, no Google Sheets requests',flush=True)
        ctx.close();browser.close()

    print('UI17 LIVE PASS',flush=True)

def check_share():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block',permissions=['clipboard-read','clipboard-write'])
        requests=[];errors=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append(r.url))
        ctx.add_init_script("Object.defineProperty(navigator,'share',{configurable:true,value:async x=>{window.scTestShare=x}})")
        page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
        page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
        refuse=page.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        works=page.evaluate('data')
        categories=['Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы']
        paths=['/films/'+next(x['id'] for x in works if x['type']==c)+'.html' for c in categories]
        episode=next(x.text for x in ET.fromstring(get('/sitemap.xml')[0]).findall('.//{*}loc') if '/episodes/' in x.text)
        paths+=[urlsplit(episode).path,'/collections.html','/christmas.html','/hunger-games.html','/updates.html','/']
        for path in paths:
            canonical=SITE+path
            raw,_=get(path)
            from ui05_site import head as parse_head
            meta=parse_head(raw.decode('utf-8').split('</head>',1)[0])
            assert meta.canonical==[canonical] and meta.meta['og:url']==[canonical]
            assert all(len(meta.meta.get(k,[]))==1 and meta.meta[k][0].strip() for k in ('og:title','og:description','og:image','og:image:alt'))
            image=meta.meta['og:image'][0];assert urlsplit(image).scheme=='https'
            if urlsplit(image).netloc==urlsplit(SITE).netloc:
                image_bytes,_=get(urlsplit(image).path)
                assert image_bytes
            if path in ('/christmas.html','/hunger-games.html'):
                assert image==SITE+('/assets/sc-share-christmas.jpg' if path=='/christmas.html' else '/assets/sc-share-panem.jpg')
                from PIL import Image
                from io import BytesIO
                with Image.open(BytesIO(image_bytes)) as im:assert im.size==(1200,630)
            page.goto(SITE+path+'?scBack=ui18-test&utm_source=test',wait_until='domcontentloaded',timeout=120000)
            share=page.locator('[data-sc-share="page"]')
            assert share.count()==1
            share.click()
            dlg=page.locator('.sc-share-dialog')
            assert dlg.is_visible()
            assert dlg.locator('input').input_value()==canonical
            links=dlg.locator('.sc-share-actions a').evaluate_all("xs=>xs.map(x=>[x.textContent,x.href,x.target,x.rel])")
            assert len(links)==3
            for title,url,target,rel in links:
                parsed=urlsplit(url)
                assert target=='_blank' and 'noopener' in rel
                q=parse_qs(parsed.query)
                if title=='ВКонтакте':assert parsed.netloc=='vk.com' and q['url']==[canonical]
                elif title=='Telegram':assert parsed.netloc=='t.me' and q['url']==[canonical]
                else:assert parsed.netloc=='wa.me' and q['text'][0].endswith(canonical)
            dlg.get_by_role('button',name='Скопировать ссылку',exact=True).click()
            page.wait_for_function("document.querySelector('.sc-share-status').textContent==='Ссылка скопирована'")
            assert page.evaluate('navigator.clipboard.readText()')==canonical
            dlg.get_by_role('button',name='Системное меню',exact=True).click()
            page.wait_for_function("window.scTestShare?.url")
            assert page.evaluate('window.scTestShare.url')==canonical
            dlg.get_by_role('button',name='QR-код',exact=True).click()
            canvas=dlg.locator('canvas')
            assert canvas.is_visible()
            assert canvas.evaluate('e=>e.width') in (246,390)
            assert dlg.locator('a[download]').get_attribute('href').startswith('data:image/png;base64,')
            for width in (320,390,768,1440):
                page.set_viewport_size({'width':width,'height':900})
                box=dlg.bounding_box();assert box['width']<=width and box['x']>=0,width
                assert dlg.evaluate('e=>e.scrollWidth<=e.clientWidth+1'),width
            page.keyboard.press('Escape');assert not dlg.is_visible()
            expect(share).to_be_focused()
        # Special releases are inline anchor targets, not invented episode pages.
        special='/films/D00032.html'
        if special:
            path=special
            page.goto(SITE+path,wait_until='domcontentloaded',timeout=120000)
            card=page.locator('article.episode-card[id]').first
            sid=card.get_attribute('id')
            card.evaluate("e=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true}")
            card.locator('[data-sc-share]').click()
            assert page.locator('.sc-share-dialog input').input_value()==SITE+path+'#'+sid
            page.keyboard.press('Escape')
        print('LIVE UI18 BROWSER PASS: 5 categories, episode, collections, updates, home; canonical copy, social URLs, native-share mock, offline QR, Escape and 4 widths',flush=True)
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in x for x in requests)
        assert not any(urlsplit(x).netloc in ('vk.com','t.me','wa.me') for x in requests)
        ctx.close();browser.close()

    print('UI18 LIVE PASS',flush=True)

def check_quality():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        errors=[];requests=[];bad=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append(r.url))
        ctx.on('response',lambda r:bad.append(r.url) if urlsplit(r.url).netloc==urlsplit(SITE).netloc and r.status>=400 else None)
        page=ctx.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        starts=[]
        for _ in range(3):
            start=time.monotonic()
            page.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
            page.wait_for_function("scSnapshotActive && !loading && !!document.querySelector('#cards .movie')",timeout=120000)
            starts.append(round((time.monotonic()-start)*1000))
        refuse=page.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        works=page.evaluate('data')
        assert page.locator('#sc-home .sc-home-intro > [data-sc-share="page"]').count()==1
        search=[]
        for _ in range(5):
            start=time.monotonic();page.locator('#search').fill(works[0]['title']);assert page.locator('#count').inner_text().startswith('Найдено: ');search.append(round((time.monotonic()-start)*1000))
            page.locator('#search').fill('')
        assert statistics.median(starts)<3000,starts
        assert statistics.median(search)<500,search
        assert not any('docs.google.com/spreadsheets' in x for x in requests)
        print('LIVE UI19 PERFORMANCE PASS: public first-card median',statistics.median(starts),'ms; search',statistics.median(search),'ms; budgets 3000/500 ms',flush=True)
        categories=['Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы']
        paths=['/films/'+next(x['id'] for x in works if x['type']==c)+'.html' for c in categories]
        paths+=['/','/collections.html','/christmas.html','/hunger-games.html','/updates.html','/library.html','/favorites.html','/history.html','/services.html','/about.html','/privacy.html','/team.html','/faq.html','/rights.html','/report.html','/404.html']
        # Select a canonical, non-redirect episode without depending on data row order.
        episode=next(x.text for x in ET.fromstring(get('/sitemap.xml')[0]).findall('.//{*}loc') if '/episodes/' in x.text)
        paths.append(urlsplit(episode).path)
        for path in paths:
            print('UI19 BROWSER PAGE',path,flush=True)
            page.goto(SITE+path,wait_until='domcontentloaded',timeout=120000)
            skip=page.locator('a.sc-skip')
            if not page.locator('main').count():continue
            assert skip.count()==1,path
            page.keyboard.press('Tab')
            expect(skip).to_be_focused()
            page.keyboard.press('Enter')
            expect(page.locator('main')).to_be_focused()
            for width in (320,390,768,1440):
                page.set_viewport_size({'width':width,'height':900})
                overflow=page.evaluate("""()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,items:[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.right>innerWidth+1}).slice(0,12).map(e=>({tag:e.tagName,id:e.id,cls:String(e.className).slice(0,100),right:Math.round(e.getBoundingClientRect().right)}))})""")
                if overflow['scroll']>overflow['width']+1:
                    print('UI19 OVERFLOW',path,width,json.dumps(overflow,ensure_ascii=False),flush=True)
                    raise AssertionError((path,width,overflow))
                if path in ('/rights.html','/report.html','/faq.html'):
                    assert page.evaluate("""()=>[...document.querySelectorAll('main .panel h1,main .panel a.btn')].every(e=>e.scrollWidth<=e.clientWidth+1)"""),(path,width,'support text reflow')
            assert not page.locator('main script[src^="http:"]').count()
        # Exercise the legacy URL branch with the real generated snapshot already loaded.
        # Avoid legacy Google Sheets network reads; simulate routeContent using actual snapshot data.
        page.goto(SITE+'/index.html',wait_until='domcontentloaded',timeout=120000)
        page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
        ident=works[0]['id']
        page.evaluate("id=>{history.replaceState({},'', '/index.html?film='+encodeURIComponent(id)+'&utm_source=test');scSnapshotActive=false;routeContent()}",ident)
        share=page.locator('#detail [data-sc-share="page"]')
        expect(share).to_be_visible()
        share.click()
        assert page.locator('.sc-share-dialog input').input_value()==SITE+'/films/'+ident+'.html'
        page.keyboard.press('Escape')
        assert not errors,errors[:10]
        assert not bad,bad[:10]
        print('LIVE UI19 BROWSER PASS: navigation, skip-to-main, four widths, legacy canonical share, zero JavaScript errors and local HTTP errors',flush=True)
        ctx.close();browser.close()

    print('UI19 LIVE PASS',flush=True)

def check_smart_search():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        errors=[];requests=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append(r.url))
        page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        def load():
            page.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
            page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
            refuse=page.locator('#sc-refuse')
            if refuse.is_visible():refuse.click()
        load()
        works=page.evaluate('data')
        extra=page.evaluate('sc20Extra')
        print('LIVE UI20 METADATA:',len(works),'works;',sum('aliases' in x for x in extra.values()),'with explicit aliases;',sum('actors' in x for x in extra.values()),'with actors',flush=True)
        search=page.locator('#search');popup=page.locator('#sc-smart-popup');opts=page.locator('#sc-smart-options [role=option]');count=page.locator('#count')
        assert count.inner_text()==f'Найдено: {len(works)}'
        work=next(f for f in works if f['original'] and f['director'] and len(f['title'])>=5 and len(f['title'])<=150)
        title=work['title']
        search.fill(title)
        expect(popup).to_be_visible()
        assert 1<=opts.count()<=6
        assert opts.first.locator('strong').inner_text()==title
        assert page.evaluate("localStorage.getItem('sc_search_history_v1')") is None
        search.press('ArrowDown');assert search.get_attribute('aria-activedescendant')==opts.first.get_attribute('id')
        search.press('Escape');expect(popup).to_be_hidden()
        search.press('Enter')
        assert page.evaluate("JSON.parse(localStorage.getItem('sc_search_history_v1'))")==[title]
        search.fill(work['original'])
        assert work['id'] in page.evaluate("()=>sc20Results.map(f=>f.id)")
        search.press('Escape')
        page.locator('#sc-smart-mode').select_option('all')
        search.fill(work['director'])
        assert work['id'] in page.evaluate("()=>sc20Results.map(f=>f.id)")
        expect(page.locator('#sc-smart-status')).to_have_text('Поиск по всем доступным полям')
        search.press('Escape')
        page.locator('#categories button').get_by_text(work['type'],exact=True).click()
        assert all(f['type']==work['type'] for f in page.evaluate('sc20Results'))
        search.fill(title)
        search.press('Escape')
        target=page.locator('#cards .movie').first
        href=target.get_attribute('href')
        target.click()
        page.wait_for_url(SITE+href+'?scBack=*',timeout=60000)
        with page.expect_navigation(wait_until='domcontentloaded',timeout=60000):
            page.locator('[data-sc-back]').click()
        page.wait_for_function("typeof scSnapshotActive!=='undefined' && scSnapshotActive && !loading && !restoring",timeout=120000)
        assert page.locator('#sc-smart-mode').input_value()=='all'
        assert page.locator('#search').input_value()==title
        assert page.evaluate('catalogState().category')==work['type']
        page.locator('#reset').click()
        assert page.locator('#sc-smart-mode').input_value()=='smart'
        assert count.inner_text()==f'Найдено: {len(works)}'
        # Select a real sufficiently distinctive typo, without relying on fixed catalogue IDs.
        sample=page.evaluate("""()=>{for(const f of data){for(const word of sc20Fields(f).words){if(word.length<7||!/^\\p{L}+$/u.test(word))continue;const q=word.slice(0,-1)+(word.endsWith('я')?'щ':'я');const rows=sc20Find(data,q,'smart');if(sc20Kind==='fuzzy'&&rows.some(x=>x.id===f.id))return {q,id:f.id};}}return null}""")
        assert sample,'No suitable real typo fixture'
        search.fill(sample['q'])
        expect(page.locator('#sc-smart-status')).to_have_text('Возможные совпадения с учётом опечаток')
        assert sample['id'] in page.evaluate("sc20Results.map(f=>f.id)")
        search.press('Escape')
        for field in ('aliases','actors'):
            candidates=[(ident,x[field][0]) for ident,x in extra.items() if field in x and len(x[field][0])<=150]
            if candidates:
                ident,value=candidates[0];page.locator('#sc-smart-mode').select_option('all');search.fill(value)
                assert ident in page.evaluate("sc20Results.map(f=>f.id)")
                search.press('Escape')
        page.locator('#reset').click()
        load();search=page.locator('#search');popup=page.locator('#sc-smart-popup');opts=page.locator('#sc-smart-options [role=option]')
        search.focus();expect(popup).to_be_visible()
        assert title in opts.all_text_contents()
        for width in (320,390,768,1440):
            page.set_viewport_size({'width':width,'height':900})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
            assert popup.bounding_box()['width']<=width
        page.locator('#sc-smart-clear').click()
        expect(popup).to_be_hidden()
        assert page.evaluate("localStorage.getItem('sc_search_history_v1')") is None
        search.fill(title);search.press('ArrowDown')
        href=opts.first.get_attribute('href')
        with page.expect_navigation(wait_until='domcontentloaded',timeout=60000):search.press('Enter')
        assert urlsplit(page.url).path==href
        load();search=page.locator('#search')
        timings=[]
        for _ in range(5):
            start=time.monotonic();search.fill(title[:4]);assert page.locator('#count').inner_text().startswith('Найдено: ');timings.append(round((time.monotonic()-start)*1000))
            search.fill('')
        assert statistics.median(timings)<500,timings
        assert not errors,errors[:10]
        assert not any('docs.google.com/spreadsheets' in x for x in requests)
        print('LIVE UI20 BROWSER PASS: title/original, typo, available metadata, keyboard, history/clear, four widths, filters/return, search median',statistics.median(timings),'ms; no Google Sheets requests',flush=True)
        ctx.close();browser.close()

    print('UI20 LIVE PASS',flush=True)

def check_calendar():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        errors=[];requests=[]
        ctx.on('request',lambda r:requests.append(r.url))
        page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        response=page.goto(SITE+'/updates.html',wait_until='domcontentloaded',timeout=120000)
        assert response is not None and response.status==200
        signatures=history_feed.new_signatures(response.text())
        expected=Counter((datetime.strptime(d,'%d.%m.%Y').date(),k,c,h,l) for d,k,c,h,l in signatures.elements())
        dates=sorted({x[0] for x in expected})
        assert dates
        panel=page.locator('#sc-calendar');expect(panel).to_be_visible()
        refuse=page.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        count=page.locator('#updateCount');visible=page.locator('#sc-update-feed .sc-update-group:visible')
        def selected():
            return date.fromisoformat(page.locator('#sc-cal-grid [data-selected=true]').get_attribute('data-cal-date'))
        def verify(mode,kind='',cat=''):
            day=selected()
            start=end=None
            if mode=='day':start=end=day
            elif mode=='week':start=day-timedelta(days=day.weekday());end=start+timedelta(days=6)
            elif mode=='month':start=day.replace(day=1);end=day.replace(day=calendar.monthrange(day.year,day.month)[1])
            filtered={x:n for x,n in expected.items() if (not kind or x[1]==kind) and (not cat or x[2]==cat)}
            wanted=sum(n for x,n in filtered.items() if start is None or start<=x[0]<=end)
            shown=page.locator('#sc-update-feed .sc-update-group').evaluate_all("""(xs,args)=>xs.filter(r=>{const d=r.closest('.update-day').dataset.date.split('.').reverse().join('-');return (!args[0]||r.dataset.kind===args[0])&&(!args[1]||r.dataset.category===args[1])&&(!args[2]||d>=args[2]&&d<=args[3])}).length""",[kind,cat,start.isoformat() if start else None,end.isoformat() if end else None])
            assert count.inner_text()==f'Обновлений: {wanted} · Групп: {shown}',(mode,kind,cat,wanted,count.inner_text())
            assert visible.count()==min(40,shown)
            assert page.locator('#updateEmpty').is_visible()==(shown==0)
            assert page.locator(f'[data-cal-mode="{mode}"]').get_attribute('aria-pressed')=='true'
            totals=Counter();kinds=Counter()
            for x,n in filtered.items():totals[x[0]]+=n;kinds[(x[0],x[1])]+=n
            cells=page.locator('#sc-cal-grid button').evaluate_all("xs=>xs.map(b=>[b.dataset.calDate,b.dataset.count,b.dataset.work,b.dataset.episode,b.getAttribute('aria-pressed')])")
            assert len(cells)==calendar.monthrange(day.year,day.month)[1]
            for iso,n,w,e,pressed in cells:
                d=date.fromisoformat(iso)
                assert (int(n),int(w),int(e))==(totals[d],kinds[d,'work'],kinds[d,'episode']),(iso,n,w,e)
                assert (pressed=='true')==(start is not None and start<=d<=end)
            for d,k,c,n in visible.evaluate_all("xs=>xs.map(r=>[r.closest('.update-day').dataset.date,r.dataset.kind,r.dataset.category,r.dataset.count])"):
                d=datetime.strptime(d,'%d.%m.%Y').date()
                assert (start is None or start<=d<=end) and (not kind or k==kind) and (not cat or c==cat) and int(n)>0
        assert selected()==dates[-1]
        verify('all')
        assert page.locator('#sc-cal-next').is_disabled()
        # Clicking a day from all-history switches to day view, without a duplicate feed.
        page.locator(f'[data-cal-date="{dates[-1].isoformat()}"]').click()
        verify('day')
        for mode in ('week','month','all','day'):
            page.locator(f'[data-cal-mode="{mode}"]').click()
            verify(mode)
        # All 18 category/type combinations within a chosen month.
        page.locator('[data-cal-mode="month"]').click()
        for kind in ('','work','episode'):
            page.locator('#updateKind').select_option(kind)
            for cat in ('','Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы'):
                page.locator('#updateCategory').select_option(cat)
                verify('month',kind,cat)
        page.locator('#updateKind').select_option('')
        page.locator('#updateCategory').select_option('')
        if not page.locator('#sc-cal-prev').is_disabled():
            month=selected().month
            page.locator('#sc-cal-prev').click();assert selected().month!=month
            verify('month')
            page.locator('#sc-cal-next').click();assert selected().month==month
            verify('month')
        # A date with no entries remains selectable and reports an empty feed.
        empty=page.locator('#sc-cal-grid [data-count="0"]').first
        if empty.count():
            page.locator('[data-cal-mode="day"]').click()
            empty.click();verify('day')
            expect(page.locator('#updateEmpty')).to_be_visible()
        page.locator('[data-cal-mode="all"]').click();verify('all')
        first=visible.first.locator('[data-sc-update-entry]').first.get_attribute('href')
        if not page.locator('#sc-update-next').is_disabled():
            page.locator('#sc-update-next').click();assert page.locator('#sc-update-page').inner_text().startswith('Страница 2 из ')
            page.locator('#sc-update-prev').click()
            assert visible.first.locator('[data-sc-update-entry]').first.get_attribute('href')==first
        for width in (320,390,768,1440):
            page.set_viewport_size({'width':width,'height':900})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
            assert panel.bounding_box()['width']<=width
            assert page.locator('#sc-cal-grid button').first.bounding_box()['height']>=44
        # Check the actual original episode link, without opening a third-party page.
        page.locator('#updateKind').select_option('episode');verify('all','episode')
        link=visible.first.locator('[data-sc-update-entry]').first
        href=link.get_attribute('href')
        with page.expect_navigation(wait_until='domcontentloaded',timeout=60000):link.click()
        assert urlsplit(page.url).path==href and page.locator('#detail').count()==1
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in x for x in requests)
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        nojs.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        p=nojs.new_page();p.goto(SITE+'/updates.html',wait_until='domcontentloaded',timeout=120000)
        assert p.locator('#sc-calendar').is_hidden()
        assert p.locator('#sc-update-feed [data-sc-update-entry]').count()==sum(expected.values())
        assert p.locator('#sc-update-feed .sc-update-group[hidden]').count()==0
        nojs.close();browser.close()
        print('LIVE UI21 BROWSER PASS:',sum(expected.values()),'entries;',len(dates),'actual dates; day/week/month/all, 18 filter combinations, exact cell counters, paging, original links, four widths, no-JS fallback, no Google Sheets requests',flush=True)

    print('UI21 LIVE PASS',flush=True)

def check_subscriptions():
    raw,_=get('/assets/sc-subscription-feed.json')
    data=json.loads(raw)
    assert data['schema']==1 and data['events']
    events=data['events']
    assert len({e[1] for e in events})==len(events)
    history_html,_=get('/updates.html')
    originals={(datetime.strptime(d,'%d.%m.%Y').date().isoformat(),k,h,l) for d,k,c,h,l in history_feed.new_signatures(history_html.decode('utf-8'))}
    assert all((e[2],e[3],e[4],e[5]) in originals for e in events)
    assert {(e[2],e[3],e[4]) for e in events}=={(d,k,h) for d,k,h,l in originals}
    print('LIVE UI22 INDEX:',len(events),'unique confirmed events;',len(raw),'bytes; matches public history',flush=True)
    from collections import Counter
    candidates=Counter(e[0] for e in events)
    event=next(e for e in events if e[3]=='episode' and candidates[e[0]]>1)
    ident,key=event[:2]
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block',accept_downloads=True)
        errors=[];requests=[];phase={'new':False}
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        def index(route):
            if phase['new']:
                route.continue_();return
            data=[e for e in events if e[1]!=key]
            route.fulfill(status=200,content_type='application/json',body=json.dumps({'schema':1,'events':data},ensure_ascii=False))
        ctx.route('**/assets/sc-subscription-feed.json',index)
        ctx.on('request',lambda r:requests.append(r.url))
        page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(SITE+'/films/'+ident+'.html',wait_until='domcontentloaded',timeout=120000)
        refuse=page.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        button=page.locator('[data-sc-sub]')
        expect(button).to_have_count(1);expect(button).to_have_attribute('aria-pressed','false')
        assert not any('/assets/sc-subscription-feed.json' in r for r in requests)
        button.click();expect(button).to_have_attribute('aria-pressed','true')
        badge=page.locator('header [data-sc-sub-badge]').first
        expect(badge).to_have_text('0')
        state=page.evaluate("JSON.parse(localStorage.getItem('sc_subscriptions_v1'))")
        assert len(state)==1 and state[0]['id']==ident and key not in state[0]['seen']
        assert set(state[0]['seen'])=={e[1] for e in events if e[0]==ident and e[1]!=key}
        phase['new']=True
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('1')
        page.locator('header [data-sc-sub-nav]').first.click()
        page.wait_for_url(SITE+'/library.html#sc-subscriptions',wait_until='domcontentloaded')
        feed=page.locator('#sc-sub-feed')
        expect(feed.locator('[data-sub-event]')).to_have_count(1)
        expect(feed.locator('[data-sub-event="'+key+'"] a')).to_have_attribute('href',event[4])
        page.locator('#sc-sub-category').select_option('Фильмы')
        expect(feed.locator('[data-sub-event]')).to_have_count(0)
        page.locator('#sc-sub-category').select_option('')
        expect(feed.locator('[data-sub-event]')).to_have_count(1)
        for width in (320,390,768,1440):
            page.set_viewport_size({'width':width,'height':900})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        feed.locator('button').click();expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('0')
        expect(feed.locator('[data-sub-event]')).to_have_count(0)
        page.locator('#sc-sub-unread').uncheck()
        assert feed.locator('[data-sub-event]').count()>0
        with page.expect_download() as download:page.locator('#sc-lib-export').click()
        exported=json.loads(Path(download.value.path()).read_text(encoding='utf-8'))
        assert exported['version']==2 and exported['format']=='SCREENCAPS_LIBRARY'
        assert key in exported['subscriptions'][0]['seen']
        assert all(k in exported for k in ('favorites','history','watch','groups'))
        def upload(obj,accept=True):
            if accept:page.once('dialog',lambda d:d.accept())
            page.locator('#sc-lib-import').set_input_files({'name':'library.json','mimeType':'application/json','buffer':json.dumps(obj).encode()})
        legacy={k:v for k,v in exported.items() if k!='subscriptions'}
        old=page.evaluate("localStorage.getItem('sc_subscriptions_v1')")
        upload(legacy)
        page.wait_for_function("document.getElementById('sc-lib-status').textContent.startsWith('Импорт завершён')")
        assert page.evaluate("localStorage.getItem('sc_subscriptions_v1')")==old
        bad={**exported,'subscriptions':[{'id':ident,'at':1,'seen':['invalid']}]}
        upload(bad,False)
        page.wait_for_function("document.getElementById('sc-lib-status').textContent.startsWith('Импорт не выполнен')")
        assert page.evaluate("localStorage.getItem('sc_subscriptions_v1')")==old
        page.locator('#sc-sub-list button').click()
        expect(page.locator('#sc-sub-list button')).to_have_count(0)
        upload(exported)
        page.wait_for_function("document.getElementById('sc-lib-status').textContent.startsWith('Импорт завершён')")
        expect(page.locator('#sc-sub-list button')).to_have_count(1)
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('0')
        # Remove one seen key in isolated browser to test explicit mark-all and persistence.
        page.evaluate("""key=>{const k='sc_subscriptions_v1',s=JSON.parse(localStorage.getItem(k));s[0].seen=s[0].seen.filter(x=>x!==key);localStorage.setItem(k,JSON.stringify(s))}""",key)
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('1')
        page.locator('#sc-sub-read-all').click()
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('0')
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('0')
        assert page.locator('[data-sc-lib-tab="favorites"]').count()==1
        assert page.locator('[data-sc-lib-tab="watch"]').count()==1
        page.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
        page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
        assert page.locator('#cards [data-sc-sub]').count()>0
        page.goto(SITE+'/updates.html',wait_until='domcontentloaded',timeout=120000)
        expect(page.locator('#sc-calendar')).to_be_visible()
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('0')
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in r for r in requests)
        ctx.close();browser.close()
        print('LIVE UI22 BROWSER PASS: subscribe baseline, simulated new confirmed event, header count, category, mark one/all, unsubscribe, persistence, v2 export/old import, invalid rejection, four widths, UI17 and UI21, no Google Sheets requests',flush=True)

    print('UI22 LIVE PASS',flush=True)

def check_themes():
    home,_,snapshot_path,raw,manifest=current_snapshot()
    rows=[(f['type'],{'ID':f['id'],'Русское название':f['title'],'Оригинальное название':f.get('original',''),'Год выпуска':f.get('year','')}) for f in manifest['works']]
    registry=json.loads((Path(__file__).resolve().parents[1]/'ui23-collections.json').read_text(encoding='utf-8'))
    cards=u.resolve(rows,registry)
    assert len(cards)==8
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        errors=[];requests=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append(r.url))
        p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(SITE+'/collections.html',wait_until='domcontentloaded',timeout=120000)
        refuse=p.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        tiles=p.locator('.sc-collection-tile')
        assert tiles.count()==10
        assert tiles.nth(0).get_attribute('data-collection')=='christmas'
        assert tiles.nth(1).get_attribute('data-collection')=='panem'
        for width in (320,390,768,1440):
            p.set_viewport_size({'width':width,'height':900})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        for c,matches,excluded in cards:
            slug=c['slug'];tile=p.locator('[data-collection="'+slug+'"]')
            expect(tile).to_have_attribute('data-count',str(len(matches)))
            cover=tile.locator('img');cover.scroll_into_view_if_needed()
            expect(cover).to_be_visible()
            p.wait_for_function("(el)=>el.complete&&el.naturalWidth>0",arg=cover.element_handle())
            tile.click();p.wait_for_url(SITE+'/collection-'+slug+'.html',wait_until='domcontentloaded')
            expect(p.locator('#sc-theme')).to_have_attribute('data-theme-slug',slug)
            expect(p.locator('#sc-theme-count')).to_have_text('Найдено: '+str(len(matches)))
            loc=p.locator('.sc-theme-card')
            actual=loc.evaluate_all("xs=>xs.map(x=>[x.dataset.workId,x.dataset.category,x.getAttribute('href')])")
            assert actual==[[r['ID'],cat,'/films/'+r['ID']+'.html'] for cat,r in matches],slug
            assert len({x[0] for x in actual})==len(actual)
            for _,_,href in actual:get(href)
            print('LIVE UI23 COLLECTION:',slug,len(matches),'matches;',len(excluded),'excluded',flush=True)
            for cat in ('',*u.CATS):
                p.locator('#sc-theme-category').select_option(cat)
                n=sum(1 for kind,_ in matches if not cat or cat==kind)
                expect(loc.filter(visible=True)).to_have_count(n)
                expect(p.locator('#sc-theme-count')).to_have_text('Найдено: '+str(n))
            p.locator('#sc-theme-reset').click()
            p.locator('#sc-theme-search').fill('ZZZ_UI23_NO_MATCH')
            expect(loc.filter(visible=True)).to_have_count(0)
            expect(p.locator('#sc-theme-empty')).to_be_visible()
            p.locator('#sc-theme-reset').click()
            if matches:
                query=matches[0][1]['Русское название']
                p.locator('#sc-theme-search').fill(query)
                assert p.locator('.sc-theme-card[data-work-id="'+matches[0][1]['ID']+'"]').is_visible()
                p.locator('#sc-theme-reset').click()
            for width in (320,390,768,1440):
                p.set_viewport_size({'width':width,'height':900})
                assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(slug,width)
            if matches:
                href=loc.first.get_attribute('href')
                loc.first.click();p.wait_for_url(SITE+href,wait_until='domcontentloaded')
                assert p.locator('#detail').count()==1
            p.goto(SITE+'/collections.html',wait_until='domcontentloaded')
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in x for x in requests)
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        nojs.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        p=nojs.new_page()
        for c,matches,_ in cards:
            p.goto(SITE+'/collection-'+c['slug']+'.html',wait_until='domcontentloaded')
            assert p.locator('.sc-theme-card').count()==len(matches)
            assert p.locator('.sc-theme-card[hidden]').count()==0
        nojs.close();browser.close()
        print('LIVE UI23 BROWSER PASS: 10 collections, eight covers, exact membership/counters, category and title filters, original links, four widths, no-JS fallback, no Google Sheets requests',flush=True)
    print('UI23 LIVE PASS',flush=True)

def check_statistics():
    # Read-only public reconciliation: compare the embedded aggregate with actual
    # published snapshot, episode mapping, history, and collection directory.
    from html.parser import HTMLParser
    class Payload(HTMLParser):
        def __init__(self):super().__init__();self.active=False;self.parts=[]
        def handle_starttag(self,tag,attrs):
            if tag=='script' and dict(attrs).get('id')=='sc-stat-data':self.active=True
        def handle_endtag(self,tag):
            if tag=='script':self.active=False
        def handle_data(self,s):
            if self.active:self.parts.append(s)
    home,_,_,_,manifest=current_snapshot()
    raw,_=get('/statistics.html')
    parser=Payload();parser.feed(raw.decode());data=json.loads(''.join(parser.parts))
    assert data['schema']==1
    v=data['views'][''];works=manifest['works']
    assert v['works']==len(works)
    assert dict(v['categories'])=={c:sum(f['type']==c for f in works) for c in stats.TYPES}
    feed,_=get('/updates.html')
    signatures=history_feed.new_signatures(feed.decode())
    assert v['events']==sum(signatures.values())
    directory,_=get('/collections.html')
    tiles=stats.CollectionTiles();tiles.feed(directory.decode());tiles.close()
    assert data['collections']==tiles.records and len(tiles.records)==10
    for cat in ('',*stats.TYPES):
        x=data['views'][cat];subset=[f for f in works if not cat or f['type']==cat]
        assert x['works']==len(subset)
        assert dict(x['categories'])=={c:sum(f['type']==c for f in subset) for c in stats.TYPES}
        for field,key in [('genres','genres'),('country','countries')]:
            expected=Counter()
            for f in subset:
                expected.update({v.strip().casefold() for v in re.split(r'[,;]',str(f.get(field) or '')) if v.strip()} or {'Не указано'})
            assert dict(x[key])==dict(expected),(cat,key)
        years=Counter(str(f['year']) if re.fullmatch(r'[1-9]\d{3}',str(f.get('year',''))) else 'Не указано' for f in subset)
        assert dict(x['years'])==dict(years),(cat,'years')
        for period in ('day','week','month'):
            for kind in ('all','work','episode'):
                expected=Counter()
                for (d,k,c,h,l),n in signatures.items():
                    if (cat and cat!=c) or (kind!='all' and kind!=k):continue
                    dt=datetime.strptime(d,'%d.%m.%Y').date()
                    label=dt.isoformat() if period=='day' else (dt-timedelta(days=dt.weekday())).isoformat() if period=='week' else dt.strftime('%Y-%m')
                    expected[label]+=n
                assert dict(x['history'][period+'-'+kind])==dict(expected),(cat,period,kind)
        assert x['episodeSlots']==sum(row[3] for row in x['series'])
        assert x['readySlots']==sum(row[4] for row in x['series'])
        assert x['readyPages']<=x['pages']<=x['episodeSlots']
        assert x['readySlots']<=x['episodeSlots']
    # Validate each published series entry against the independent snapshot and
    # representative live work pages; full per-work reconciliation ran in review.
    ids={f['id']:f for f in works if f['type'] in stats.SERIAL}
    assert len(ids)==len(v['series'])==v['serials']
    assert len({r[0] for r in v['series']})==len(ids)
    for ident,cat,title,total,ready in v['series']:
        assert ids[ident]['type']==cat and ids[ident]['title']==title and 0<=ready<=total
    for cat in stats.SERIAL:
        sample=[r for r in v['series'] if r[1]==cat]
        for ident,_,_,total,ready in sample[:2]+sample[-2:]:
            body,_=get('/films/'+ident+'.html')
            assert f'Добавлено {ready} из {total} серий' in body.decode(),ident
    print('LIVE UI24 RECONCILIATION:',{k:n for k,n in v.items() if isinstance(n,int)},'collections',len(tiles.records),flush=True)

    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        errors=[];requests=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append(r.url))
        p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
        refuse=p.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        p.locator('[data-sc-stat-link]').click()
        p.wait_for_url(SITE+'/statistics.html',wait_until='domcontentloaded')
        expect(p.locator('#sc-statistics h1')).to_have_text('SCREENCAPS в цифрах')
        def values(key):
            return p.locator('[data-stat-chart="'+key+'"] .sc-stat-row').evaluate_all("rs=>rs.map(r=>[r.querySelector('span').textContent,Number(r.querySelector('strong').textContent.replace(/\\s/g,''))])")
        for cat in ('',*stats.TYPES):
            p.locator('#sc-stat-category').select_option(cat)
            v=data['views'][cat]
            for key in ('works','pages','readyPages','albums','events','specials'):
                assert int(re.sub(r'\s','',p.locator('[data-stat-kpi="'+key+'"]').inner_text()))==v[key],(cat,key)
            for key in ('categories','genres','countries','years','fill'):
                assert values(key)==v[key],(cat,key)
            for period in ('day','week','month'):
                p.locator('#sc-stat-period').select_option(period)
                for kind in ('all','work','episode'):
                    p.locator('#sc-stat-kind').select_option(kind)
                    assert values('updates')==v['history'][period+'-'+kind],(cat,period,kind)
            assert p.locator('#sc-stat-series tr').count()==len(v['series'])
            assert p.locator('#sc-stat-ready').inner_text().replace('\xa0','').replace(' ','')==str(v['readySlots'])
            assert p.locator('#sc-stat-total').inner_text().replace('\xa0','').replace(' ','')==str(v['episodeSlots'])
        p.locator('#sc-stat-reset').click()
        assert p.locator('#sc-stat-category').input_value()=='' and p.locator('#sc-stat-period').input_value()=='day'
        p.locator('#sc-stat-series-search').fill('ZZZ_UI24_NO_MATCH')
        expect(p.locator('#sc-stat-series tr')).to_have_count(0)
        expect(p.locator('#sc-stat-series-empty')).to_be_visible()
        p.locator('#sc-stat-reset').click()
        if data['views']['']['series']:
            first=data['views']['']['series'][0]
            p.locator('#sc-stat-series-search').fill(first[2])
            assert p.locator('#sc-stat-series a[href="/films/'+first[0]+'.html"]').is_visible()
            p.locator('#sc-stat-reset').click()
        for width in (320,390,768,1440):
            p.set_viewport_size({'width':width,'height':900})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in x for x in requests)
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        p=nojs.new_page();p.goto(SITE+'/statistics.html',wait_until='domcontentloaded')
        assert p.locator('#sc-stat-series tr').count()==len(data['views']['']['series'])
        assert p.locator('[data-stat-chart="categories"] .sc-stat-row').count()==5
        nojs.close();browser.close()
    print('LIVE UI24 BROWSER PASS: six category views, all dimensions, 54 timeline combinations, search/reset, four widths, no-JS tables and no Google Sheets requests',flush=True)
    print('UI24 LIVE PASS',flush=True)

def check_orders():
    from html.parser import HTMLParser
    class Payload(HTMLParser):
        def __init__(self):super().__init__();self.active=False;self.parts=[]
        def handle_starttag(self,tag,attrs):
            if tag=='script' and dict(attrs).get('id')=='sc-order-data':self.active=True
        def handle_endtag(self,tag):
            if tag=='script':self.active=False
        def handle_data(self,s):
            if self.active:self.parts.append(s)
    home,_,_,_,manifest=current_snapshot()
    raw,_=get('/orders.html')
    parser=Payload();parser.feed(raw.decode());data=json.loads(''.join(parser.parts))
    assert data['schema']==1 and data['destination']==orders.DEST
    service,_=get('/services.html')
    assert data['terms']==orders.terms(service.decode())
    byid={w['id']:w for w in data['works']}
    assert len(byid)==len(data['works'])==len(manifest['works'])
    for w in manifest['works']:
        actual=byid[w['id']]
        assert actual['category']==w['type'] and actual['title']==w['title']
    # Compare all order availability counts with the separately published statistics.
    raw,_=get('/statistics.html')
    m=re.search(rb'<script type="application/json" id="sc-stat-data">(.*?)</script>',raw,re.S)
    assert m
    v=json.loads(m[1])['views']['']
    expected={r[0]:(r[3],r[4]) for r in v['series']}
    actual={w['id']:(len(w['episodes']),sum(e[2] for e in w['episodes'])) for w in data['works'] if w['category'] in orders.SERIAL}
    assert actual==expected
    assert sum(n for n,_ in actual.values())==v['episodeSlots']
    for cat in orders.SERIAL:
        sample=[w for w in data['works'] if w['category']==cat and w['episodes']]
        for w in sample[:2]+sample[-2:]:
            body,_=get('/films/'+w['id']+'.html')
            total,ready=actual[w['id']]
            assert f'Добавлено {ready} из {total} серий' in body.decode(),w['id']
            for e in w['episodes'][:2]+w['episodes'][-2:]:get(e[3])
    print('LIVE UI25 RECONCILIATION:',len(byid),'works;',sum(n for n,_ in actual.values()),'episode positions;',len(data['terms']),'published terms; destination',data['destination'],flush=True)

    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        ctx.grant_permissions(['clipboard-read','clipboard-write'],origin=SITE)
        errors=[];requests=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append((r.method,r.url)))
        p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
        refuse=p.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        p.locator('[data-sc-order-link]').click()
        p.wait_for_url(SITE+'/orders.html',wait_until='domcontentloaded')
        def loc(id):return p.locator('#sc-order-'+id)
        expect(loc('form')).to_be_visible()
        expect(loc('copy')).to_be_disabled()
        assert loc('vk').get_attribute('href')==orders.DEST
        assert loc('vk').get_attribute('target')=='_blank'
        assert loc('vk').get_attribute('rel')=='noopener noreferrer'
        # Every category, with an actual catalogue item, not a fabricated work.
        for cat in orders.TYPES:
            loc('category').select_option(cat)
            works=[w for w in data['works'] if w['category']==cat]
            if not works:continue
            w=next((w for w in works if w['episodes']),works[0])
            loc('search').fill(w['title'])
            loc('year').fill(w['year'])
            result=loc('results').locator('[data-work-id="'+w['id']+'"]')
            expect(result).to_be_visible();result.click()
            assert loc('selected').locator('a').get_attribute('href')=='/films/'+w['id']+'.html'
            if cat in orders.SERIAL:
                expect(loc('episode-panel')).to_be_visible()
                if w['episodes']:
                    season=w['episodes'][0][0];loc('season').select_option(str(season))
                    wanted=[e for e in w['episodes'] if e[0]==season]
                    rows=loc('episodes').locator('input[type=checkbox]')
                    assert rows.count()==len(wanted)
                    assert rows.evaluate_all("xs=>xs.map(x=>[x.dataset.episode,x.dataset.ready])")==[[f'{e[0]}:{e[1]}',str(e[2]).lower()] for e in wanted]
                    loc('missing').click()
                    assert rows.evaluate_all("xs=>xs.filter(x=>x.checked).map(x=>x.dataset.episode)")==[f'{e[0]}:{e[1]}' for e in wanted if not e[2]]
                    loc('all').click()
                    assert rows.evaluate_all("xs=>xs.filter(x=>x.checked).length")==len(wanted)
                    expect(loc('copy')).to_be_enabled()
                    assert 'Сезон '+str(season)+':' in loc('preview').input_value()
                    if len(wanted)>24:assert 'более 24 серий' in loc('warning').inner_text()
                    if any(e[2] for e in wanted):assert 'уже доступна' in loc('warning').inner_text()
                    loc('clear').click();expect(loc('copy')).to_be_disabled()
                loc('extra').fill('Сезон 99, серия 1')
                expect(loc('copy')).to_be_enabled()
                assert 'указано вручную' in loc('preview').input_value()
                assert 'не проверены' in loc('warning').inner_text()
            else:
                expect(loc('episode-panel')).to_be_hidden()
                expect(loc('copy')).to_be_enabled()
                assert ('материалы уже есть' in loc('preview').input_value())==bool(w['ready'])
            assert 'Карточка: https://screencaps.github.io/films/'+w['id']+'.html' in loc('preview').input_value()
        loc('category').select_option('Сериалы')
        loc('search').fill('ZZZ_UI25_TEST')
        loc('year').fill('2020')
        expect(loc('copy')).to_be_disabled()
        loc('manual').check();expect(loc('copy')).to_be_disabled()
        loc('extra').fill('Сезон 1, серии 1–5')
        loc('note').fill('<тест>')
        loc('service').select_option('archive')
        expect(loc('copy')).to_be_enabled()
        assert 'Архив' in loc('terms').inner_text()
        assert 'ZZZ_UI25_TEST (2020)' in loc('preview').input_value()
        assert '<тест>' in loc('preview').input_value()
        assert loc('preview').get_attribute('readonly') is not None
        expected=loc('preview').input_value()
        loc('copy').click()
        expect(loc('copy-status')).to_contain_text('скопирован')
        assert p.evaluate('navigator.clipboard.readText()')==expected
        for width in (320,390,768,1440):
            p.set_viewport_size({'width':width,'height':900})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        p.goto(SITE+'/services.html',wait_until='domcontentloaded')
        assert p.locator('[data-sc-order-link]').get_attribute('href')=='/orders.html'
        assert not errors,errors
        assert not any(method not in ('GET','HEAD') or 'docs.google.com/spreadsheets' in url or urlsplit(url).hostname in ('vk.me','vk.ru','vk.com') for method,url in requests),requests[-30:]
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        nojs.route(lambda url:urlsplit(url).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        p=nojs.new_page();p.goto(SITE+'/orders.html',wait_until='domcontentloaded')
        assert p.locator('noscript a[href="'+orders.DEST+'"]').is_visible()
        nojs.close();browser.close()
    print('LIVE UI25 BROWSER PASS: five categories, actual catalogue selection, known/missing episodes, manual request, source tariffs, clipboard, explicit VK destination, four widths, no automatic submission or Sheets requests',flush=True)

    print('UI25 LIVE PASS',flush=True)

if __name__=='__main__':
    main()
    check_library()
    check_share()
    check_quality()
    check_smart_search()
    check_calendar()
    check_subscriptions()
    check_themes()
    check_statistics()
    check_orders()









