"""UI26: credit-name index from published metadata only, no network or identity inference."""
import hashlib,html,re,unicodedata
from collections import Counter,defaultdict
from pathlib import Path
from ui08_speed import TYPES
from ui20_search import ACTOR_KEYS
from ui15_collections import safe_file
from ui23_themes import MAIN,LINK as THEME_LINK
from ui18_share import TAG as SHARE_TAG
SITE='https://screencaps.github.io'
LINK='<link rel="stylesheet" href="/assets/sc-people.css">'
SCRIPT='<script defer src="/assets/sc-people.js"></script>'
HOME_ANCHOR='<a href="/orders.html" data-sc-order-link>Заказать кадры</a>'
HOME_LINK='<a href="/people.html" data-sc-people-link>Актёры и режиссёры</a>'
ROLES={'director':'Режиссёр','actor':'Актёр'}
CSS="""/* UI26 scoped people index and credited works. */
#sc-people,.sc-credit-links{min-width:0;max-width:100%;overflow-wrap:anywhere;color:#EAF2FF}
#sc-people{display:grid;gap:16px}
#sc-people .sc-person-panel,.sc-credit-links{background:#182638;border:1px solid #40536D;border-radius:14px;padding:clamp(12px,3vw,26px)}
#sc-people h1{font:500 clamp(28px,5vw,46px)/1.2 Georgia,serif;letter-spacing:0;margin:8px 0}
#sc-people h2,.sc-credit-links h2{font-size:clamp(19px,3vw,24px);margin:0 0 12px}
#sc-people a,.sc-credit-links a{color:#9AD1FF}
#sc-people .sc-person-controls{display:flex;flex-wrap:wrap;gap:10px;align-items:end}
#sc-people label{display:grid;gap:5px;min-width:0}
#sc-people input,#sc-people select,#sc-people button{font:inherit;box-sizing:border-box;min-height:44px;max-width:100%;min-width:0;background:#101B2A;color:#EAF2FF;border:1px solid #526881;border-radius:8px;padding:8px}
#sc-people .sc-person-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:10px}
#sc-people .sc-person-card{display:flex;gap:10px;align-items:center;background:#101B2A;border:1px solid #40536D;border-radius:10px;padding:12px;text-decoration:none;min-width:0}
#sc-people .sc-person-card:hover{border-color:#8EC5FF}
#sc-people .sc-person-card>div{min-width:0;display:grid;gap:5px}
#sc-people .sc-person-initial{display:grid;place-items:center;background:#29496D;color:#EAF2FF;border-radius:50%;width:44px;height:44px;flex:0 0 44px;font-size:19px;font-weight:700}
#sc-people .sc-person-muted{color:#B7C7DA}
#sc-people .sc-person-work{display:flex;gap:12px;align-items:center;text-decoration:none;min-width:0}
#sc-people .sc-person-work img{width:64px;height:96px;object-fit:contain;background:#101B2A;border-radius:6px;flex:0 0 64px}
#sc-people .sc-person-work div{min-width:0}
#sc-people [hidden]{display:none!important}
.sc-credit-links{margin-top:16px}
.sc-credit-links a{display:inline-flex;min-height:44px;align-items:center;margin:3px 7px 3px 0;padding:6px 10px;border:1px solid #526881;border-radius:8px;text-decoration:none;max-width:100%}
@media(max-width:650px){#sc-people .sc-person-controls>*{flex:1 1 100%}}
"""
def esc(s):return html.escape(str(s),quote=True)
def one(s,a,b):
    if s.count(a)!=1:raise ValueError('UI26 unexpected anchor: '+a[:100])
    return s.replace(a,b,1)
def clean(raw):
    return ' '.join(unicodedata.normalize('NFC',str(raw or '')).split())
def names(raw):
    """Only split explicit list separators; preserve spelling, no transliteration or aliases."""
    good=set();bad=[]
    for part in re.split(r'[,;\n\r]+',str(raw or '')):
        name=clean(part)
        if not name:continue
        low=name.casefold()
        if low in {'-','—','нет','не указано','неизвестно','n/a','none','unknown','null','нет данных','неизвестен','неизвестна'} or not 1<=len(name)<=120 or not any(c.isalpha() for c in name) or any(not(c.isalpha() or unicodedata.category(c).startswith('M') or c in " .-'’‘ʼ‐‑–") for c in name):
            bad.append(name);continue
        good.add(name)
    return sorted(good),bad
def person_id(role,name):
    return role+'-'+hashlib.sha256((role+'\0'+name).encode('utf-8')).hexdigest()[:24]
def index(rows):
    people={};by_work=defaultdict(set);coverage={c:Counter(total=0,director=0,actor=0) for c in TYPES};excluded=[]
    for cat,r in rows:
        ident=r['ID']
        if cat not in TYPES or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',ident):raise ValueError('UI26 invalid work')
        coverage[cat]['total']+=1
        for role,fields in [('director',('Режиссёр',)),('actor',ACTOR_KEYS)]:
            found=set()
            for field in fields:
                good,bad=names(r.get(field,''))
                found.update(good)
                excluded.extend((ident,role,b) for b in bad)
            if found:coverage[cat][role]+=1
            for name in found:
                pid=person_id(role,name)
                p=people.setdefault(pid,{'id':pid,'name':name,'role':role,'works':{}})
                if (p['name'],p['role'])!=(name,role):raise ValueError('UI26 ID collision')
                p['works'][ident]=(cat,r)
                by_work[ident].add(pid)
    return people,by_work,{c:dict(v) for c,v in coverage.items()},excluded
def options(values,first):
    return '<option value="">'+esc(first)+'</option>'+''.join(f'<option value="{esc(v)}">{esc(label)}</option>' for v,label in values)
def directory_body(people,coverage):
    totals={k:sum(v[k] for v in coverage.values()) for k in ('total','director','actor')}
    counts=Counter(p['role'] for p in people.values())
    letters=sorted({p['name'][0].upper() for p in people.values()})
    s=['<section id="sc-people" data-view="directory"><section class="sc-person-panel"><small>SCREENCAPS · ЛЮДИ КИНО</small><h1>Актёры и режиссёры</h1><p>Указатель имён из опубликованных полей каталога. Фильмографии ограничены архивом SCREENCAPS, а не всей карьерой человека.</p><p>Заполнены сведения о режиссёрах у '+str(totals['director'])+' из '+str(totals['total'])+' произведений; об актёрах — у '+str(totals['actor'])+'.</p>']
    if not counts['actor']:s.append('<p>Подтверждённых данных об актёрах пока нет. Пустые карточки не создаются.</p>')
    s.append('<p class="sc-person-muted">Имена сохранены как в каталоге. Совпадение написания не доказывает совпадение личности; разные написания и роли не объединяются без идентификаторов. Фото и биографии не добавляются без источника.</p><p><a href="/">Каталог</a></p><div class="sc-person-controls" hidden><label>Имя<input type="search" id="sc-person-search" maxlength="160" autocomplete="off"></label><label>Роль<select id="sc-person-role">'+options([(k,ROLES[k]) for k in ROLES if counts[k]],'Все роли')+'</select></label><label>Алфавит (первая буква имени)<select id="sc-person-letter">'+options([(x,x) for x in letters],'Все буквы')+'</select></label><button id="sc-person-reset" type="button">Сбросить</button></div><p id="sc-person-count" role="status">Записей имён: '+str(len(people))+'</p></section><section class="sc-person-panel"><div class="sc-person-grid">')
    for pid,p in sorted(people.items(),key=lambda kv:(kv[1]['name'].casefold(),kv[1]['role'],kv[0])):
        name=p['name'];role=p['role']
        s.append(f'<a class="sc-person-card" data-person-id="{pid}" data-role="{role}" data-name="{esc(name)}" data-letter="{esc(name[0].upper())}" href="/people/{pid}.html"><span class="sc-person-initial" aria-hidden="true">{esc(name[0].upper())}</span><div><strong>{esc(name)}</strong><small>{ROLES[role]} · {len(p["works"])} в каталоге</small></div></a>')
    s.append('</div><p id="sc-person-empty"'+(' hidden' if people else '')+'>Нет записей по выбранным параметрам.</p><div class="sc-person-controls" id="sc-person-pages" hidden><button type="button" id="sc-person-prev">Назад</button><span id="sc-person-page" role="status"></span><button type="button" id="sc-person-next">Вперёд</button></div></section></section>')
    return ''.join(s)
def person_body(p,poster_for):
    works=sorted(p['works'].items(),key=lambda kv:(str(kv[1][1].get('Год выпуска','')),kv[1][1]['Русское название'].casefold(),kv[0]),reverse=True)
    years=sorted({str(r.get('Год выпуска','')).strip() for _,(_,r) in works if str(r.get('Год выпуска','')).strip()},reverse=True)
    cats=[c for c in TYPES if any(cat==c for _,(cat,r) in works)]
    s=[f'<section id="sc-people" data-view="person" data-person-id="{p["id"]}"><section class="sc-person-panel"><a href="/people.html">← Все персоны</a><h1>{esc(p["name"])}</h1><p>{ROLES[p["role"]]} · {len(works)} произведений в каталоге</p><p class="sc-person-muted">Фильмография по точному написанию имени в опубликованных данных. Одноимённые люди не различены без идентификатора; разные варианты имени не объединены. Это не полная биография или фильмография.</p><div class="sc-person-controls" hidden><label>Категория<select id="sc-person-category">'+options([(c,c) for c in cats],'Все категории')+'</select></label><label>Год выпуска<select id="sc-person-year">'+options([(y,y) for y in years],'Все годы')+'</select></label><label>Название<input id="sc-person-search" type="search" maxlength="160"></label><button id="sc-person-reset" type="button">Сбросить</button></div><p id="sc-person-count" role="status">Произведений: '+str(len(works))+'</p></section><section class="sc-person-panel"><h2>Фильмография в SCREENCAPS</h2><div class="sc-person-grid">']
    for ident,(cat,r) in works:
        title=r['Русское название'];original=r.get('Оригинальное название','');year=r.get('Год выпуска','');poster=poster_for(r) or '/assets/posters/placeholder.svg'
        s.append(f'<a class="sc-person-card sc-person-work" data-work-id="{ident}" data-category="{esc(cat)}" data-year="{esc(year)}" data-name="{esc(title+" "+original)}" href="/films/{ident}.html"><img src="{esc(poster)}" alt="" width="64" height="96" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=&#39;/assets/posters/placeholder.svg&#39;"><div><strong>{esc(title)}</strong><small>{esc(year)} · {esc(cat)}</small></div></a>')
    s.append('</div><p id="sc-person-empty" hidden>Нет произведений по выбранным параметрам.</p></section></section>')
    return ''.join(s)
def page(template,body,path,title):
    if len(MAIN.findall(template))!=1:raise ValueError('UI26 invalid template')
    s=MAIN.sub(lambda m:m[1]+body+m[2],template,count=1)
    s=one(s,SHARE_TAG,'');s=one(s,THEME_LINK,'')
    title=title+' — SCREENCAPS';desc='Подтверждённые имена и фильмографии в архиве SCREENCAPS.'
    s,n=re.subn(r'<title>.*?</title>',lambda m:'<title>'+esc(title)+'</title>',s,count=1,flags=re.S)
    if n!=1:raise ValueError('UI26 missing title')
    for attr,key,value in [('name','description',desc),('name','robots','noindex,follow'),('property','og:title',title),('property','og:description',desc),('property','og:url',SITE+path),('property','og:image:alt',title)]:
        s,n=re.subn(r'<meta '+attr+'="'+key+r'" content="[^"]*"\s*/?>',lambda m:f'<meta {attr}="{key}" content="{esc(value)}">',s,count=1)
        if n!=1:raise ValueError('UI26 missing '+key)
    s=one(s,'<link rel="canonical" href="'+SITE+'/collections.html">','<link rel="canonical" href="'+SITE+path+'">')
    s=s.replace('href="/collections.html" aria-current="page"','href="/collections.html"')
    return one(s,'</head>',LINK+SCRIPT+'</head>')
def work_links(s,ids,people):
    block='<section class="sc-credit-links"><h2>Персоны в каталоге</h2>'
    for pid in sorted(ids,key=lambda i:(people[i]['role'],people[i]['name'].casefold(),i)):
        p=people[pid]
        block+=f'<a data-sc-person-link="{pid}" href="/people/{pid}.html">{esc(p["name"])} · {ROLES[p["role"]]}</a>'
    block+='<p><a href="/people.html">Все персоны</a></p></section>'
    return one(one(s,'</head>',LINK+'</head>'),'</main>',block+'</main>')
def apply_people(root,rows,poster_for,js):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI26 expects public')
    people,by_work,coverage,excluded=index(rows)
    home=safe_file(root,'index.html');old=home.read_text(encoding='utf-8')
    template=safe_file(root,'collections.html').read_text(encoding='utf-8')
    out={'people.html':page(template,directory_body(people,coverage),'/people.html','Актёры и режиссёры'),'assets/sc-people.css':CSS,'assets/sc-people.js':js}
    for pid,p in people.items():
        if not p['works']:raise ValueError('UI26 empty filmography')
        rel='people/'+pid+'.html';out[rel]=page(template,person_body(p,poster_for),'/'+rel,p['name'])
    changes={}
    for ident,ids in by_work.items():
        p=safe_file(root,'/films/'+ident+'.html');changes[p]=work_links(p.read_text(encoding='utf-8'),ids,people)
    new_home=one(old,HOME_ANCHOR,HOME_ANCHOR+HOME_LINK)
    for rel in out:
        p=root/rel
        if p.exists() or p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('UI26 unsafe output')
    for rel,value in out.items():
        p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value,encoding='utf-8')
    for p,s in changes.items():p.write_text(s,encoding='utf-8')
    home.write_text(new_home,encoding='utf-8')
    print('UI26:',len(rows),'works;',len(people),'credit-name pages;',len(by_work),'linked works;',sum(len(p['works']) for p in people.values()),'credits;',dict(Counter(p['role'] for p in people.values())),'coverage',coverage,'excluded',len(excluded),flush=True)
    for row in excluded[:30]:print('UI26 EXCLUDED:',row,flush=True)
    return people,by_work,coverage,excluded
