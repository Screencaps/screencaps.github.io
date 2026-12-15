"""Read-only public UI27 and previous UI26 / exact shelf checks."""
import time
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
import check_live_ui26 as prior
SITE=prior.SITE
def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        ctx.route(lambda x:urlsplit(x).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        p=ctx.new_page();errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        for attempt in range(40):
            errors.clear()
            p.goto(prior.url('/'),wait_until='domcontentloaded',timeout=120000)
            if p.locator('#sc-pref-panel').count()==1:
                break
            print('UI27 public deployment not visible yet',attempt+1,flush=True)
            p.wait_for_timeout(20000)
        else:
            raise AssertionError('UI27 public deployment not visible')
        refuse=p.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        cards=p.locator('#cards .movie')
        expect(cards.first).to_be_visible(timeout=120000)
        panel=p.locator('#sc-pref-panel')
        expect(panel).to_be_visible()
        panel.locator('summary').click()
        def select(k,v):p.locator('#sc-pref-'+k).select_option(v)
        def links():return cards.evaluate_all("xs=>xs.map(x=>x.getAttribute('href'))")
        def shelf():return p.locator('#sc-home-work .sc-home-card').evaluate_all("xs=>xs.map(x=>x.getAttribute('href'))")
        def attr(k):return p.locator('html').get_attribute('data-sc-pref-'+k)
        before=links();recent=shelf();assert len(recent)==8
        select('theme','graphite');assert attr('theme')=='graphite'
        assert p.locator('body').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(21, 23, 26)'
        select('theme','black');assert attr('theme')=='black'
        assert p.locator('body').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(8, 9, 11)'
        select('density','compact');select('size','small')
        assert p.locator('#cards').evaluate("e=>getComputedStyle(e).gap")=='9px'
        assert links()==before and shelf()==recent
        select('density','expanded');select('size','large')
        assert p.locator('#cards').evaluate("e=>getComputedStyle(e).gap")=='22px'
        assert links()==before and shelf()==recent
        prior.widths(p)
        p.reload(wait_until='domcontentloaded')
        expect(cards.first).to_be_visible(timeout=120000)
        assert [attr(k) for k in ('theme','density','size')]==['black','expanded','large']
        assert links()==before and shelf()==recent
        panel.locator('summary').click()
        p.locator('#sc-pref-reset').click()
        assert all(attr(k) is None for k in ('theme','density','size'))
        assert links()==before and shelf()==recent
        assert not errors,errors
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        nojs.route(lambda x:urlsplit(x).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        q=nojs.new_page();q.goto(prior.url('/'),wait_until='domcontentloaded')
        assert q.locator('#sc-pref-panel').get_attribute('hidden') is not None
        assert q.locator('#sc-home-work .sc-home-card').count()==8
        nojs.close();browser.close()
    print('LIVE UI27 PASS: three themes including reset, computed theme and density styles, size controls, local persistence, four widths, card order and no-JS shelf',flush=True)
    prior.main()
if __name__=='__main__':main()
