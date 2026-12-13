"""Read-only public-site UI09 measurements after deployment. No writes or deploys."""
import json
import re
import statistics
import time
import urllib.request
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from playwright.sync_api import sync_playwright

SITE='https://screencaps.github.io'
def get(path):
    start=time.monotonic()
    with urllib.request.urlopen(urllib.request.Request(SITE+path,headers={'User-Agent':'SCREENCAPS UI09 read-only check','Cache-Control':'no-cache'}),timeout=30) as r:
        body=r.read()
        assert r.status==200 and urlsplit(r.geturl()).hostname=='screencaps.github.io'
    return body,round((time.monotonic()-start)*1000)

def main():
    # Allow the separate production workflow to complete before measuring.
    for i in range(60):
        try:
            home,ms=get('/')
            if b'scSnapshotActive' in home and b'catalog-index-' in home and b'id="sc-popularity"' in home:break
        except Exception as e:print('Waiting for deployment:',str(e),flush=True)
        time.sleep(10)
    else:raise AssertionError('UI09 not visible on public site')
    path=re.search(rb'const scFastPath="(/assets/catalog-index-[a-f0-9]+\.json)"',home)
    assert path,'Snapshot URL missing'
    snapshot_path=path.group(1).decode()
    raw,_=get(snapshot_path)
    manifest=json.loads(raw)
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
                panel=page.locator('#sc-popularity')
                assert panel.count()==1
                groups=panel.locator('details')
                assert groups.count()==6
                totals=[]
                for g in groups.all():
                    g.locator('summary').click()
                    items=g.locator('li')
                    assert items.count()<=20
                    links=g.locator('li a').evaluate_all('(a)=>a.map(e=>e.getAttribute("href"))')
                    assert len(links)==len(set(links)) and all(re.fullmatch(r'/films/[A-Za-z0-9_-]+\.html',u) for u in links)
                    nums=[int(re.search(r' — (\d+) просмотров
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
                    groups.first.locator('li a').first.click()
                assert nav.value.status==200
                page.wait_for_url(SITE+target,wait_until='domcontentloaded',timeout=60000)
                page.locator('#detail h2').wait_for()
                print('LIVE UI09 ranked work link HTTP 200 PASS',flush=True)
            assert not errors,errors
            page.close()
            ctx.unroute_all(behavior='wait')
            ctx.close()
        browser.close()
    print('LIVE median first card ms:',statistics.median(samples),'samples:',samples,flush=True)
    print('UI09 LIVE PASS',flush=True)

if __name__=='__main__':main()
,li.inner_text()).group(1)) for li in items.all()]
                    assert nums==sorted(nums,reverse=True) and all(n>0 for n in nums)
                    totals.append({'positions':len(nums),'views':sum(nums)})
                    g.locator('summary').click()
                assert totals[0]['positions']>0
                print('LIVE UI09 ranks (all, films, series, cartoons, animated series, dramas):',json.dumps(totals),flush=True)
                print('LIVE UI09 period:',panel.locator('p').first.inner_text(),flush=True)
                target=groups.first.locator('li a').first.get_attribute('href')
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    groups.first.locator('summary').click()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                    groups.first.locator('summary').click()
                print('LIVE UI09 expanded mobile panels PASS',flush=True)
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
            assert not errors,errors
            ctx.close()
        browser.close()
    print('LIVE median first card ms:',statistics.median(samples),'samples:',samples,flush=True)
    print('UI09 LIVE PASS',flush=True)

if __name__=='__main__':main()
