"""UI25: regression, exact generated scope and browser-only request preparation."""
import hashlib,json,sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui25_orders as u
import ui19_audit as audit
from check_ui23 import hashes
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright,expect

def browser_check(root,data):
    with serve(root,b'') as origin,sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        ctx.grant_permissions(['clipboard-read','clipboard-write'],origin=origin)
        errors=[];requests=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append((r.method,r.url)))
        p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
        refuse=p.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        p.locator('[data-sc-order-link]').click()
        p.wait_for_url(origin+'/orders.html',wait_until='domcontentloaded')
        def loc(id):return p.locator('#sc-order-'+id)
        expect(loc('form')).to_be_visible()
        expect(loc('copy')).to_be_disabled()
        assert loc('vk').get_attribute('href')==u.DEST
        assert loc('vk').get_attribute('target')=='_blank'
        assert loc('vk').get_attribute('rel')=='noopener noreferrer'
        # Every category, with an actual catalogue item, not a fabricated work.
        for cat in u.TYPES:
            loc('category').select_option(cat)
            works=[w for w in data['works'] if w['category']==cat]
            if not works:continue
            w=next((w for w in works if w['episodes']),works[0])
            loc('search').fill(w['title'])
            loc('year').fill(w['year'])
            result=loc('results').locator('[data-work-id="'+w['id']+'"]')
            expect(result).to_be_visible();result.click()
            assert loc('selected').locator('a').get_attribute('href')=='/films/'+w['id']+'.html'
            if cat in u.SERIAL:
                expect(loc('episode-panel')).to_be_visible()
                if w['episodes']:
                    season=w['episodes'][0][0];loc('season').select_option(str(season))
                    wanted=[e for e in w['episodes'] if e[0]==season]
                    rows=loc('episodes').locator('input[type=checkbox]')
                    assert rows.count()==len(wanted)
                    assert rows.evaluate_all("xs=>xs.map(x=>[x.dataset.episode,x.dataset.ready])")==[[f'{e[0]}:{e[1]}',str(e[2]).lower()] for e in wanted]
                    loc('missing').click()
                    assert rows.evaluate_all("xs=>xs.filter(x=>x.checked).map(x=>x.dataset.episode)")==[f'{e[0]}:{e[1]}' for e in wanted if not e[2]]
                    loc('all').click()
                    assert rows.evaluate_all("xs=>xs.filter(x=>x.checked).length")==len(wanted)
                    expect(loc('copy')).to_be_enabled()
                    assert 'Сезон '+str(season)+':' in loc('preview').input_value()
                    if any(e[2] for e in wanted):assert 'уже доступна' in loc('warning').inner_text()
                    loc('clear').click();expect(loc('copy')).to_be_disabled()
                loc('extra').fill('Сезон 99, серия 1')
                expect(loc('copy')).to_be_enabled()
                assert 'указано вручную' in loc('preview').input_value()
                assert 'не проверены' in loc('warning').inner_text()
            else:
                expect(loc('episode-panel')).to_be_hidden()
                expect(loc('copy')).to_be_enabled()
                assert ('материалы уже есть' in loc('preview').input_value())==bool(w['ready'])
            assert 'Карточка: https://screencaps.github.io/films/'+w['id']+'.html' in loc('preview').input_value()
        loc('category').select_option('Сериалы')
        loc('search').fill('ZZZ_UI25_TEST')
        loc('year').fill('2020')
        expect(loc('copy')).to_be_disabled()
        loc('manual').check();expect(loc('copy')).to_be_disabled()
        loc('extra').fill('Сезон 1, серии 1–5')
        loc('note').fill('<тест>')
        loc('service').select_option('archive')
        expect(loc('copy')).to_be_enabled()
        assert 'Архив' in loc('terms').inner_text()
        assert 'ZZZ_UI25_TEST (2020)' in loc('preview').input_value()
        assert '<тест>' in loc('preview').input_value()
        assert loc('preview').get_attribute('readonly') is not None
        expected=loc('preview').input_value()
        loc('copy').click()
        expect(loc('copy-status')).to_contain_text('скопирован')
        assert p.evaluate('navigator.clipboard.readText()')==expected
        for width in (320,390,768,1440):
            p.set_viewport_size({'width':width,'height':900})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        p.goto(origin+'/services.html',wait_until='domcontentloaded')
        assert p.locator('[data-sc-order-link][href="/orders.html"]').count()==1
        assert p.locator('.service-card a.sc-price-pick').count()==len(data['terms'])
        # Real canonical links open the existing form with identity and episode(s), without a second order button.
        film=next(w for w in data['works'] if w['category'] not in u.SERIAL)
        p.goto(origin+'/films/'+film['id']+'.html',wait_until='domcontentloaded')
        assert p.locator('#orderFilm').count()==1
        p.locator('#orderFilm').click()
        expect(loc('form')).to_be_visible()
        assert loc('selected').locator('a').get_attribute('href')=='/films/'+film['id']+'.html'
        expect(loc('copy')).to_be_enabled()
        series=[w for w in data['works'] if w['episodes']]
        for availability in (False,True):
            example=next(((w,e) for w in series for e in w['episodes'] if e[2]==availability),None)
            if not example:continue
            w,e=example
            p.goto(origin+e[3],wait_until='domcontentloaded')
            assert p.locator('#orderFilm').count()==1
            p.locator('#orderFilm').click()
            expect(loc('form')).to_be_visible()
            assert loc('category').input_value()==w['category']
            assert loc('selected').locator('a').get_attribute('href')=='/films/'+w['id']+'.html'
            assert loc('season').input_value()==str(e[0])
            assert loc('episodes').locator('input:checked').evaluate_all("xs=>xs.map(x=>x.dataset.episode)")==[f'{x[0]}:{x[1]}' for x in w['episodes'] if x[3]==e[3]]
            expect(loc('copy')).to_be_enabled()
        # Explicit package estimates, not an automatic switch to the cheapest package.
        p.goto(origin+'/orders.html',wait_until='domcontentloaded')
        loc('category').select_option('Сериалы')
        loc('search').fill('ZZZ_UI25_PRICE_TEST')
        loc('manual').check()
        loc('extra').fill('Сезон 1, серии 1–11')
        loc('manual-count').fill('11')
        loc('duration').fill('45')
        package=next(t for t in data['terms'] if t['group']=='Сериалы' and t['calc']['kind']=='season' and t['calc']['limit']==10)
        loc('tariff').select_option(package['key'])
        assert '700 ₽' in loc('estimate').inner_text()
        assert 'Предварительная стоимость: 700 ₽' in loc('preview').input_value()
        package=next(t for t in data['terms'] if t['group']=='Сериалы' and t['calc']['kind']=='season' and t['calc']['limit']==24)
        loc('tariff').select_option(package['key'])
        loc('extra').fill('Сезон 1, серии 1–25')
        loc('manual-count').fill('25')
        assert '1 790 ₽' in loc('estimate').inner_text().replace('\u00a0',' ').replace('\u202f',' ')
        for width in (320,390,768,1440):
            p.set_viewport_size({'width':width,'height':900})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        assert not errors,errors
        assert not any(method not in ('GET','HEAD') or 'docs.google.com/spreadsheets' in url or urlsplit(url).hostname in ('vk.me','vk.ru','vk.com') for method,url in requests),requests[-30:]
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        nojs.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        p=nojs.new_page();p.goto(origin+'/orders.html',wait_until='domcontentloaded')
        assert p.locator('noscript a[href="'+u.DEST+'"]').is_visible()
        nojs.close();browser.close()
    print('UI25 BROWSER PASS: five categories, actual catalogue selection, known/missing episodes, manual request, source tariffs, clipboard, explicit VK destination, four widths, no automatic submission or Sheets requests',flush=True)

def main():
    import check_ui24 as prior
    import check_ui19 as quality
    original=u.apply_orders;completed=[]
    def verify(root,rows,episodes,episode_pages,aliases,special_groups,vk_urls,material_ready,js):
        root=Path(root);before=hashes(root)
        home=root/'index.html';services=root/'services.html'
        old_h=home.read_text(encoding='utf-8');old_s=services.read_text(encoding='utf-8')
        expected_data=u.build_data(rows,episodes,episode_pages,aliases,special_groups,vk_urls,material_ready,u.terms(old_s))
        targets=u.catalog_order_targets(expected_data)
        untouched={}
        for rel in targets:
            path=root/rel
            raw=path.read_text(encoding='utf-8')
            assert len(u.ORDER_ANCHOR.findall(raw))==1
            untouched[path]=hashlib.sha256(u.ORDER_ANCHOR.sub('',raw).encode()).digest()
        data=original(root,rows,episodes,episode_pages,aliases,special_groups,vk_urls,material_ready,js)
        after=hashes(root)
        assert set(after)==set(before)|{root/'orders.html',root/'assets/sc-orders.css',root/'assets/sc-orders.js'}
        assert all(after[p]==h for p,h in before.items() if p not in (home,services) and p not in untouched)
        for rel,(ident,episode,missing) in targets.items():
            path=root/rel
            raw=path.read_text(encoding='utf-8')
            assert hashlib.sha256(u.ORDER_ANCHOR.sub('',raw).encode()).digest()==untouched[path]
            anchor=u.ORDER_ANCHOR.findall(raw)
            assert len(anchor)==1
            assert 'href="/orders.html?work='+ident+('&amp;episode='+episode if episode else '')+'"' in anchor[0]
            assert ('недостающие' in anchor[0])==missing
        assert home.read_text(encoding='utf-8')==old_h.replace(u.HOME_ANCHOR,u.HOME_ANCHOR+u.HOME_LINK,1)
        new_s=services.read_text(encoding='utf-8')
        assert new_s==u.enhance_services(old_s,u.terms(old_s))
        old_parser=u.ServiceCards();old_parser.feed(old_s);new_parser=u.ServiceCards();new_parser.feed(new_s)
        assert old_parser.cards==new_parser.cards
        assert new_s.count('class="sc-price-pick"')==len(u.terms(old_s))
        works={w['id']:w for w in data['works']}
        assert len(works)==len(rows)
        assert [{k:v for k,v in c.items() if k not in ('key','calc','conditions')} for c in data['terms']]==u.terms(old_s)
        assert len({c['key'] for c in data['terms']})==len(data['terms'])
        assert all(c['calc'] and c['key'] for c in data['terms'])
        assert data['destination']==u.DEST
        assert sum(len(w['episodes']) for w in works.values())==len(episode_pages)
        for cat,r in rows:
            w=works[r['ID']]
            assert w['category']==cat and w['title']==r['Русское название']
            assert (root/'films'/f'{w["id"]}.html').is_file()
            if cat in u.SERIAL:
                total=len(w['episodes']);ready=sum(e[2] for e in w['episodes'])
                assert f'Добавлено {ready} из {total} серий' in (root/'films'/f'{w["id"]}.html').read_text(encoding='utf-8')
        for w in works.values():
            for season,num,ready,href in w['episodes']:
                assert (root/href.lstrip('/')).is_file()
        report=audit.audit(root);path=Path('quality-reports/ui25-audit.json');path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print('UI25 EXACT PASS: home and services, exactly one order action per canonical card and three new files; all other card bytes, bindings, history, statistics, collections and sitemap unchanged',flush=True)
        print('UI25 FINAL AUDIT:',json.dumps({k:v for k,v in report.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
        assert report['errors']==0
        quality.browser_check(root)
        browser_check(root,data)
        completed.append(True)
    with patch.object(u,'apply_orders',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
