"""Full UI01–UI28 regression followed by exact UI29 sitemap and markup checks."""
import json,re,sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui29_seo as u
import ui19_audit as audit
from check_ui23 import hashes
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright,expect
def locations(root):
    return [x.text for x in ET.parse(root/'sitemap.xml').getroot().findall('.//{*}loc')]
def browser_check(root,add):
    with serve(root,b'') as origin,sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={'width':390,'height':844},service_workers='block',java_script_enabled=False)
        ctx.route(lambda x:urlsplit(x).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
        p=ctx.new_page()
        rels=[u.relpath(x) for x in locations(root)]
        work=next(x for x in rels if u.WORK.fullmatch(x))
        ep=next(x for x in rels if u.EPISODE.fullmatch(x))
        for rel in [work,ep,*add]:
            p.goto(origin+'/'+rel,wait_until='domcontentloaded')
            nav=p.locator('[data-sc-breadcrumbs]')
            expect(nav).to_be_visible()
            assert nav.locator('a').first.get_attribute('href')=='/'
            expect(nav.locator('[aria-current=page]')).to_have_count(1)
            obj=json.loads(p.locator('script[data-sc-seo]').text_content())
            assert obj['@type']=='BreadcrumbList'
            assert obj['itemListElement'][-1]['item']==u.absolute(rel)
            for w in (320,390,768,1440):
                p.set_viewport_size({'width':w,'height':900})
                assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(rel,w,p.evaluate("""()=>[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,12).map(e=>[e.tagName,e.id,String(e.className),Math.round(e.getBoundingClientRect().right)])"""))
        p.goto(origin+'/',wait_until='domcontentloaded')
        assert json.loads(p.locator('script[data-sc-seo]').text_content())['@type']=='WebSite'
        assert p.locator('#sc-home-work .sc-home-card').count()==8
        assert p.locator('link[rel=manifest]').count()==1
        ctx.close();browser.close()
    print('UI29 BROWSER PASS: no-JS breadcrumbs, exact canonical links, four widths, Website, shelf and PWA manifest',flush=True)
def main():
    import check_ui28 as prior
    original=u.apply_seo;completed=[]
    def verify(root):
        root=Path(root);before=hashes(root);old=locations(root)
        candidate=[p for p in [*sorted(root.glob('collection-*.html')),root/'statistics.html',root/'people.html'] if p.is_file() and u.eligible(p.relative_to(root).as_posix(),p.read_text(encoding='utf-8'))]
        expected_add={p.relative_to(root).as_posix() for p in candidate}
        assert 'statistics.html' in expected_add and 'people.html' in expected_add
        # Preserve precise card order and every byte outside explicit SEO insertions.
        home=(root/'index.html').read_text(encoding='utf-8')
        add=original(root);after=hashes(root);new=locations(root)
        assert set(add)==expected_add
        assert len(new)==len(set(new)) and new[:len(old)]==old and set(new)-set(old)=={u.absolute(x) for x in add}
        assert set(after)==set(before)
        allowed={u.relpath(x) for x in new}
        assert {p.relative_to(root).as_posix() for p,h in before.items() if h!=after[p]}<=allowed|{'sitemap.xml'}
        assert (root/'index.html').read_text(encoding='utf-8').replace(u.jsonld({'@context':'https://schema.org','@type':'WebSite','name':'SCREENCAPS','url':u.SITE+'/'}),'')==home
        newset=set(new)
        for rel in allowed:
            if not (rel=='index.html' or rel in u.ROOTS or u.COLLECTION.fullmatch(rel) or u.WORK.fullmatch(rel) or u.EPISODE.fullmatch(rel)):continue
            s=(root/rel).read_text(encoding='utf-8')
            u.valid(s,rel)
            scripts=re.findall(r'<script type="application/ld\+json" data-sc-seo="1">(.*?)</script>',s,re.S)
            assert len(scripts)==1,rel
            obj=json.loads(scripts[0])
            if rel=='index.html':assert obj['@type']=='WebSite'
            else:
                items=obj['itemListElement']
                assert obj['@type']=='BreadcrumbList' and items[0]['item']==u.SITE+'/' and items[-1]['item']==u.absolute(rel)
                assert [x['position'] for x in items]==list(range(1,len(items)+1))
                assert all(x['name'] and x['item'] in newset for x in items)
        for rel in u.NOINDEX:
            p=root/rel
            if p.exists():assert 'noindex' in ' '.join(u.head(p.read_text(encoding='utf-8')).meta.get('robots',[])).lower(),rel
        assert all(not x.startswith(u.SITE+'/people/') for x in new)
        report=audit.audit(root);path=Path('quality-reports/ui29-audit.json');path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        assert not report['errors'] and not report['warnings'],report
        print('UI29 FINAL AUDIT:',json.dumps({k:v for k,v in report.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
        print('UI29 SITEMAP PASS:',len(old),'prior;',len(add),'added;',len(new),'total;',add,flush=True)
        browser_check(root,add);completed.append(True)
    with patch.object(u,'apply_seo',side_effect=verify):status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
