"""UI19 browser quality smoke on generated pages, plus the full prior regression chain in review."""
import json,re,statistics,sys,time
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui19_accessibility as a
import ui19_audit as q
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright,expect

def browser_check(root):
    root=Path(root)
    with serve(root,b'') as origin,sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        errors=[];requests=[];bad=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append(r.url))
        ctx.on('response',lambda r:bad.append(r.url) if urlsplit(r.url).netloc==urlsplit(origin).netloc and r.status>=400 else None)
        page=ctx.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        starts=[]
        for _ in range(3):
            start=time.monotonic()
            page.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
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
        print('UI19 PERFORMANCE PASS: local first-card median',statistics.median(starts),'ms; search',statistics.median(search),'ms; budgets 3000/500 ms',flush=True)
        categories=['Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы']
        paths=['/films/'+next(x['id'] for x in works if x['type']==c)+'.html' for c in categories]
        paths+=['/','/collections.html','/christmas.html','/hunger-games.html','/updates.html','/library.html','/favorites.html','/history.html','/services.html','/about.html','/privacy.html','/team.html','/faq.html','/rights.html','/report.html','/404.html']
        # Select a canonical, non-redirect episode without depending on data row order.
        for p in sorted((root/'episodes').glob('*.html')):
            if 'http-equiv="refresh"' not in p.read_text(encoding='utf-8').split('</head>',1)[0]:
                paths.append('/episodes/'+p.name);break
        for path in paths:
            print('UI19 BROWSER PAGE',path,flush=True)
            page.goto(origin+path,wait_until='domcontentloaded',timeout=120000)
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
        page.goto(origin+'/index.html',wait_until='domcontentloaded',timeout=120000)
        page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
        ident=works[0]['id']
        page.evaluate("id=>{history.replaceState({},'', '/index.html?film='+encodeURIComponent(id)+'&utm_source=test');scSnapshotActive=false;routeContent()}",ident)
        share=page.locator('#detail [data-sc-share="page"]')
        expect(share).to_be_visible()
        share.click()
        assert page.locator('.sc-share-dialog input').input_value()==q.SITE+'/films/'+ident+'.html'
        page.keyboard.press('Escape')
        assert not errors,errors[:10]
        assert not bad,bad[:10]
        print('UI19 BROWSER PASS: navigation, skip-to-main, four widths, legacy canonical share, zero JavaScript errors and local HTTP errors',flush=True)
        ctx.close();browser.close()

def main():
    import check_ui18 as prior
    original=a.apply_accessibility
    completed=[]
    def verify(root):
        original(root)
        result=q.audit(root)
        path=Path('quality-reports/ui19-audit.json');path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print('UI19 AUDIT:',json.dumps({k:v for k,v in result.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
        for k,items in result['examples'].items():print('UI19 FINDING',k,json.dumps(items[:3],ensure_ascii=False),flush=True)
        browser_check(root)
        assert not result['errors'],'UI19 static audit errors; see artifact'
        completed.append(True)
    with patch.object(a,'apply_accessibility',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':
    if len(sys.argv)==2:browser_check(Path(sys.argv[1]))
    else:sys.exit(main())
