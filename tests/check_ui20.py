"""UI20: exact generated scope, browser regression, final UI19 gate."""
import hashlib,json,statistics,sys,time
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui20_search as u
import ui19_audit as audit
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright,expect

def hashes(root):
    return {p:hashlib.sha256(p.read_bytes()).digest() for p in root.rglob('*') if p.is_file()}

def browser_check(root,extra):
    with serve(root,b'') as origin,sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        errors=[];requests=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append(r.url))
        page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        def load():
            page.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
            page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
            refuse=page.locator('#sc-refuse')
            if refuse.is_visible():refuse.click()
        load()
        works=page.evaluate('data')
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
        page.wait_for_url(origin+href+'?scBack=*',timeout=60000)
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
        print('UI20 BROWSER PASS: title/original, typo, available metadata, keyboard, history/clear, four widths, filters/return, search median',statistics.median(timings),'ms; no Google Sheets requests',flush=True)
        ctx.close();browser.close()

def main():
    import check_ui19 as prior
    completed=[]
    original=u.apply_search
    def verify(root,rows,js):
        root=Path(root);home=root/'index.html';asset=root/'assets/sc-smart-search.css'
        before=hashes(root);old=home.read_text(encoding='utf-8')
        extra=u.extras(rows)
        original(root,rows,js)
        after=hashes(root)
        assert set(after)==set(before)|{asset}
        assert all(after[p]==v for p,v in before.items() if p!=home)
        assert home.read_text(encoding='utf-8')==u.enhance(old,extra,js)
        print('UI20 EXACT PASS: only home and new scoped CSS; all other pages, redirects, snapshot, catalogue and sitemap unchanged',flush=True)
        result=audit.audit(root)
        path=Path('quality-reports/ui20-audit.json');path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print('UI20 FINAL AUDIT:',json.dumps({k:v for k,v in result.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
        assert result['errors']==0
        prior.browser_check(root)
        browser_check(root,extra)
        completed.append(True)
    with patch.object(u,'apply_search',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
