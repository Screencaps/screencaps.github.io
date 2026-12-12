"""Browser regression on generated synthetic catalog; no live requests."""
import mimetypes
import re
import shutil
import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote,urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import ui05_site as ui
import test_ui05 as previous
import test_ui07 as header_test

ORIGIN='http://sc-ui07.test'
def inspect(root):
    header_test.inspect(root)
    theme=ROOT/'assets/hunger-games/theme.css'
    if theme.is_file():
        dest=root/'assets/hunger-games/theme.css'
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(theme,dest)
    def route_request(route):
        u=urlsplit(route.request.url)
        if u.scheme!='http' or u.netloc!='sc-ui07.test':
            route.abort()
            return
        path=(root/(unquote(u.path).lstrip('/') or 'index.html')).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            route.fulfill(status=404,body='Not found')
            return
        mime=mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
        if mime.startswith('text/') or mime in ('application/javascript','application/json'):
            mime+='; charset=utf-8'
        route.fulfill(status=200,content_type=mime,body=path.read_bytes())
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        ctx=browser.new_context(viewport={'width':1440,'height':900})
        ctx.route('**/*',route_request)
        page=ctx.new_page()
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.goto(ORIGIN+'/films/FTEST01.html',wait_until='domcontentloaded')
        util=page.locator('header .sc-utility')
        primary=page.locator('header .sc-primary')
        fav=util.locator('[data-sc-count="favorites"]')
        hist=util.locator('[data-sc-count="history"]')
        fav.wait_for()
        assert fav.inner_text()=='0'
        assert hist.inner_text()=='1'
        assert primary.locator('[data-sc-library-nav]').count()==0
        assert primary.locator('a').count()==7
        assert page.locator('header .theme-toggle:visible').count()==0
        for width in (320,390,768,1440):
            page.set_viewport_size({'width':width,'height':900})
            pbox=primary.bounding_box()
            ubox=util.bounding_box()
            assert pbox and ubox and ubox['y']>=pbox['y']+pbox['height']-1,width
            assert page.evaluate('''()=>{const h=document.querySelector('header');return [...h.querySelectorAll('.sc-primary a,.sc-utility a,.sc-utility button')].every(e=>{const r=e.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.height>=40})}'''),width
            print('UI07 responsive header PASS',width,flush=True)
        page.locator('#detail [data-sc-fav="FTEST01"]').first.click(force=True)
        assert fav.inner_text()=='1'
        page.locator('header .sc-utility a[href="/favorites.html"]').click(force=True)
        page.wait_for_url('**/favorites.html')
        assert page.locator('#sc-library-grid [data-sc-fav="FTEST01"]').count()==1
        page.locator('header .sc-utility a[href="/history.html"]').click(force=True)
        page.wait_for_url('**/history.html')
        assert page.locator('#sc-library-grid [data-sc-fav="FTEST01"]').count()==1
        page.goto(ORIGIN+'/films/FTEST01.html',wait_until='domcontentloaded')
        assert page.locator('header .sc-utility [data-sc-count="favorites"]').inner_text()=='1'
        page.locator('header .sc-utility button').click(force=True)
        page.wait_for_url(re.compile(r'/films/(?:FTEST02|MS00058|STEST01)\.html$'))
        assert page.locator('header .sc-utility [data-sc-count="history"]').inner_text()=='2'
        print('UI07 library counters, favorites, history and random work PASS',flush=True)
        assert not errors,errors
        browser.close()

def main():
    original=ui.apply_ui05
    def wrapped(root):
        original(root)
        inspect(root)
    with patch.object(ui,'apply_ui05',side_effect=wrapped):
        previous.regression()

if __name__=='__main__':
    main()
