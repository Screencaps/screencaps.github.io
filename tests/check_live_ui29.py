"""Read-only public sitemap and representative HTML verification, then UI26–28 live tests."""
import json,sys,time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui29_seo as seo
import check_live_ui28 as prior
from playwright.sync_api import sync_playwright,expect
SITE=seo.SITE
ADDED=['collection-book-adaptations.html','collection-dc.html','collection-disney.html','collection-halloween.html','collection-harry-potter.html','collection-marvel.html','collection-teen-series.html','collection-vampires.html','statistics.html','people.html']
def bust(url):return url+'?audit='+str(time.time_ns())
def sample(values):
    assert values
    return list(dict.fromkeys([values[0],values[len(values)//2],values[-1]]))
def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':390,'height':844},java_script_enabled=False,service_workers='block')
        ctx.route(lambda x:urlsplit(x).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        p=ctx.new_page()
        for attempt in range(45):
            res=ctx.request.get(bust(SITE+'/sitemap.xml'),timeout=60000)
            assert res.status==200
            root=ET.fromstring(res.body())
            locs=[x.text or '' for x in root.findall('.//{*}loc')]
            if {seo.absolute(x) for x in ADDED}<=set(locs):break
            print('UI29 public sitemap not visible yet',attempt+1,flush=True)
            p.wait_for_timeout(20000)
        else:raise AssertionError('UI29 sitemap additions unavailable')
        assert root.tag=='{'+seo.NS+'}urlset'
        assert len(locs)==len(set(locs)) and len(locs)>0
        rels=[seo.relpath(x) for x in locs];known=set(locs)
        assert not any(x in seo.NOINDEX or x.startswith('people/') for x in rels)
        assert SITE+'/' in known
        robots=ctx.request.get(bust(SITE+'/robots.txt'));assert robots.status==200
        rp=RobotFileParser();rp.parse(robots.text().splitlines())
        assert SITE+'/sitemap.xml' in (rp.site_maps() or [])
        assert all(rp.can_fetch(bot,url) for bot in ('Googlebot','YandexBot') for url in locs)
        works=sample([x for x in rels if seo.WORK.fullmatch(x)])
        episodes=sample([x for x in rels if seo.EPISODE.fullmatch(x)])
        chosen=list(dict.fromkeys(['index.html',*ADDED,*works,*episodes]))
        for rel in chosen:
            url=seo.absolute(rel)
            res=p.goto(bust(url),wait_until='domcontentloaded',timeout=120000)
            assert res and res.status==200,rel
            assert p.locator('link[rel=canonical]').count()==1,rel
            assert p.locator('link[rel=canonical]').get_attribute('href')==url,rel
            assert p.locator('meta[property="og:url"]').get_attribute('content')==url,rel
            assert 'noindex' not in ' '.join(p.locator('meta[name=robots]').evaluate_all('xs=>xs.map(x=>x.content)')).lower(),rel
            assert 'noindex' not in (res.headers.get('x-robots-tag') or '').lower(),rel
            assert p.locator('meta[name=description]').get_attribute('content').strip(),rel
            assert p.locator('script[data-sc-seo]').count()==1,rel
            obj=json.loads(p.locator('script[data-sc-seo]').text_content())
            if rel=='index.html':
                assert obj['@type']=='WebSite' and obj['url']==SITE+'/'
                assert p.locator('#sc-home-work .sc-home-card').count()==8
                assert p.locator('link[rel=manifest]').count()==1
                continue
            assert obj['@type']=='BreadcrumbList',rel
            items=obj['itemListElement']
            assert items[0]['item']==SITE+'/' and items[-1]['item']==url,rel
            assert [x['position'] for x in items]==list(range(1,len(items)+1))
            assert all(x['name'] and x['item'] in known for x in items),rel
            nav=p.locator('[data-sc-breadcrumbs]')
            expect(nav).to_be_visible()
            assert nav.locator('li').count()==len(items)
            assert nav.locator('a').evaluate_all('xs=>xs.map(x=>x.getAttribute("href"))')==[x['item'][len(SITE):] for x in items[:-1]],rel
            assert nav.locator('[aria-current=page]').inner_text()==items[-1]['name'],rel
            if seo.EPISODE.fullmatch(rel):assert len(items)==3 and seo.WORK.fullmatch(seo.relpath(items[1]['item'])),rel
            for w in (320,390,768,1440):
                p.set_viewport_size({'width':w,'height':900})
                assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(rel,w)
        # Recheck the exact formerly failing page; log actual geometry, never hide overflow.
        p.goto(bust(SITE+'/statistics.html'),wait_until='domcontentloaded')
        for w in (320,390,768,1440):
            p.set_viewport_size({'width':w,'height':900})
            geometry=p.evaluate("()=>({viewport:innerWidth,document:document.documentElement.scrollWidth,stats:document.querySelector('#sc-statistics').getBoundingClientRect().width,rows:document.querySelectorAll('#sc-stat-series tr').length})")
            assert geometry['document']<=w+1 and geometry['rows']>0,geometry
            print('LIVE STATISTICS WIDTH PASS:',geometry,flush=True)
        assert p.locator('#sc-stat-series tr').count()>0
        p.goto(bust(SITE+'/people.html'),wait_until='domcontentloaded')
        person=p.locator('.sc-person-card').first.get_attribute('href')
        for rel in sorted(seo.NOINDEX)+[person.lstrip('/')]:
            res=p.goto(bust(SITE+'/'+rel),wait_until='domcontentloaded',timeout=120000)
            assert res and res.status in (200,404),rel
            assert 'noindex' in ' '.join(p.locator('meta[name=robots]').evaluate_all('xs=>xs.map(x=>x.content)')).lower(),rel
            assert seo.absolute(rel) not in known,rel
        print('LIVE UI29 PASS:',len(locs),'unique sitemap URLs; robots Googlebot/YandexBot allow sitemap; all ten additions; canonical, OG, no-JS BreadcrumbList and WebSite on',len(chosen),'representative pages; noindex on',len(seo.NOINDEX)+1,'excluded pages; four widths',flush=True)
        ctx.close();browser.close()
    prior.main()
if __name__=='__main__':main()
