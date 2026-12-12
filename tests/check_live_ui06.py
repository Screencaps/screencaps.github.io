"""Read-only public HTTP checks and browser measurements. Never writes to production."""
import json
import re
import statistics
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit, quote
from xml.etree import ElementTree as ET
from html.parser import HTMLParser
from playwright.sync_api import sync_playwright

SITE='https://screencaps.github.io'

def get(path, status=200):
    start=time.monotonic()
    request=urllib.request.Request(SITE+path,headers={'User-Agent':'SCREENCAPS UI review (read-only)'})
    try:
        r=urllib.request.urlopen(request,timeout=60)
    except urllib.error.HTTPError as e:
        r=e
    with r:
        ttfb=time.monotonic()-start
        body=r.read()
        result={'path':path,'status':r.code,'ttfb_ms':round(ttfb*1000),'total_ms':round((time.monotonic()-start)*1000),'bytes':len(body)}
        print(json.dumps(result,ensure_ascii=False),flush=True)
        assert r.code==status,(path,r.code,status)
        assert urlsplit(r.geturl()).hostname=='screencaps.github.io'
        return body, result

class Meta(HTMLParser):
    def __init__(self,body):
        super().__init__()
        self.values={}
        self.canon=[]
        self.vk=[]
        self.feed(body.decode('utf-8'))
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='meta':
            k=a.get('property') or a.get('name')
            if k:self.values.setdefault(k,[]).append(a.get('content',''))
        if tag=='link' and a.get('rel')=='canonical':self.canon.append(a.get('href'))
        if tag=='a' and re.match(r'https://(?:m\.)?vk\.(ru|com)/',a.get('href','')):
            self.vk.append(a['href'])

def seo(body,path):
    m=Meta(body)
    assert m.canon==[SITE+path],(path,m.canon)
    assert m.values.get('og:url')==[SITE+path],path
    assert len(m.values.get('og:image',[]))==1 and m.values['og:image'][0].startswith('https://'),path
    assert not any('noindex' in v for v in m.values.get('robots',[])),path
    return m

def main():
    home,first=get('/')
    seo(home,'/')
    assert b'scSearchCache' in home and b'sc-ui03-responsive' in home
    times=[first]+[get('/')[1] for _ in range(2)]
    print('Home HTTP median ms:',statistics.median(x['total_ms'] for x in times),flush=True)
    sm,_=get('/sitemap.xml')
    locs=[x.text for x in ET.fromstring(sm).findall('.//{*}loc')]
    assert len(locs)>100 and len(locs)==len(set(locs))
    assert all(x.startswith(SITE+'/') for x in locs)
    print('Public sitemap unique URLs:',len(locs),flush=True)
    for path in ('/faq.html','/rights.html','/collections.html','/christmas.html'):
        assert SITE+path in locs,path
        body,_=get(path);seo(body,path)
    robots,_=get('/robots.txt')
    assert (SITE+'/sitemap.xml').encode() in robots
    for path,status in (('/404.html',200),('/report.html',200),('/__sc_ui06_missing_20261212__.html',404)):
        body,_=get(path,status)
        assert any('noindex' in v for v in Meta(body).values.get('robots',[])),path
    assert SITE+'/404.html' not in locs and SITE+'/report.html' not in locs
    films=[urlsplit(x).path for x in locs if '/films/' in x]
    episodes=[urlsplit(x).path for x in locs if '/episodes/' in x]
    print('Indexable film/work pages:',len(films),'indexable episode pages:',len(episodes),flush=True)
    assert films and episodes
    for path in (films[0],films[len(films)//2],films[-1],episodes[0],episodes[len(episodes)//2],episodes[-1]):
        body,_=get(path)
        m=seo(body,path)
        assert b'data-sc-ui04-report' in body,path
        if path.startswith('/episodes/'):assert any('/album' in x or '/wall' in x for x in m.vk),path
        print('Sample VK links:',path,len(m.vk),flush=True)
    get('/assets/sc-share.png')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        try:
            context=browser.new_context(viewport={'width':1440,'height':900})
            page=context.new_page()
            errors=[]
            page.on('pageerror',lambda e: errors.append(str(e)))
            started=time.monotonic()
            page.goto(SITE+'/',wait_until='domcontentloaded',timeout=120000)
            page.wait_for_selector('#cards .movie',timeout=180000)
            print('Browser first card ms:',round((time.monotonic()-started)*1000),flush=True)
            print('Navigation timing:',page.evaluate("""()=>{const n=performance.getEntriesByType('navigation')[0];return {ttfb:Math.round(n.responseStart),domContentLoaded:Math.round(n.domContentLoadedEventEnd),transferSize:n.transferSize}}"""),flush=True)
            print('Resource timings:',page.evaluate("""()=>performance.getEntriesByType('resource').filter(r=>r.name.includes('google.com')).map(r=>({host:new URL(r.name).hostname,duration:Math.round(r.duration),bytes:r.transferSize}))"""),flush=True)
            name=page.locator('#cards .movie .info strong').first.inner_text()
            start=time.monotonic()
            page.locator('#search').fill(name)
            page.wait_for_function("(name)=>Array.from(document.querySelectorAll('#cards .movie .info strong')).some(e=>e.textContent===name)",arg=name,timeout=20000)
            print('Search result ready ms:',round((time.monotonic()-start)*1000),flush=True)
            assert page.locator('#sc-search-suggestions option').count()<=8
            page.locator('#search').fill('')
            for width in (320,390,768,1440):
                page.set_viewport_size({'width':width,'height':900})
                page.wait_for_timeout(100)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),('horizontal overflow',width)
                print('Responsive home PASS',width,flush=True)
            page.goto(SITE+'/faq.html',wait_until='domcontentloaded')
            details=page.locator('details').first
            details.locator('summary').click()
            assert details.get_attribute('open') is not None
            page.goto(SITE+'/report.html?page='+quote(episodes[0],safe=''),wait_until='domcontentloaded')
            assert SITE+episodes[0] in page.locator('#report').input_value()
            page.locator('#copy').click()
            page.wait_for_function("document.querySelector('#status').textContent.includes('скопирован')||document.querySelector('#status').textContent.includes('Выделен')")
            assert page.locator('a[href="https://vk.me/screencaps"]').count()>0
            print('Browser search, FAQ, report PASS; page errors:',errors,flush=True)
            assert not errors,errors
        finally:
            browser.close()
    print('PUBLIC CHECKS PASS',flush=True)

if __name__=='__main__':
    main()
