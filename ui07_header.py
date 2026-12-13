"""Shared two-row header. Only touches generated HTML, never catalog data."""
import html
import re
from html.parser import HTMLParser
from pathlib import Path

PAGES = {'index.html','about.html','services.html','team.html','collections.html','christmas.html','hunger-games.html','privacy.html','updates.html','favorites.html','history.html','faq.html','rights.html','report.html','404.html'}
LINKS = (('/about.html','О проекте'),('/','Каталог'),('/services.html','Услуги'),('/team.html','В команду'),('/collections.html','Коллекции'),('/faq.html','Помощь'))
VK = '<svg aria-hidden="true" focusable="false" viewBox="0 0 48 32" width="48" height="32"><path fill="currentColor" d="M25.8 31C9.4 31 1.4 19.8 1 1h8.4c.3 13.3 6.1 18.9 10.7 20V1H28v11.4C32.5 11.9 37 6.7 38.6 1h8c-1.3 7-6.4 12.2-10.1 14.4C40.2 17.4 46 22 47.8 31H39c-1.8-6-5.8-10.7-11-11.4V31z"/></svg>'
CSS = """/* SCREENCAPS — approved navigation layout */
header .topnav.sc-primary,header .sc-utility {
  box-sizing:border-box; width:100%; min-width:0; display:flex; flex:1 0 100%;
  flex-wrap:wrap; align-items:center; justify-content:flex-start;
  gap:8px 18px; margin:0; padding:6px 0; color:#efb866;
}
header .topnav.sc-primary a,header .sc-utility a {
  color:inherit; display:inline-flex; align-items:center; gap:7px;
  min-height:44px; text-decoration:none; overflow-wrap:anywhere; max-width:100%;
}
header .topnav.sc-primary a.sc-vk-logo {
  flex:0 0 58px; width:58px; height:48px; margin-right:6px; justify-content:flex-start;
}
header .sc-vk-logo svg{max-width:100%;height:auto}
header .sc-utility{border-top:1px solid #69492e55;padding-top:9px}
header .sc-utility button{
  display:inline-flex; align-items:center; gap:8px; min-height:44px; max-width:100%;
  background:#251b19; border:1px solid #69492e; border-radius:10px; padding:8px 13px;
  color:#efb866; font:inherit; cursor:pointer; white-space:normal;
}
header .sc-utility a[href="/updates.html"]::before{content:"↻";font-size:23px}
header .sc-utility a[href="/favorites.html"]::before{content:"♡";font-size:23px}
header .sc-utility a[href="/history.html"]::before{content:"◷";font-size:23px}
header .sc-utility button::before{content:"⚄";font-size:23px}
header .sc-primary a[aria-current="page"],header .sc-utility a[aria-current="page"]{text-decoration:underline;text-underline-offset:5px}
header .sc-primary a:focus-visible,header .sc-utility a:focus-visible,header .sc-utility button:focus-visible{outline:2px solid #efb866;outline-offset:3px}
header .theme-toggle{display:none!important}
html[data-sc-theme="panem"] header .topnav.sc-primary{margin-left:0;gap:8px 18px}
@media(max-width:600px){
 header .topnav.sc-primary,html[data-sc-theme="panem"] header .topnav.sc-primary,header .sc-utility{gap:4px 12px;font-size:14px}
 header .topnav.sc-primary a.sc-vk-logo{width:46px;flex-basis:46px}
 header .sc-vk-logo svg{width:38px}
 header .sc-utility button{padding:8px 10px}
}

/* Winter palette: ordinary pages only. Preserve the Panem collection. */
html:not([data-sc-theme="panem"]) header .topnav.sc-primary,
html:not([data-sc-theme="panem"]) header .sc-utility{color:#AFC0D6;gap:6px 12px}
html:not([data-sc-theme="panem"]) header .sc-primary a,
html:not([data-sc-theme="panem"]) header .sc-utility a{border-radius:8px;padding:6px 9px;gap:5px}
html:not([data-sc-theme="panem"]) header .sc-primary a.sc-vk-logo{color:#8EC5FF;flex:0 0 48px;width:48px;height:44px;margin-right:2px;padding:4px 7px;justify-content:center}
html:not([data-sc-theme="panem"]) header .sc-vk-logo svg{width:34px}
html:not([data-sc-theme="panem"]) header .sc-utility{border-top:1px solid #334155;padding-top:8px}
html:not([data-sc-theme="panem"]) header .sc-primary a[aria-current="page"],
html:not([data-sc-theme="panem"]) header .sc-utility a[aria-current="page"]{color:#EAF2FF;background:#223650;text-decoration:none;box-shadow:inset 0 -2px #8EC5FF}
html:not([data-sc-theme="panem"]) header .sc-primary a:hover,
html:not([data-sc-theme="panem"]) header .sc-utility a:hover{color:#EAF2FF;background:#202D40}
html:not([data-sc-theme="panem"]) header .sc-utility button{background:#202D40;border:1px solid #334155;color:#EAF2FF;border-radius:8px}
html:not([data-sc-theme="panem"]) header .sc-utility button:hover{background:#29496D;border-color:#8EC5FF}
html:not([data-sc-theme="panem"]) header .sc-utility a::before,
html:not([data-sc-theme="panem"]) header .sc-utility button::before{color:#8EC5FF;font-size:19px}
html:not([data-sc-theme="panem"]) header .sc-primary a:focus-visible,
html:not([data-sc-theme="panem"]) header .sc-utility a:focus-visible,
html:not([data-sc-theme="panem"]) header .sc-utility button:focus-visible{outline:2px solid #8EC5FF}
@media(max-width:600px){
 html:not([data-sc-theme="panem"]) header .topnav.sc-primary,html:not([data-sc-theme="panem"]) header .sc-utility{gap:4px 5px}
 html:not([data-sc-theme="panem"]) header .sc-primary a,html:not([data-sc-theme="panem"]) header .sc-utility a{padding:5px 7px}
}
"""
class NavLinks(HTMLParser):
    def __init__(self,s):
        super().__init__()
        self.links=[]
        self.feed(s)
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            self.links.append(dict(attrs))

def rewrite_header(s,rel):
    if re.search(r'<meta\b[^>]*http-equiv=["\']refresh["\']',s,re.I):
        return s
    match=re.search(r'<header\b[^>]*>[\s\S]*?</header>',s,re.I)
    if not match:
        raise ValueError('Missing header: '+rel)
    header=match.group()
    nav=re.search(r'<nav\b[^>]*>[\s\S]*?</nav>',header,re.I)
    if not nav:
        raise ValueError('Missing navigation: '+rel)
    old=NavLinks(nav.group()).links
    vk_id=next((x.get('id') for x in old if x.get('id') in ('group','groupLink')), 'groupLink')
    if not vk_id:
        vk_id='groupLink'
    # Existing groupLink ID remains compatible with VK config and analytics.
    primary='<nav class="topnav sc-primary" aria-label="Основная навигация">'
    primary+=f'<a class="sc-vk-logo" id="{vk_id}" href="https://vk.ru/screencaps" target="_blank" rel="noopener noreferrer" aria-label="Группа ВКонтакте" title="Группа ВКонтакте">{VK}</a>'
    current='/' if rel=='index.html' else '/'+rel
    for url,label in LINKS:
        active=' aria-current="page"' if current==url or (url=='/collections.html' and rel in ('hunger-games.html','christmas.html')) else ''
        primary+=f'<a href="{url}"{active}>{label}</a>'
    primary+='</nav>'
    active=' aria-current="page"' if rel=='updates.html' else ''
    utility=f'<nav class="sc-utility" aria-label="Личная навигация"><a href="/updates.html"{active}>Обновления</a></nav>'
    header=header[:nav.start()]+primary+utility+header[nav.end():]
    s=s[:match.start()]+header+s[match.end():]
    # Remove the existing theme button insertion, leaving theme preference and favicon code intact.
    s=s.replace("document.querySelector('header .topnav')?.append(b);update()", "update()")
    if s.count('</head>')!=1:
        raise ValueError('Unexpected head: '+rel)
    return s.replace('</head>','<link rel="stylesheet" href="/assets/sc-header.css"></head>',1)

def apply_header(root):
    root=root.resolve()
    if root.name!='public':
        raise ValueError('Expected generated public folder')
    targets=[*sorted(p for p in root.glob('*.html') if p.name in PAGES),
             *sorted((root/'films').glob('*.html')), *sorted((root/'episodes').glob('*.html'))]
    changes=0
    for p in targets:
        if p.is_symlink() or not p.resolve().is_relative_to(root):
            raise ValueError('Unsafe path')
        old=p.read_text(encoding='utf-8')
        new=rewrite_header(old,p.relative_to(root).as_posix())
        if old!=new:
            p.write_text(new,encoding='utf-8')
            changes+=1
    asset=root/'assets/sc-header.css'
    asset.parent.mkdir(exist_ok=True,parents=True)
    asset.write_text(CSS,encoding='utf-8')
    print('UI07: header updated on',changes,'pages')
