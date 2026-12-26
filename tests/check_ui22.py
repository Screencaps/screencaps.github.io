"""UI22 real generated data, browser-local state and backward compatible export."""
import hashlib,json,sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui22_subscriptions as u
import ui14_updates as history
import ui19_audit as audit
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright,expect

def hashes(root):
    return {p:hashlib.sha256(p.read_bytes()).digest() for p in root.rglob('*') if p.is_file()}

def browser_check(root,events):
    from collections import Counter
    candidates=Counter(e[0] for e in events)
    event=next(e for e in events if e[3]=='episode' and candidates[e[0]]>1)
    ident,key=event[:2]
    with serve(root,b'') as origin,sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block',accept_downloads=True)
        errors=[];requests=[];phase={'new':False}
        ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        def index(route):
            data=events if phase['new'] else [e for e in events if e[1]!=key]
            route.fulfill(status=200,content_type='application/json',body=json.dumps({'schema':1,'events':data},ensure_ascii=False))
        ctx.route('**/assets/sc-subscription-feed.json',index)
        def shard(route):
            bucket=int(urlsplit(route.request.url).path.rsplit('/',1)[1][:-5])
            data=[e for e in events if u.subscription_bucket(e[0])==bucket and (phase['new'] or e[1]!=key)]
            route.fulfill(status=200,content_type='application/json',body=json.dumps({'schema':1,'events':data},ensure_ascii=False))
        ctx.route('**/assets/sc-subscription-shards/*.json',shard)
        ctx.on('request',lambda r:requests.append(r.url))
        page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(origin+'/films/'+ident+'.html',wait_until='domcontentloaded',timeout=120000)
        refuse=page.locator('#sc-refuse')
        if refuse.is_visible():refuse.click()
        button=page.locator('[data-sc-sub]')
        expect(button).to_have_count(1);expect(button).to_have_attribute('aria-pressed','false')
        assert not any('/assets/sc-subscription-' in r for r in requests)
        button.click();expect(button).to_have_attribute('aria-pressed','true')
        assert any('/assets/sc-subscription-shards/' in r for r in requests)
        assert not any('/assets/sc-subscription-feed.json' in r for r in requests)
        badge=page.locator('header [data-sc-sub-badge]').first
        expect(badge).to_have_text('0')
        state=page.evaluate("JSON.parse(localStorage.getItem('sc_subscriptions_v1'))")
        assert len(state)==1 and state[0]['id']==ident and key not in state[0]['seen']
        assert set(state[0]['seen'])=={e[1] for e in events if e[0]==ident and e[1]!=key}
        phase['new']=True
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('1')
        page.locator('header [data-sc-sub-nav]').first.click()
        page.wait_for_url(origin+'/library.html#sc-subscriptions',wait_until='domcontentloaded')
        feed=page.locator('#sc-sub-feed')
        expect(feed.locator('[data-sub-event]')).to_have_count(1)
        expect(feed.locator('[data-sub-event="'+key+'"] a')).to_have_attribute('href',event[4])
        page.locator('#sc-sub-category').select_option('Фильмы')
        expect(feed.locator('[data-sub-event]')).to_have_count(0)
        page.locator('#sc-sub-category').select_option('')
        expect(feed.locator('[data-sub-event]')).to_have_count(1)
        for width in (320,390,768,1440):
            page.set_viewport_size({'width':width,'height':900})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        feed.locator('button').click();expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('0')
        expect(feed.locator('[data-sub-event]')).to_have_count(0)
        page.locator('#sc-sub-unread').uncheck()
        assert feed.locator('[data-sub-event]').count()>0
        with page.expect_download() as download:page.locator('#sc-lib-export').click()
        exported=json.loads(Path(download.value.path()).read_text(encoding='utf-8'))
        assert exported['version']==2 and exported['format']=='SCREENCAPS_LIBRARY'
        assert key in exported['subscriptions'][0]['seen']
        assert all(k in exported for k in ('favorites','history','watch','groups'))
        def upload(obj,accept=True):
            if accept:page.once('dialog',lambda d:d.accept())
            page.locator('#sc-lib-import').set_input_files({'name':'library.json','mimeType':'application/json','buffer':json.dumps(obj).encode()})
        legacy={k:v for k,v in exported.items() if k!='subscriptions'}
        old=page.evaluate("localStorage.getItem('sc_subscriptions_v1')")
        upload(legacy)
        page.wait_for_function("document.getElementById('sc-lib-status').textContent.startsWith('Импорт завершён')")
        assert page.evaluate("localStorage.getItem('sc_subscriptions_v1')")==old
        bad={**exported,'subscriptions':[{'id':ident,'at':1,'seen':['invalid']}]}
        upload(bad,False)
        page.wait_for_function("document.getElementById('sc-lib-status').textContent.startsWith('Импорт не выполнен')")
        assert page.evaluate("localStorage.getItem('sc_subscriptions_v1')")==old
        page.locator('#sc-sub-list button').click()
        expect(page.locator('#sc-sub-list button')).to_have_count(0)
        upload(exported)
        page.wait_for_function("document.getElementById('sc-lib-status').textContent.startsWith('Импорт завершён')")
        expect(page.locator('#sc-sub-list button')).to_have_count(1)
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('0')
        # Remove one seen key in isolated browser to test explicit mark-all and persistence.
        page.evaluate("""key=>{const k='sc_subscriptions_v1',s=JSON.parse(localStorage.getItem(k));s[0].seen=s[0].seen.filter(x=>x!==key);localStorage.setItem(k,JSON.stringify(s))}""",key)
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('1')
        page.locator('#sc-sub-read-all').click()
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('0')
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('0')
        assert page.locator('[data-sc-lib-tab="favorites"]').count()==1
        assert page.locator('[data-sc-lib-tab="watch"]').count()==1
        page.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
        page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
        assert page.locator('#cards [data-sc-sub]').count()>0
        page.goto(origin+'/updates.html',wait_until='domcontentloaded',timeout=120000)
        expect(page.locator('#sc-calendar')).to_be_visible()
        expect(page.locator('header [data-sc-sub-badge]').first).to_have_text('0')
        assert not errors,errors
        assert not any('docs.google.com/spreadsheets' in r for r in requests)
        ctx.close();browser.close()
        print('UI22 BROWSER PASS: subscribe baseline, simulated new confirmed event, header count, category, mark one/all, unsubscribe, persistence, v2 export/old import, invalid rejection, four widths, UI17 and UI21, no Google Sheets requests',flush=True)

def main():
    import check_ui21 as prior
    import check_ui19 as quality
    original=u.apply_subscriptions
    completed=[]
    def verify(root,rows,episodes,episode_pages,items,extension):
        root=Path(root);page=root/'library.html';script=root/'sc-library.js'
        css=root/'assets/sc-subscriptions.css';index=root/'assets/sc-subscription-feed.json'
        before=hashes(root);old=page.read_text(encoding='utf-8');oldjs=script.read_text(encoding='utf-8')
        original(root,rows,episodes,episode_pages,items,extension)
        after=hashes(root)
        shards={root/f'assets/sc-subscription-shards/{i}.json' for i in range(u.SUB_BUCKETS)}
        assert set(after)==set(before)|{css,index}|shards
        assert all(after[p]==v for p,v in before.items() if p not in (page,script))
        assert page.read_text(encoding='utf-8')==u.enhance_page(old)
        assert script.read_text(encoding='utf-8')==u.enhance_script(oldjs,extension)
        data=json.loads(index.read_text(encoding='utf-8'))
        assert data==u.event_index(rows,episodes,episode_pages,items)
        assert [json.loads((root/f'assets/sc-subscription-shards/{i}.json').read_text(encoding='utf-8')) for i in range(u.SUB_BUCKETS)]==u.subscription_shards(data)
        from datetime import datetime
        original_records={(datetime.strptime(d,'%d.%m.%Y').date().isoformat(),k,h,l) for d,k,c,h,l in history.new_signatures((root/'updates.html').read_text(encoding='utf-8'))}
        assert all((e[2],e[3],e[4],e[5]) in original_records for e in data['events'])
        assert {(e[2],e[3],e[4]) for e in data['events']}=={(d,k,h) for d,k,h,l in original_records}
        print('UI22 EXACT PASS: unchanged catalogue, history, calendar, sitemap and all other pages; confirmed index',len(data['events']),flush=True)
        result=audit.audit(root)
        path=Path('quality-reports/ui22-audit.json');path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print('UI22 FINAL AUDIT:',json.dumps({k:v for k,v in result.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
        assert result['errors']==0
        quality.browser_check(root)
        browser_check(root,data['events'])
        completed.append(True)
    with patch.object(u,'apply_subscriptions',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
