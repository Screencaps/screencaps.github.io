"""Read-only public verification of UI26 and precise recent shelf."""
import sys,time
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import generate_catalog as gen
import ui26_people as u
from home_timestamps import FIELD
from playwright.sync_api import sync_playwright,expect
SITE='https://screencaps.github.io'
def url(path):
    return SITE+path+('?audit='+str(time.time_ns()))
def snapshot():
    rows=[(cat,r) for cat in list(gen.SHEETS)[:5] for r in gen.read_sheet(cat) if gen.published(r)]
    recent=sorted([(r[FIELD],'/films/'+r['ID']+'.html',r['Русское название']) for _,r in rows if r.get(FIELD)],reverse=True)[:8]
    people,by_work,coverage,excluded=u.index(rows)
    return rows,recent,people,by_work
def widths(p):
    for w in (320,390,768,1440):
        p.set_viewport_size({'width':w,'height':900})
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),w
def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(service_workers='block',viewport={'width':1440,'height':900})
        ctx.route(lambda x:urlsplit(x).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        p=ctx.new_page();errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        for attempt in range(30):
            errors.clear()
            p.goto(url('/'),wait_until='domcontentloaded',timeout=120000)
            if p.locator('[data-sc-people-link]').count()!=1:
                print('UI26 public deployment not visible yet',attempt+1,flush=True)
                p.wait_for_timeout(20000);continue
            rows,recent,people,by_work=snapshot()
            shelf=p.locator('#sc-home-work')
            got=shelf.locator('a.sc-home-card').evaluate_all("xs=>xs.map(a=>[a.getAttribute('href'),a.querySelector('span').textContent])")
            if shelf.count()!=1 or got!=[[href,title] for _,href,title in recent] or len(got)!=8:
                print('Public shelf not matched yet',attempt+1,flush=True)
                p.wait_for_timeout(20000);continue
            refuse=p.locator('#sc-refuse')
            if refuse.is_visible():refuse.click()
            widths(p)
            p.locator('[data-sc-people-link]').click()
            p.wait_for_url('**/people.html',wait_until='domcontentloaded')
            cards=p.locator('.sc-person-card')
            actual={tuple(x) for x in cards.evaluate_all("xs=>xs.map(x=>[x.dataset.personId,x.dataset.name,x.dataset.role,x.getAttribute('href')])")}
            want={(pid,d['name'],d['role'],'/people/'+pid+'.html') for pid,d in people.items()}
            if actual!=want or cards.count()!=len(people):
                print('Public index not matched yet',attempt+1,len(actual),len(want),flush=True)
                p.wait_for_timeout(20000);continue
            assert people
            expect(p.locator('#sc-person-count')).to_have_text('Записей имён: '+str(len(people)))
            assert cards.filter(visible=True).count()==min(48,len(people))
            if len(people)>48:
                first=cards.filter(visible=True).first.get_attribute('data-person-id')
                p.locator('#sc-person-next').click()
                assert cards.filter(visible=True).first.get_attribute('data-person-id')!=first
                p.locator('#sc-person-prev').click()
            pid,d=max(people.items(),key=lambda x:len(x[1]['works']))
            p.locator('#sc-person-search').fill('ZZZ_UI26_NO_MATCH')
            expect(p.locator('#sc-person-empty')).to_be_visible()
            p.locator('#sc-person-reset').click()
            p.locator('#sc-person-letter').select_option(d['name'][0].upper())
            expect(p.locator('#sc-person-count')).to_have_text('Записей имён: '+str(sum(x['name'][0].upper()==d['name'][0].upper() for x in people.values())))
            p.locator('#sc-person-reset').click()
            widths(p)
            p.locator('#sc-person-search').fill(d['name'])
            p.locator('[data-person-id="'+pid+'"]').click()
            p.wait_for_url('**/people/'+pid+'.html',wait_until='domcontentloaded')
            expect(p.locator('#sc-people h1')).to_have_text(d['name'])
            works=p.locator('.sc-person-work')
            assert set(works.evaluate_all('xs=>xs.map(x=>x.dataset.workId)'))==set(d['works'])
            for cat in sorted({c for c,r in d['works'].values()}):
                p.locator('#sc-person-category').select_option(cat)
                expect(p.locator('#sc-person-count')).to_have_text('Произведений: '+str(sum(c==cat for c,r in d['works'].values())))
            p.locator('#sc-person-reset').click()
            for year in sorted({str(r.get('Год выпуска','')) for c,r in d['works'].values()}-{''}):
                p.locator('#sc-person-year').select_option(year)
                expect(p.locator('#sc-person-count')).to_have_text('Произведений: '+str(sum(str(r.get('Год выпуска',''))==year for c,r in d['works'].values())))
            p.locator('#sc-person-reset').click()
            widths(p)
            href=works.first.get_attribute('href')
            works.first.click();p.wait_for_url('**'+href,wait_until='domcontentloaded')
            p.locator('[data-sc-person-link="'+pid+'"]').click()
            p.wait_for_url('**/people/'+pid+'.html',wait_until='domcontentloaded')
            for _,href,_ in recent:
                assert ctx.request.get(SITE+href,timeout=30000).status==200
            assert not errors,errors
            nojs=browser.new_context(java_script_enabled=False)
            nojs.route(lambda x:urlsplit(x).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
            q=nojs.new_page();q.goto(url('/people.html'),wait_until='domcontentloaded')
            assert q.locator('.sc-person-card:not([hidden])').count()==len(people)
            q.goto(url('/people/'+pid+'.html'),wait_until='domcontentloaded')
            assert q.locator('.sc-person-work').count()==len(d['works'])
            print('LIVE UI26 PASS:',len(rows),'works;',len(people),'credit pages;',len(by_work),'linked works;',sum(len(x['works']) for x in people.values()),'credits; representative filmography',d['name'],len(d['works']),flush=True)
            print('LIVE HOME EXACT TIMESTAMP PASS:',recent,flush=True)
            print('LIVE BROWSER PASS: navigation, filters, pagination, four widths, reciprocal links, no-JS and eight HTTP links',flush=True)
            nojs.close();ctx.close();browser.close();return
        raise AssertionError('Live directory or shelf does not match published data')
if __name__=='__main__':main()
