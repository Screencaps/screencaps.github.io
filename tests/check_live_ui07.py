"""Read-only live UI07 checks; only temporary browser storage is changed."""
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
import re
SITE='https://screencaps.github.io'
expected=['https://vk.ru/screencaps','/about.html','/','/services.html','/team.html','/collections.html','/faq.html']
def check(page,path):
    response=page.goto(SITE+path,wait_until='domcontentloaded',timeout=120000)
    assert response and response.status==200,path
    primary=page.locator('header .sc-primary')
    util=page.locator('header .sc-utility')
    primary.wait_for()
    assert primary.locator('a').evaluate_all("(xs)=>xs.map(x=>x.getAttribute('href'))")==expected,path
    assert primary.locator('.sc-vk-logo svg').count()==1
    assert primary.locator('.sc-vk-logo').get_attribute('aria-label')=='Группа ВКонтакте'
    assert primary.locator('button').count()==0
    assert page.locator('header .theme-toggle:visible').count()==0
    util.locator('[data-sc-count="favorites"]').wait_for()
    assert util.locator('a').evaluate_all("(xs)=>xs.map(x=>x.getAttribute('href'))")==['/updates.html','/favorites.html','/history.html'],path
    assert util.get_by_role('button',name='Случайное произведение').is_enabled()
    for width in (320,390,768,1440):
        page.set_viewport_size({'width':width,'height':900})
        p,u=primary.bounding_box(),util.bounding_box()
        assert p and u and u['y']>=p['y']+p['height']-1,(path,width)
        assert page.evaluate("""()=>[...document.querySelectorAll('header .sc-primary a,header .sc-utility a,header .sc-utility button')].every(e=>{const r=e.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.height>=40})"""),(path,width)
    print('PASS menu and responsive:',path,flush=True)
def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        ctx=browser.new_context(viewport={'width':1440,'height':900})
        page=ctx.new_page()
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        check(page,'/')
        assert page.locator('#recent').count()==1
        check(page,'/films/F00001.html')
        util=page.locator('header .sc-utility')
        fav=util.locator('[data-sc-count="favorites"]')
        hist=util.locator('[data-sc-count="history"]')
        assert fav.inner_text()=='0'
        assert hist.inner_text()=='1'
        page.locator('#detail [data-sc-fav="F00001"]').first.click(force=True)
        assert fav.inner_text()=='1'
        util.locator('a[href="/favorites.html"]').click(force=True)
        page.wait_for_url('**/favorites.html')
        page.locator('#sc-library-grid [data-sc-fav="F00001"]').wait_for()
        page.locator('header .sc-utility a[href="/history.html"]').click(force=True)
        page.wait_for_url('**/history.html')
        page.locator('#sc-library-grid [data-sc-fav="F00001"]').wait_for()
        page.goto(SITE+'/films/F00001.html',wait_until='domcontentloaded')
        page.locator('header .sc-utility button').click(force=True)
        page.wait_for_url(re.compile(r'/films/(?!F00001\.html)[A-Za-z0-9_-]+\.html$'))
        assert page.locator('header .sc-utility [data-sc-count="history"]').inner_text()=='2'
        print('PASS live favorites, history, counters and random work',flush=True)
        for path in ('/about.html','/services.html','/team.html','/collections.html','/faq.html','/updates.html'):
            check(page,path)
        print('JavaScript errors:',errors,flush=True)
        assert not errors,errors
        ctx.close()
        browser.close()
    print('UI07 LIVE PASS',flush=True)
if __name__=='__main__':
    main()
