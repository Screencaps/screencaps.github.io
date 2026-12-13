"""UI16 exact generated scope and functional browser audit after UI08–UI15."""
import hashlib,re,sys,time,statistics
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit,quote
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui16_filters as u
import check_ui15 as prior
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright

def digest(data):return hashlib.sha256(data).digest()
def parts(s):return [v.strip().lower() for v in re.split(r'[,;]+',s or '') if v.strip()]

def main():
    original=u.apply_filters
    completed=[]
    def verify(root,rows,sheets,special_groups,material_ready,vk_urls):
        root=Path(root);home=root/'index.html'
        before={p:digest(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
        old=home.read_text(encoding='utf-8')
        items=u.records(rows,sheets,special_groups,material_ready,vk_urls)
        ready={i for i,r in items.items() if r['ready']}
        original(root,rows,sheets,special_groups,material_ready,vk_urls)
        assert set(p for p in root.rglob('*') if p.is_file())==set(before)|{root/'assets/sc-filters.css'}
        assert all(digest(p.read_bytes())==h for p,h in before.items() if p!=home)
        assert home.read_text(encoding='utf-8')==u.enhance(old,ready)
        print('UI16 EXACT PASS:',len(ready),'ready works;',len(items),'catalog works; unchanged snapshot and all unrelated files',flush=True)
        with serve(root,b'') as origin,sync_playwright() as pw:
            browser=pw.chromium.launch()
            ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
            ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            page=ctx.new_page();errors=[];requests=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:requests.append(r.url))
            page.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
            page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
            refuse=page.locator('#sc-refuse')
            if refuse.is_visible():refuse.click()
            assert page.evaluate('Array.from(scReadyIds).sort()')==sorted(ready)
            data=page.evaluate('data')
            count=page.locator('#count')
            assert count.inner_text()==f'Найдено: {len(data)}'
            assert page.locator('#sc-filter-panel').get_attribute('open') is not None
            assert page.locator('#genres').is_hidden()
            page.locator('#sc-ready-only').check()
            assert count.inner_text()==f'Найдено: {len(ready)}'
            assert all(h.rsplit('/',1)[-1].removesuffix('.html') in ready for h in page.locator('#cards .movie').evaluate_all("xs=>xs.map(x=>x.getAttribute('href'))"))
            page.locator('[data-filter="ready"]').click()
            assert not page.locator('#sc-ready-only').is_checked()
            assert count.inner_text()==f'Найдено: {len(data)}'
            opts=page.locator('#genres option').evaluate_all('xs=>xs.map(x=>x.value)')
            bylower={x.lower():x for x in opts}
            f=next(f for f in data if f['id'] in ready and len(set(parts(f['genres'])))>=2 and all(g in bylower for g in parts(f['genres'])[:2]) and f['year'] and parts(f['country']) and re.match(r'[А-ЯЁ]',f['title'].upper()))
            gs=[bylower[g] for g in list(dict.fromkeys(parts(f['genres'])))[:2]]
            assert len(gs)==2
            page.locator('#sc-genre-menu summary').click()
            for g in gs:page.locator('#sc-genre-options input').nth(opts.index(g)).check()
            assert page.locator('#genres').evaluate('e=>Array.from(e.selectedOptions,o=>o.value)')==[g for g in opts if g in gs]
            filtered=[x for x in data if all(g.lower() in parts(x['genres']) for g in gs)]
            assert count.inner_text()==f'Найдено: {len(filtered)}'
            page.locator('#sc-ready-only').check()
            filtered=[x for x in filtered if x['id'] in ready]
            assert count.inner_text()==f'Найдено: {len(filtered)}'
            page.locator('#categories button').get_by_text(f['type'],exact=True).click()
            filtered=[x for x in filtered if x['type']==f['type']]
            country_opts=page.locator('#country option').evaluate_all('xs=>xs.map(x=>x.value)')
            country=next(x for x in country_opts if x.lower()==parts(f['country'])[0])
            page.locator('#country').select_option(country)
            filtered=[x for x in filtered if country.lower() in parts(x['country'])]
            year=str(f['year'])
            page.locator('#from').select_option(year)
            page.locator('#to').select_option(year)
            filtered=[x for x in filtered if str(x['year'])==year]
            letter=f['title'][0].upper()
            page.locator('#ru button').get_by_text(letter,exact=True).click()
            filtered=[x for x in filtered if re.sub(r'^[^\w]+','',x['title'].strip()).upper().startswith(letter)]
            assert count.inner_text()==f'Найдено: {len(filtered)}'
            page.locator('#search').fill(f['title'])
            filtered=[x for x in filtered if f['title'].lower() in (x['title']+' '+x['original']).lower()]
            assert count.inner_text()==f'Найдено: {len(filtered)}' and filtered
            page.locator('#sort').select_option('new')
            state=page.evaluate('catalogState()')
            assert state['readyOnly'] and state['letter']==letter and state['category']==f['type']
            assert page.locator('#sc-active-filters button').count()>=8
            page.locator('#sc-genre-menu summary').click()
            page.locator('#sc-filter-panel summary').first.click()
            target=page.locator('#cards .movie').first
            href=target.get_attribute('href')
            target.click()
            page.wait_for_url(origin+href+'?scBack=*',timeout=60000)
            back=page.locator('[data-sc-back]')
            assert 'scReturn=' in back.get_attribute('href')
            # The detail document has no catalogue globals. Wait for navigation
            # before evaluating them, then guard against an incompletely parsed home.
            token=urlsplit(page.url).query.split('scBack=',1)[1]
            saved=page.evaluate("token=>JSON.parse(sessionStorage.getItem('scCatalogV1:'+token)||'null')",token)
            assert saved and saved['readyOnly'] and saved['filterOpen'] is False
            with page.expect_navigation(wait_until='domcontentloaded',timeout=60000) as navigation:
                back.click()
            assert navigation.value is not None and navigation.value.status==200
            assert urlsplit(page.url).path=='/'
            page.wait_for_function("typeof scSnapshotActive!=='undefined' && typeof loading!=='undefined' && typeof restoring!=='undefined' && scSnapshotActive && !loading && !restoring",timeout=120000)
            returned=page.evaluate('catalogState()')
            assert returned['filterOpen']==saved['filterOpen']
            assert abs(returned['scroll']-saved['scroll'])<=2,(returned['scroll'],saved['scroll'])
            print('UI16 RETURN PASS: saved token, home navigation, restored scroll and panel state',flush=True)
            for k in ('category','letter','page','search','from','to','country','genres','sort','readyOnly'):
                assert state[k]==returned[k],k
            assert returned['filterOpen'] is False
            assert page.locator('#cards .movie').first.get_attribute('href')==href
            assert count.inner_text()==f'Найдено: {len(filtered)}'
            page.locator('[data-filter="genre:'+gs[0]+'"]').click()
            assert not page.locator('#sc-genre-options input').nth(opts.index(gs[0])).is_checked()
            assert page.locator('#genres').evaluate('e=>Array.from(e.selectedOptions,o=>o.value)')==[gs[1]]
            page.locator('#reset').click()
            assert count.inner_text()==f'Найдено: {len(data)}'
            assert page.locator('#sc-active-filters button').count()==0
            assert not page.locator('#sc-ready-only').is_checked()
            assert page.locator('#ru button.active').inner_text()=='Все'
            for width in (320,390,768,1440):
                page.set_viewport_size({'width':width,'height':900})
                page.locator('#sc-filter-panel').evaluate('e=>e.open=true')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                page.locator('#sc-genre-menu').evaluate('e=>e.open=true')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                assert page.locator('#sc-genre-options label').first.bounding_box()['height']>=44
                page.locator('#sc-genre-menu').evaluate('e=>e.open=false')
            times=[]
            for _ in range(3):
                start=time.monotonic();page.locator('#search').fill(f['title'][:3]);assert count.inner_text().startswith('Найдено: ');times.append(round((time.monotonic()-start)*1000))
                page.locator('#search').fill('')
            assert not any('docs.google.com/spreadsheets' in x for x in requests)
            assert not errors,errors
            print('UI16 BROWSER PASS: multiple genres, ready counts, combined filters, alphabet, return state, remove/reset, 4 widths; search median',statistics.median(times),'ms; no Google Sheets requests',flush=True)
            ctx.close()
            mobile=browser.new_context(viewport={'width':320,'height':800},service_workers='block')
            mobile.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            p=mobile.new_page()
            p.goto(origin+'/?category='+quote(f['type'])+'&genre='+quote(gs[0])+'#search',wait_until='domcontentloaded',timeout=120000)
            p.wait_for_function('scSnapshotActive && !loading',timeout=120000)
            assert p.evaluate('catalogState().category')==f['type']
            assert p.evaluate('catalogState().genres')==[gs[0]]
            assert p.locator('#sc-filter-panel').get_attribute('open') is None
            assert p.locator('#sc-active-filters button').count()>=2
            assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
            browser.close()
        completed.append(True)
    with patch.object(u,'apply_filters',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
