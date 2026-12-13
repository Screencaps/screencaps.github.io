"""UI18 exact scope and browser audit following UI08–UI17."""
import hashlib,sys,re
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit,parse_qs
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui18_share as u
import check_ui17 as prior
from test_ui09_browser import serve
from playwright.sync_api import sync_playwright, expect

def digest(data):return hashlib.sha256(data).digest()
def main():
    original=u.apply_share
    completed=[]
    def verify(root,menu,qr):
        root=Path(root)
        before={p:digest(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
        targets=[p for p in before if p.name in u.ROOTS and p.parent==root or p.parent in (root/'films',root/'episodes') and p.suffix=='.html']
        originals={}
        for p in targets:
            s=p.read_text(encoding='utf-8')
            h,b=s.split('</head>',1)
            meta=u.parse_head(h)
            if not meta.redirect:originals[p]=(digest(b.encode()),meta)
        original(root,menu,qr)
        extras={root/'assets'/x for x in ('sc-share-menu.css','sc-share-menu.js','sc-qr.js','sc-share-christmas.jpg','sc-share-panem.jpg')}
        assert set(p for p in root.rglob('*') if p.is_file())==set(before)|extras
        assert all(digest(p.read_bytes())==h for p,h in before.items() if p not in originals)
        local=external=0
        for p,(body,old) in originals.items():
            s=p.read_text(encoding='utf-8');h,b=s.split('</head>',1);m=u.parse_head(h)
            assert digest(b.encode())==body and s.count(u.TAG)==1
            assert m.canonical==old.canonical
            for k in ('og:title','og:description','og:url','description'):assert m.meta[k]==old.meta[k]
            assert len(m.meta['og:image'])==1 and u.local_image(root,m.meta['og:image'][0])
            if urlsplit(m.meta['og:image'][0]).netloc==urlsplit(u.SITE).netloc:local+=1
            else:external+=1
        print('UI18 EXACT PASS:',len(originals),'canonical pages; local preview images',local,'external HTTPS previews',external,'; all body bytes, redirects, library, catalog data and sitemap preserved',flush=True)
        with serve(root,b'') as origin,sync_playwright() as pw:
            browser=pw.chromium.launch()
            ctx=browser.new_context(viewport={'width':1440,'height':900},service_workers='block',permissions=['clipboard-read','clipboard-write'])
            requests=[];errors=[]
            ctx.route(lambda url:urlsplit(url).netloc!=urlsplit(origin).netloc,lambda r:r.abort())
            ctx.on('request',lambda r:requests.append(r.url))
            ctx.add_init_script("Object.defineProperty(navigator,'share',{configurable:true,value:async x=>{window.scTestShare=x}})")
            page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(origin+'/',wait_until='domcontentloaded',timeout=120000)
            page.wait_for_function('scSnapshotActive && !loading',timeout=120000)
            refuse=page.locator('#sc-refuse')
            if refuse.is_visible():refuse.click()
            works=page.evaluate('data')
            categories=['Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы']
            paths=['/films/'+next(x['id'] for x in works if x['type']==c)+'.html' for c in categories]
            episode=next(p for p in originals if p.parent==root/'episodes')
            paths+=['/'+episode.relative_to(root).as_posix(),'/collections.html','/christmas.html','/hunger-games.html','/updates.html','/']
            for path in paths:
                canonical=u.SITE+path
                page.goto(origin+path+'?scBack=ui18-test&utm_source=test',wait_until='domcontentloaded',timeout=120000)
                share=page.locator('[data-sc-share="page"]')
                assert share.count()==1
                share.click()
                dlg=page.locator('.sc-share-dialog')
                assert dlg.is_visible()
                assert dlg.locator('input').input_value()==canonical
                links=dlg.locator('.sc-share-actions a').evaluate_all("xs=>xs.map(x=>[x.textContent,x.href,x.target,x.rel])")
                assert len(links)==3
                for title,url,target,rel in links:
                    parsed=urlsplit(url)
                    assert target=='_blank' and 'noopener' in rel
                    q=parse_qs(parsed.query)
                    if title=='ВКонтакте':assert parsed.netloc=='vk.com' and q['url']==[canonical]
                    elif title=='Telegram':assert parsed.netloc=='t.me' and q['url']==[canonical]
                    else:assert parsed.netloc=='wa.me' and q['text'][0].endswith(canonical)
                dlg.get_by_role('button',name='Скопировать ссылку',exact=True).click()
                page.wait_for_function("document.querySelector('.sc-share-status').textContent==='Ссылка скопирована'")
                assert page.evaluate('navigator.clipboard.readText()')==canonical
                dlg.get_by_role('button',name='Системное меню',exact=True).click()
                page.wait_for_function("window.scTestShare?.url")
                assert page.evaluate('window.scTestShare.url')==canonical
                dlg.get_by_role('button',name='QR-код',exact=True).click()
                canvas=dlg.locator('canvas')
                assert canvas.is_visible()
                assert canvas.evaluate('e=>e.width') in (246,390)
                assert dlg.locator('a[download]').get_attribute('href').startswith('data:image/png;base64,')
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    box=dlg.bounding_box();assert box['width']<=width and box['x']>=0,width
                    assert dlg.evaluate('e=>e.scrollWidth<=e.clientWidth+1'),width
                page.keyboard.press('Escape');assert not dlg.is_visible()
                expect(share).to_be_focused()
            # Special releases are inline anchor targets, not invented episode pages.
            special=next((p for p in originals if p.parent==root/'films' and 'class="episode-card" id="' in p.read_text(encoding='utf-8')),None)
            if special:
                path='/'+special.relative_to(root).as_posix()
                page.goto(origin+path,wait_until='domcontentloaded',timeout=120000)
                card=page.locator('article.episode-card[id]').first
                sid=card.get_attribute('id')
                card.evaluate("e=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true}")
                card.locator('[data-sc-share]').click()
                assert page.locator('.sc-share-dialog input').input_value()==u.SITE+path+'#'+sid
                page.keyboard.press('Escape')
            print('UI18 BROWSER PASS: 5 categories, episode, collections, updates, home; canonical copy, social URLs, native-share mock, offline QR, Escape and 4 widths',flush=True)
            assert not errors,errors
            assert not any('docs.google.com/spreadsheets' in x for x in requests)
            assert not any(urlsplit(x).netloc in ('vk.com','t.me','wa.me') for x in requests)
            ctx.close();browser.close()
        completed.append(True)
    with patch.object(u,'apply_share',side_effect=verify):
        status=prior.main()
    return status or (0 if completed==[True] else 1)
if __name__=='__main__':sys.exit(main())
