"""UI23 exact generated scope and browser verification on real catalogue."""
import hashlib,json,sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui23_themes as u
import ui19_audit as audit
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright,expect
def hashes(root):
    return {p:hashlib.sha256(p.read_bytes()).digest() for p in root.rglob('*') if p.is_file()}
def browser_check(root,cards):
    with serve(root,b'') as origin,sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        errors=[];requests=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append(r.url))
        p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(origin+'/collections.html',wait_until='domcontentloaded',timeout=120000)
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
            tile.click();p.wait_for_url(origin+'/collection-'+slug+'.html',wait_until='domcontentloaded')
            expect(p.locator('#sc-theme')).to_have_attribute('data-theme-slug',slug)
            expect(p.locator('#sc-theme-count')).to_have_text('Найдено: '+str(len(matches)))
            loc=p.locator('.sc-theme-card')
            actual=loc.evaluate_all("xs=>xs.map(x=>[x.dataset.workId,x.dataset.category,x.getAttribute('href')])")
            assert actual==[[r['ID'],cat,'/films/'+r['ID']+'.html'] for cat,r in matches],slug
            assert len({x[0] for x in actual})==len(actual)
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
                loc.first.click();p.wait_for_url(origin+href,wait_until='domcontentloaded')
                assert p.locator('#detail').count()==1
            p.goto(origin+'/collections.html',wait_until='domcontentloaded')
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in x for x in requests)
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        nojs.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        p=nojs.new_page()
        for c,matches,_ in cards:
            p.goto(origin+'/collection-'+c['slug']+'.html',wait_until='domcontentloaded')
            assert p.locator('.sc-theme-card').count()==len(matches)
            assert p.locator('.sc-theme-card[hidden]').count()==0
        nojs.close();browser.close()
        print('UI23 BROWSER PASS: 10 collections, eight covers, exact membership/counters, category and title filters, original links, four widths, no-JS fallback, no Google Sheets requests',flush=True)
def main():
    import check_ui22 as prior
    import check_ui19 as quality
    original=u.apply_themes
    completed=[]
    def verify(root,rows,registry,poster_for,js):
        root=Path(root);p=root/'collections.html'
        old=p.read_text(encoding='utf-8');before=hashes(root);cards=u.resolve(rows,registry)
        original(root,rows,registry,poster_for,js)
        after=hashes(root)
        expected={root/'assets/sc-themes.css',root/'assets/sc-themes.js'}
        for c,matches,excluded in cards:
            slug=c['slug'];expected|={root/('assets/sc-theme-'+slug+'.svg'),root/('collection-'+slug+'.html')}
            assert (root/('collection-'+slug+'.html')).read_text(encoding='utf-8')==u.page(old,c,matches,poster_for)
        assert set(after)==set(before)|expected
        assert all(after[x]==v for x,v in before.items() if x!=p)
        assert p.read_text(encoding='utf-8')==u.directory(old,cards)
        print('UI23 EXACT PASS: only collection directory and 18 new assets/pages; all catalogue, old collections, history, subscription index and sitemap unchanged;',[(c['slug'],len(m),len(e)) for c,m,e in cards],flush=True)
        report=audit.audit(root);path=Path('quality-reports/ui23-audit.json');path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print('UI23 FINAL AUDIT:',json.dumps({k:v for k,v in report.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
        assert report['errors']==0
        quality.browser_check(root)
        browser_check(root,cards)
        completed.append(True)
    with patch.object(u,'apply_themes',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
