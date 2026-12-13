"""UI21: exact output scope and independent calendar counters, full UI01–UI20 regression."""
import calendar,hashlib,json,sys
from collections import Counter
from datetime import date,datetime,timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui21_calendar as u
import ui14_updates as feed
import ui19_audit as audit
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright,expect

def hashes(root):
    return {p:hashlib.sha256(p.read_bytes()).digest() for p in root.rglob('*') if p.is_file()}
def browser_check(root,signatures):
    expected=Counter((datetime.strptime(d,'%d.%m.%Y').date(),k,c,h,l) for d,k,c,h,l in signatures.elements())
    dates=sorted({x[0] for x in expected})
    assert dates
    with serve(root,b'') as origin,sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        errors=[];requests=[]
        ctx.on('request',lambda r:requests.append(r.url))
        page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(origin+'/updates.html',wait_until='domcontentloaded',timeout=120000)
        panel=page.locator('#sc-calendar');expect(panel).to_be_visible()
        refuse=page.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        count=page.locator('#updateCount');visible=page.locator('#sc-update-feed .sc-update-group:visible')
        def selected():
            return date.fromisoformat(page.locator('#sc-cal-grid [data-selected=true]').get_attribute('data-cal-date'))
        def verify(mode,kind='',cat=''):
            day=selected()
            start=end=None
            if mode=='day':start=end=day
            elif mode=='week':start=day-timedelta(days=day.weekday());end=start+timedelta(days=6)
            elif mode=='month':start=day.replace(day=1);end=day.replace(day=calendar.monthrange(day.year,day.month)[1])
            filtered={x:n for x,n in expected.items() if (not kind or x[1]==kind) and (not cat or x[2]==cat)}
            wanted=sum(n for x,n in filtered.items() if start is None or start<=x[0]<=end)
            shown=page.locator('#sc-update-feed .sc-update-group').evaluate_all("""(xs,args)=>xs.filter(r=>{const d=r.closest('.update-day').dataset.date.split('.').reverse().join('-');return (!args[0]||r.dataset.kind===args[0])&&(!args[1]||r.dataset.category===args[1])&&(!args[2]||d>=args[2]&&d<=args[3])}).length""",[kind,cat,start.isoformat() if start else None,end.isoformat() if end else None])
            assert count.inner_text()==f'Обновлений: {wanted} · Групп: {shown}',(mode,kind,cat,wanted,count.inner_text())
            assert visible.count()==min(40,shown)
            assert page.locator('#updateEmpty').is_visible()==(shown==0)
            assert page.locator(f'[data-cal-mode="{mode}"]').get_attribute('aria-pressed')=='true'
            totals=Counter();kinds=Counter()
            for x,n in filtered.items():totals[x[0]]+=n;kinds[(x[0],x[1])]+=n
            cells=page.locator('#sc-cal-grid button').evaluate_all("xs=>xs.map(b=>[b.dataset.calDate,b.dataset.count,b.dataset.work,b.dataset.episode,b.getAttribute('aria-pressed')])")
            assert len(cells)==calendar.monthrange(day.year,day.month)[1]
            for iso,n,w,e,pressed in cells:
                d=date.fromisoformat(iso)
                assert (int(n),int(w),int(e))==(totals[d],kinds[d,'work'],kinds[d,'episode']),(iso,n,w,e)
                assert (pressed=='true')==(start is not None and start<=d<=end)
            for d,k,c,n in visible.evaluate_all("xs=>xs.map(r=>[r.closest('.update-day').dataset.date,r.dataset.kind,r.dataset.category,r.dataset.count])"):
                d=datetime.strptime(d,'%d.%m.%Y').date()
                assert (start is None or start<=d<=end) and (not kind or k==kind) and (not cat or c==cat) and int(n)>0
        assert selected()==dates[-1]
        verify('all')
        assert page.locator('#sc-cal-next').is_disabled()
        # Clicking a day from all-history switches to day view, without a duplicate feed.
        page.locator(f'[data-cal-date="{dates[-1].isoformat()}"]').click()
        verify('day')
        for mode in ('week','month','all','day'):
            page.locator(f'[data-cal-mode="{mode}"]').click()
            verify(mode)
        # All 18 category/type combinations within a chosen month.
        page.locator('[data-cal-mode="month"]').click()
        for kind in ('','work','episode'):
            page.locator('#updateKind').select_option(kind)
            for cat in ('','Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы'):
                page.locator('#updateCategory').select_option(cat)
                verify('month',kind,cat)
        page.locator('#updateKind').select_option('')
        page.locator('#updateCategory').select_option('')
        if not page.locator('#sc-cal-prev').is_disabled():
            month=selected().month
            page.locator('#sc-cal-prev').click();assert selected().month!=month
            verify('month')
            page.locator('#sc-cal-next').click();assert selected().month==month
            verify('month')
        # A date with no entries remains selectable and reports an empty feed.
        empty=page.locator('#sc-cal-grid [data-count="0"]').first
        if empty.count():
            page.locator('[data-cal-mode="day"]').click()
            empty.click();verify('day')
            expect(page.locator('#updateEmpty')).to_be_visible()
        page.locator('[data-cal-mode="all"]').click();verify('all')
        first=visible.first.locator('[data-sc-update-entry]').first.get_attribute('href')
        if not page.locator('#sc-update-next').is_disabled():
            page.locator('#sc-update-next').click();assert page.locator('#sc-update-page').inner_text().startswith('Страница 2 из ')
            page.locator('#sc-update-prev').click()
            assert visible.first.locator('[data-sc-update-entry]').first.get_attribute('href')==first
        for width in (320,390,768,1440):
            page.set_viewport_size({'width':width,'height':900})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
            assert panel.bounding_box()['width']<=width
            assert page.locator('#sc-cal-grid button').first.bounding_box()['height']>=44
        # Check the actual original episode link, without opening a third-party page.
        page.locator('#updateKind').select_option('episode');verify('all','episode')
        link=visible.first.locator('[data-sc-update-entry]').first
        href=link.get_attribute('href')
        with page.expect_navigation(wait_until='domcontentloaded',timeout=60000):link.click()
        assert urlsplit(page.url).path==href and page.locator('#detail').count()==1
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in x for x in requests)
        ctx.close()
        nojs=browser.new_context(java_script_enabled=False)
        nojs.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        p=nojs.new_page();p.goto(origin+'/updates.html',wait_until='domcontentloaded',timeout=120000)
        assert p.locator('#sc-calendar').is_hidden()
        assert p.locator('#sc-update-feed [data-sc-update-entry]').count()==sum(expected.values())
        assert p.locator('#sc-update-feed .sc-update-group[hidden]').count()==0
        nojs.close();browser.close()
        print('UI21 BROWSER PASS:',sum(expected.values()),'entries;',len(dates),'actual dates; day/week/month/all, 18 filter combinations, exact cell counters, paging, original links, four widths, no-JS fallback, no Google Sheets requests',flush=True)

def main():
    import check_ui20 as prior
    import check_ui19 as quality
    original=u.apply_calendar
    completed=[]
    def verify(root,js):
        root=Path(root);page=root/'updates.html';script=root/'assets/sc-updates.js';css=root/'assets/sc-calendar.css'
        before=hashes(root);old=page.read_text(encoding='utf-8');oldjs=script.read_text(encoding='utf-8')
        signatures=feed.new_signatures(old)
        original(root,js)
        after=hashes(root)
        assert set(after)==set(before)|{css}
        assert all(after[p]==v for p,v in before.items() if p not in (page,script))
        new=page.read_text(encoding='utf-8')
        assert new.replace(u.LINK,'').replace(u.PANEL,'')==old
        assert feed.new_signatures(new)==signatures
        assert script.read_text(encoding='utf-8')==u.enhance_js(oldjs,js)
        print('UI21 EXACT PASS: all original entries, dates, links and HTML preserved; only updates page, existing feed JS and new CSS',flush=True)
        result=audit.audit(root)
        path=Path('quality-reports/ui21-audit.json');path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print('UI21 FINAL AUDIT:',json.dumps({k:v for k,v in result.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
        assert result['errors']==0
        quality.browser_check(root)
        browser_check(root,signatures)
        completed.append(True)
    with patch.object(u,'apply_calendar',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
