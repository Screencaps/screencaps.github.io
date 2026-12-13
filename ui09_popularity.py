"""UI09: aggregate real consented pageviews. No client-side analytics requests."""
import html
import json
import os
import re
import urllib.request
from collections import Counter
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlencode, urlsplit
from zoneinfo import ZoneInfo

COUNTER=114652510
HOST='screencaps.github.io'
API='https://api-metrika.yandex.net/stat/v1/data'
CATEGORIES=('Фильмы','Сериалы','Мультфильмы','Мультсериалы','Дорамы')
LIMIT=10000
MAX_ROWS=200000
def period(now=None):
    today=(now or datetime.now(ZoneInfo('Europe/Moscow'))).astimezone(ZoneInfo('Europe/Moscow')).date()
    return today-timedelta(days=30),today-timedelta(days=1)

def get_report(token,start,end):
    # Only the read-only reporting endpoint; no raw user events or IDs.
    offset=1
    seen=set()
    expected=None
    totals=None
    result=[]
    while True:
        params={'ids':COUNTER,'metrics':'ym:pv:pageviews','dimensions':'ym:pv:URL',
                'date1':start.isoformat(),'date2':end.isoformat(),'accuracy':'full','timezone':'+03:00',
                'filters':"ym:pv:URLDomain=='screencaps.github.io'",
                'sort':'-ym:pv:pageviews,ym:pv:URL','limit':LIMIT,'offset':offset,'include_undefined':'true'}
        req=urllib.request.Request(API+'?'+urlencode(params),headers={'Authorization':'OAuth '+token,'Accept':'application/json'})
        # Do not log request/response contents, tokens, or raw visitor URLs.
        with urllib.request.urlopen(req,timeout=20) as r:
            payload=json.load(r)
        if os.environ.get('SC_METRIKA_DIAGNOSTICS')=='1':
            info={k:payload[k] for k in ('sampled','sample_share','total_rows','total_rows_rounded','data_lag') if type(payload.get(k)) in (bool,int,float)}
            info['row_count']=len(payload['data']) if isinstance(payload.get('data'),list) else None
            info['dates_match']=payload.get('query',{}).get('date1')==start.isoformat() and payload.get('query',{}).get('date2')==end.isoformat()
            info['totals']=payload['totals'] if isinstance(payload.get('totals'),list) and all(type(v) in (int,float) for v in payload['totals']) else None
            info['offset']=offset
            info['contains_sensitive_data']=payload.get('contains_sensitive_data') is True
            info['row_sum']=sum(r['metrics'][0] for r in payload.get('data',[]) if isinstance(r.get('metrics'),list) and len(r['metrics'])==1 and type(r['metrics'][0]) in (int,float))
            info['undefined_rows']=sum(1 for r in payload.get('data',[]) if isinstance(r.get('dimensions'),list) and len(r['dimensions'])==1 and isinstance(r['dimensions'][0],dict) and not r['dimensions'][0].get('name'))
            print('METRIKA SAFE STRUCTURE:',json.dumps(info),flush=True)
        if payload.get('contains_sensitive_data') is not False:
            raise ValueError('Privacy restricted report')
        if payload.get('sampled') is not False or payload.get('sample_share',1)!=1:
            raise ValueError('Sampled report')
        n=payload.get('total_rows')
        if type(n) is not int or not 0<=n<=MAX_ROWS or payload.get('total_rows_rounded',False):
            raise ValueError('Incomplete report')
        if expected is None:expected=n
        if n!=expected:raise ValueError('Report changed during pagination')
        q=payload.get('query',{})
        if q.get('date1')!=start.isoformat() or q.get('date2')!=end.isoformat():
            raise ValueError('Unexpected period')
        data=payload.get('data')
        total=payload.get('totals')
        if not isinstance(data,list) or not isinstance(total,list) or len(total)!=1:
            raise ValueError('Unexpected report structure')
        if totals is None:totals=total
        if total!=totals:raise ValueError('Totals changed')
        if not data and len(result)!=expected:raise ValueError('Truncated report')
        for r in data:
            dims=r['dimensions']
            vals=r['metrics']
            if len(dims)!=1 or len(vals)!=1:raise ValueError('Unexpected row')
            url=dims[0].get('name')
            if url is None:url=''  # Undefined address is counted in totals, never ranked.
            value=vals[0]
            if not isinstance(url,str) or url in seen or type(value) not in (int,float) or not 0<=value<=9007199254740991 or int(value)!=value:
                raise ValueError('Invalid or duplicate row')
            seen.add(url)
            result.append((url,int(value)))
        if len(result)>expected:raise ValueError('Excess rows')
        if len(result)==expected:
            if sum(v for _,v in result)!=totals[0]:raise ValueError('Report totals mismatch')
            return result
        offset+=len(data)

def mappings(rows,sheets,episode_pages,transferred):
    works={r['ID']:(category,r['Русское название']) for category,r in rows}
    eps={}
    for r in sheets.get('Серии',[]):
        eid=r.get('ID серии','')
        parent=r.get('ID произведения','')
        if eid in episode_pages and parent in works:eps[eid]=parent
    for old,(parent,_) in transferred.items():
        if parent in works:eps[old]=parent
    if 'MS00058' in works:
        for i in range(1,44):
            target=f'MS00058-S02E{i:02d}'
            if target in eps:eps[f'MS00059-S01E{i:02d}']='MS00058'
    return works,eps

def match(url,works,eps):
    try:
        u=urlsplit(url)
        if u.scheme not in ('http','https') or u.hostname!=HOST or u.username or u.password or u.port not in (None,80,443):return None
        m=re.fullmatch(r'/(films|episodes)/([A-Za-z0-9_-]+)\.html',u.path)
        if m:
            ident=m[2]
            if m[1]=='episodes':return eps.get(ident)
            if ident=='MS00059':ident='MS00058'
            return ident if ident in works else None
        if u.path not in ('/','/index.html',''):return None
        q=parse_qs(u.query)
        if 'episode' in q:
            if len(q['episode'])!=1 or len(q.get('film',[]))!=1:return None
            ident=q['film'][0]
            if ident=='MS00059':ident='MS00058'
            parent=eps.get(q['episode'][0])
            return parent if parent==ident else None
        if 'film' in q:
            if len(q['film'])!=1:return None
            ident=q['film'][0]
        elif u.fragment.startswith('film/'):
            ident=u.fragment[5:]
        else:return None
        if ident=='MS00059':ident='MS00058'
        return ident if ident in works else None
    except (ValueError,TypeError):
        return None

def rank(report,works,eps):
    counts=Counter()
    for url,n in report:
        ident=match(url,works,eps)
        if ident and n>0:counts[ident]+=n
    ordered=sorted(counts,key=lambda i:(-counts[i],i))
    return {c:[(i,works[i][1],counts[i]) for i in ordered if c=='Все' or works[i][0]==c][:20] for c in ('Все',*CATEGORIES)}

PLACEHOLDER='/assets/posters/placeholder.svg'
STYLE='<style id="sc-popularity-style">#sc-popularity .sc-pop-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(90px,1fr));gap:12px;list-style:none;padding:0;margin:8px 0 16px}#sc-popularity .sc-pop-grid li{min-width:0;margin:0;padding:0;align-self:start}#sc-popularity .sc-pop-card{display:flex;flex-direction:column;align-items:center;gap:6px;max-width:112px;margin:0 auto;text-align:center;color:inherit;text-decoration:none;overflow-wrap:anywhere;font-size:.85rem;line-height:1.25}#sc-popularity .sc-pop-card:hover span{text-decoration:underline}#sc-popularity .sc-pop-card:focus-visible{outline:2px solid currentColor;outline-offset:3px;border-radius:6px}#sc-popularity .sc-pop-card img{display:block;width:104px;max-width:100%;height:auto;aspect-ratio:2/3;object-fit:cover;border-radius:6px;background:#171c26}#sc-popularity .sc-pop-card span{max-width:100%}@media(max-width:360px){#sc-popularity .sc-pop-grid{grid-template-columns:repeat(auto-fill,minmax(76px,1fr));gap:8px}}</style>'

def poster_source(value):
    # Reuse the catalog's own poster URLs, never analytics URLs.
    try:
        if not isinstance(value,str):return PLACEHOLDER
        u=urlsplit(value)
        if u.scheme in ('http','https') and u.hostname and not u.username and not u.password:
            if u.hostname==HOST and re.fullmatch(r'/assets/posters/[A-Za-z0-9_.-]+',u.path) and not u.query and not u.fragment:return u.path
            if u.hostname!=HOST and u.scheme=='https':return value
        if not u.scheme and not u.netloc and re.fullmatch(r'/assets/posters/[A-Za-z0-9_.-]+',u.path) and not u.query and not u.fragment:return u.path
    except (ValueError,TypeError):
        pass
    return PLACEHOLDER

def poster_sources(rows,poster_for=None):
    return {r['ID']:poster_source(poster_for(r) if poster_for else r.get('Постер','')) for _,r in rows}

def render(ranks,posters=None):
    if not ranks['Все']:return ''
    posters=posters or {}
    esc=lambda x:html.escape(str(x),quote=True)
    s='<section class="panel" id="sc-popularity" aria-labelledby="sc-popularity-title"><h2 id="sc-popularity-title">Популярные произведения</h2>'
    for c,items in ranks.items():
        s+=f'<details><summary>{esc("Общий ТОП-20" if c=="Все" else c+" — ТОП-20")}</summary>'
        if items:
            s+='<ul class="sc-pop-grid">'
            for ident,title,_ in items:
                src=esc(poster_source(posters.get(ident,PLACEHOLDER)))
                s+=f'<li><a class="sc-pop-card" href="/films/{esc(ident)}.html"><img src="{src}" alt="" width="104" height="156" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=&#39;/assets/posters/placeholder.svg&#39;"><span>{esc(title)}</span></a></li>'
            s+='</ul>'
        else:s+='<p>Пока нет популярных произведений.</p>'
        s+='</details>'
    return s+'</section>'

def apply_popularity(root,rows,sheets,episode_pages,transferred,poster_for=None):
    if root.resolve().name!='public':raise ValueError('Expected generated public folder')
    token=os.environ.get('SC_METRIKA_READ_TOKEN','').strip()
    if not token:
        print('UI09: analytics access not configured; ranking hidden',flush=True)
        return
    try:
        start,end=period()
        works,eps=mappings(rows,sheets,episode_pages,transferred)
        ranks=rank(get_report(token,start,end),works,eps)
        block=render(ranks,poster_sources(rows,poster_for))
        if not block:
            print('UI09: no eligible views; ranking hidden',flush=True)
            return
        path=root/'index.html'
        s=path.read_text(encoding='utf-8')
        anchor='<nav id="pager" class="pager" aria-label="Страницы каталога"></nav>'
        if s.count(anchor)!=1 or 'id="sc-popularity"' in s:raise ValueError('Unexpected catalog anchor')
        if s.count('</head>')!=1 or 'id="sc-popularity-style"' in s:raise ValueError('Unexpected head anchor')
        path.write_text(s.replace('</head>',STYLE+'</head>',1).replace(anchor,anchor+block,1),encoding='utf-8')
        print('UI09: ranking generated from complete 30-day report',flush=True)
    except Exception as e:
        # Failure must not break the catalog build or expose credentials/URLs.
        print('UI09: ranking hidden; report unavailable or invalid ('+type(e).__name__+')',flush=True)
