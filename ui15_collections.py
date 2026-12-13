"""UI15: generated collection index; individual collection pages remain untouched."""
import html,json,re
from pathlib import Path
from html.parser import HTMLParser

LINK='<link rel="stylesheet" href="/assets/sc-collections.css">'
MAIN=re.compile(r'(<main>)(.*?)(</main>)',re.S)
OLD_GRID=re.compile(r'<section class="collection-grid">.*?</section>',re.S)
SAFE_PAGE=re.compile(r'/[a-zA-Z0-9_-]+\.html')
SAFE_COVER=re.compile(r'/assets/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.(?:png|webp|jpg|jpeg|svg)')
SAFE_SOURCE=re.compile(r'[A-Za-z0-9_-]+\.(?:json|html)')
TARGET=re.compile(r'/(films|episodes)/[A-Za-z0-9_-]+\.html(?:#[A-Za-z0-9_-]+)?')
CSS="""/* UI15 scoped collection directory. Individual themes are independent. */
#sc-collections{display:grid;gap:24px;min-width:0}
#sc-collections .sc-collections-intro{padding:clamp(20px,4vw,48px) 0;text-align:center}
#sc-collections .sc-collections-intro small{color:#8EC5FF;font-size:12px;letter-spacing:2px}
#sc-collections h1{font:500 clamp(32px,5vw,58px)/1.1 Georgia,serif;color:#EAF2FF;margin:12px 0}
#sc-collections .sc-collections-intro p{margin:0 auto;max-width:660px;color:#C3D2E5;line-height:1.6}
#sc-collections .sc-collections-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px}
#sc-collections .sc-collection-tile{min-width:0;display:flex;flex-direction:column;border:1px solid #40536D;border-radius:16px;overflow:hidden;background:#182638;color:#EAF2FF;text-decoration:none}
#sc-collections .sc-collection-tile:hover{border-color:var(--sc-accent)}
#sc-collections .sc-collection-tile:focus-visible{outline:2px solid var(--sc-accent);outline-offset:3px}
#sc-collections .sc-collection-tile[data-theme=panem]{--sc-accent:#EFB866;background:#251D1B;border-color:#69492e}
#sc-collections .sc-collection-tile[data-theme=winter]{--sc-accent:#8EC5FF}
#sc-collections .sc-collection-tile[data-theme=neutral]{--sc-accent:#A8C9EC}
#sc-collections .sc-cover{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:#101B2A}
#sc-collections .sc-collection-tile[data-theme=panem] .sc-cover{background:#1A1310}
#sc-collections .sc-collection-copy{padding:clamp(16px,3vw,26px);display:flex;flex:1;flex-direction:column;gap:12px;overflow-wrap:anywhere;min-width:0}
#sc-collections .sc-collection-meta{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;color:var(--sc-accent);font-size:13px}
#sc-collections .sc-collection-count{padding:5px 9px;border:1px solid currentColor;border-radius:6px;max-width:100%}
#sc-collections .sc-collection-copy h2{font:500 clamp(22px,3.3vw,34px)/1.2 Georgia,serif;margin:0;color:#EAF2FF}
#sc-collections .sc-collection-copy p{color:#C3D2E5;margin:0;line-height:1.6}
#sc-collections .sc-collection-open{display:inline-flex;align-items:center;min-height:44px;margin-top:auto;padding-top:10px;color:var(--sc-accent);font-weight:bold}
#sc-collections .sc-collections-note{text-align:center;color:#C3D2E5;font-size:14px;line-height:1.6;margin:0}
@media(max-width:700px){#sc-collections .sc-collections-grid{grid-template-columns:minmax(0,1fr);gap:16px}#sc-collections{gap:16px}}
"""

def esc(s):return html.escape(str(s),quote=True)

class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='a' and 'href' in a:self.hrefs.append(a['href'])

class Cards(HTMLParser):
    """Count all displayed franchise slots, and only distinct linked works."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cards=[]
        self.current=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='article' and 'collection-card' in a.get('class','').split():
            if self.current is not None:raise ValueError('UI15 nested collection cards')
            self.current=[]
        if tag=='a' and self.current is not None and 'collection-link' in a.get('class','').split():
            href=a.get('href','')
            if not re.fullmatch(r'/films/[A-Za-z0-9_-]+\.html',href):raise ValueError('UI15 invalid collection card link')
            self.current.append(href)
    def handle_endtag(self,tag):
        if tag=='article' and self.current is not None:
            self.cards.append(self.current)
            self.current=None

def safe_file(root,rel):
    path=root/rel.lstrip('/')
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError('UI15 missing or unsafe local file: '+rel)
    return path

def count_collection(root,counter):
    source=counter['source']
    if not SAFE_SOURCE.fullmatch(source):raise ValueError('UI15 invalid counter source')
    p=safe_file(root,source)
    if counter['type']=='json_records':
        data=json.loads(p.read_text(encoding='utf-8'))
        if not isinstance(data,list):raise ValueError('UI15 expected record list')
        hrefs=[r['href'] for r in data]
        if len(set(hrefs))!=len(hrefs):raise ValueError('UI15 duplicate collection records')
        for href in hrefs:
            if not TARGET.fullmatch(href):raise ValueError('UI15 invalid record target')
            safe_file(root,href.split('#',1)[0])
        return len(hrefs),None
    if counter['type']=='linked_cards':
        parser=Cards()
        parser.feed(p.read_text(encoding='utf-8'))
        if not parser.cards or parser.current is not None:raise ValueError('UI15 incomplete collection slots')
        hrefs=[h for card in parser.cards for h in card]
        if any(len(c)>1 for c in parser.cards) or len(set(hrefs))!=len(hrefs):raise ValueError('UI15 ambiguous collection cards')
        for href in hrefs:safe_file(root,href)
        return len(hrefs),len(parser.cards)
    raise ValueError('UI15 unknown counter type')

def prepare(root,registry):
    if not isinstance(registry,list) or not registry:raise ValueError('UI15 empty registry')
    seen=set();slugs=set();result=[]
    for record in registry:
        c=dict(record)
        slug,href,cover=c['slug'],c['href'],c['cover']
        if not re.fullmatch(r'[a-z0-9-]+',slug) or slug in slugs or href in seen:raise ValueError('UI15 duplicate or invalid collection')
        if not SAFE_PAGE.fullmatch(href) or href=='/collections.html' or not SAFE_COVER.fullmatch(cover):raise ValueError('UI15 invalid collection path')
        if c['theme'] not in ('winter','panem','neutral') or any(not isinstance(c[k],str) or not c[k].strip() for k in ('title','kind','description')):raise ValueError('UI15 invalid collection description')
        safe_file(root,href);safe_file(root,cover)
        if c['counter']['type']=='linked_cards' and c['counter']['source']!=href[1:]:raise ValueError('UI15 counter must match collection page')
        count,total=count_collection(root,c['counter'])
        c.update(count=count,total=total)
        result.append(c);seen.add(href);slugs.add(slug)
    return result

def render(cards):
    out=['<div id="sc-collections"><section class="sc-collections-intro"><small>SCREENCAPS · COLLECTIONS</small><h1>Коллекции</h1><p>Любимые киновселенные, атмосферные истории и тематические подборки. Откройте для себя кино в кадрах.</p></section><section class="sc-collections-grid" aria-label="Тематические коллекции">']
    for c in cards:
        n,total=c['count'],c['total']
        label=f'{n} записей' if total is None else f'{n} из {total} в каталоге'
        # Exact count in stable machine-readable attributes. No promise of frames for linked but empty works.
        total_attr='' if total is None else f' data-total="{total}"'
        out.append(f'<a class="sc-collection-tile" data-collection="{esc(c["slug"])}" data-theme="{esc(c["theme"])}" data-count="{n}"{total_attr} href="{esc(c["href"])}"><img class="sc-cover" src="{esc(c["cover"])}" alt="" width="640" height="360" loading="lazy" decoding="async"><div class="sc-collection-copy"><div class="sc-collection-meta"><span>{esc(c["kind"])}</span><span class="sc-collection-count">{esc(label)}</span></div><h2>{esc(c["title"])}</h2><p>{esc(c["description"])}</p><span class="sc-collection-open">Открыть коллекцию →</span></div></a>')
    out.append('</section><p class="sc-collections-note">Коллекции SCREENCAPS будут пополняться новыми произведениями и тематическими подборками.</p></div>')
    return ''.join(out)

def enhance(s,cards):
    if s.count('</head>')!=1 or LINK in s or 'id="sc-collections"' in s:raise ValueError('UI15 unexpected head')
    match=MAIN.search(s)
    if not match or len(MAIN.findall(s))!=1 or not OLD_GRID.search(match[2]):raise ValueError('UI15 unexpected collection index')
    parser=Links();parser.feed(match[2])
    if not set(parser.hrefs)<=set(c['href'] for c in cards):raise ValueError('UI15 original collection link missing')
    return (s[:match.start(2)]+render(cards)+s[match.end(2):]).replace('</head>',LINK+'</head>',1)

def apply_collections(root,registry):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI15 expects public')
    page=safe_file(root,'collections.html');asset=root/'assets/sc-collections.css'
    if asset.exists() or asset.is_symlink():raise ValueError('UI15 unexpected asset')
    cards=prepare(root,registry)
    new=enhance(page.read_text(encoding='utf-8'),cards)
    page.write_text(new,encoding='utf-8')
    asset.write_text(CSS,encoding='utf-8')
    print('UI15:',len(cards),'collections; counts:',[(c['slug'],c['count'],c['total']) for c in cards],flush=True)
