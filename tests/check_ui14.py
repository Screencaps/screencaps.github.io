"""UI14 full data and browser regression after UI08–UI13."""
import hashlib,sys
from pathlib import Path
from unittest.mock import patch
from collections import Counter
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui14_updates as u
import check_ui13 as prior
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright

def digest(data):return hashlib.sha256(data).digest()

def main():
    original=u.apply_updates
    completed=[]
    def verify(root,rows,episodes,episode_pages,items,poster_for):
        root=Path(root)
        home=root/'index.html'; updates=root/'updates.html'
        before={p:digest(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
        old_home=home.read_text(encoding='utf-8')
        old_updates=updates.read_text(encoding='utf-8')
        expected=Counter(u.signature(i) for i in items)
        assert u.old_signatures(old_updates)==expected
        original(root,rows,episodes,episode_pages,items,poster_for)
        added={root/'assets/sc-updates.css',root/'assets/sc-updates.js'}
        assert set(p for p in root.rglob('*') if p.is_file())==set(before)|added
        assert all(digest(p.read_bytes())==h for p,h in before.items() if p not in (home,updates))
        new_home=home.read_text(encoding='utf-8')
        assert new_home==u.remove_recent(old_home)
        assert 'id="sc-home-work"' in new_home and 'id="sc-home-episode"' in new_home
        assert 'id="recent"' not in new_home and 'recentItems' not in new_home
        assert u.new_signatures(updates.read_text(encoding='utf-8'))==expected
        groups=u.group_updates(rows,episodes,episode_pages,items)
        n_groups=sum(len(g) for g in groups.values())
        assert n_groups<=len(items) and n_groups>40
        assert any(len(g['entries'])>1 for day in groups.values() for g in day.values())
        print(f'UI14 EXACT PASS: {len(items)} history entries, {n_groups} groups, {len(groups)} dates; all original links and all unrelated files preserved',flush=True)
        with serve(root,b'') as origin,sync_playwright() as pw:
            browser=pw.chromium.launch()
            ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
            ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            page=ctx.new_page()
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
            refuse=page.locator('#sc-refuse')
            if refuse.is_visible():refuse.click()
            assert page.locator('#recent').count()==0
            assert page.locator('#sc-home-work a.sc-home-card').count()>0
            assert page.locator('#sc-home-episode a.sc-home-card').count()>0
            page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
            assert page.locator('#search').is_visible()
            page.goto(origin+'/updates.html',wait_until='domcontentloaded',timeout=120000)
            feed=page.locator('#sc-update-feed')
            entries=feed.locator('[data-sc-update-entry]')
            groups_loc=feed.locator('.sc-update-group')
            assert entries.count()==len(items) and groups_loc.count()==n_groups
            count=page.locator('#updateCount')
            assert count.inner_text()==f'Обновлений: {len(items)} · Групп: {n_groups}'
            visible=feed.locator('.sc-update-group:visible')
            assert visible.count()==40
            first=visible.first.locator('[data-sc-update-entry]').first.get_attribute('href')
            page.locator('#sc-update-next').click()
            assert page.locator('#sc-update-page').inner_text().startswith('Страница 2 из ')
            assert visible.count()==min(40,n_groups-40)
            assert page.locator('#sc-update-prev').is_enabled()
            page.locator('#sc-update-prev').click()
            assert visible.first.locator('[data-sc-update-entry]').first.get_attribute('href')==first
            for kind in ('','work','episode'):
                page.locator('#updateKind').select_option(kind)
                for cat in ('','Фильмы','Сериалы','Мультфильмы','Мультсериалы','Дорамы'):
                    page.locator('#updateCategory').select_option(cat)
                    expected_items=sum(1 for i in items if (not kind or i['kind']==kind) and (not cat or i['category']==cat))
                    expected_groups=sum(1 for day in groups.values() for g in day.values() if (not kind or g['kind']==kind) and (not cat or g['category']==cat))
                    assert count.inner_text()==f'Обновлений: {expected_items} · Групп: {expected_groups}'
                    assert visible.count()==min(40,expected_groups)
                    assert page.locator('#updateEmpty').is_visible()==(expected_groups==0)
            page.locator('#updateKind').select_option('episode')
            page.locator('#updateCategory').select_option('')
            for width in (320,390,768,1440):
                page.set_viewport_size({'width':width,'height':900})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
                assert visible.first.locator('[data-sc-update-entry]').first.bounding_box()['height']>=44
            image=visible.first.locator('img')
            image.scroll_into_view_if_needed()
            page.wait_for_function('im=>im.complete && im.naturalWidth>0',arg=image.element_handle(),timeout=30000)
            href=visible.first.locator('[data-sc-update-entry]').first.get_attribute('href')
            visible.first.locator('[data-sc-update-entry]').first.click()
            page.wait_for_url(origin+href,wait_until='domcontentloaded',timeout=60000)
            assert page.locator('#detail .episode-nav').count()==1
            assert not errors,errors
            print('UI14 BROWSER PASS: home shelves, all filter combinations, 40-group pagination, posters, episode link, 4 widths',flush=True)
            ctx.close()
            # Full history still accessible when JavaScript is unavailable.
            nojs=browser.new_context(java_script_enabled=False)
            nojs.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            page=nojs.new_page()
            page.goto(origin+'/updates.html',wait_until='domcontentloaded',timeout=120000)
            assert page.locator('#sc-update-feed [data-sc-update-entry]').count()==len(items)
            assert page.locator('#sc-update-feed .sc-update-group[hidden]').count()==0
            browser.close()
        completed.append(True)
    with patch.object(u,'apply_updates',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)

if __name__=='__main__':sys.exit(main())
