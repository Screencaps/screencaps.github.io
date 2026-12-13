"""UI14: presentation-only update feed and removal of the duplicate home list."""
import html
import re
from collections import Counter
from pathlib import Path
from ui09_popularity import poster_sources,PLACEHOLDER

LINK='<link rel="stylesheet" href="/assets/sc-updates.css">'
SCRIPT='<script src="/assets/sc-updates.js"></script>'
HOME=re.compile(r'<section class="panel recent" id="recent" hidden>.*?</section>',re.S)
HOME_JS=re.compile(r'const scUpdates=[^\n]*?;function recent\(\)\{[^\n]*\}(?=\r?\n)')
OLD_COUNT='<p id="updateCount" aria-live="polite"></p>'
OLD_EMPTY='<p id="updateEmpty" hidden>'
OLD_SCRIPT=re.compile(r'<script>function filterUpdates\(\)\{.*?</script>',re.S)
OLD_DAY=re.compile(r'<section class="panel update-day"><h3>([^<]*)</h3>(.*?)</section>',re.S)
OLD_ROW=re.compile(r'<article class="update-row" data-kind="([^"]*)" data-category="([^"]*)"><small>[^<]*</small><a href="([^"]*)">([^<]*)</a></article>')
ENTRY=re.compile(r'<a class="sc-update-entry" data-sc-update-entry="1" href="([^"]*)" aria-label="([^"]*)">')
DAY=re.compile(r'<section class="panel update-day" data-date="([^"]*)">')
GROUP=re.compile(r'<article class="update-row sc-update-group" data-kind="([^"]*)" data-category="([^"]*)" data-count="(\d+)">')
PATH=re.compile(r'/films/([A-Za-z0-9_-]+)\.html')
EP_PATH=re.compile(r'/episodes/[A-Za-z0-9_-]+\.html')
CSS="""/* UI14 only: full history, compact groups and accessible filters. */
.update-controls{align-items:end;gap:12px}
.update-controls label{display:flex;flex-direction:column;gap:5px;min-width:0}
.update-controls select{max-width:100%;min-height:44px}
#sc-update-feed{display:grid;gap:16px;min-width:0}
#sc-update-feed .update-day{margin:0;padding:clamp(10px,2.4vw,24px);min-width:0}
#sc-update-feed .update-day>h3{font-size:clamp(18px,3vw,24px);margin:0 0 12px;color:#EAF2FF}
#sc-update-feed .sc-update-group{display:grid;grid-template-columns:76px minmax(0,1fr);align-items:start;gap:14px;padding:14px 0;border-bottom:1px solid #334155;min-width:0}
#sc-update-feed .sc-update-group:last-child{border-bottom:0}
#sc-update-feed .sc-update-poster{display:block;width:100%;height:auto;aspect-ratio:2/3;object-fit:contain;background:#202D40;border-radius:8px}
#sc-update-feed .sc-update-body{min-width:0;overflow-wrap:anywhere;display:grid;gap:6px}
#sc-update-feed .sc-update-title{font-size:clamp(16px,2.6vw,20px);color:#EAF2FF;margin:0}
#sc-update-feed .sc-update-title a{color:inherit;text-decoration:none}
#sc-update-feed .sc-update-meta{font-size:13px;color:#C3D2E5}
#sc-update-feed .sc-update-links{display:flex;flex-wrap:wrap;gap:8px}
#sc-update-feed .sc-update-entry{display:inline-flex;align-items:center;min-height:44px;padding:6px 10px;border:1px solid #40536D;background:#202D40;border-radius:8px;color:#D9ECFF;text-decoration:none;font-size:14px;max-width:100%;overflow-wrap:anywhere}
#sc-update-feed .sc-update-entry:hover,#sc-update-feed .sc-update-title a:hover{color:#8EC5FF;text-decoration:underline}
#sc-update-feed a:focus-visible,#sc-update-pages button:focus-visible{outline:2px solid #8EC5FF;outline-offset:3px}
#sc-update-pages{display:flex;gap:10px;flex-wrap:wrap;align-items:center;justify-content:center;margin:20px 0}
#sc-update-pages button{min-height:44px}
#sc-update-pages button:disabled{opacity:.5;cursor:default}
#sc-update-feed [hidden],#sc-update-pages[hidden],#updateEmpty[hidden]{display:none!important}
@media(max-width:600px){.update-controls label{flex:1 1 100%}#sc-update-feed .sc-update-group{grid-template-columns:54px minmax(0,1fr);gap:10px}#sc-update-feed .sc-update-entry{padding:6px 8px}}
"""
JS="""(function(){
'use strict';
const feed=document.getElementById('sc-update-feed'),kind=document.getElementById('updateKind'),category=document.getElementById('updateCategory'),count=document.getElementById('updateCount'),empty=document.getElementById('updateEmpty'),nav=document.getElementById('sc-update-pages'),prev=document.getElementById('sc-update-prev'),next=document.getElementById('sc-update-next'),status=document.getElementById('sc-update-page');
if(!feed||!kind||!category||!count||!empty||!nav||!prev||!next||!status)return;
const days=Array.from(feed.querySelectorAll('.update-day'));
const rows=Array.from(feed.querySelectorAll('.sc-update-group'));
const pageSize=40;
let page=0,matched=[];
function show(){
  const pages=Math.max(1,Math.ceil(matched.length/pageSize));
  page=Math.max(0,Math.min(page,pages-1));
  const visible=new Set(matched.slice(page*pageSize,(page+1)*pageSize));
  for(const row of rows)row.hidden=!visible.has(row);
  for(const day of days)day.hidden=!Array.from(day.querySelectorAll('.sc-update-group')).some(r=>visible.has(r));
  const total=matched.reduce((n,r)=>n+Number(r.dataset.count),0);
  count.textContent='Обновлений: '+total+' · Групп: '+matched.length;
  empty.hidden=matched.length!==0;
  nav.hidden=pages<=1;
  status.textContent='Страница '+(page+1)+' из '+pages;
  prev.disabled=page===0;next.disabled=page+1>=pages;
}
function filter(){
  page=0;
  matched=rows.filter(r=>(!kind.value||r.dataset.kind===kind.value)&&(!category.value||r.dataset.category===category.value));
  show();
}
kind.addEventListener('change',filter);category.addEventListener('change',filter);
prev.addEventListener('click',()=>{page--;show();count.scrollIntoView({block:'start'});});
next.addEventListener('click',()=>{page++;show();count.scrollIntoView({block:'start'});});
filter();
})();"""

def esc(x):return html.escape(str(x),quote=True)
def unesc(x):return html.unescape(x)

def signature(item):
    return tuple(item[k] for k in ('date','kind','category','href','label'))

def old_signatures(s):
    out=[]
    for day,body in OLD_DAY.findall(s):
        matches=OLD_ROW.findall(body)
        if ''.join(m[0] for m in OLD_ROW.finditer(body))!=body:raise ValueError('UI14 unexpected legacy row')
        out.extend((unesc(day),*(unesc(v) for v in m)) for m in matches)
    return Counter(out)

def remove_recent(s):
    if s.count('id="recent"')!=1 or s.count('function recent(){')!=1:raise ValueError('UI14 unexpected home anchors')
    s,n=HOME.subn('',s)
    if n!=1:raise ValueError('UI14 missing old home list')
    s,n=HOME_JS.subn('function recent(){}',s)
    if n!=1:raise ValueError('UI14 missing old home handler')
    if 'recentItems' in s or 'showRecent' in s or 'const scUpdates=' in s:raise ValueError('UI14 old home handler remains')
    return s

def group_updates(rows,episodes,episode_pages,items):
    works={r['ID']:(cat,r) for cat,r in rows}
    ep_map={}
    for ep in episodes:
        href=episode_pages.get(ep.get('ID серии'))
        ident=ep.get('ID произведения')
        season=ep.get('Сезон','')
        if href and ident in works and str(season).isdigit():
            ep_map.setdefault(href,set()).add((ident,int(season)))
    days={}
    for i,item in enumerate(items):
        date=item['date'];kind=item['kind'];href=item['href'];cat=item['category']
        if kind=='work':
            m=PATH.fullmatch(href)
            if not m or m[1] not in works:raise ValueError('UI14 unknown work')
            ident=m[1];season=None;short='Открыть произведение'
            key=(kind,i)
        elif kind=='episode':
            if not EP_PATH.fullmatch(href):raise ValueError('UI14 unexpected episode link')
            candidates=[]
            for ident0,season0 in ep_map.get(href,set()):
                category,row=works[ident0]
                prefix=row['Русское название']+' — сезон '
                label=item['label']
                if category!=cat or not label.startswith(prefix):continue
                m=re.fullmatch(r'(\d+), (серия \d+|серии \d+–\d+)',label[len(prefix):])
                if m and int(m[1])==season0:candidates.append((ident0,season0,m[2]))
            if len(candidates)!=1:raise ValueError('UI14 ambiguous episode parent/season')
            ident,season,short=candidates[0]
            short=short.capitalize()
            key=(kind,ident,season)
        else:raise ValueError('UI14 unknown update type')
        category,row=works[ident]
        if category!=cat:raise ValueError('UI14 category mismatch')
        group=days.setdefault(date,{}).setdefault(key,dict(kind=kind,category=cat,ident=ident,season=season,title=row['Русское название'],entries=[]))
        group['entries'].append((item,short))
    return days

def render(days,posters):
    out=['<div id="sc-update-feed">']
    for date,groups in days.items():
        out.append(f'<section class="panel update-day" data-date="{esc(date)}"><h3>{esc(date)}</h3>')
        for g in groups.values():
            kind,cat,ident,season,title=(g[k] for k in ('kind','category','ident','season','title'))
            entries=g['entries']
            if kind=='episode':
                entries=sorted(entries,key=lambda x:int(re.search(r'\d+',x[1])[0]))
            src=posters.get(ident,PLACEHOLDER)
            meta='Новое произведение' if kind=='work' else f'Сезон {season} · Обновлений: {len(entries)}'
            out.append(f'<article class="update-row sc-update-group" data-kind="{esc(kind)}" data-category="{esc(cat)}" data-count="{len(entries)}"><img class="sc-update-poster" src="{esc(src)}" alt="" width="76" height="114" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=&#39;/assets/posters/placeholder.svg&#39;"><div class="sc-update-body"><small class="sc-update-meta">{esc(cat)} · {esc(meta)}</small><h4 class="sc-update-title"><a href="/films/{esc(ident)}.html">{esc(title)}</a></h4><div class="sc-update-links">')
            for item,short in entries:
                text=item['label'] if kind=='work' else short
                out.append(f'<a class="sc-update-entry" data-sc-update-entry="1" href="{esc(item["href"])}" aria-label="{esc(item["label"])}">{esc(text)}</a>')
            out.append('</div></div></article>')
        out.append('</section>')
    out.append('</div>')
    return ''.join(out)

def new_signatures(s):
    # Parse only generated entry markers, not additional parent-card links.
    start=s.index('<div id="sc-update-feed">')
    end=s.index('<nav id="sc-update-pages"',start)
    block=s[start:end]
    out=[]
    date=None;kind=None;cat=None;n=0;expected=0
    tokens=re.compile('|'.join((DAY.pattern,GROUP.pattern,ENTRY.pattern)))
    for m in tokens.finditer(block):
        if m[1] is not None:
            date=unesc(m[1])
        elif m[2] is not None:
            if n!=expected:raise ValueError('UI14 group count mismatch')
            kind,cat=unesc(m[2]),unesc(m[3]);expected=int(m[4]);n=0
        else:
            if date is None or kind is None:raise ValueError('UI14 entry outside group')
            out.append((date,kind,cat,unesc(m[5]),unesc(m[6])));n+=1
    if n!=expected:raise ValueError('UI14 final group count mismatch')
    return Counter(out)

def enhance_updates(s,days,posters,items):
    expected=Counter(signature(i) for i in items)
    if old_signatures(s)!=expected:raise ValueError('UI14 legacy history mismatch')
    if s.count(OLD_COUNT)!=1 or s.count(OLD_EMPTY)!=1 or s.count('</head>')!=1 or LINK in s:raise ValueError('UI14 unexpected history anchors')
    a=s.index(OLD_COUNT)+len(OLD_COUNT);b=s.index(OLD_EMPTY,a)
    nav='<nav id="sc-update-pages" aria-label="Страницы обновлений" hidden><button type="button" id="sc-update-prev">← Назад</button><span id="sc-update-page" aria-live="polite"></span><button type="button" id="sc-update-next">Вперёд →</button></nav>'
    result=s[:a]+render(days,posters)+nav+s[b:]
    result,n=OLD_SCRIPT.subn(SCRIPT,result)
    if n!=1:raise ValueError('UI14 unexpected old filter')
    result=result.replace('</head>',LINK+'</head>',1)
    if new_signatures(result)!=expected:raise ValueError('UI14 history lost or altered')
    return result

def apply_updates(root,rows,episodes,episode_pages,items,poster_for):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI14 expects public')
    for rel in ('index.html','updates.html','assets/sc-updates.css','assets/sc-updates.js'):
        path=root/rel
        if path.is_symlink() or not path.resolve().is_relative_to(root):raise ValueError('UI14 unsafe path')
    css=root/'assets/sc-updates.css';js=root/'assets/sc-updates.js'
    if css.exists() or js.exists():raise ValueError('UI14 unexpected assets')
    home=root/'index.html';updates=root/'updates.html'
    home_new=remove_recent(home.read_text(encoding='utf-8'))
    days=group_updates(rows,episodes,episode_pages,items)
    posters=poster_sources(rows,poster_for)
    new=enhance_updates(updates.read_text(encoding='utf-8'),days,posters,items)
    for item in items:
        target=root/item['href'].lstrip('/')
        if not target.is_file() or not target.resolve().is_relative_to(root):raise ValueError('UI14 missing history link')
    home.write_text(home_new,encoding='utf-8');updates.write_text(new,encoding='utf-8')
    css.write_text(CSS,encoding='utf-8');js.write_text(JS,encoding='utf-8')
    print(f'UI14: {len(items)} history entries, {sum(len(g) for g in days.values())} groups, {len(days)} dates; duplicate home block removed',flush=True)
