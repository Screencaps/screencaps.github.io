"""UI23: curated thematic collections, generated from existing published rows only."""
import html,re,unicodedata
from pathlib import Path
from collections import Counter
from ui15_collections import safe_file
from ui05_site import head as parse_head
from ui18_share import TAG as SHARE_TAG

SITE='https://screencaps.github.io'
CATS=('Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы')
LINK='<link rel="stylesheet" href="/assets/sc-themes.css">'
SCRIPT='<script defer src="/assets/sc-themes.js"></script>'
GRID='<section class="sc-collections-grid" aria-label="Тематические коллекции">'
MAIN=re.compile(r'(<main(?:\s[^>]*)?>).*?(</main>)',re.S)
MOTIFS={
'magic':'<path d="M320 40l22 88 88 22-88 22-22 88-22-88-88-22 88-22z"/><circle cx="320" cy="150" r="115" fill="none" stroke-width="2" opacity=".6"/>',
'shield':'<path d="M320 34l100 37v80c0 65-52 101-100 130-48-29-100-65-100-130V71z" fill="none" stroke-width="9"/><path d="M320 76l-55 102h48l-10 65 71-109h-48z"/>',
'lightning':'<path d="M350 36L228 181h83l-25 105 126-157h-86z"/><circle cx="320" cy="160" r="130" fill="none" stroke-width="3" opacity=".55"/>',
'fangs':'<path d="M190 107q130-70 260 0l-25 42-40-14-23 111-42-80-42 80-23-111-40 14z"/><circle cx="320" cy="153" r="132" fill="none" stroke-width="2" opacity=".5"/>',
'castle':'<path d="M190 250V123h50v-39h35v39h22V65l23-36 23 36v58h22V84h35v39h50v127z"/><path d="M307 250v-63a13 13 0 0 1 26 0v63" fill="#142137"/>',
'moon':'<path d="M377 44a114 114 0 1 0 53 193A125 125 0 0 1 377 44z"/><path d="M190 245l30-24 30 24 30-36 40 36 45-24 35 24" fill="none" stroke-width="5"/>',
'stars':'<path d="M320 40l29 66 72 8-54 49 15 71-62-36-62 36 15-71-54-49 72-8z"/><path d="M190 75v48m-24-24h48M455 175v44m-22-22h44" stroke-width="5"/>',
'book':'<path d="M320 88q-65-55-125-25v149q65-18 125 31 60-49 125-31V63q-60-30-125 25z" fill="none" stroke-width="7"/><path d="M320 88v155M219 101q45-8 78 20m-78 20q45-8 78 20m46-40q33-28 78-20m-78 60q33-28 78-20" fill="none" stroke-width="4"/>',
}
CSS="""/* UI23: scoped thematic collection directory and pages. */
#sc-collections .sc-collection-tile[data-theme=curated]{--sc-accent:var(--sc-theme-accent);border-color:var(--sc-theme-accent)}
#sc-collections .sc-collection-tile[data-theme=curated] .sc-cover{background:var(--sc-theme-bg)}
#sc-theme{min-width:0;max-width:100%;color:#EAF2FF;overflow-wrap:anywhere}
#sc-theme .sc-theme-back{display:inline-flex;align-items:center;min-height:44px;color:var(--sc-theme-accent)}
#sc-theme .sc-theme-hero{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px;align-items:center;background:var(--sc-theme-bg);border:1px solid var(--sc-theme-accent);border-radius:16px;padding:clamp(12px,3vw,28px)}
#sc-theme .sc-theme-hero img{width:100%;height:auto;aspect-ratio:16/9;border-radius:12px;object-fit:contain}
#sc-theme h1{font:500 clamp(28px,5vw,50px)/1.15 Georgia,serif;margin:8px 0}
#sc-theme small,#sc-theme .sc-theme-count{color:var(--sc-theme-accent)}
#sc-theme p{line-height:1.55}
#sc-theme .sc-theme-filters{display:flex;flex-wrap:wrap;align-items:end;gap:12px;margin:20px 0}
#sc-theme .sc-theme-filters label{display:flex;flex-direction:column;gap:5px;min-width:0}
#sc-theme input,#sc-theme select,#sc-theme button{box-sizing:border-box;min-height:44px;max-width:100%;font:inherit}
#sc-theme .sc-theme-filters label:first-child{flex:1 1 200px}
#sc-theme .sc-theme-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,150px),1fr));gap:12px}
#sc-theme .sc-theme-card{min-width:0;display:flex;flex-direction:column;border:1px solid #40536D;border-radius:12px;background:#182638;overflow:hidden;text-decoration:none}
#sc-theme .sc-theme-card:hover,#sc-theme .sc-theme-card:focus-visible{border-color:var(--sc-theme-accent)}
#sc-theme .sc-theme-card img{width:100%;aspect-ratio:2/3;height:auto;object-fit:contain;background:#101B2A}
#sc-theme .sc-theme-card div{padding:12px;display:grid;gap:6px;min-width:0}
#sc-theme [hidden]{display:none!important}
@media(max-width:600px){#sc-theme .sc-theme-hero{grid-template-columns:minmax(0,1fr)}#sc-theme .sc-theme-filters label{flex:1 1 100%}#sc-theme .sc-theme-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
"""
def esc(x):return html.escape(str(x),quote=True)
def norm(x):return ' '.join(unicodedata.normalize('NFKC',str(x or '')).casefold().split())
def one(s,a,b):
    if s.count(a)!=1:raise ValueError('UI23 unexpected anchor: '+a[:100])
    return s.replace(a,b,1)
def resolve(rows,registry):
    by_id={r['ID']:(cat,r) for cat,r in rows}
    if not isinstance(registry,list) or len(registry)!=8:raise ValueError('UI23 expected eight collections')
    out=[];slugs=set()
    for c in registry:
        slug=c['slug']
        if not re.fullmatch(r'[a-z0-9-]+',slug) or slug in slugs or slug in ('christmas','panem'):raise ValueError('UI23 invalid slug')
        slugs.add(slug)
        if c['motif'] not in MOTIFS or any(not re.fullmatch(r'#[0-9A-Fa-f]{6}',c[k]) for k in ('accent','bg')):raise ValueError('UI23 invalid theme')
        if any(not isinstance(c[k],str) or not c[k].strip() for k in ('title','kind','description')):raise ValueError('UI23 invalid title')
        seen=set();matches=[];excluded=[]
        for ident,cat,original,year in c['members']:
            if ident in seen or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',ident) or cat not in CATS or not original or not year:raise ValueError('UI23 invalid member')
            seen.add(ident)
            actual=by_id.get(ident)
            if not actual or actual[0]!=cat or norm(actual[1].get('Оригинальное название'))!=norm(original) or norm(actual[1].get('Год выпуска'))!=norm(year):
                excluded.append(ident);continue
            matches.append(actual)
        matches.sort(key=lambda x:(CATS.index(x[0]),str(x[1].get('Год выпуска','')),norm(x[1]['Русское название']),x[1]['ID']))
        out.append((c,matches,excluded))
    return out
def cover(c):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" viewBox="0 0 640 360"><defs><radialGradient id="g"><stop stop-color="{esc(c["accent"])}" stop-opacity=".25"/><stop offset="1" stop-color="{esc(c["bg"])}"/></radialGradient></defs><rect width="640" height="360" fill="{esc(c["bg"])}"/><rect width="640" height="360" fill="url(#g)"/><rect x="18" y="18" width="604" height="324" rx="18" fill="none" stroke="{esc(c["accent"])}" opacity=".5"/><g fill="{esc(c["accent"])}" stroke="{esc(c["accent"])}">{MOTIFS[c["motif"]]}</g><path d="M80 292H560" stroke="{esc(c["accent"])}" opacity=".5"/><text x="320" y="326" fill="#fff" font-family="sans-serif" font-size="18" letter-spacing="4" text-anchor="middle">SCREENCAPS · COLLECTIONS</text></svg>'
def tile(c,count):
    slug=c['slug']
    return f'<a class="sc-collection-tile" data-collection="{slug}" data-theme="curated" data-count="{count}" href="/collection-{slug}.html" style="--sc-theme-accent:{c["accent"]};--sc-theme-bg:{c["bg"]}"><img class="sc-cover" src="/assets/sc-theme-{slug}.svg" alt="" width="640" height="360" loading="lazy" decoding="async"><div class="sc-collection-copy"><div class="sc-collection-meta"><span>{esc(c["kind"])}</span><span class="sc-collection-count">{count} произведений</span></div><h2>{esc(c["title"])}</h2><p>{esc(c["description"])}</p><span class="sc-collection-open">Открыть коллекцию →</span></div></a>'
def page_body(c,matches,poster_for):
    slug=c['slug'];count=len(matches)
    out=[f'<section id="sc-theme" data-theme-slug="{slug}" style="--sc-theme-accent:{c["accent"]};--sc-theme-bg:{c["bg"]}"><a class="sc-theme-back" href="/collections.html">← Все коллекции</a><div class="sc-theme-hero"><div><small>SCREENCAPS · {esc(c["kind"])}</small><h1>{esc(c["title"])}</h1><p>{esc(c["description"])}</p><p class="sc-theme-count">В каталоге: {count} произведений</p><p>Подборка пополняется по мере проверки произведений. Это не полный список франшизы.</p></div><img src="/assets/sc-theme-{slug}.svg" alt="" width="640" height="360"></div><div class="sc-theme-filters" hidden><label>Поиск <input id="sc-theme-search" type="search" placeholder="Название"></label><label>Категория <select id="sc-theme-category"><option value="">Все категории</option>']
    out.extend(f'<option>{esc(cat)}</option>' for cat in CATS)
    out.append('</select></label><button id="sc-theme-reset" type="button">Сбросить</button></div><p id="sc-theme-count" role="status">'+f'Найдено: {count}'+'</p><p id="sc-theme-empty"'+(' hidden' if count else '')+'>Нет произведений по выбранным параметрам.</p><div class="sc-theme-grid">')
    for cat,r in matches:
        ident=r['ID'];title=r['Русское название'];original=r.get('Оригинальное название','');year=r.get('Год выпуска','')
        poster=poster_for(r) or '/assets/posters/placeholder.svg'
        out.append(f'<a class="sc-theme-card" data-work-id="{ident}" data-category="{esc(cat)}" data-search="{esc(title+" "+original)}" href="/films/{ident}.html"><img src="{esc(poster)}" alt="" width="150" height="225" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=&#39;/assets/posters/placeholder.svg&#39;"><div><strong>{esc(title)}</strong><small>{esc(year)} · {esc(cat)}</small></div></a>')
    out.append('</div></section>')
    return ''.join(out)
def directory(old,cards):
    start=old.index(GRID)+len(GRID);end=old.index('</section>',start)
    return one(old[:end]+''.join(tile(c,len(matches)) for c,matches,_ in cards)+old[end:],'</head>',LINK+'</head>')
def page(old,c,matches,poster_for):
    slug=c['slug'];url=SITE+'/collection-'+slug+'.html';title=c['title']+' — SCREENCAPS';desc=c['description']
    if len(MAIN.findall(old))!=1:raise ValueError('UI23 invalid main template')
    s=MAIN.sub(lambda m:m[1]+page_body(c,matches,poster_for)+m[2],old,count=1)
    # Keep the site header, consent, skip link and library; avoid a share control with unsupported canonical route.
    s=one(s,SHARE_TAG,'')
    s,n=re.subn(r'<title>.*?</title>',lambda m:'<title>'+esc(title)+'</title>',s,count=1,flags=re.S)
    if n!=1:raise ValueError('UI23 missing title')
    for key,value in [('description',desc),('robots','noindex,follow')]:
        s,n=re.subn(r'<meta name="'+key+r'" content="[^"]*"\s*/?>',lambda m:f'<meta name="{key}" content="{esc(value)}">',s,count=1)
        if n!=1:raise ValueError('UI23 missing '+key)
    for key,value in [('og:title',title),('og:description',desc),('og:url',url),('og:image:alt',title)]:
        s,n=re.subn(r'<meta property="'+key+r'" content="[^"]*"\s*/?>',lambda m:f'<meta property="{key}" content="{esc(value)}">',s,count=1)
        if n!=1:raise ValueError('UI23 missing '+key)
    s=one(s,'<link rel="canonical" href="'+SITE+'/collections.html">','<link rel="canonical" href="'+url+'">')
    return one(s,'</head>',LINK+SCRIPT+'</head>')
def apply_themes(root,rows,registry,poster_for,js):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI23 expects public')
    p=safe_file(root,'collections.html');old=p.read_text(encoding='utf-8');cards=resolve(rows,registry)
    outputs={'assets/sc-themes.css':CSS,'assets/sc-themes.js':js}
    for c,matches,excluded in cards:
        slug=c['slug']
        for _,r in matches:safe_file(root,'/films/'+r['ID']+'.html')
        outputs['assets/sc-theme-'+slug+'.svg']=cover(c)
        outputs['collection-'+slug+'.html']=page(old,c,matches,poster_for)
        print('UI23:',slug,len(matches),'published matches;',len(excluded),'unavailable or identity changed;',','.join(excluded),flush=True)
    for rel in outputs:
        dest=root/rel
        if dest.exists() or dest.is_symlink() or not dest.resolve().is_relative_to(root):raise ValueError('UI23 unsafe output')
    for rel,value in outputs.items():(root/rel).write_text(value,encoding='utf-8')
    p.write_text(directory(old,cards),encoding='utf-8')
