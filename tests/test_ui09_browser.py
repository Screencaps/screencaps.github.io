"""Compare UI08 and UI09 on the same generated snapshot, without external browser traffic."""
import json
import mimetypes
import statistics
import time
from urllib.parse import urlsplit,unquote
from playwright.sync_api import sync_playwright

ORIGIN='http://sc-ui09.test'

def compare(root,before,ranks):
    expected=[[(f'/films/{i}.html',title,str(n)) for i,title,n in items] for items in ranks.values()]
    timings={False:[],True:[]}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        def run(enabled,interactive):
            ctx=browser.new_context(viewport={'width':1440,'height':900})
            requests=[]
            external=[]
            errors=[]
            def route(r):
                u=urlsplit(r.request.url)
                if u.scheme!='http' or u.netloc!='sc-ui09.test':
                    external.append(u.hostname)
                    r.abort()
                    return
                path=(root/(unquote(u.path).lstrip('/') or 'index.html')).resolve()
                if not path.is_relative_to(root.resolve()) or not path.is_file():
                    r.fulfill(status=404,body='Not found')
                    return
                requests.append(path.name)
                content=before if not enabled and path.name=='index.html' else path.read_bytes()
                mime=mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
                if mime.startswith('text/') or mime in ('application/javascript','application/json'):mime+='; charset=utf-8'
                r.fulfill(status=200,content_type=mime,body=content)
            ctx.route('**/*',route)
            page=ctx.new_page()
            page.on('pageerror',lambda e:errors.append(type(e).__name__))
            start=time.monotonic()
            page.goto(ORIGIN+'/',wait_until='domcontentloaded',timeout=120000)
            page.wait_for_function("typeof loading!=='undefined' && !loading && scSnapshotActive && !!document.querySelector('#cards .movie')",timeout=120000)
            timings[enabled].append(round((time.monotonic()-start)*1000))
            state=page.evaluate("""()=>({works:data.map(x=>[x.id,x.title,x.type]),stats:document.querySelector('#sc-numbers-grid').innerText,cards:[...document.querySelectorAll('#cards .movie')].map(a=>[a.getAttribute('href'),a.innerText]),count:document.querySelector('#count').innerText})""")
            assert sum(n.startswith('catalog-index-') for n in requests)==1
            assert not any(n.startswith('episode-pages-') for n in requests)
            assert not any(h and ('docs.google.com' in h or 'api-metrika.yandex' in h) for h in external)
            panel=page.locator('#sc-popularity')
            assert panel.count()==int(enabled)
            if interactive:
                refuse=page.locator('#sc-refuse')
                if refuse.is_visible():refuse.click()
                if enabled:
                    groups=panel.locator('details')
                    assert groups.count()==6
                    for i,items in enumerate(expected):
                        group=groups.nth(i)
                        group.locator('summary').click()
                        assert group.get_attribute('open') is not None
                        got=group.locator('li').evaluate_all("""els=>els.map(li=>[li.querySelector('a').getAttribute('href'),li.querySelector('a').textContent,li.textContent.match(/ — (\\d+) просмотров$/)[1]])""")
                        assert got==[list(item) for item in items]
                        group.locator('summary').click()
                    # Check expanded panels on narrow screens, not just collapsed layout.
                    for width in (320,390,768,1440):
                        page.set_viewport_size({'width':width,'height':900})
                        panel.locator('summary').first.click()
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                        panel.locator('summary').first.click()
                    print('UI09 browser rank groups, exact order, counts, mobile expansion PASS',flush=True)
                name=state['works'][0][1]
                page.locator('#search').fill(name)
                state['search']=page.locator('#cards .movie').evaluate_all("(a)=>a.map(e=>e.getAttribute('href'))")
                page.locator('#search').fill('')
                state['filters']=[]
                for name in ('Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы'):
                    page.locator('#categories').get_by_role('button',name=name,exact=True).click(force=True)
                    state['filters'].append(page.locator('#count').inner_text())
                if enabled:
                    group=panel.locator('details').first
                    group.locator('summary').click()
                    link=group.locator('li a').first
                    target=link.get_attribute('href')
                    with page.expect_navigation(wait_until='domcontentloaded',timeout=60000) as nav:
                        link.click()
                    assert nav.value and nav.value.status==200
                    assert urlsplit(page.url).path==target
                    page.locator('#detail h2').wait_for()
                    print('UI09 browser rank link PASS',flush=True)
            assert not errors
            ctx.close()
            return state
        for i in range(5):
            if i%2==0:
                a=run(False,i==0);b=run(True,i==0)
            else:
                b=run(True,False);a=run(False,False)
            assert a==b
        browser.close()
    old=statistics.median(timings[False])
    new=statistics.median(timings[True])
    print('UI09 BROWSER TIMINGS:',json.dumps({'ui08_ms':timings[False],'ui09_ms':timings[True],'ui08_median_ms':old,'ui09_median_ms':new}),flush=True)
    # Guard against substantial regressions; small timing differences on shared CI are noisy.
    assert new<=old*1.5+100
    print('UI09 BROWSER COMPATIBILITY PASS: unchanged catalog and no extra data requests',flush=True)
