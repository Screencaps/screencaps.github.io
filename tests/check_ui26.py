"""UI26: exact generated scope, independent credit reconciliation and browser regression."""
import json,re,sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui26_people as u
import ui19_audit as audit
from check_ui23 import hashes
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright,expect

def browser_check(root,people,by_work):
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
        p.locator('[data-sc-people-link]').click()
        p.wait_for_url(origin+'/people.html',wait_until='domcontentloaded')
        def loc(id):return p.locator('#sc-person-'+id)
        cards=p.locator('.sc-person-card')
        assert cards.count()==len(people)
        assert {x[0]:x[1:] for x in cards.evaluate_all("xs=>xs.map(x=>[x.dataset.personId,x.dataset.name,x.dataset.role,x.getAttribute('href')])")}=={pid:[person['name'],person['role'],'/people/'+pid+'.html'] for pid,person in people.items()}
        expect(loc('count')).to_have_text('Записей имён: '+str(len(people)))
        assert cards.filter(visible=True).count()==min(48,len(people))
        if len(people)>48:
            first=cards.filter(visible=True).first.get_attribute('data-person-id')
            loc('next').click()
            assert cards.filter(visible=True).first.get_attribute('data-person-id')!=first
            loc('prev').click()
            assert cards.filter(visible=True).first.get_attribute('data-person-id')==first
        if people:
            pid,person=max(people.items(),key=lambda x:len(x[1]['works']))
            for role in sorted({x['role'] for x in people.values()}):
                loc('role').select_option(role)
                expect(loc('count')).to_have_text('Записей имён: '+str(sum(x['role']==role for x in people.values())))
            loc('reset').click()
            letter=person['name'][0].upper()
            loc('letter').select_option(letter)
            expect(loc('count')).to_have_text('Записей имён: '+str(sum(x['name'][0].upper()==letter for x in people.values())))
            loc('reset').click()
            loc('search').fill('ZZZ_UI26_NO_MATCH')
            expect(loc('empty')).to_be_visible()
            loc('reset').click()
            loc('search').fill(person['name'])
            target=cards.locator('xpath=self::a[@data-person-id="'+pid+'"]')
            # Exact-name search could also match a longer name, but never loses the credited item.
            assert target.count()==1
            target.click()
            p.wait_for_url(origin+'/people/'+pid+'.html',wait_until='domcontentloaded')
            expect(p.locator('#sc-people h1')).to_have_text(person['name'])
            works=p.locator('.sc-person-work')
            assert set(works.evaluate_all("xs=>xs.map(x=>x.dataset.workId)"))==set(person['works'])
            assert works.count()>0
            for cat in sorted({x[0] for x in person['works'].values()}):
                loc('category').select_option(cat)
                expect(loc('count')).to_have_text('Произведений: '+str(sum(x[0]==cat for x in person['works'].values())))
            loc('reset').click()
            for y in sorted({str(r.get('Год выпуска','')) for _,r in person['works'].values()}-{''}):
                loc('year').select_option(y)
                expect(loc('count')).to_have_text('Произведений: '+str(sum(str(r.get('Год выпуска',''))==y for _,r in person['works'].values())))
            loc('reset').click()
            loc('search').fill('ZZZ_UI26_NO_MATCH')
            expect(loc('empty')).to_be_visible()
            loc('reset').click()
            for width in (320,390,768,1440):
                p.set_viewport_size({'width':width,'height':900})
                assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
            href=works.first.get_attribute('href')
            works.first.click();p.wait_for_url(origin+href,wait_until='domcontentloaded')
            back=p.locator('[data-sc-person-link="'+pid+'"]')
            expect(back).to_be_visible()
            back.click();p.wait_for_url(origin+'/people/'+pid+'.html',wait_until='domcontentloaded')
        p.goto(origin+'/people.html',wait_until='domcontentloaded')
        for width in (320,390,768,1440):
            p.set_viewport_size({'width':width,'height':900})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in url for url in requests)
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        nojs.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        p=nojs.new_page();p.goto(origin+'/people.html',wait_until='domcontentloaded')
        assert p.locator('.sc-person-card').count()==len(people)
        assert p.locator('.sc-person-card[hidden]').count()==0
        if people:
            p.goto(origin+'/people/'+pid+'.html',wait_until='domcontentloaded')
            assert p.locator('.sc-person-work').count()==len(person['works'])
        nojs.close();browser.close()
    print('UI26 BROWSER PASS: exact names and roles, search, alphabet, pagination, filmography category/year/title, reciprocal links, four widths, no-JS and no Sheets requests',flush=True)

def main():
    import check_ui25 as prior
    import check_ui19 as quality
    original=u.apply_people;completed=[]
    def verify(root,rows,poster_for,js):
        root=Path(root);before=hashes(root);home=root/'index.html';old=home.read_text(encoding='utf-8')
        prior_pages={r['ID']:(root/'films'/f'{r["ID"]}.html').read_text(encoding='utf-8') for cat,r in rows}
        people,by_work,coverage,excluded=original(root,rows,poster_for,js)
        after=hashes(root)
        added={root/'people.html',root/'assets/sc-people.css',root/'assets/sc-people.js'}|{root/'people'/f'{pid}.html' for pid in people}
        changed={root/'films'/f'{ident}.html' for ident in by_work}|{home}
        assert set(after)==set(before)|added
        assert {p for p,h in before.items() if after[p]!=h}==changed
        assert home.read_text(encoding='utf-8')==old.replace(u.HOME_ANCHOR,u.HOME_ANCHOR+u.HOME_LINK,1)
        # Reconcile each credited relation to source field, not descriptions or inferred names.
        raw={r['ID']:(cat,r) for cat,r in rows}
        expected=set()
        for ident,(cat,r) in raw.items():
            for role,fields in [('director',('Режиссёр',)),('actor',u.ACTOR_KEYS)]:
                for field in fields:
                    for name in u.names(r.get(field,''))[0]:expected.add((role,name,ident))
        actual={(p['role'],p['name'],ident) for p in people.values() for ident in p['works']}
        assert actual==expected
        assert sum(v['total'] for v in coverage.values())==len(rows)
        for pid,p in people.items():
            assert p['works']
            s=(root/'people'/f'{pid}.html').read_text(encoding='utf-8')
            assert set(re.findall(r'data-work-id="([^"]+)"',s))==set(p['works'])
            assert 'name="robots" content="noindex,follow"' in s
            assert f'rel="canonical" href="{u.SITE}/people/{pid}.html"' in s
        for ident,ids in by_work.items():
            p=root/'films'/f'{ident}.html';s=p.read_text(encoding='utf-8')
            assert s==u.work_links(prior_pages[ident],ids,people)
            assert set(re.findall(r'data-sc-person-link="([^"]+)"',s))==ids
        report=audit.audit(root);path=Path('quality-reports/ui26-audit.json');path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print('UI26 EXACT PASS:',len(people),'nonempty credit pages;',len(actual),'source relations;',len(by_work),'reciprocal work links; all other files, original links, history, statistics, orders and sitemap unchanged',flush=True)
        print('UI26 FINAL AUDIT:',json.dumps({k:v for k,v in report.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
        assert report['errors']==0
        quality.browser_check(root)
        browser_check(root,people,by_work)
        completed.append(True)
    with patch.object(u,'apply_people',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
