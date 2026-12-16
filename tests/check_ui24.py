"""UI24 full regression, exact generated scope and independent data reconciliation."""
import json,re,sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui24_statistics as u
import ui19_audit as audit
from ui14_updates import new_signatures
from check_ui23 import hashes
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright,expect
def browser_check(root,data):
    with serve(root,b'') as origin,sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        errors=[];requests=[]
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        ctx.on('request',lambda r:requests.append(r.url))
        p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
        refuse=p.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        p.locator('[data-sc-stat-link]').click()
        p.wait_for_url(origin+'/statistics.html',wait_until='domcontentloaded')
        expect(p.locator('#sc-statistics h1')).to_have_text('SCREENCAPS в цифрах')
        def values(key):
            return p.locator('[data-stat-chart="'+key+'"] .sc-stat-row').evaluate_all("rs=>rs.map(r=>[r.querySelector('span').textContent,Number(r.querySelector('strong').textContent.replace(/\\s/g,''))])")
        for cat in ('',*u.TYPES):
            p.locator('#sc-stat-category').select_option(cat)
            v=data['views'][cat]
            for key in ('works','pages','readyPages','albums','events','specials'):
                assert int(re.sub(r'\s','',p.locator('[data-stat-kpi="'+key+'"]').inner_text()))==v[key],(cat,key)
            for key in ('categories','genres','countries','years','fill'):
                assert values(key)==v[key],(cat,key)
            for period in ('day','week','month'):
                p.locator('#sc-stat-period').select_option(period)
                for kind in ('all','work','episode'):
                    p.locator('#sc-stat-kind').select_option(kind)
                    assert values('updates')==v['history'][period+'-'+kind],(cat,period,kind)
            assert p.locator('#sc-stat-series tr').count()==len(v['series'])
            assert p.locator('#sc-stat-ready').inner_text().replace('\xa0','').replace(' ','')==str(v['readySlots'])
            assert p.locator('#sc-stat-total').inner_text().replace('\xa0','').replace(' ','')==str(v['episodeSlots'])
        p.locator('#sc-stat-reset').click()
        assert p.locator('#sc-stat-category').input_value()=='' and p.locator('#sc-stat-period').input_value()=='day'
        p.locator('#sc-stat-series-search').fill('ZZZ_UI24_NO_MATCH')
        expect(p.locator('#sc-stat-series tr')).to_have_count(0)
        expect(p.locator('#sc-stat-series-empty')).to_be_visible()
        p.locator('#sc-stat-reset').click()
        if data['views']['']['series']:
            first=data['views']['']['series'][0]
            p.locator('#sc-stat-series-search').fill(first[2])
            assert p.locator('#sc-stat-series a[href="/films/'+first[0]+'.html"]').is_visible()
            p.locator('#sc-stat-reset').click()
        for width in (320,390,768,1440):
            p.set_viewport_size({'width':width,'height':900})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in x for x in requests)
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        p=nojs.new_page();p.goto(origin+'/statistics.html',wait_until='domcontentloaded')
        assert p.locator('#sc-stat-series tr').count()==len(data['views']['']['series'])
        assert p.locator('[data-stat-chart="categories"] .sc-stat-row').count()==5
        for width in (320,390,768,1440):
            p.set_viewport_size({'width':width,'height':900})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,p.evaluate("""()=>[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,12).map(e=>[e.tagName,e.id,String(e.className),Math.round(e.getBoundingClientRect().right)])"""))
        # Stress long titles and large numbers in a disposable browser DOM only.
        p.set_viewport_size({'width':320,'height':900})
        p.locator('#sc-stat-series tr').first.evaluate("r=>{r.cells[0].querySelector('a').textContent='ОченьДлинноеНазвание'.repeat(20);r.cells[1].textContent='123456789012345 / 123456789012345'}")
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        nojs.close();browser.close()
    print('UI24 BROWSER PASS: six category views, all dimensions, 54 timeline combinations, search/reset, four widths, no-JS tables and no Google Sheets requests',flush=True)
def main():
    import check_ui23 as prior
    import check_ui19 as quality
    original=u.apply_statistics;completed=[]
    def verify(root,rows,episodes,episode_pages,aliases,special_groups,updates,vk_urls,material_ready,js):
        root=Path(root);before=hashes(root);home=root/'index.html';old=home.read_text(encoding='utf-8')
        data=original(root,rows,episodes,episode_pages,aliases,special_groups,updates,vk_urls,material_ready,js)
        after=hashes(root)
        assert set(after)==set(before)|{root/'statistics.html',root/'assets/sc-statistics.css',root/'assets/sc-statistics.js'}
        assert all(after[p]==h for p,h in before.items() if p!=home)
        assert home.read_text(encoding='utf-8')==old.replace(u.HOME_ANCHOR,u.HOME_ANCHOR+u.HOME_LINK,1)
        v=data['views'][''];history=new_signatures((root/'updates.html').read_text(encoding='utf-8'))
        assert v['events']==sum(history.values())==len(updates)
        assert v['pages']==len(set(episode_pages.values()))
        assert v['works']==len(rows)
        assert v['specials']==sum(len(items) for groups in special_groups.values() for items in groups.values())
        assert dict(v['categories'])==dict(Counter(cat for cat,r in rows)) or all(dict(v['categories'])[cat]==sum(c==cat for c,r in rows) for cat in u.TYPES)
        assert sum(x[3] for x in v['series'])==v['episodeSlots']
        assert sum(x[4] for x in v['series'])==v['readySlots']
        for id,cat,title,total,ready in v['series']:
            assert total>=ready>=0
            page=(root/'films'/f'{id}.html').read_text(encoding='utf-8')
            assert f'Добавлено {ready} из {total} серий' in page,(id,total,ready)
        for cat in ('',*u.TYPES):
            x=data['views'][cat]
            assert sum(n for _,n in x['years'])==x['works']
            assert sum(n for _,n in x['fill'])==x['serials']
            for period in ('day','week','month'):
                assert sum(n for _,n in x['history'][period+'-all'])==x['events']
        # The snapshot's baseline album count excludes some specials and counts only album-bearing episodes.
        idx=re.search(r'const scFastPath="(/assets/catalog-index-[a-f0-9]+\.json)"',old)[1]
        manifest=json.loads((root/idx[1:]).read_text(encoding='utf-8'))
        assert len(manifest['works'])==v['works']
        assert len(data['collections'])==10
        report=audit.audit(root);path=Path('quality-reports/ui24-audit.json');path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print('UI24 EXACT PASS: only home link and three new files, existing catalogue, episodes, collections, history, subscriptions and sitemap identical',flush=True)
        print('UI24 FINAL AUDIT:',json.dumps({k:v for k,v in report.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
        assert report['errors']==0
        quality.browser_check(root)
        browser_check(root,data)
        completed.append(True)
    with patch.object(u,'apply_statistics',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
