"""Verify UI12 on real read-only data, after the complete UI11 suite."""
import hashlib,sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui12_episodes as u
import check_ui11 as prior
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright

def digest(data): return hashlib.sha256(data).digest()

def main():
    original=u.apply_episodes
    completed=[]
    def verify(root,rows):
        root=Path(root)
        before={p:digest(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
        series={root/'films'/f'{r["ID"]}.html':cat for cat,r in rows if cat in {'Сериалы','Дорамы','Мультсериалы'}}
        original(root,rows)
        assert set(p for p in root.rglob('*') if p.is_file())==set(before)|{root/'assets/sc-seasons.css'}
        samples={}
        changed=episodes=0
        for p,h in before.items():
            raw=p.read_bytes()
            if digest(raw)==h:
                assert p not in series, p
                continue
            assert p in series or (p.parent==root/'episodes' and p.suffix=='.html'),p
            html=raw.decode('utf-8')
            assert digest(u.restore(html).encode('utf-8'))==h,p
            changed+=1
            if p in series:
                assert u.START in html
                if 'sc-season-progress' in html:samples.setdefault(series[p],p)
                if 'Ожидается</small>' in html and 'Добавлена</small>' in html:samples.setdefault('mixed',p)
                if 'объединённый эпизод</strong>' in html:samples.setdefault('combined',p)
                if 'id="specials-' in html:samples.setdefault('special',p)
                if 'sc-season-jump' in html:samples.setdefault('jump',p)
            else:
                assert '<nav class="episode-nav"' in html
                episodes+=1
        assert episodes>0 and changed==len(series)+episodes
        assert {'Сериалы','Дорамы','Мультсериалы'}<=set(samples)
        print(f'UI12 EXACT PASS: {len(series)} series cards, {episodes} episode pages; all prior files reconstruct exactly and all other files unchanged',flush=True)
        with serve(root,b'') as origin,sync_playwright() as pw:
            browser=pw.chromium.launch()
            ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
            ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            page=ctx.new_page()
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            episode_url=None
            for kind,path in samples.items():
                page.goto(origin+'/'+path.relative_to(root).as_posix(),wait_until='domcontentloaded',timeout=120000)
                refuse=page.locator('#sc-refuse')
                if refuse.is_visible():refuse.click()
                section=page.locator('#detail .sc-season-section')
                assert section.count()==1
                assert page.locator('link[href="/assets/sc-work-card.css"]').count()==1
                assert page.locator('link[href="/assets/sc-seasons.css"]').count()==1
                assert page.locator('body').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(15, 23, 34)'
                season=section.locator('details[id^="sc-ui12-season-"]').first
                assert season.count()==1
                # Preserve native disclosure behaviour, including collapsed seasons.
                summary=season.locator('summary')
                state=season.evaluate('e=>e.open')
                summary.click()
                assert season.evaluate('e=>e.open')!=state
                summary.click()
                assert season.evaluate('e=>e.open')==state
                section.locator('details').evaluate_all("ds=>ds.forEach(d=>d.open=true)")
                for w in (320,390,768,1440):
                    page.set_viewport_size({'width':w,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(kind,w)
                    assert season.locator('progress').is_visible()
                    assert season.locator('summary').bounding_box()['height']>=44
                    assert section.locator('a.episode-card').first.is_visible()
                if kind=='jump':
                    link=section.locator('.sc-season-jump a').last
                    target=link.get_attribute('href')
                    link.click()
                    assert page.evaluate('location.hash')==target
                    assert page.locator(target).count()==1
                if kind=='mixed':
                    assert section.locator('a.episode-card:has(.episode-ready)').count()>0
                    assert section.locator('a.episode-card:not(:has(.episode-ready))').count()>0
                if kind=='special': assert section.locator('details[id^="specials-"] article.episode-card').count()>0
                if kind=='combined': assert section.get_by_text('объединённый эпизод',exact=False).count()>0
                if episode_url is None:episode_url=section.locator('a.episode-card').first.get_attribute('href')
                print('UI12 BROWSER PASS:',kind,path.name,'4 widths, progress, disclosure',flush=True)
            page.goto(origin+episode_url,wait_until='domcontentloaded')
            assert page.locator('link[href="/assets/sc-seasons.css"]').count()==1
            nav=page.locator('#detail .episode-nav')
            assert nav.get_by_text('Все сезоны',exact=True).is_visible()
            for w in (320,390,768,1440):
                page.set_viewport_size({'width':w,'height':900})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),w
                assert nav.get_by_text('Все сезоны',exact=True).bounding_box()['height']>=44
            assert not errors,errors
            print('UI12 EPISODE NAV PASS',flush=True)
            browser.close()
        completed.append(True)
    with patch.object(u,'apply_episodes',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)

if __name__=='__main__':sys.exit(main())
