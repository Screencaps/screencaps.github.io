"""Offline regression: compact banner and unchanged collection controls."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
from playwright.sync_api import sync_playwright
import json
ROOT=Path(__file__).resolve().parents[1]
def main():
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
    Thread(target=server.serve_forever,daemon=True).start()
    origin=f'http://127.0.0.1:{server.server_port}'
    rows=[{'title':'Праздничный фильм','category':'Фильмы','href':'/films/F00001.html','year':2020,'country':'Россия'}, {'title':'Зимний сериал','category':'Серии сериалов','href':'/episodes/S00001-1x01.html','year':2021,'country':'США'}]
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            page=browser.new_page(viewport={'width':1440,'height':900})
            errors=[]
            page.on('pageerror',lambda e: errors.append(str(e)))
            page.route('**/christmas-data.json',lambda route:route.fulfill(status=200,content_type='application/json',body=json.dumps(rows,ensure_ascii=False)))
            page.goto(origin+'/christmas.html',wait_until='domcontentloaded')
            banner=page.locator('.sc-christmas-banner')
            page.wait_for_function("im=>im.complete && im.naturalWidth===1600 && im.naturalHeight===800",arg=banner.element_handle())
            page.wait_for_function("document.querySelector('#total').textContent==='2'")
            for w in (320,390,650,768,1024,1440,1920):
                page.set_viewport_size({'width':w,'height':900})
                box=banner.bounding_box()
                hero=page.locator('#hero').bounding_box()
                assert box and hero and box['width']<=680 and box['height']<=340
                assert abs(box['width']/box['height']-2)<0.02
                assert abs(hero['x']+hero['width']/2-w/2)<2
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                if w>=768: assert 675<=box['width']<=680
                if w<=650: assert box['width']>=w-32
                print(f'COMPACT BANNER {w}px: {box["width"]:.0f} × {box["height"]:.0f}',flush=True)
            page.locator('#search').fill('Зимний')
            assert page.locator('#items .item').count()==1
            page.locator('#search').fill('')
            assert page.locator('#items .item').count()==2
            before=page.locator('#snow-toggle').get_attribute('aria-pressed')
            page.locator('#snow-toggle').click()
            assert page.locator('#snow-toggle').get_attribute('aria-pressed')!=before
            assert not errors,errors
            print('COMPACT BANNER responsive, full image, collection search and snow PASS',flush=True)
            browser.close()
    finally: server.shutdown()
if __name__=='__main__':main()
