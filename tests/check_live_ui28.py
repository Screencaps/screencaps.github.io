"""Public UI28 verification: never deploys, writes Sheets or modifies the remote worker."""
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
import check_live_ui27 as prior
SITE=prior.SITE
def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':390,'height':844},service_workers='allow')
        ctx.route(lambda x:urlsplit(x).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        p=ctx.new_page()
        for attempt in range(45):
            p.goto(prior.prior.url('/'),wait_until='load',timeout=120000)
            if p.locator('#sc-pwa-panel').count()==1:
                break
            print('UI28 public deployment not visible yet',attempt+1,flush=True)
            p.wait_for_timeout(20000)
        else:raise AssertionError('UI28 deployment not visible')
        p.wait_for_function("navigator.serviceWorker.controller !== null",timeout=120000)
        assert p.locator('link[rel=manifest]').get_attribute('href')=='/manifest.webmanifest'
        m=ctx.request.get(SITE+'/manifest.webmanifest');assert m.status==200
        data=m.json();assert data['display']=='standalone' and data['scope']=='/' and data['start_url']=='/'
        for i in data['icons']:
            res=ctx.request.get(SITE+i['src']);assert res.status==200
            from PIL import Image
            from io import BytesIO
            with Image.open(BytesIO(res.body())) as im:assert im.size==tuple(map(int,i['sizes'].split('x')))
        sw=ctx.request.get(SITE+'/sw.js');assert sw.status==200
        assert 'sc-pwa-offline-' in sw.text()
        def cache_state():return p.evaluate("async()=>{let a=[];for(const k of await caches.keys()){const c=await caches.open(k);a.push([k,(await c.keys()).map(x=>new URL(x.url).pathname)])}return a}")
        initial=cache_state()
        assert len(initial)==1 and initial[0][0].startswith('sc-pwa-offline-') and initial[0][1]==['/offline.html'],initial
        work=p.locator('#sc-home-work .sc-home-card').first.get_attribute('href')
        assert p.goto(SITE+work,wait_until='domcontentloaded').status==200
        assert p.goto(SITE+'/library.html',wait_until='domcontentloaded').status==200
        assert cache_state()==initial
        p.goto(SITE+'/',wait_until='domcontentloaded')
        ctx.set_offline(True)
        resp=p.goto(SITE+work,wait_until='domcontentloaded')
        assert resp.status==503
        expect(p.locator('h1')).to_have_text('Нет подключения к интернету')
        assert cache_state()==initial
        try:p.goto(SITE+'/library.html',wait_until='domcontentloaded',timeout=15000)
        except Exception:pass
        else:raise AssertionError('private navigation unexpectedly served offline')
        ctx.set_offline(False)
        p.goto(SITE+'/',wait_until='load',timeout=120000)
        expect(p.locator('#sc-home-work .sc-home-card')).to_have_count(8)
        refuse=p.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        p.locator('#sc-pwa-panel summary').click()
        prior.prior.widths(p)
        p.evaluate('async()=>{await (await navigator.serviceWorker.ready).update()}')
        assert cache_state()==initial
        print('LIVE UI28 PASS: manifest, PNG icon sizes, worker control, online catalogue, offline 503, private exclusion, exact cache contents, online recovery, update check, four widths',initial,flush=True)
        ctx.close();browser.close()
    prior.main()
if __name__=='__main__':main()
