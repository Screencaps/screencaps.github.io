"""UI22: local subscriptions, using confirmed UI14 history and UI17 transfer."""
import hashlib,json,re
from datetime import datetime
from pathlib import Path
from ui14_updates import group_updates, new_signatures

LINK='<link rel="stylesheet" href="/assets/sc-subscriptions.css">'
PANEL="""<section id="sc-subscriptions" class="panel" aria-labelledby="sc-sub-title"><h3 id="sc-sub-title">Мои подписки</h3><p>Подписки сохраняются в этом браузере. Новые записи определяются по подтверждённой истории каталога при посещении сайта; рассылки и фоновых push-уведомлений нет.</p><p id="sc-sub-status" role="status"></p><div class="sc-sub-controls"><label>Категория <select id="sc-sub-category"><option value="">Все категории</option><option>Фильмы</option><option>Сериалы</option><option>Мультфильмы</option><option>Дорамы</option><option>Мультсериалы</option></select></label><button type="button" id="sc-sub-read-all">Отметить все прочитанными</button><label class="sc-sub-check"><input type="checkbox" id="sc-sub-unread" checked> Только непрочитанные</label></div><h4>Отслеживаемые произведения</h4><div id="sc-sub-list"></div><h4>Персональная лента</h4><div id="sc-sub-feed"></div><button type="button" id="sc-sub-more" hidden>Показать ещё</button><noscript>Для работы подписок включите JavaScript.</noscript></section>"""
CSS="""/* UI22: scoped controls, no change to existing library styles. */
[data-sc-sub]{box-sizing:border-box;min-height:44px;max-width:100%;white-space:normal;overflow-wrap:anywhere;font:inherit}
[data-sc-sub][aria-pressed=true]{border-color:#8EC5FF;color:#8EC5FF}
.sc-card-wrap>[data-sc-sub]{font-size:13px;width:100%}
header [data-sc-sub-nav]{display:inline-flex;gap:5px;align-items:center;flex-wrap:wrap;max-width:100%;overflow-wrap:anywhere}
.sc-sub-badge{font-variant-numeric:tabular-nums;font-weight:700}
#sc-subscriptions{min-width:0;max-width:100%;box-sizing:border-box;overflow-wrap:anywhere;margin-top:24px}
#sc-subscriptions [hidden]{display:none!important}
#sc-subscriptions .sc-sub-controls{display:flex;flex-wrap:wrap;gap:10px;align-items:end;margin:12px 0}
#sc-subscriptions label{display:flex;flex-direction:column;gap:5px;min-width:0}
#sc-subscriptions .sc-sub-check{flex-direction:row;align-items:center;min-height:44px}
#sc-subscriptions button,#sc-subscriptions select{min-height:44px;max-width:100%;white-space:normal;overflow-wrap:anywhere;font:inherit}
#sc-subscriptions input[type=checkbox]{width:18px;height:18px}
#sc-sub-list,#sc-sub-feed{display:grid;gap:6px}
.sc-sub-row{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;padding:10px;border:1px solid #40536D;border-radius:8px;min-width:0}
.sc-sub-row>div{flex:1 1 160px;min-width:0}
.sc-sub-row a{color:#D9ECFF;overflow-wrap:anywhere}
.sc-sub-row small{display:block;color:#AFC0D6;margin-top:4px}
.sc-sub-row[data-unread=true]{border-color:#8EC5FF}
#sc-subscriptions :focus-visible,[data-sc-sub]:focus-visible{outline:2px solid #8EC5FF;outline-offset:2px}
@media(max-width:500px){#sc-subscriptions .sc-sub-controls>*{flex:1 1 100%}.sc-sub-row button{max-width:100%}}
"""
def one(s,a,b):
    if s.count(a)!=1:raise ValueError('UI22 unexpected anchor: '+a[:100])
    return s.replace(a,b,1)

def event_index(rows,episodes,episode_pages,items):
    groups=group_updates(rows,episodes,episode_pages,items)
    events={}
    for date,day in groups.items():
        iso=datetime.strptime(date,'%d.%m.%Y').date().isoformat()
        for g in day.values():
            for item,_ in g['entries']:
                ident=g['ident'];href=item['href'];kind=g['kind']
                if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',ident) or not re.fullmatch(r'/(films|episodes)/[A-Za-z0-9_-]+\.html',href):raise ValueError('UI22 invalid entry')
                key=hashlib.sha256(json.dumps([ident,iso,kind,href],separators=(',',':')).encode()).hexdigest()[:24]
                event=[ident,key,iso,kind,href,item['label']]
                if key in events and events[key][:5]!=event[:5]:raise ValueError('UI22 event collision')
                events.setdefault(key,event)
    return {'schema':1,'events':sorted(events.values(),key=lambda e:(e[2],e[0],e[1]),reverse=True)}

# Keep schema-1 event keys and the old endpoint for cached clients.
# Buckets are deterministic for ASCII catalogue IDs; canonical legacy ID matches the client.
SUB_BUCKETS=64
def subscription_bucket(ident):
    ident='MS00058' if ident=='MS00059' else ident
    return sum((i+1)*ord(c) for i,c in enumerate(ident)) % SUB_BUCKETS

def subscription_shards(data):
    groups=[[] for _ in range(SUB_BUCKETS)]
    for event in data['events']:
        groups[subscription_bucket(event[0])].append(event)
    return [{'schema':1,'events':events} for events in groups]

def enhance_page(s):
    s=one(s,'</head>',LINK+'</head>')
    s=one(s,'<section class="sc-lib-transfer">',PANEL+'<section class="sc-lib-transfer">')
    return s

def enhance_script(s,extension):
    anchor='\n})();\n'
    if not s.endswith(anchor) or 'const subKey=' in s:raise ValueError('UI22 unexpected library script')
    # Keep version 2 and accept old files without subscriptions. Merge within existing rollback transaction.
    s=one(s,'watch:x.watch,groups:x.groups};\n if(libFailure', 'watch:x.watch,groups:x.groups,subscriptions:subRead()};\n if(subFailure||libFailure')
    s=one(s,'const imported=libValidate(p),fav=', 'const importedSubs=p.subscriptions===undefined?null:subValidate(p.subscriptions);\n const imported=libValidate(p),fav=')
    s=one(s,"const updates=[[keys.favorites", "const mergedSubs=importedSubs===null?null:subMerge(subRead(),importedSubs);\n if(importedSubs!==null&&subFailure)throw Error('Хранилище подписок недоступно');\n const updates=[[keys.favorites")
    s=one(s,'[libKey,JSON.stringify(merged)]];', '[libKey,JSON.stringify(merged)]];\n if(mergedSubs!==null)updates.push([subKey,JSON.stringify(mergedSubs)]);')
    s=one(s,'libMemory=merged;libRefresh();libStatus(', 'libMemory=merged;libRefresh();subRefresh();libStatus(')
    return s[:-len(anchor)]+'\n'+extension.rstrip()+anchor

def apply_subscriptions(root,rows,episodes,episode_pages,items,extension):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI22 expects public')
    page=root/'library.html';js=root/'sc-library.js';css=root/'assets/sc-subscriptions.css';index=root/'assets/sc-subscription-feed.json'
    for p in (page,js,css,index):
        if p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('UI22 unsafe path')
    if css.exists() or index.exists():raise ValueError('UI22 unexpected assets')
    data=event_index(rows,episodes,episode_pages,items)
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()
    if len(raw)>12000000:raise ValueError('UI22 feed exceeds size budget')
    for event in data['events']:
        if not (root/event[4].lstrip('/')).is_file():raise ValueError('UI22 missing event link')
    html=enhance_page(page.read_text(encoding='utf-8'));script=enhance_script(js.read_text(encoding='utf-8'),extension)
    page.write_text(html,encoding='utf-8');js.write_text(script,encoding='utf-8');css.write_text(CSS,encoding='utf-8');index.write_bytes(raw)
    shard_dir=root/'assets/sc-subscription-shards'
    if shard_dir.exists():raise ValueError('UI22 unexpected shards')
    shard_dir.mkdir()
    sizes=[]
    for i,shard in enumerate(subscription_shards(data)):
        payload=json.dumps(shard,ensure_ascii=False,separators=(',',':')).encode()
        (shard_dir/f'{i}.json').write_bytes(payload)
        sizes.append(len(payload))
    print('UI22 shard sizes:',len(sizes),'shards;',max(sizes),'max bytes;',sum(sizes)//len(sizes),'mean bytes; legacy feed retained',flush=True)
    print('UI22:',len(data['events']),'unique confirmed events from',len(items),'history entries;',len(raw),'index bytes; no new source requests',flush=True)
