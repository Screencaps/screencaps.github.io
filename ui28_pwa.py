"""UI28: installable shell, network-only catalogue, isolated offline fallback."""
import hashlib,json
from pathlib import Path
from PIL import Image,ImageDraw
from ui15_collections import safe_file
LINK='<link rel="manifest" href="/manifest.webmanifest"><meta name="theme-color" content="#101218"><link rel="apple-touch-icon" href="/assets/sc-pwa-192.png"><script defer src="/assets/sc-pwa.js"></script>'
ANCHOR='<div id="cards"></div>'
PANEL='''<details id="sc-pwa-panel" style="border:1px solid #40536D;border-radius:12px;padding:12px;margin:12px 0;overflow-wrap:anywhere"><summary style="cursor:pointer;min-height:44px">Установить SCREENCAPS</summary><p>Добавьте сайт на главный экран через меню браузера. На iPhone/iPad используйте «Поделиться» → «На экран Домой». Кнопка установки доступна, если браузер её поддерживает.</p><p>Без интернета доступна только справочная офлайн-страница; каталог, кадры и материалы ВКонтакте требуют подключения. Личные списки, заказы и история не кешируются.</p><button id="sc-pwa-install" type="button" hidden>Установить приложение</button> <button id="sc-pwa-update" type="button" hidden>Обновить приложение</button><p id="sc-pwa-status" role="status">Для установки нужна поддержка браузера.</p></details>'''
OFFLINE='''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,follow"><title>Нет подключения — SCREENCAPS</title><style>body{margin:0;background:#101218;color:#e9edf5;font:16px/1.6 system-ui,sans-serif}main{box-sizing:border-box;max-width:640px;margin:auto;padding:24px}a{color:#82aaff;overflow-wrap:anywhere}.sc-skip{position:fixed;top:-100px;left:8px}.sc-skip:focus{top:8px;background:#101218;padding:8px}a:focus-visible{outline:2px solid #82aaff}</style></head><body><a class="sc-skip" href="#sc-main-content">Перейти к содержимому</a><main id="sc-main-content" tabindex="-1"><h1>Нет подключения к интернету</h1><p>SCREENCAPS не сохраняет копии каталога и личных страниц для офлайн-просмотра, чтобы не показывать устаревшие материалы. Для поиска и просмотра кадров восстановите подключение.</p><p><a href="/">Вернуться в каталог</a></p><p>После подключения можно также обновить текущую страницу браузера.</p></main></body></html>'''
def transform(s):
    if s.count(ANCHOR)!=1 or s.count('</head>')!=1 or 'id="sc-pwa-panel"' in s or 'rel="manifest"' in s:raise ValueError('UI28 unexpected anchors')
    return s.replace(ANCHOR,PANEL+ANCHOR,1).replace('</head>',LINK+'</head>',1)
def icon(path,size,maskable=False):
    im=Image.new('RGB',(size,size),'#101218');d=ImageDraw.Draw(im)
    def xy(x):return int(x*size/64)
    def box(a):return tuple(xy(x) for x in a)
    # Same clapperboard motif as favicon; maskable glyph stays in safe circle.
    a,b,c,e=(15,20,49,44) if maskable else (10,15,54,49)
    d.rounded_rectangle(box((a,b,c,e)),radius=xy(5),outline='#82aaff',width=max(2,xy(3)))
    d.line(box((a,b+8,c,b+8)),fill='#82aaff',width=max(2,xy(3)))
    d.line(box((a+8,b,a+14,b+8)),fill='#82aaff',width=max(2,xy(3)))
    d.line(box((c-14,b,c-8,b+8)),fill='#82aaff',width=max(2,xy(3)))
    d.polygon([box((28,31)),box((39,37)),box((28,43))],fill='#e9edf5')
    im.save(path,format='PNG')
def apply_pwa(root,js,sw):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI28 expects public')
    home=safe_file(root,'index.html');s=transform(home.read_text(encoding='utf-8'))
    manifest={'id':'/','name':'SCREENCAPS — каталог кадров','short_name':'SCREENCAPS','lang':'ru','start_url':'/','scope':'/','display':'standalone','background_color':'#101218','theme_color':'#101218','icons':[{'src':'/assets/sc-pwa-192.png','sizes':'192x192','type':'image/png','purpose':'any'},{'src':'/assets/sc-pwa-512.png','sizes':'512x512','type':'image/png','purpose':'any'},{'src':'/assets/sc-pwa-maskable.png','sizes':'512x512','type':'image/png','purpose':'maskable'}]}
    if sw.count('__VERSION__')!=1:raise ValueError('UI28 invalid version token')
    version=hashlib.sha256((sw+OFFLINE+js).encode()).hexdigest()[:16]
    out={'manifest.webmanifest':json.dumps(manifest,ensure_ascii=False),'sw.js':sw.replace('__VERSION__',version),'offline.html':OFFLINE,'assets/sc-pwa.js':js}
    images={'assets/sc-pwa-192.png':(192,False),'assets/sc-pwa-512.png':(512,False),'assets/sc-pwa-maskable.png':(512,True)}
    for rel in (*out,*images):
        p=root/rel
        if p.exists() or p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('UI28 unsafe output')
    for rel,value in out.items():
        p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value,encoding='utf-8')
    for rel,(size,maskable) in images.items():icon(root/rel,size,maskable)
    home.write_text(s,encoding='utf-8')
    print('UI28: version',version,'; only offline help cached; no catalogue or personal data cache',flush=True)
