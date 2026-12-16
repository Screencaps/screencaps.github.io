"""UI24: statistics from the same build inputs as the published catalogue, no network."""
import html,json,re
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from ui08_speed import TYPES,SERIAL
from ui18_share import TAG as SHARE_TAG
from ui23_themes import MAIN,LINK as THEME_LINK
from ui15_collections import safe_file

SITE='https://screencaps.github.io'
LINK='<link rel="stylesheet" href="/assets/sc-statistics.css">'
SCRIPT='<script defer src="/assets/sc-statistics.js"></script>'
HOME_ANCHOR='<a href="#search">Перейти к каталогу</a>'
HOME_LINK='<a href="/statistics.html" data-sc-stat-link>Статистика архива</a>'
DIMENSIONS={'categories':'Категории','genres':'Жанры','countries':'Страны','years':'Годы выпуска','updates':'Динамика обновлений','fill':'Наполнение сериалов'}
CSS="""/* UI24 isolated statistics page. */
#sc-statistics{display:grid;gap:18px;min-width:0;max-width:100%;overflow-wrap:anywhere;color:#EAF2FF}
#sc-statistics .sc-stat-intro,#sc-statistics .sc-stat-section{background:#182638;border:1px solid #40536D;border-radius:16px;padding:clamp(12px,3vw,28px);min-width:0}
#sc-statistics h1{font:500 clamp(28px,5vw,48px)/1.15 Georgia,serif;margin:8px 0}
#sc-statistics h2{font-size:clamp(20px,3vw,26px);margin:0 0 12px}
#sc-statistics small,#sc-statistics .sc-stat-muted{color:#AFC0D6}
#sc-statistics p{line-height:1.5}
#sc-statistics a{color:#9AD1FF;text-decoration:underline;text-underline-offset:3px}
#sc-statistics .sc-stat-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,160px),1fr));gap:10px}
#sc-statistics .sc-stat-kpi{padding:12px;background:#101B2A;border:1px solid #40536D;border-radius:10px;display:grid;gap:8px}
#sc-statistics .sc-stat-value{font-size:clamp(20px,4vw,32px);font-variant-numeric:tabular-nums;color:#EAF2FF}
#sc-statistics .sc-stat-controls{display:flex;flex-wrap:wrap;gap:12px;align-items:end}
#sc-statistics label{display:flex;flex-direction:column;gap:6px;min-width:0}
#sc-statistics select,#sc-statistics input,#sc-statistics button{min-height:44px;max-width:100%;box-sizing:border-box;font:inherit}
#sc-statistics .sc-stat-charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;min-width:0}
#sc-statistics .sc-stat-bars{display:grid;gap:10px;max-height:430px;overflow:auto;padding:3px}
#sc-statistics .sc-stat-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:5px 10px;align-items:center;min-width:0}
#sc-statistics .sc-stat-track{height:9px;grid-column:1/-1;background:#30445C;border-radius:8px;overflow:hidden}
#sc-statistics .sc-stat-bar{height:100%;background:#8EC5FF;border-radius:8px;display:block}
#sc-statistics .sc-stat-row strong{font-variant-numeric:tabular-nums}
#sc-statistics table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
#sc-statistics th,#sc-statistics td{text-align:left;padding:8px 5px;border-bottom:1px solid #40536D}
#sc-statistics td:not(:first-child),#sc-statistics th:not(:first-child){text-align:right}
#sc-statistics .sc-stat-series-list{max-height:450px;overflow:auto}
#sc-statistics [hidden]{display:none!important}
@media(max-width:700px){#sc-statistics .sc-stat-charts{grid-template-columns:minmax(0,1fr)}#sc-statistics .sc-stat-controls>*{flex:1 1 100%}}
/* Constrain intrinsic grid/table widths on narrow screens without hiding content. */
@media(max-width:700px){
 #sc-statistics{box-sizing:border-box;width:100%;grid-template-columns:minmax(0,1fr)}
 #sc-statistics .sc-stat-intro,#sc-statistics .sc-stat-section,#sc-statistics .sc-stat-kpis,#sc-statistics .sc-stat-kpi,#sc-statistics .sc-stat-bars,#sc-statistics .sc-stat-series-list{box-sizing:border-box;min-width:0;max-width:100%}
 #sc-statistics .sc-stat-kpi{grid-template-columns:minmax(0,1fr)}
 #sc-statistics table{width:100%;max-width:100%;table-layout:fixed}
 #sc-statistics th,#sc-statistics td,#sc-statistics td a,#sc-statistics .sc-stat-row>*{min-width:0;white-space:normal;overflow-wrap:anywhere;word-break:normal}
 #sc-statistics th:first-child{width:45%}
 #sc-statistics .sc-stat-row{grid-template-columns:minmax(0,1fr) minmax(0,auto)}
}
"""
def esc(x):return html.escape(str(x),quote=True)
def one(s,a,b):
    if s.count(a)!=1:raise ValueError('UI24 unexpected anchor: '+a[:100])
    return s.replace(a,b,1)
def tags(s):
    # Same separators as catalog. Deduplicate within a work, case-insensitively.
    return {v.strip().casefold() for v in re.split(r'[,;]',str(s or '')) if v.strip()}
def distribution(counter,chronological=False):
    return [[k,v] for k,v in sorted(counter.items(),key=(lambda x:(x[0]=='Не указано',x[0])) if chronological else (lambda x:(-x[1],x[0])))]
def album_keys(raw,vk_urls):
    result=set()
    for url in vk_urls(raw):
        m=re.fullmatch(r'/album(-?\d+_\d+)/?',urlsplit(url).path,re.I)
        if m:result.add(m[1])
    return result
class CollectionTiles(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.records=[];self.tile=None;self.title=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='a' and 'sc-collection-tile' in a.get('class','').split():
            if self.tile is not None:raise ValueError('UI24 nested collection tile')
            self.tile={'slug':a['data-collection'],'href':a['href'],'count':int(a['data-count']),'total':int(a['data-total']) if 'data-total' in a else None,'title':''}
        if self.tile is not None and tag=='h2':self.title=True
    def handle_data(self,s):
        if self.title:self.tile['title']+=s
    def handle_endtag(self,tag):
        if tag=='h2':self.title=False
        if tag=='a' and self.tile is not None:
            self.records.append(self.tile);self.tile=None
def collection_counts(root):
    p=CollectionTiles();p.feed(safe_file(root,'collections.html').read_text(encoding='utf-8'));p.close()
    if p.tile or not p.records or len({c['slug'] for c in p.records})!=len(p.records):raise ValueError('UI24 invalid collection directory')
    for c in p.records:
        if not c['title'].strip() or not re.fullmatch(r'/[a-z0-9-]+\.html',c['href']) or c['count']<0 or c['total'] is not None and c['total']<c['count']:raise ValueError('UI24 invalid collection count')
        safe_file(root,c['href'])
    return p.records
def calculate(rows,episodes,episode_pages,aliases,special_groups,updates,vk_urls,material_ready,collections):
    by_id={r['ID']:(cat,r) for cat,r in rows}
    if len(by_id)!=len(rows):raise ValueError('UI24 duplicate work')
    serial={ident:[cat,r['Русское название'],0,0] for ident,(cat,r) in by_id.items() if cat in SERIAL}
    albums=defaultdict(set);ep_paths=defaultdict(set);ready_paths=defaultdict(set);specials=Counter()
    for ident,(cat,r) in by_id.items():
        if cat not in SERIAL:albums[cat].update(album_keys(r.get('Альбом ВК'),vk_urls))
    seen=set()
    for ep in episodes:
        eid=ep.get('ID серии');parent=ep.get('ID произведения');href=episode_pages.get(eid)
        if parent not in serial or not href:continue
        if eid in seen:raise ValueError('UI24 duplicate episode')
        seen.add(eid);cat=serial[parent][0];serial[parent][2]+=1
        ep_paths[cat].add(href)
        if material_ready(ep) or eid in aliases:
            serial[parent][3]+=1;ready_paths[cat].add(href)
        if material_ready(ep):albums[cat].update(album_keys(ep.get('Альбом ВК'),vk_urls))
    for parent,groups in special_groups.items():
        if parent not in serial:raise ValueError('UI24 invalid special parent')
        cat=serial[parent][0]
        for items in groups.values():
            for r in items:
                specials[cat]+=1;albums[cat].update(album_keys(r.get('Альбом ВК'),vk_urls))
    if set().union(*ep_paths.values())!=set(episode_pages.values()):raise ValueError('UI24 episode mapping mismatch')
    timeline=[]
    for item in updates:
        d=datetime.strptime(item['date'],'%d.%m.%Y').date()
        if item['category'] not in TYPES or item['kind'] not in ('work','episode'):raise ValueError('UI24 invalid history item')
        timeline.append((d,item['category'],item['kind']))
    def view(c):
        works=[(cat,r) for cat,r in rows if not c or cat==c]
        series=[(ident,*v) for ident,v in serial.items() if not c or v[0]==c]
        cats=[c] if c else TYPES
        category=Counter(cat for cat,r in works)
        genre=Counter();country=Counter();year=Counter()
        for cat,r in works:
            genre.update(tags(r.get('Жанры')) or {'Не указано'})
            country.update(tags(r.get('Страна')) or {'Не указано'})
            y=str(r.get('Год выпуска','')).strip()
            year[y if re.fullmatch(r'[1-9]\d{3}',y) else 'Не указано']+=1
        fill=Counter({'Полностью добавлены':0,'Частично добавлены':0,'Без материалов':0,'Нет списка серий':0})
        for ident,cat,title,total,ready in series:
            fill['Нет списка серий' if not total else 'Полностью добавлены' if total==ready else 'Частично добавлены' if ready else 'Без материалов']+=1
        history={}
        for period in ('day','week','month'):
            for kind in ('all','work','episode'):
                bins=Counter()
                for d,cat,k in timeline:
                    if c and cat!=c or kind!='all' and k!=kind:continue
                    label=d.isoformat() if period=='day' else (d-timedelta(days=d.weekday())).isoformat() if period=='week' else d.strftime('%Y-%m')
                    bins[label]+=1
                history[period+'-'+kind]=distribution(bins,True)
        total=sum(v[3] for v in series);ready=sum(v[4] for v in series)
        return {'works':len(works),'pages':len(set().union(*(ep_paths[k] for k in cats))),'readyPages':len(set().union(*(ready_paths[k] for k in cats))),'episodeSlots':total,'readySlots':ready,'albums':len(set().union(*(albums[k] for k in cats))),'specials':sum(specials[k] for k in cats),'events':sum(v for _,v in history['day-all']),'serials':len(series),
            'categories':[[k,category[k]] for k in TYPES],'genres':distribution(genre),'countries':distribution(country),'years':distribution(year,True),'fill':distribution(fill),'history':history,'series':sorted(series,key=lambda v:(v[2].casefold(),v[0]))}
    views={c:view(c) for c in ('',*TYPES)}
    if sum(views[c]['works'] for c in TYPES)!=len(rows) or views['']['events']!=len(updates):raise ValueError('UI24 totals mismatch')
    return {'schema':1,'generatedAt':datetime.now(timezone.utc).isoformat(),'views':views,'collections':collections}
def number(n):return f'{n:,}'.replace(',',' ')
def percent(n,total):return f'{100*n/total:.1f}'.replace('.',',')+'%' if total else '—'
def bars(values):
    maximum=max((v for _,v in values),default=0) or 1
    return ''.join(f'<div class="sc-stat-row"><span>{esc(label)}</span><strong>{number(n)}</strong><span class="sc-stat-track" aria-hidden="true"><span class="sc-stat-bar" style="width:{100*n/maximum:.4f}%"></span></span></div>' for label,n in values) or '<p>Нет данных</p>'
def chart(key,title,values,note=''):
    return f'<section class="sc-stat-section"><h2>{esc(title)}</h2><p class="sc-stat-muted">{esc(note)}</p><div class="sc-stat-bars" data-stat-chart="{key}" tabindex="0" aria-label="{esc(title)}">{bars(values)}</div></section>'
def kpis(v):
    items=[('works','Произведения'),('pages','Страницы серий'),('readyPages','Страницы серий с материалами'),('albums','Уникальные фотоальбомы'),('events','Записи обновлений'),('specials','Спецвыпуски')]
    return ''.join(f'<div class="sc-stat-kpi"><span>{label}</span><strong class="sc-stat-value" data-stat-kpi="{key}">{number(v[key])}</strong></div>' for key,label in items)
def series_rows(series):
    return ''.join(f'<tr><td><a href="/films/{esc(ident)}.html">{esc(title)}</a><br><small>{esc(cat)}</small></td><td>{number(ready)} / {number(total)}</td><td>{percent(ready,total)}</td></tr>' for ident,cat,title,total,ready in series)
def content(data):
    v=data['views']['']
    out=['<section id="sc-statistics"><section class="sc-stat-intro"><small>SCREENCAPS · STATISTICS</small><h1>SCREENCAPS в цифрах</h1><p>Статистика опубликованного каталога. Показатели рассчитываются при сборке сайта, без новых запросов к источникам.</p><p><a href="/">Каталог</a> · <a href="/updates.html">История обновлений</a> · <a href="/collections.html">Коллекции</a></p><p class="sc-stat-muted">Снимок от <time datetime="'+esc(data['generatedAt'])+'">'+esc(data['generatedAt'][:10])+' UTC</time></p><div class="sc-stat-controls" hidden><label>Категория <select id="sc-stat-category"><option value="">Все категории</option>']
    out.extend(f'<option>{esc(c)}</option>' for c in TYPES)
    out.append('</select></label><label>Период обновлений <select id="sc-stat-period"><option value="day">Дни</option><option value="week">Недели (с понедельника)</option><option value="month">Месяцы</option></select></label><label>Тип обновлений <select id="sc-stat-kind"><option value="all">Все</option><option value="work">Произведения</option><option value="episode">Серии</option></select></label><button type="button" id="sc-stat-reset">Сбросить</button></div><p id="sc-stat-status" role="status"></p><div class="sc-stat-kpis">'+kpis(v)+'</div></section><div class="sc-stat-charts">')
    for key,note in [('categories','Каждое произведение учитывается один раз.'),('genres','Произведение может входить в несколько жанров. Пустое поле — «Не указано».'),('countries','Страны из заполненных полей каталога, без угадывания происхождения.'),('years','Год выпуска, указанный в каталоге; не дата добавления.')]:
        out.append(chart(key,DIMENSIONS[key],v[key],note))
    out.append('</div>'+chart('updates',DIMENSIONS['updates'],v['history']['day-all'],'Записи опубликованной истории с известной датой. Даты без записей не подставляются. Это не число скриншотов.'))
    out.append('<section class="sc-stat-section"><h2>Наполнение сериалов</h2><p>Добавлено <strong id="sc-stat-ready">'+number(v['readySlots'])+'</strong> из <strong id="sc-stat-total">'+number(v['episodeSlots'])+'</strong> учтённых серий · <strong id="sc-stat-percent">'+percent(v['readySlots'],v['episodeSlots'])+'</strong></p><p class="sc-stat-muted">Объединённые серии учитываются в количестве серий по их номерам, но как одна страница. Спецвыпуски отдельно; неизвестный список серий не считается нулевой заполненностью.</p><div class="sc-stat-bars" data-stat-chart="fill" tabindex="0" aria-label="Наполнение сериалов">'+bars(v['fill'])+'</div><h3>По произведениям</h3><label id="sc-stat-series-filter" hidden>Название <input type="search" id="sc-stat-series-search"></label><div class="sc-stat-series-list" tabindex="0" aria-label="Таблица наполнения сериалов"><table><thead><tr><th scope="col">Название</th><th scope="col">Добавлено / всего</th><th scope="col">Доля</th></tr></thead><tbody id="sc-stat-series">'+series_rows(v['series'])+'</tbody></table></div><p id="sc-stat-series-empty"'+(' hidden' if v['series'] else '')+'>Нет сериалов по выбранным параметрам.</p></section>')
    out.append('<section class="sc-stat-section"><h2>Тематические коллекции</h2><p>Фактические счётчики раздела коллекций, без фильтра категории. Новогодняя коллекция считает материалы, остальные — карточки. Суммировать их как уникальные произведения нельзя.</p><table><thead><tr><th scope="col">Коллекция</th><th scope="col">Записей</th></tr></thead><tbody>')
    for c in data['collections']:
        label=number(c['count'])+(' из '+number(c['total']) if c['total'] is not None else '')
        out.append(f'<tr><td><a href="{esc(c["href"])}">{esc(c["title"])}</a></td><td>{label}</td></tr>')
    out.append('</tbody></table></section><section class="sc-stat-section"><h2>Как считаются показатели</h2><p>Фотоальбомы — уникальные идентификаторы VK в опубликованных ссылках фильмов, мультфильмов, серий и спецвыпусков; разные варианты домена не дублируются. Посты без альбома считаются материалами, но не альбомами. Ссылки не означают проверку доступности VK или количество изображений. Пустые и неподтверждённые значения не додумываются.</p></section></section>')
    return ''.join(out)
def page(template,data):
    title='Статистика — SCREENCAPS';desc='Статистика опубликованного каталога, наполнения сериалов, альбомов и истории обновлений.'
    s=MAIN.sub(lambda m:m[1]+content(data)+m[2],template,count=1)
    if len(MAIN.findall(template))!=1:raise ValueError('UI24 invalid template')
    s=one(s,SHARE_TAG,'');s=one(s,THEME_LINK,'')
    s,n=re.subn(r'<title>.*?</title>',lambda m:'<title>'+title+'</title>',s,count=1,flags=re.S)
    if n!=1:raise ValueError('UI24 missing title')
    url=SITE+'/statistics.html'
    for attr,key,value in [('name','description',desc),('name','robots','noindex,follow'),('property','og:title',title),('property','og:description',desc),('property','og:url',url),('property','og:image:alt',title)]:
        s,n=re.subn(r'<meta '+attr+'="'+key+r'" content="[^"]*"\s*/?>',lambda m:f'<meta {attr}="{key}" content="{esc(value)}">',s,count=1)
        if n!=1:raise ValueError('UI24 missing '+key)
    s=one(s,'<link rel="canonical" href="'+SITE+'/collections.html">','<link rel="canonical" href="'+url+'">')
    s=s.replace('href="/collections.html" aria-current="page"','href="/collections.html"')
    # Inline aggregate data only. Escape script-ending sequences, never interpolate HTML in JS.
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return one(s,'</head>',LINK+SCRIPT+'</head>').replace('</body>','<script type="application/json" id="sc-stat-data">'+payload+'</script></body>',1)
def apply_statistics(root,rows,episodes,episode_pages,aliases,special_groups,updates,vk_urls,material_ready,js):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI24 expects public')
    collections=collection_counts(root)
    data=calculate(rows,episodes,episode_pages,aliases,special_groups,updates,vk_urls,material_ready,collections)
    home=safe_file(root,'index.html');old=home.read_text(encoding='utf-8')
    template=safe_file(root,'collections.html').read_text(encoding='utf-8')
    new=one(old,HOME_ANCHOR,HOME_ANCHOR+HOME_LINK)
    outputs={'statistics.html':page(template,data),'assets/sc-statistics.css':CSS,'assets/sc-statistics.js':js}
    for rel in outputs:
        p=root/rel
        if p.exists() or p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('UI24 unsafe output')
    for rel,value in outputs.items():(root/rel).write_text(value,encoding='utf-8')
    home.write_text(new,encoding='utf-8')
    print('UI24:',{k:v for k,v in data['views'][''].items() if isinstance(v,int)},'collections',len(collections),flush=True)
    return data
