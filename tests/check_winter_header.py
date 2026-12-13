"""Offline shared header palette and responsive layout checks."""
import sys,re
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import ui07_header as h

def main():
    winter=(ROOT/'assets/sc-winter.css').read_text(encoding='utf-8')
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page()
        page.route('**/*',lambda route:route.abort())
        for name in ('index.html','christmas.html','hunger-games.html'):
            src=(ROOT/name).read_text(encoding='utf-8')
            updated=h.rewrite_header(src,name)
            header=re.search(r'<header\b[^>]*>[\s\S]*?</header>',updated).group()
            links=h.NavLinks(header).links
            assert [x['href'] for x in h.NavLinks(re.search(r'<nav class="topnav sc-primary".*?</nav>',header,re.S).group()).links]==['https://vk.ru/screencaps']+[url for url,_ in h.LINKS]
            header=header.replace('<a href="/updates.html">Обновления</a></nav>','<a href="/updates.html">Обновления</a><a href="/favorites.html">Избранное (0)</a><a href="/history.html">История (61)</a><button type="button">Случайное произведение</button></nav>')
            base=''.join(re.findall(r'<style\b[^>]*>[\s\S]*?</style>',src))
            panem=name=='hunger-games.html'
            theme=(ROOT/'assets/hunger-games/theme.css').read_text(encoding='utf-8') if panem else winter
            page.set_content('<html'+(' data-sc-theme="panem"' if panem else '')+'><head>'+base+'<style>'+theme+h.CSS+'</style></head><body>'+header+'</body></html>')
            for width in (320,390,768,1440):
                page.set_viewport_size({'width':width,'height':900})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(name,width)
                assert page.locator('.sc-utility button').is_visible()
            vk=page.locator('.sc-vk-logo')
            color=vk.evaluate("e=>getComputedStyle(e).color")
            button=page.locator('.sc-utility button')
            if not panem:
                assert color=='rgb(142, 197, 255)',color
                assert button.evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(32, 45, 64)'
                assert page.locator('.sc-utility').evaluate("e=>getComputedStyle(e).borderTopColor")=='rgb(51, 65, 85)'
                assert page.locator('.sc-primary a[aria-current="page"]').evaluate("e=>getComputedStyle(e).color")=='rgb(234, 242, 255)'
                assert page.locator('.sc-primary a[href="/about.html"]').evaluate("e=>getComputedStyle(e).color")=='rgb(175, 192, 214)'
            else:
                assert color=='rgb(239, 184, 102)',color
            print('WINTER HEADER PASS:',name,'4 widths, nav links and palette',flush=True)
        browser.close()
if __name__=='__main__':main()
