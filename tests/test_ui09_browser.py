"""Compare UI08 and UI09 on the same generated snapshot, without external browser traffic."""
import json
import mimetypes
import statistics
import time
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from contextlib import contextmanager
from urllib.parse import urlsplit,unquote
from playwright.sync_api import sync_playwright

@contextmanager
def serve(root,before):
    """Serve actual HTTP responses, instead of fulfilling in-flight local routes."""
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_GET(self):
            path=(root/(unquote(urlsplit(self.path).path).lstrip('/') or 'index.html')).resolve()
            if not path.is_relative_to(root.resolve()) or not path.is_file():
                self.send_error(404)
                return
            content=before if self.headers.get('X-SC-Test-Variant')=='ui08' and path.name=='index.html' else path.read_bytes()
            mime=mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
            if mime.startswith('text/') or mime in ('application/javascript','application/json'):mime+='; charset=utf-8'
            self.send_response(200)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(content)))
            self.end_headers()
            try:self.wfile.write(content)
            except (BrokenPipeError,ConnectionResetError):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

def compare(root,before,ranks,posters):
    expected=[[(f'/films/{i}.html',title,posters[i]) for i,title,n in items] for items in ranks.values()]
    timings={False:[],True:[]}
    with serve(root,before) as origin, sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        def run(enabled,interactive):
            ctx=browser.new_context(viewport={'width':1440,'height':900},extra_http_headers={'X-SC-Test-Variant':'ui09' if enabled else 'ui08'},service_workers='block')
            requests=[]
            external=[]
            errors=[]
            def record(r):
                u=urlsplit(r.url)
                if u.scheme=='http' and u.netloc==urlsplit(origin).netloc:
                    requests.append(u.path.rsplit('/',1)[-1])
                else:external.append(u.hostname)
            # All external traffic remains blocked; local HTTP is not intercepted.
            ctx.route(lambda u:urlsplit(u).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            ctx.on('request',record)
            page=ctx.new_page()
            page.on('pageerror',lambda e:errors.append(type(e).__name__))
            start=time.monotonic()
            page.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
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
                    assert 'Метрик' not in panel.inner_text()
                    assert 'просмотров' not in panel.inner_text()
                    assert panel.locator('details[open]').count()==0
                    for i,items in enumerate(expected):
                        group=groups.nth(i)
                        group.locator('summary').click()
                        assert group.get_attribute('open') is not None
                        got=group.locator('li').evaluate_all("""els=>els.map(li=>[li.querySelector('a').getAttribute('href'),li.querySelector('span').textContent,li.querySelector('img').getAttribute('src')])""")
                        assert [(a,b) for a,b,_ in got]==[(a,b) for a,b,_ in items]
                        assert all(src in (expected_src,'/assets/posters/placeholder.svg') for (_,_,src),(_,_,expected_src) in zip(got,items))
                        assert group.locator('img[loading=lazy][decoding=async]').count()==len(items)
                        assert 'просмотров' not in group.inner_text()
                        if items:
                            im=group.locator('img').first
                            im.scroll_into_view_if_needed()
                            page.wait_for_function("img=>img.complete && img.naturalWidth>0",arg=im.element_handle(),timeout=20000)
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
                    assert target==expected[0][0][0]
                    with page.expect_response(lambda r:r.request.is_navigation_request() and r.url==origin+target,timeout=60000) as nav:
                        link.click()
                    response=nav.value
                    print('UI09 rank document HTTP status:',response.status,flush=True)
                    assert response.status==200
                    page.wait_for_url(origin+target,wait_until='domcontentloaded',timeout=60000)
                    assert urlsplit(page.url).path==target
                    page.locator('#detail h2').wait_for()
                    assert page.locator('#detail h2').inner_text().strip()==expected[0][0][1].strip()
                    print('UI09 browser rank link PASS',flush=True)
            assert not errors
            page.close()
            ctx.unroute_all(behavior='wait')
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
