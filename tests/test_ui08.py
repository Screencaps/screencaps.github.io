"""Compare old/new browser paths with identical published CSV data. GET only."""
import csv
import io
import mimetypes
import re
import sys
import time
import statistics
import urllib.request
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs,unquote,urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import generate_catalog as gen
import ui08_speed as speed
import check_published_ui05 as audit

ORIGIN='http://sc-ui08.test'
def csv_bytes(rows):
    if not rows:return b''
    f=io.StringIO()
    keys=list(dict.fromkeys(k for row in rows for k in row))
    w=csv.DictWriter(f,fieldnames=keys)
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode('utf-8')

def browser_compare(root,before,sheets):
    csvs={str(gid):csv_bytes(sheets[name]) for name,gid in gen.SHEETS.items()}
    for k,v in csvs.items():print('CSV bytes',k,len(v),flush=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        def run(mode,interactive=False):
            ctx=browser.new_context(viewport={'width':1440,'height':900})
            counts={'csv':0,'csv_bytes':0,'local_json':0,'local_json_bytes':0}
            def route(r):
                u=urlsplit(r.request.url)
                if r.request.url.startswith(gen.BASE+'?'):
                    gid=parse_qs(u.query).get('gid',[''])[0]
                    if gid not in csvs:r.abort();return
                    content=csvs[gid]
                    counts['csv']+=1
                    counts['csv_bytes']+=len(content)
                    r.fulfill(status=200,content_type='text/csv; charset=utf-8',headers={'Access-Control-Allow-Origin':'*'},body=content)
                    return
                if u.scheme!='http' or u.netloc!='sc-ui08.test':r.abort();return
                path=(root/(unquote(u.path).lstrip('/') or 'index.html')).resolve()
                if not path.is_relative_to(root.resolve()) or not path.is_file():r.fulfill(status=404,body='Not found');return
                if mode=='fallback' and path.name.startswith('catalog-index-'):r.fulfill(status=503,body='Unavailable');return
                content=before if mode=='before' and path.name=='index.html' else path.read_bytes()
                if path.suffix=='.json':
                    counts['local_json']+=1
                    counts['local_json_bytes']+=len(content)
                mime=mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
                if mime.startswith('text/') or mime in ('application/javascript','application/json'):mime+='; charset=utf-8'
                r.fulfill(status=200,content_type=mime,body=content)
            ctx.route('**/*',route)
            page=ctx.new_page()
            errors=[]
            page.on('pageerror',lambda e: errors.append(str(e)))
            started=time.monotonic()
            page.goto(ORIGIN+'/',wait_until='domcontentloaded',timeout=120000)
            page.wait_for_function('!loading && data.length>0 && document.querySelector("#cards .movie")',timeout=120000)
            elapsed=round((time.monotonic()-started)*1000)
            result=page.evaluate("""()=>({works:data.map(f=>[f.id,f.title,f.type,f.original,f.year,f.country||'',f.genres||'',f.added||'']),stats:document.querySelector('#sc-numbers-grid').innerText,cards:[...document.querySelectorAll('#cards .movie')].map(a=>[a.getAttribute('href'),a.innerText]),count:document.querySelector('#count').innerText})""")
            if mode=='after':
                assert counts['csv']==0 and counts['local_json']==1,counts
                assert page.evaluate('scSnapshotActive')
            else:assert counts['csv']==7,counts
            print('UI08 measurement',mode,elapsed,'ms',counts,flush=True)
            if interactive:
                checks=[]
                for name in ('Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы'):
                    page.locator('#categories').get_by_role('button',name=name,exact=True).click(force=True)
                    checks.append(page.locator('#count').inner_text())
                page.locator('#categories').get_by_role('button',name='Все',exact=True).click(force=True)
                name=result['works'][0][1]
                page.locator('#search').fill(name)
                checks.append(page.locator('#count').inner_text())
                checks.append(page.locator('#cards .movie').evaluate_all("(a)=>a.map(e=>e.getAttribute('href'))"))
                page.locator('#search').fill('')
                for sort in ('new','old','added','za','az'):
                    page.locator('#sort').select_option(sort)
                    checks.append(page.locator('#cards .movie').evaluate_all("(a)=>a.map(e=>e.getAttribute('href'))"))
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                page.locator('#cards .movie').first.click(force=True)
                page.wait_for_url(re.compile(r'/films/[^/]+\.html'))
                page.locator('header .sc-utility [data-sc-count="history"]').wait_for()
                assert int(page.locator('header .sc-utility [data-sc-count="history"]').inner_text())>=1
                result['checks']=checks
            assert not errors,errors
            ctx.close()
            return elapsed,result
        old=[]
        new=[]
        for i in range(3):
            a,x=run('before',i==0)
            b,y=run('after',i==0)
            assert x==y,('Parity failure',[(k,len(str(x[k])),len(str(y.get(k)))) for k in x if x[k]!=y.get(k)])
            old.append(a)
            new.append(b)
        _,fallback=run('fallback')
        assert {k:v for k,v in x.items() if k!='checks'}==fallback
        print('UI08 local controlled browser median before ms:',statistics.median(old),'after ms:',statistics.median(new),flush=True)
        print('PASS: identical works, statistics, cards, categories, search, sort, mobile layout, history and fallback',flush=True)
        browser.close()

def main():
    allowed={str(x) for x in gen.SHEETS.values()}|{str(gen.COMBINED_GID),str(gen.SPECIAL_GID)}
    real=urllib.request.urlopen
    def read_only(req,*a,**kw):
        url=req.full_url if hasattr(req,'full_url') else str(req)
        q=parse_qs(urlsplit(url).query)
        method=req.get_method() if hasattr(req,'get_method') else 'GET'
        if method!='GET' or url.split('?',1)[0]!=gen.BASE or q.get('output')!=['csv'] or q.get('gid',[''])[0] not in allowed:raise AssertionError('Network outside CSV allowlist')
        return real(req,*a,**kw)
    original=speed.apply_speed
    def checked(root,rows,sheets,episode_pages,vk_urls):
        before=(root/'index.html').read_bytes()
        protection=audit.snapshot(root)
        sitemap=(root/'sitemap.xml').read_bytes()
        original(root,rows,sheets,episode_pages,vk_urls)
        assert audit.snapshot(root)==protection
        assert (root/'sitemap.xml').read_bytes()==sitemap
        print('PASS: all generated VK links, redirects, protected files and sitemap unchanged',flush=True)
        generated=(root/'index.html').read_text(encoding='utf-8')
        assert re.search(r"function poster\(f\)\{[^\n]*?im\.decoding='async'",generated), 'Generated poster function missing async decoding'
        browser_compare(root,before,sheets)
    with patch('urllib.request.urlopen',side_effect=read_only),patch.object(gen,'prepare_posters',return_value={}),patch.object(speed,'apply_speed',side_effect=checked):
        sheets={name:gen.read_sheet(name) for name in gen.SHEETS}
        sheets['Объединённые серии']=gen.read_combined_sheet()
        sheets['Специальные выпуски']=gen.read_special_sheet()
        gen.build(sheets,(ROOT/'index.html').read_text(encoding='utf-8'))

if __name__=='__main__':main()
