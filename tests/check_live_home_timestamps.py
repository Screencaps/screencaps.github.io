"""Read-only public shelf verification against all five exact source exports."""
import sys,time,re
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import generate_catalog as gen
from home_timestamps import FIELD
from playwright.sync_api import sync_playwright
SITE='https://screencaps.github.io'
def expected():
    works=[]
    for cat in list(gen.SHEETS)[:5]:
        for row in gen.read_sheet(cat):
            if gen.published(row) and row.get(FIELD):
                works.append((row[FIELD],'/films/'+row['ID']+'.html',row['Русское название']))
    return sorted(works,key=lambda x:(x[0],x[1]),reverse=True)[:8]
def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(service_workers='block',viewport={'width':1440,'height':900})
        ctx.route(lambda u:urlsplit(u).netloc!=urlsplit(SITE).netloc,lambda r:r.abort())
        errors=[];page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        # Deployment and hourly data can change during verification. Read current
        # source again for every attempt; do not report PASS for stale expectations.
        for attempt in range(30):
            wanted=expected()
            page.goto(SITE+'/?sc_timestamp_audit='+str(time.time_ns()),wait_until='domcontentloaded',timeout=120000)
            shelf=page.locator('#sc-home-work')
            got=shelf.locator('a.sc-home-card').evaluate_all("xs=>xs.map(a=>[a.getAttribute('href'),a.querySelector('span').textContent])")
            if shelf.count()==1 and got==[[href,title] for _,href,title in wanted] and len(got)==8:
                print('LIVE HOME EXACT TIMESTAMP PASS:',wanted,flush=True)
                for width in (320,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
                for stamp,href,title in wanted:
                    with urlopen(Request(SITE+href,headers={'User-Agent':'SCREENCAPS read-only shelf verification'}),timeout=30) as resp:
                        assert resp.status==200
                assert not errors,errors
                print('LIVE HOME PASS: one shelf, eight work cards, exact timestamps, four widths and all eight links return 200',flush=True)
                ctx.close();browser.close();return
            print('LIVE HOME not matched yet:',attempt+1,'actual IDs',[x[0] for x in got],'expected IDs',[x[1] for x in wanted],flush=True)
            page.wait_for_timeout(20000)
        raise AssertionError('Live shelf does not match precise published source')
if __name__=='__main__':main()
