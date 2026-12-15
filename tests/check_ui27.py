"""UI27: preserve all prior stages and verify display-only preferences."""
import json,sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui27_preferences as u
import ui19_audit as audit
from check_ui23 import hashes
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright,expect
def browser_check(root):
    with serve(root,b'') as origin,sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        ctx.route(lambda x:urlsplit(x).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        p=ctx.new_page();errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
        refuse=p.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        cards=p.locator('#cards .movie')
        expect(cards.first).to_be_visible(timeout=120000)
        expect(p.locator('#sc-pref-panel')).to_be_visible()
        p.locator('#sc-pref-panel summary').click()
        def select(k,v):p.locator('#sc-pref-'+k).select_option(v)
        def links():return cards.evaluate_all("xs=>xs.map(x=>x.getAttribute('href'))")
        before=links()
        shelf=p.locator('#sc-home-work .sc-home-card').evaluate_all("xs=>xs.map(x=>x.getAttribute('href'))")
        assert len(shelf)==8
        select('theme','graphite')
        assert p.locator('html').get_attribute('data-sc-pref-theme')=='graphite'
        select('theme','black')
        assert p.locator('html').get_attribute('data-sc-pref-theme')=='black'
        select('density','compact');select('size','small')
        assert links()==before
        select('density','expanded');select('size','large')
        assert links()==before
        for width in (320,390,768,1440):
            p.set_viewport_size({'width':width,'height':900})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        p.reload(wait_until='domcontentloaded')
        expect(cards.first).to_be_visible(timeout=120000)
        assert p.locator('html').get_attribute('data-sc-pref-theme')=='black'
        assert p.locator('html').get_attribute('data-sc-pref-density')=='expanded'
        assert p.locator('html').get_attribute('data-sc-pref-size')=='large'
        assert p.locator('#sc-home-work .sc-home-card').evaluate_all("xs=>xs.map(x=>x.getAttribute('href'))")==shelf
        p.locator('#sc-pref-panel summary').click()
        p.locator('#sc-pref-reset').click()
        for k in ('theme','density','size'):assert p.locator('html').get_attribute('data-sc-pref-'+k) is None
        assert links()==before
        assert not errors,errors
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        q=nojs.new_page();q.goto(origin+'/',wait_until='domcontentloaded')
        assert q.locator('#sc-pref-panel').get_attribute('hidden') is not None
        assert q.locator('#sc-home-work .sc-home-card').count()==8
        nojs.close();browser.close()
    print('UI27 BROWSER PASS: dark themes, density, size, persistence, reset, four widths, exact card order, no-JS shelf',flush=True)
def main():
    import check_ui26 as prior
    import check_ui19 as quality
    original=u.apply_preferences;completed=[]
    def verify(root,js):
        root=Path(root);home=root/'index.html';old=home.read_text(encoding='utf-8');before=hashes(root)
        original(root,js);after=hashes(root)
        assert set(after)==set(before)|{root/'assets/sc-preferences.css',root/'assets/sc-preferences.js'}
        assert {p for p,h in before.items() if after[p]!=h}=={home}
        assert home.read_text(encoding='utf-8').replace(u.LINK,'').replace(u.PANEL,'')==old
        report=audit.audit(root);path=Path('quality-reports/ui27-audit.json');path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        assert report['errors']==0 and report['warnings']==0,report
        print('UI27 FINAL AUDIT:',json.dumps({k:v for k,v in report.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
        quality.browser_check(root);browser_check(root);completed.append(True)
    with patch.object(u,'apply_preferences',side_effect=verify):status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
