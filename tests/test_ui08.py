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
                # Close the consent notice in this isolated browser context only.
                refuse=page.locator('#sc-refuse')
                if refuse.is_visible():
                    refuse.click()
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
                def state():
                    return page.evaluate("""()=>({state:catalogState(),count:document.querySelector('#count').innerText,cards:[...document.querySelectorAll('#cards .movie')].map(a=>a.getAttribute('href'))})""")
                def result_only():
                    x=state()
                    x['state'].pop('scroll',None)
                    return x
                # Exercise each alphabet and compare both the count and actual ordered IDs.
                for bar,letters in (('ru',('А','Б','Я','0–9')),('en',('A','M','Z'))):
                    for ch in letters:
                        page.locator('#'+bar).get_by_role('button',name=ch,exact=True).click(force=True)
                        checks.append(result_only())
                page.locator('#reset').click(force=True)
                # Select filters from an actual work with complete metadata.
                sample=page.evaluate("""()=>data.find(f=>f.year>=1888&&f.year<=new Date().getFullYear()+1&&parts(f.country).length&&parts(f.genres).length)""")
                assert sample
                country=page.evaluate("(f)=>[...document.querySelector('#country').options].find(o=>o.value.toLowerCase()===parts(f.country)[0].toLowerCase()).value",sample)
                genre=page.evaluate("(f)=>[...document.querySelector('#genres').options].find(o=>o.value.toLowerCase()===parts(f.genres)[0].toLowerCase()).value",sample)
                page.locator('#country').select_option(country)
                checks.append(result_only())
                page.locator('#genres').select_option([genre])
                checks.append(result_only())
                page.locator('#from').select_option(str(sample['year']))
                page.locator('#to').select_option(str(sample['year']))
                checks.append(result_only())
                assert page.evaluate("document.querySelectorAll('#cards .movie').length>0")
                page.locator('#reset').click(force=True)
                page.locator('#categories').get_by_role('button',name='Фильмы',exact=True).click(force=True)
                page.locator('#pager').get_by_role('button',name='→',exact=True).click(force=True)
                assert page.evaluate('catalogState().page')==2
                checks.append(result_only())
                page.locator('#pager').get_by_role('button',name='←',exact=True).click(force=True)
                assert page.evaluate('catalogState().page')==1
                checks.append(result_only())
                page.locator('#pager').get_by_role('button',name='→',exact=True).click(force=True)
                # Open a card from the second page and return via the site's own link.
                first=page.locator('#cards .movie').first
                first.scroll_into_view_if_needed()
                saved=result_only()
                work_id=first.get_attribute('href').split('/')[-1].removesuffix('.html')
                first.click(force=True)
                page.wait_for_url(re.compile(r'/films/[^/]+\.html'))
                back=page.locator('#detail [data-sc-back]')
                back.wait_for()
                assert 'scReturn=' in back.get_attribute('href')
                scroll=page.evaluate("()=>{const token=new URLSearchParams(location.search).get('scBack');const k=Object.keys(sessionStorage).find(k=>k.endsWith(':'+token));return JSON.parse(sessionStorage.getItem(k)).scroll}")
                with page.expect_navigation(wait_until='domcontentloaded',timeout=120000) as returning:
                    back.click()
                response=returning.value
                assert response and response.status==200, 'Return navigation failed'
                page.wait_for_url(lambda u:urlsplit(u).path=='/',wait_until='domcontentloaded',timeout=120000)
                page.wait_for_function("typeof loading !== 'undefined' && typeof catalogState === 'function' && !loading && !restoring && navReady && data.length>0 && catalogState().page===2",timeout=120000)
                assert result_only()==saved,('Restored filters differ',result_only(),saved)
                page.wait_for_function('(y)=>Math.abs(scrollY-y)<=4',arg=scroll)
                print('PASS UI08 alphabet, country, genre, years, pagination and return position',mode,flush=True)
                # Favorite and history use the same local keys and static card URLs.
                page.locator('#cards .movie').first.click(force=True)
                page.wait_for_url(re.compile(r'/films/[^/]+\.html'))
                fav=page.locator('#detail [data-sc-fav="'+work_id+'"]').first
                fav.click(force=True)
                page.wait_for_function("document.querySelector('header [data-sc-count=favorites]').textContent==='1'")
                page.locator('header .sc-utility a[href="/favorites.html"]').click(force=True)
                page.wait_for_url('**/favorites.html')
                page.locator('#sc-library-grid [data-sc-fav="'+work_id+'"]').wait_for()
                page.locator('header .sc-utility a[href="/history.html"]').click(force=True)
                page.wait_for_url('**/history.html')
                page.locator('#sc-library-grid [data-sc-fav="'+work_id+'"]').wait_for()
                page.goto(ORIGIN+'/films/'+work_id+'.html',wait_until='domcontentloaded')
                page.locator('header .sc-utility button').click(force=True)
                page.wait_for_url(lambda u:'/films/' in u and '/'+work_id+'.html' not in u)
                print('PASS UI08 favorites, history and random work',mode,flush=True)
                # Choose a published regular episode with a stable generated URL.
                import json
                epmap=json.loads(next((root/'assets').glob('episode-pages-*.json')).read_text(encoding='utf-8'))
                ep=next(r for r in sheets['Серии'] if r.get('Статус','').strip().lower()=='опубликовано' and r.get('ID серии') in epmap and r.get('ID произведения')!='MS00059' and r.get('Альбом ВК') and epmap[r['ID серии']].endswith('/'+r['ID серии']+'.html'))
                from urllib.parse import urlencode
                query='/?'+urlencode({'film':ep['ID произведения'],'episode':ep['ID серии']})
                page.goto(ORIGIN+query,wait_until='domcontentloaded')
                page.wait_for_function("typeof loading !== 'undefined' && !loading && !document.querySelector('#detail').hidden && !!document.querySelector('#detail h3')",timeout=120000)
                detail=page.locator('#detail').inner_text()
                assert 'Серия не найдена' not in detail and 'Материалы ВКонтакте' in detail
                checks.append(page.locator('#detail a').evaluate_all("(a)=>a.map(e=>e.getAttribute('href'))"))
                assert page.evaluate("(id)=>episodePages.has(id)",ep['ID серии'])
                print('PASS UI08 legacy episode URL',mode,ep['ID серии'],flush=True)
                page.goto(ORIGIN+'/',wait_until='domcontentloaded')
                page.wait_for_function('!loading && data.length>0 && document.querySelector("#cards .movie")',timeout=120000)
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
