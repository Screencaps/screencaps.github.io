"""UI10: winter showcase using already generated catalog data only."""
import html
import re
from urllib.parse import urlencode
from ui09_popularity import poster_sources,PLACEHOLDER,CATEGORIES

WINTER_LINK='<link rel="stylesheet" href="/assets/sc-winter.css">'
WINTER_PAGES={'about.html','services.html','team.html','privacy.html','collections.html','faq.html','rights.html','report.html','404.html'}
PANEM=re.compile(r'<link\b[^>]*href="/assets/hunger-games/theme\.css"[^>]*>\s*<script>(?:(?!</script>).)*?</script>',re.S)
def winter_theme(s):
    if '/assets/hunger-games/theme.css' in s:
        s,n=PANEM.subn('',s,count=1)
        if n!=1 or '/assets/hunger-games/theme.css' in s:raise ValueError('Unexpected seasonal theme')
    if s.count('</head>')!=1 or WINTER_LINK in s:raise ValueError('Unexpected winter head')
    return s.replace('</head>',WINTER_LINK+'</head>',1)

def winter_pages(root):
    for name in sorted(WINTER_PAGES):
        p=root/name
        if p.is_file():p.write_text(winter_theme(p.read_text(encoding='utf-8')),encoding='utf-8')

STYLE='<style id="sc-home-style">#sc-home{display:grid;gap:14px;margin:0 0 24px}#sc-home .sc-home-intro{position:relative;overflow:hidden;padding:clamp(20px,4vw,36px);background:radial-gradient(circle at 85% 12%,#29486B 0,transparent 36%),linear-gradient(125deg,#1A293D,#0F1722 80%);border:1px solid #334155;border-radius:16px}#sc-home .sc-home-intro:before{content:"";display:block;width:52px;height:2px;margin:0 0 16px;background:#8EC5FF;opacity:.85}#sc-home .sc-home-intro h2{font:600 clamp(28px,5vw,46px)/1.1 Georgia,serif;color:#EAF2FF}#sc-home .sc-home-kicker{font-size:.75rem;letter-spacing:.13em;color:#8EC5FF}#sc-home h2{margin:0 0 12px}#sc-home .panel{margin:0}#sc-home .sc-home-links{display:flex;flex-wrap:wrap;gap:8px}#sc-home .sc-home-links a,#sc-home .sc-home-more{display:inline-block;padding:8px 12px;border:1px solid #334155;border-radius:8px;color:inherit;text-decoration:none}#sc-home .sc-home-main{background:#8EC5FF;color:#0F1722!important;font-weight:700}#sc-home .sc-home-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px}#sc-home .sc-home-head h2{margin:0}#sc-home .sc-home-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(90px,1fr));gap:12px;list-style:none;padding:0;margin:0}#sc-home .sc-home-grid li{min-width:0}#sc-home .sc-home-card{display:flex;flex-direction:column;align-items:center;gap:6px;max-width:112px;margin:0 auto;text-align:center;text-decoration:none;color:inherit;overflow-wrap:anywhere;font-size:.85rem;line-height:1.3}#sc-home .sc-home-card img{width:104px;max-width:100%;height:auto;aspect-ratio:2/3;object-fit:cover;border-radius:6px;background:#202D40}#sc-home .sc-home-card span{max-width:100%}#sc-home .sc-home-card:hover span{text-decoration:underline}#sc-home a:focus-visible{outline:2px solid currentColor;outline-offset:3px}#sc-home .sc-home-collection{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}#sc-home .sc-home-collection a{display:block;border:1px solid #334155;border-radius:10px;padding:14px;color:inherit;text-decoration:none;overflow-wrap:anywhere}#sc-home .sc-home-collection a:first-child{background:#1D3047}#sc-home .sc-home-collection a:last-child{background:#1A2332}@media(max-width:360px){#sc-home .sc-home-grid{grid-template-columns:repeat(auto-fill,minmax(76px,1fr));gap:8px}#sc-home .sc-home-collection{grid-template-columns:1fr}}</style>'
def esc(x):return html.escape(str(x),quote=True)

def choose(root,rows,sheets,episode_pages,updates,limit=8):
    works={r['ID']:r['Русское название'] for _,r in rows}
    from home_timestamps import FIELD,parse
    timestamps={r['ID']:r.get(FIELD) for _,r in rows}
    def work_key(item):
        href=item.get('href','')
        ident=href.removeprefix('/films/').removesuffix('.html')
        dt=parse(timestamps.get(ident) or item.get('key') or item.get('date'))
        return (dt.isoformat(timespec='microseconds') if dt else '',href)
    # Build work candidates from the existing history plus any exact XLSX dates
    # not representable by legacy CSV display formats; never modify the history.
    work_items={x['href']:x for x in updates if x.get('kind')=='work'}
    for ident,value in timestamps.items():
        href='/films/'+ident+'.html'
        if value and href not in work_items:
            dt=parse(value)
            work_items[href]={'kind':'work','href':href,'date':dt.strftime('%d.%m.%Y')}
    updates=sorted(work_items.values(),key=work_key,reverse=True)+[x for x in updates if x.get('kind')!='work']
    ep_parents={}
    for ep in sheets.get('Серии',[]):
        eid=ep.get('ID серии')
        parent=ep.get('ID произведения')
        href=episode_pages.get(eid)
        if href and parent in works:ep_parents.setdefault(href,set()).add(parent)
    result={'work':[],'episode':[]}
    seen=set()
    for item in updates:
        kind=item.get('kind')
        href=item.get('href','')
        if kind not in result or len(result[kind])>=limit or href in seen:continue
        match=re.fullmatch(r'/(films|episodes)/([A-Za-z0-9_-]+)\.html',href)
        if not match or not (root/href.lstrip('/')).is_file():continue
        folder,ident=match.groups()
        if kind=='work' and folder=='films' and ident in works:
            parent=ident
            title=works[parent]
            subtitle=item.get('date','')
        elif kind=='episode' and folder=='episodes' and len(ep_parents.get(href,set()))==1:
            parent=next(iter(ep_parents[href]))
            title=works[parent]
            label=item.get('label','')
            prefix=title+' — '
            subtitle=label[len(prefix):] if label.startswith(prefix) else label
            if not subtitle:continue
        else:continue
        seen.add(href)
        result[kind].append((href,parent,title,subtitle))
        if all(len(x)>=limit for x in result.values()):break
    return result

def shelf(kind,title,items,posters):
    if not items:return ''
    s=f'<section class="panel" id="sc-home-{kind}"><div class="sc-home-head"><h2>{esc(title)}</h2><a class="sc-home-more" href="/updates.html">Все обновления →</a></div><ul class="sc-home-grid">'
    for href,parent,name,subtitle in items:
        src=posters.get(parent,PLACEHOLDER)
        s+=f'<li><a class="sc-home-card" href="{esc(href)}"><img src="{esc(src)}" alt="" width="104" height="156" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=&#39;/assets/posters/placeholder.svg&#39;"><span>{esc(name)}</span><small>{esc(subtitle)}</small></a></li>'
    return s+'</ul></section>'

def apply_home(root,rows,sheets,episode_pages,updates,poster_for=None):
    if root.resolve().name!='public':raise ValueError('Expected generated public folder')
    index=root/'index.html'
    original=index.read_text(encoding='utf-8')
    anchor='<section id="catalog">'
    theme_start='<section class="panem-hero"'
    if original.count(anchor)!=1 or original.count(theme_start)!=1 or original.count('</head>')!=1 or 'id="sc-home"' in original:raise ValueError('Unexpected home anchors')
    pos=original.index(theme_start)
    end=original.index('</section>',pos)+len('</section>')
    s=original[:pos]+original[end:]
    popular=''
    marker='<section class="panel" id="sc-popularity"'
    if marker in s:
        if s.count(marker)!=1:raise ValueError('Duplicate popularity block')
        pos=s.index(marker)
        end=s.index('</section>',pos)+len('</section>')
        popular=s[pos:end]
        s=s[:pos]+s[end:]
    posters=poster_sources(rows,poster_for)
    chosen=choose(root,rows,sheets,episode_pages,updates)
    intro='<section class="sc-home-intro" aria-labelledby="sc-winter-title"><span class="sc-home-kicker">НОВОГОДНЯЯ КОЛЛЕКЦИЯ</span><h2 id="sc-winter-title">Зимние вечера в кадрах</h2><p>Праздничное кино, любимые сериалы и волшебство Нового года.</p><div class="sc-home-links"><a class="sc-home-main" href="/christmas.html">Новогодняя коллекция</a><a href="#search">Перейти к каталогу</a></div><div class="sc-home-links" style="margin-top:12px">'
    for category in CATEGORIES:
        intro+=f'<a href="/?{esc(urlencode({"category":category}))}#search">{esc(category)}</a>'
    intro+='</div></section>'
    collections='<section class="panel"><div class="sc-home-head"><h2>Коллекции</h2><a class="sc-home-more" href="/collections.html">Все коллекции →</a></div><div class="sc-home-collection"><a href="/christmas.html">❄ Новогодняя</a><a href="/hunger-games.html">Голодные игры</a></div></section>'
    block='<div id="sc-home">'+intro+popular+shelf('work','Недавно добавленные',chosen['work'],posters)+shelf('episode','Свежие серии',chosen['episode'],posters)+collections+'</div>'
    result=s.replace(anchor,anchor+block,1).replace('</head>',STYLE+'</head>',1)
    if len(result.encode())-len(original.encode())>25000:raise ValueError('UI10 home size budget exceeded')
    index.write_text(result,encoding='utf-8')
    print('UI10: winter showcase generated; new works',len(chosen['work']),'episode updates',len(chosen['episode']),'UI09 preserved',bool(popular),'added bytes',len(result.encode())-len(original.encode()),flush=True)
