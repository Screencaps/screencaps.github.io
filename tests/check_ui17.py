"""UI17 read-only generation and actual browser checks, preserving UI08–UI16."""
import hashlib,json,sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui17_library as u
import check_ui16 as prior
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright

def digest(data):return hashlib.sha256(data).digest()
def main():
    original=u.apply_library
    completed=[]
    def verify(root,extension):
        root=Path(root);legacy=root/'sc-library.js'
        before={p:digest(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
        old=legacy.read_text(encoding='utf-8')
        original(root,extension)
        assert set(p for p in root.rglob('*') if p.is_file())==set(before)|{root/'assets/sc-library-v2.css',root/'library.html'}
        assert all(digest(p.read_bytes())==h for p,h in before.items() if p!=legacy)
        assert legacy.read_text(encoding='utf-8')==u.enhance_script(old,extension)
        print('UI17 EXACT PASS: original pages, collections, filters, snapshot, links and sitemap unchanged',flush=True)
        with serve(root,b'') as origin,sync_playwright() as pw:
            browser=pw.chromium.launch()
            ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True,service_workers='block')
            ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            requests=[];errors=[]
            ctx.on('request',lambda r:requests.append(r.url))
            page=ctx.new_page()
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
            page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
            refuse=page.locator('#sc-refuse')
            if refuse.is_visible():refuse.click()
            assert page.locator('header a[href="/library.html"]').count()==1
            works=page.evaluate('data')
            f=next(x for x in works if x['type']=='Фильмы')
            s=next(x for x in works if x['type']=='Сериалы')
            ids={f['id'],s['id']};missing='ZZ_UI17_NOT_IN_CATALOG'
            assert missing not in {x['id'] for x in works}
            seed={'sc_favorites_v1':[{'id':f['id'],'at':100},{'id':missing,'at':50}],'sc_history_v1':[{'id':s['id'],'at':200}]}
            page.evaluate('(seed)=>Object.entries(seed).forEach(([k,v])=>localStorage.setItem(k,JSON.stringify(v)))',seed)
            page.locator('header a[href="/library.html"]').click()
            page.wait_for_url(origin+'/library.html',wait_until='domcontentloaded')
            count=page.locator('#sc-lib-count')
            assert count.inner_text()=='Найдено: 1'
            assert page.locator('#sc-lib-missing').inner_text().endswith(': 1')
            assert page.locator('#sc-lib-grid a.movie').first.get_attribute('href')=='/films/'+f['id']+'.html'
            assert page.evaluate("(seed)=>Object.entries(seed).every(([k,v])=>localStorage.getItem(k)===JSON.stringify(v))",seed)
            def tab(k):page.locator('[data-sc-lib-tab="'+k+'"]').click()
            tab('history');assert count.inner_text()=='Найдено: 1'
            tab('watch');assert count.inner_text()=='Найдено: 0'
            tab('groups');assert count.inner_text()=='Найдено: 0'
            page.once('dialog',lambda d:d.accept('Моя подборка'))
            page.locator('#sc-lib-create').click()
            assert page.locator('#sc-lib-group').input_value()=='Моя подборка'
            tab('favorites')
            page.locator('#sc-lib-grid [data-sc-watch]').click()
            page.locator('#sc-lib-grid .sc-lib-choose select').select_option('Моя подборка')
            page.locator('#sc-lib-grid .sc-lib-choose button').first.click()
            tab('watch');assert count.inner_text()=='Найдено: 1'
            tab('groups');assert count.inner_text()=='Найдено: 1'
            page.locator('#sc-lib-search').fill('zzzzznotfound');assert count.inner_text()=='Найдено: 0'
            page.locator('#sc-lib-search').fill(f['title']);assert count.inner_text()=='Найдено: 1'
            page.locator('#sc-lib-category').select_option('Сериалы');assert count.inner_text()=='Найдено: 0'
            page.locator('#sc-lib-category').select_option('');page.locator('#sc-lib-search').fill('')
            page.locator('#sc-lib-sort').select_option('az');assert count.inner_text()=='Найдено: 1'
            for width in (320,390,768,1440):
                page.set_viewport_size({'width':width,'height':900})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                assert page.locator('#sc-lib-grid [data-sc-watch]').bounding_box()['height']>=44
            with page.expect_download() as download:
                page.locator('#sc-lib-export').click()
            exported=json.loads(Path(download.value.path()).read_text(encoding='utf-8'))
            assert exported['format']=='SCREENCAPS_LIBRARY' and exported['version']==2
            assert {r['id'] for r in exported['favorites']}=={f['id'],missing}
            assert exported['watch'][0]['id']==f['id']
            assert exported['groups'][0]['entries'][0]['id']==f['id']
            def snapshot():return page.evaluate("()=>['sc_favorites_v1','sc_history_v1','sc_library_v2'].map(k=>localStorage.getItem(k))")
            before_import=snapshot()
            bad={**exported,'watch':[{'id':'javascript:alert(1)','at':1}]}
            def upload(obj):
                page.locator('#sc-lib-import').set_input_files({'name':'test.json','mimeType':'application/json','buffer':json.dumps(obj).encode()})
            upload(bad)
            page.wait_for_function("document.getElementById('sc-lib-status').textContent.startsWith('Импорт не выполнен')")
            assert snapshot()==before_import
            # A declined merge must not write anything.
            incoming={**exported,'favorites':[{'id':s['id'],'at':300}],'watch':[{'id':s['id'],'at':400}], 'groups':[{'name':'Моя подборка','entries':[{'id':s['id'],'at':400}]},{'name':'<img src=x onerror=alert(1)>','entries':[]}]}
            page.once('dialog',lambda d:d.dismiss())
            upload(incoming)
            page.wait_for_function("document.getElementById('sc-lib-import').value===''")
            assert snapshot()==before_import
            page.once('dialog',lambda d:d.accept())
            upload(incoming)
            page.wait_for_function("document.getElementById('sc-lib-status').textContent.startsWith('Импорт завершён')")
            tab('favorites');assert count.inner_text()=='Найдено: 2'
            assert {r['id'] for r in json.loads(snapshot()[0])}==ids|{missing}
            tab('watch');assert count.inner_text()=='Найдено: 2'
            tab('groups');assert count.inner_text()=='Найдено: 2'
            assert page.locator('#sc-lib-group option').get_by_text('<img src=x onerror=alert(1)>',exact=True).count()==1
            assert page.locator('#sc-lib-group img').count()==0
            page.reload(wait_until='domcontentloaded')
            tab('watch');assert count.inner_text()=='Найдено: 2'
            page.goto(origin+'/favorites.html',wait_until='domcontentloaded');assert page.locator('#sc-library-count').inner_text()=='Найдено: 2'
            page.goto(origin+'/history.html',wait_until='domcontentloaded');assert page.locator('#sc-library-count').inner_text()=='Найдено: 1'
            page.goto(origin+'/films/'+f['id']+'.html',wait_until='domcontentloaded')
            assert page.locator('[data-sc-fav]').count()==1
            watch=page.locator('[data-sc-watch]');assert watch.count()==1 and watch.get_attribute('aria-pressed')=='true'
            watch.click();assert watch.get_attribute('aria-pressed')=='false'
            for width in (320,390,768,1440):
                page.set_viewport_size({'width':width,'height':900})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
            page.goto(origin+'/library.html',wait_until='domcontentloaded')
            tab('watch');assert count.inner_text()=='Найдено: 1'
            tab('groups');assert count.inner_text()=='Найдено: 2'
            page.once('dialog',lambda d:d.accept())
            page.locator('#sc-lib-delete').click()
            assert page.locator('#sc-lib-group').input_value()=='<img src=x onerror=alert(1)>'
            tab('favorites');assert count.inner_text()=='Найдено: 2'
            assert not errors,errors
            assert not any('docs.google.com/spreadsheets' in x for x in requests)
            print('UI17 BROWSER PASS: old keys/links, watchlist, groups, search/filter/sort, JSON merge and rejection, persistence, 4 widths, no Google Sheets requests',flush=True)
            ctx.close();browser.close()
        completed.append(True)
    with patch.object(u,'apply_library',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
