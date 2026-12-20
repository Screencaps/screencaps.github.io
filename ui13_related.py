"""UI13: deterministic, metadata-only recommendations for canonical work pages."""
import html
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from ui09_popularity import poster_sources, PLACEHOLDER

LINK='<link rel="stylesheet" href="/assets/sc-related.css">'
START='<section class="sc-related" aria-labelledby="sc-related-title">'
END='</section><!--sc-ui13-end-->'
ANCHOR='<!--sc-ui11-actions-end--></article></section>'
LIMIT=6
SERIES={'Сериалы','Дорамы','Мультсериалы'}
CSS="""/* UI13: scoped recommendations, no script or data fetch. */
#detail .sc-related{clear:both;margin:24px 0;padding:clamp(14px,3vw,26px);background:#162334;border:1px solid #334155;border-radius:16px;min-width:0}
#detail .sc-related h3{margin:0 0 6px;font-size:clamp(21px,3vw,26px);color:#EAF2FF}
#detail .sc-related>p{margin:0 0 16px;color:#C3D2E5;font-size:14px}
#detail .sc-related-list{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px;padding:3px;margin:0;list-style:none}
#detail .sc-related-list li{min-width:0;list-style:none}
#detail a.sc-related-card{display:flex;flex-direction:column;gap:6px;color:#EAF2FF;text-decoration:none;overflow-wrap:anywhere;line-height:1.35}
#detail .sc-related-card img{display:block;width:100%;height:auto;aspect-ratio:2/3;object-fit:contain;background:#202D40;border-radius:8px;border:1px solid #40536D;box-sizing:border-box}
#detail .sc-related-card strong{font-size:14px}
#detail .sc-related-card small{font-size:12px;color:#C3D2E5}
#detail .sc-related-card:hover strong{text-decoration:underline}
#detail .sc-related-card:focus-visible{outline:2px solid #8EC5FF;outline-offset:2px;border-radius:6px}
@media(max-width:900px){#detail .sc-related-list{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:600px){#detail .sc-related-list{display:flex;overflow-x:auto;scroll-snap-type:x proximity;overscroll-behavior-x:contain;padding:4px 3px 12px}#detail .sc-related-list li{flex:0 0 116px;scroll-snap-align:start}}
"""

def esc(value): return html.escape(str(value),quote=True)

def norm(value):
    return ' '.join(unicodedata.normalize('NFKC',str(value or '')).casefold().replace('ё','е').split())

def tokens(value):
    return frozenset(norm(x) for x in re.split(r'[,;]',str(value or '')) if norm(x))

def year_of(value):
    m=re.fullmatch(r'\d{4}',str(value or '').strip())
    return int(m[0]) if m else None

def records(rows,sheets,special_groups,material_ready,vk_urls):
    available=set()
    for ep in sheets.get('Серии',[]):
        if material_ready(ep):available.add(ep.get('ID произведения'))
    for parent,groups in special_groups.items():
        if any(vk_urls(r.get('Альбом ВК','')) or vk_urls(r.get('Пост ВК','')) for items in groups.values() for r in items):
            available.add(parent)
    result={}
    for cat,r in rows:
        ident=r['ID']
        if ident in result or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',ident):
            raise ValueError('UI13 invalid or duplicate ID')
        title=r['Русское название']
        y=year_of(r.get('Год выпуска'))
        result[ident]={'id':ident,'category':cat,'title':title,'year':y,
          'genres':tokens(r.get('Жанры')),'countries':tokens(r.get('Страна')),
          'directors':tokens(r.get('Режиссёр')),
          'identity':(norm(r.get('Оригинальное название') or title),y),
          'ready':ident in available or (cat not in SERIES and bool(vk_urls(r.get('Альбом ВК','')) or vk_urls(r.get('Пост ВК',''))))}
    return result

def similarity(a,b):
    if a['id']==b['id'] or a['category']!=b['category'] or a['identity']==b['identity']:return None
    common=a['genres'] & b['genres']
    director=bool(a['directors'] & b['directors'])
    # Country and date alone are not evidence of similarity.
    if not common and not director:return None
    genre_score=round(100*len(common)/len(a['genres']|b['genres'])) if common else 0
    close=0
    if a['year'] is not None and b['year'] is not None:close=max(0,12-abs(a['year']-b['year']))
    return genre_score+20*director+8*bool(a['countries'] & b['countries'])+close

def recommendations(items,limit=LIMIT):
    pools=defaultdict(list)
    for r in items.values():pools[r['category']].append(r)
    result={}
    for ident,a in items.items():
        ranked=[]
        for b in pools[a['category']]:
            score=similarity(a,b)
            if score is not None:
                # Small availability bonus, not a substitute for similarity.
                ranked.append((-(score+5*int(b['ready'])),not b['ready'],b['id'],b))
        ranked.sort(key=lambda t:t[:3])
        seen={a['identity']}
        selected=[]
        for _,_,_,b in ranked:
            if b['identity'] in seen:continue
            seen.add(b['identity'])
            selected.append(b['id'])
            if len(selected)>=limit:break
        result[ident]=selected
    return result

def render(ids,items,posters):
    if not ids:return ''
    s=START+'<h3 id="sc-related-title">Похожие произведения</h3><p>По жанрам и другим данным каталога</p><ul class="sc-related-list">'
    for ident in ids:
        b=items[ident]
        src=posters.get(ident,PLACEHOLDER)
        title=esc(b['title'])
        year=str(b['year']) if b['year'] else ''
        status='Кадры добавлены' if b['ready'] else 'Кадры ожидаются'
        subtitle=' · '.join(x for x in (year,status) if x)
        s+=f'<li><a class="sc-related-card" href="/films/{esc(ident)}.html"><img src="{esc(src)}" alt="" width="116" height="174" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=&#39;/assets/posters/placeholder.svg&#39;"><strong>{title}</strong><small>{esc(subtitle)}</small></a></li>'
    return s+'</ul>'+END

def enhance(s,block):
    if not block:return s
    if s.count('</head>')!=1 or s.count(ANCHOR)!=1 or START in s or LINK in s or 'data-sc-work-card' not in s:
        raise ValueError('UI13 unexpected canonical markup')
    new=s.replace(ANCHOR,'<!--sc-ui11-actions-end--></article>'+block+'</section>',1).replace('</head>',LINK+'</head>',1)
    if len(new.encode())-len(s.encode())>16000:raise ValueError('UI13 size budget exceeded')
    return new

def restore(s):
    if LINK not in s:return s
    if s.count(LINK)!=1 or s.count(START)!=1 or s.count(END)!=1:raise ValueError('UI13 invalid block')
    start=s.index(START)
    end=s.index(END,start)+len(END)
    return (s[:start]+s[end:]).replace(LINK,'',1)

def apply_related(root,rows,sheets,special_groups,material_ready,vk_urls,poster_for):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI13 expects public')
    asset=root/'assets/sc-related.css'
    if asset.exists():raise ValueError('UI13 unexpected asset')
    items=records(rows,sheets,special_groups,material_ready,vk_urls)
    ranked=recommendations(items)
    posters=poster_sources(rows,poster_for)
    paths={ident:root/'films'/f'{ident}.html' for ident in items}
    for path in paths.values():
        if path.is_symlink() or not path.resolve().is_relative_to(root) or not path.is_file():raise ValueError('UI13 invalid target')
    count=links=0
    for ident,ids in ranked.items():
        if not ids:continue
        path=paths[ident]
        old=path.read_text(encoding='utf-8')
        new=enhance(old,render(ids,items,posters))
        if restore(new)!=old:raise ValueError('UI13 original content changed')
        path.write_text(new,encoding='utf-8')
        count+=1
        links+=len(ids)
    asset.write_text(CSS,encoding='utf-8')
    print(f'UI13: {count} work pages, {links} related links, no external metadata requests',flush=True)
