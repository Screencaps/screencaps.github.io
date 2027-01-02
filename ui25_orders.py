"""UI25: local request composer, published availability, confirmed service terms only."""
import hashlib,html,json,re
from pathlib import Path
from html.parser import HTMLParser
from datetime import datetime,timezone
from ui08_speed import TYPES,SERIAL
from ui15_collections import safe_file
from ui23_themes import MAIN,LINK as THEME_LINK
from ui18_share import TAG as SHARE_TAG

DEST='https://vk.me/screencaps'
LINK='<link rel="stylesheet" href="/assets/sc-orders.css">'
SCRIPT='<script defer src="/assets/sc-orders.js"></script>'
HOME_ANCHOR='<a href="/statistics.html" data-sc-stat-link>Статистика архива</a>'
HOME_LINK='<a href="/orders.html" data-sc-order-link>Заказать кадры</a>'
SERVICE_ANCHOR='Для оформления заказа перейдите в сообщения сообщества ВКонтакте.</p>'
SERVICE_LINK='<p><a class="vk" data-sc-order-link href="/orders.html">Подготовить заказ</a></p>'
SERVICE_CSS="""/* Service navigation and tariff cards; scoped to the services page. */
main .sc-service-guide{border:1px solid #49515d;border-radius:16px;background:#1a1e26;color:#eef1f6;padding:clamp(16px,3vw,26px);margin:18px 0 28px}
main .sc-service-guide h2{color:#eef1f6;margin:0 0 14px;font-size:22px}
main .sc-service-guide ol{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;margin:12px 0;padding-left:22px;line-height:1.55}
main .sc-service-guide p{color:#c6ccd6;line-height:1.55}
main .sc-service-actions,main .sc-service-nav{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
main .sc-service-actions a,main .sc-service-nav a{display:inline-flex;align-items:center;min-height:44px;padding:9px 14px;border:1px solid #687386;border-radius:8px;color:#e5eaf2!important;text-decoration:none;background:#242a34}
main .sc-service-actions a[data-sc-order-link],main .service-card a.sc-price-pick{background:#a7c7ff;color:#111927!important;font-weight:700;border:1px solid #a7c7ff}
main .service-card a.sc-price-pick{display:flex;align-items:center;justify-content:center;text-align:center;min-height:48px;width:100%;padding:10px;border-radius:8px;text-decoration:none}
main .service-card a.sc-price-pick:hover,main .sc-service-actions a[data-sc-order-link]:hover{background:#c9dcff}
main .service-card a.vk.sc-order-direct{background:transparent!important;color:inherit!important;border:1px solid #79869a;min-height:44px;padding:9px}
main .service-card{min-width:0}
main .service-card .sc-service-condition{line-height:1.55;color:inherit;opacity:.88;font-size:14px}
main .service-grid{grid-template-columns:repeat(auto-fit,minmax(min(245px,100%),1fr))}
main .service-section{scroll-margin-top:24px}
@media(max-width:650px){main .sc-service-guide ol{grid-template-columns:1fr;gap:8px}main .sc-service-actions a{width:100%;justify-content:center}}
"""
SERVICE_GROUPS=(('Фильмы','films'),('Сериалы','series'),('Архив','archive'),('Загрузка в вашу группу','group'),('Видео','video'))
def tariff_key(card):
    return hashlib.sha256('\x1f'.join(card[k] for k in ('group','title','description')).encode('utf-8')).hexdigest()[:16]
def service_rule(c):
    group,title,desc=c['group'],c['title'],c['description']
    price=re.fullmatch(r'([\d \u00a0\u202f]+) ₽',c['price'])
    if not price:return None
    base=int(re.sub(r'\s','',price[1]))
    if base<=0:return None
    if group=='Фильмы' and title=='Заказ фильма':
        bounds={'До 2 часов':(1,120),'От 2 до 2,5 часов':(120,150),'Более 2,5 часов':(151,None)}
        if desc in bounds:
            low,high=bounds[desc]
            return {'kind':'film-tier','base':base,'min':low,'max':high}
    if title=='Заказ фильма' and group in ('Архив','Загрузка в вашу группу'):
        return {'kind':'film-flat','base':base}
    if title=='Заказ 1 серии':
        if group in ('Сериалы','Архив','Загрузка в вашу группу'):
            return {'kind':'episode-unit','base':base,'min':35 if group=='Архив' else 20 if group=='Сериалы' else None}
    if title=='Заказ сезона' and group in ('Сериалы','Загрузка в вашу группу'):
        m=re.fullmatch(r'До (10|24) серий(?: · ваша группа)?',desc)
        if m:return {'kind':'season','base':base,'limit':int(m[1]),'extra':40 if group=='Сериалы' else 50}
    return None

def service_conditions(c):
    group,title=c['group'],c['title']
    rule=service_rule(c)
    if rule and rule['kind']=='season':
        target='в альбом нашей группы, материалы доступны всем участникам' if group=='Сериалы' else 'в вашу группу, независимо от количества участников'
        return f'Пакет на сезон: до {rule["limit"]} серий. Сверх пакета — +{rule["extra"]} ₽ за каждую следующую серию. Загружаем {target}.'
    if title=='Заказ 1 серии' and group=='Сериалы':
        return 'Серия 20–60 минут, загружается в альбом нашей группы и доступна всем участникам. Свыше 60 минут — тариф фильма.'
    if title=='Заказ 1 серии' and group=='Архив':
        return 'Серия 35–60 минут. Архив присылаем в личные сообщения; доступ только заказчику, удаление через 30 дней. Свыше 60 минут — тариф фильма.'
    if group=='Видео' and c['description']=='10–30 минут':
        return 'Видео свыше 10 и до 30 минут включительно, не серии сериалов. Источник — ВКонтакте или YouTube. Материалы передаём архивом.'
    return ''
def enhance_services(s,cards):
    # The published cards remain authoritative: no price or eligibility changes.
    parser=ServiceCards();parser.feed(s);parser.close()
    all_cards=parser.cards
    eligible={tariff_key(c) for c in cards}
    if len(eligible)!=len(cards):raise ValueError('UI25 duplicate tariff keys')
    seen=set()
    pattern=r'<article\b[^>]*class="[^"]*\bservice-card\b[^"]*"[^>]*>.*?</article>'
    matches=list(re.finditer(pattern,s,re.S))
    if len(matches)!=len(all_cards):raise ValueError('UI25 service card markup mismatch')
    for match,card in reversed(list(zip(matches,all_cards))):
        token=tariff_key(card)
        block=match.group(0)
        condition=service_conditions(card)
        if token not in eligible or card['href']!=DEST:
            if condition:
                updated=one(block,'</article>','<small class="sc-service-condition">'+esc(condition)+'</small></article>')
                s=s[:match.start()]+updated+s[match.end():]
            continue
        anchor=re.search(r'<a\b[^>]*href="https://vk\.me/screencaps"[^>]*>Заказать</a>',block)
        if not anchor:raise ValueError('UI25 service direct link missing')
        direct=anchor.group().replace('class="vk"','class="vk sc-order-direct"').replace('>Заказать</a>','>Написать ВКонтакте</a>')
        if direct==anchor.group():raise ValueError('UI25 service direct link mismatch')
        pick=f'<a class="sc-price-pick" data-sc-order-link href="/orders.html?tariff={token}">Выбрать тариф</a>'
        details='<small class="sc-service-condition">'+esc(condition)+'</small>' if condition else ''
        new_block=block[:anchor.start()]+details+pick+direct+block[anchor.end():]
        s=s[:match.start()]+new_block+s[match.end():]
        seen.add(token)
    if seen!=eligible:raise ValueError('UI25 tariff coverage mismatch')
    nav=[]
    for title,slug in SERVICE_GROUPS:
        s=one(s,f'<section class="service-section"><h2>{title}</h2>',f'<section class="service-section" id="service-{slug}"><h2>{title}</h2>')
        nav.append(f'<a href="#service-{slug}">{title}</a>')
    guide='<aside class="sc-service-guide" aria-labelledby="sc-service-guide-title"><h2 id="sc-service-guide-title">Как оформить заказ</h2><ol><li>Выберите услугу и подходящий тариф.</li><li>Укажите фильм, сериал и нужные серии в форме заказа.</li><li>Скопируйте заявку и согласуйте условия в сообщениях ВКонтакте.</li></ol><p>Для коротких видео используйте указанные на карточке ссылки. Условия и сроки подтверждает администратор. Заказы выполняются для материалов, которые разрешено использовать и обрабатывать.</p><div class="sc-service-actions"><a data-sc-order-link href="/orders.html">Подготовить заказ</a><a href="https://vk.me/screencaps" target="_blank" rel="noopener noreferrer">Связаться с нами ВКонтакте</a></div></aside><nav class="sc-service-nav" aria-label="Категории услуг">'+''.join(nav)+'</nav>'
    s=one(s,'Выберите нужную услугу. '+SERVICE_ANCHOR,'Выберите тариф для подготовки заявки или напишите нам напрямую.</p>'+guide)
    return one(s,'</head>','<style>'+SERVICE_CSS+'</style></head>')

CSS="""/* UI25: local order composer */
#sc-orders{display:grid;gap:16px;min-width:0;overflow-wrap:anywhere;color:#EAF2FF}
#sc-orders .sc-order-panel{background:#182638;border:1px solid #40536D;border-radius:16px;padding:clamp(12px,3vw,26px);min-width:0}
#sc-orders h1{font:500 clamp(28px,5vw,46px)/1.2 Georgia,serif;letter-spacing:0;margin:8px 0}
#sc-orders h2{font-size:clamp(19px,3vw,25px);margin:0 0 12px}
#sc-orders a{color:#9AD1FF}
#sc-orders label{display:grid;gap:5px;min-width:0}
#sc-orders input,#sc-orders select,#sc-orders textarea,#sc-orders button{font:inherit;box-sizing:border-box;max-width:100%;min-width:0;min-height:44px;background:#101B2A;color:#EAF2FF;border:1px solid #526881;border-radius:8px;padding:9px}
#sc-orders input[type=checkbox]{width:20px;height:20px;min-height:20px;accent-color:#8EC5FF}
#sc-orders textarea{width:100%;resize:vertical}
#sc-orders .sc-order-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
#sc-orders .sc-order-actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
#sc-orders .sc-order-actions a,#sc-orders .sc-order-actions button{display:inline-flex;min-height:44px;align-items:center;padding:10px 14px;border:1px solid #526881;border-radius:8px;white-space:normal;text-decoration:none}
#sc-orders .sc-order-primary{background:#8EC5FF;color:#101B2A!important;font-weight:700}
#sc-orders .sc-order-list{display:grid;gap:7px;max-height:310px;overflow:auto;margin:10px 0}
#sc-orders .sc-order-list button{text-align:left;white-space:normal;overflow-wrap:anywhere}
#sc-orders .sc-order-list button[aria-pressed=true]{border-color:#8EC5FF;background:#29496D}
#sc-orders .sc-order-episode{display:grid;grid-template-columns:24px minmax(0,1fr) auto;align-items:center;gap:8px;padding:6px;border-bottom:1px solid #40536D;min-height:44px}
#sc-orders .sc-order-episode label{display:block}
#sc-orders .sc-order-muted{color:#B7C7DA}
#sc-orders .sc-order-warning{color:#FFCB8B}
#sc-orders .sc-order-estimate{background:#101B2A;border:1px solid #526881;border-radius:12px;padding:14px;margin:12px 0}
#sc-orders .sc-order-estimate h3{margin:0 0 8px;font-size:18px}
#sc-orders .sc-order-estimate strong{display:block;font-size:clamp(24px,4vw,36px);color:#a7c7ff;margin:8px 0}
#sc-orders .sc-order-estimate p{margin:6px 0;line-height:1.5}
#sc-orders [hidden]{display:none!important}
#sc-orders button:disabled{opacity:.55;cursor:not-allowed}
@media(max-width:650px){#sc-orders .sc-order-fields{grid-template-columns:minmax(0,1fr)}#sc-orders .sc-order-episode{grid-template-columns:24px minmax(0,1fr)}#sc-orders .sc-order-episode a{grid-column:2}}
"""
def esc(v):return html.escape(str(v),quote=True)
def one(s,a,b):
    if s.count(a)!=1:raise ValueError('UI25 unexpected anchor: '+a[:100])
    return s.replace(a,b,1)
class ServiceCards(HTMLParser):
    """Read actual visible service cards, not guessed prices or limits."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.section=False;self.card=None;self.field=None;self.group='';self.cards=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);classes=a.get('class','').split()
        if tag=='section' and 'service-section' in classes:self.section=True;self.group=''
        if self.section and tag=='h2':self.field='group'
        if self.section and tag=='article' and 'service-card' in classes:
            self.card={'group':self.group.strip(),'title':'','description':'','price':'','href':''}
        if self.card is not None:
            if tag in ('h3','p','strong'):self.field={'h3':'title','p':'description','strong':'price'}[tag]
            if tag=='a' and 'vk' in classes:self.card['href']=a.get('href','')
    def handle_data(self,s):
        if self.field=='group':self.group+=s
        elif self.card is not None and self.field in ('title','description','price'):self.card[self.field]+=s
    def handle_endtag(self,tag):
        if tag in ('h2','h3','p','strong'):self.field=None
        if tag=='article' and self.card is not None:
            self.cards.append({k:v.strip() for k,v in self.card.items()});self.card=None
        if tag=='section':self.section=False
def terms(s):
    p=ServiceCards();p.feed(s);p.close()
    cards=[c for c in p.cards if c['href']==DEST and c['group'] in ('Фильмы','Сериалы','Архив','Загрузка в вашу группу')]
    if not cards or any(not c['title'] or not c['description'] or not c['price'] for c in cards):raise ValueError('UI25 service terms unavailable')
    return cards
def build_data(rows,episodes,episode_pages,aliases,special_groups,vk_urls,material_ready,cards):
    works={}
    for cat,r in rows:
        ident=r['ID']
        if ident in works or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',ident):raise ValueError('UI25 invalid work ID')
        works[ident]={'id':ident,'category':cat,'title':r['Русское название'],'original':r.get('Оригинальное название',''),'year':r.get('Год выпуска',''),'duration':r.get('Продолжительность',''),'ready':None if cat in SERIAL else bool(vk_urls(r.get('Альбом ВК','')) or vk_urls(r.get('Пост ВК',''))),'episodes':[],'specials':0}
    seen=set()
    for ep in episodes:
        ident=ep.get('ID серии');parent=ep.get('ID произведения');href=episode_pages.get(ident)
        if not href:continue
        if parent not in works or works[parent]['category'] not in SERIAL or ident in seen or not re.fullmatch(r'/episodes/[A-Za-z0-9_-]+\.html',href):raise ValueError('UI25 invalid episode')
        seen.add(ident)
        season=int(ep['Сезон']);num=int(ep['Номер серии'])
        works[parent]['episodes'].append([season,num,bool(material_ready(ep) or ident in aliases),href])
    if set(seen)!=set(episode_pages):raise ValueError('UI25 episode coverage mismatch')
    for parent,groups in special_groups.items():
        works[parent]['specials']=sum(len(items) for items in groups.values())
        if works[parent]['category'] not in SERIAL and works[parent]['specials']:
            works[parent]['ready']=True
    for w in works.values():
        w['episodes'].sort(key=lambda e:(e[0],e[1]))
        if len({(e[0],e[1]) for e in w['episodes']})!=len(w['episodes']):raise ValueError('UI25 duplicate episode position')
    return {'schema':1,'generatedAt':datetime.now(timezone.utc).isoformat(),'destination':DEST,'works':sorted(works.values(),key=lambda w:(w['title'].casefold(),w['id'])),'terms':[dict(c,key=tariff_key(c),calc=service_rule(c),conditions=service_conditions(c)) for c in cards]}
def body():
    options=''.join(f'<option>{esc(c)}</option>' for c in TYPES)
    return '''<section id="sc-orders"><section class="sc-order-panel"><small>SCREENCAPS · ИНДИВИДУАЛЬНЫЕ ЗАКАЗЫ</small><h1>Заказать скриншоты</h1><p>Подготовьте текст заказа, проверьте материалы каталога и отправьте его самостоятельно в личные сообщения сообщества.</p><p><a href="/services.html">Услуги и действующие цены</a> · <a href="/">Каталог</a></p><p>Оформление заявки не означает её принятия или оплаты. Итоговые условия подтверждает администратор ВКонтакте.</p><noscript><p>Для выбора произведений и подготовки текста включите JavaScript. Вы можете <a href="https://vk.me/screencaps" target="_blank" rel="noopener noreferrer">написать сообществу напрямую</a>.</p></noscript><p id="sc-order-load" role="status">Загрузка формы…</p></section><div id="sc-order-form" hidden><section class="sc-order-panel"><h2>1. Произведение и услуга</h2><div class="sc-order-fields"><label>Категория<select id="sc-order-category">'''+options+'''</select></label><label>Услуга<select id="sc-order-service"><option value="standard">Индивидуальный заказ</option><option value="archive">Архив</option><option value="group">Загрузка в вашу группу</option></select></label><label>Название / оригинальное название<input id="sc-order-search" type="search" maxlength="200" autocomplete="off" placeholder="Начните вводить название"></label><label>Год (для уточнения)<input id="sc-order-year" maxlength="30" autocomplete="off" placeholder="Необязательно"></label></div><p id="sc-order-results-status" role="status"></p><div class="sc-order-list" id="sc-order-results" aria-label="Найденные произведения"></div><label><span><input type="checkbox" id="sc-order-manual"> Моего произведения нет в каталоге / хочу указать название вручную</span></label><div id="sc-order-selected" role="status"></div></section><section class="sc-order-panel" id="sc-order-episode-panel" hidden><h2>2. Сезоны и серии</h2><p id="sc-order-availability"></p><div id="sc-order-known" hidden><label>Сезон<select id="sc-order-season"></select></label><div class="sc-order-actions"><button type="button" id="sc-order-missing">Выбрать недостающие в сезоне</button><button type="button" id="sc-order-all">Выбрать все в сезоне</button><button type="button" id="sc-order-clear">Очистить выбор</button></div><div class="sc-order-list" id="sc-order-episodes" aria-label="Серии выбранного сезона"></div><p id="sc-order-selection" role="status"></p></div><label>Другие сезоны / серии (если нет в списке)<textarea id="sc-order-extra" rows="2" maxlength="400" placeholder="Например, сезон 4, серии 1–5"></textarea></label><p class="sc-order-muted">Ручной список не проверяется автоматически. Совпадение с каталогом и доступность уточняются в переписке.</p></section><section class="sc-order-panel"><h2>3. Условия и пожелания</h2><label>Тариф<select id="sc-order-tariff"><option value="">Уточнить стоимость в переписке</option></select></label><div id="sc-order-terms"></div><div class="sc-order-estimate"><h3>Предварительная стоимость</h3><div class="sc-order-fields"><label id="sc-order-duration-label">Длительность (минут)<input id="sc-order-duration" type="number" min="1" max="10000" step="1" placeholder="Если известна"></label><label id="sc-order-manual-count-label" hidden>Количество серий в одном сезоне (ручной заказ)<input id="sc-order-manual-count" type="number" min="1" max="1000" step="1" placeholder="Например, 11"></label></div><div id="sc-order-estimate" role="status" aria-live="polite"></div></div><p id="sc-order-warning" class="sc-order-warning" role="status"></p><label>Комментарий<textarea id="sc-order-note" rows="3" maxlength="800" placeholder="Уточнения к заказу"></textarea></label></section><section class="sc-order-panel"><h2>4. Готовый текст заказа</h2><label>Предпросмотр<textarea id="sc-order-preview" rows="9" readonly></textarea></label><p id="sc-order-copy-status" role="status"></p><div class="sc-order-actions"><button type="button" id="sc-order-copy" disabled>Скопировать заказ</button><a class="sc-order-primary" id="sc-order-vk" href="https://vk.me/screencaps" target="_blank" rel="noopener noreferrer">Открыть личные сообщения ВК</a></div><p>Вставьте скопированный текст в сообщения сообщества и отправьте его сами. Сайт не передаёт текст заказа во ВКонтакте, не сохраняет его на сервере и не отправляет сообщений автоматически.</p></section></div></section>'''
def page(template,data):
    if len(MAIN.findall(template))!=1:raise ValueError('UI25 invalid template')
    s=MAIN.sub(lambda m:m[1]+body()+m[2],template,count=1)
    s=one(s,SHARE_TAG,'');s=one(s,THEME_LINK,'')
    title='Центр заказов — SCREENCAPS';desc='Подготовка заказа скриншотов для личных сообщений сообщества SCREENCAPS.'
    s,n=re.subn(r'<title>.*?</title>',lambda m:'<title>'+title+'</title>',s,count=1,flags=re.S)
    if n!=1:raise ValueError('UI25 missing title')
    for attr,key,value in [('name','description',desc),('name','robots','noindex,follow'),('property','og:title',title),('property','og:description',desc),('property','og:url','https://screencaps.github.io/orders.html'),('property','og:image:alt',title)]:
        s,n=re.subn(r'<meta '+attr+'="'+key+r'" content="[^"]*"\s*/?>',lambda m:f'<meta {attr}="{key}" content="{esc(value)}">',s,count=1)
        if n!=1:raise ValueError('UI25 missing '+key)
    s=one(s,'<link rel="canonical" href="https://screencaps.github.io/collections.html">','<link rel="canonical" href="https://screencaps.github.io/orders.html">')
    s=s.replace('href="/collections.html" aria-current="page"','href="/collections.html"')
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return one(one(s,'</head>',LINK+SCRIPT+'</head>'),'</body>','<script type="application/json" id="sc-order-data">'+payload+'</script></body>')
ORDER_ANCHOR=re.compile(r'<a\b(?=[^>]*\bid="orderFilm")[^>]*>[^<]+</a>')
def catalog_order_targets(data):
    """Only canonical cards represented in the existing order dataset."""
    targets={}
    for w in data['works']:
        ident=w['id']
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',ident):raise ValueError('UI25 invalid order work ID')
        missing=any(not ep[2] for ep in w['episodes']) if w['category'] in SERIAL else not w['ready']
        targets[f'films/{ident}.html']=(ident,None,missing)
        for ep in w['episodes']:
            href=ep[3]
            match=re.fullmatch(r'/episodes/([A-Za-z0-9_-]{1,150})\.html',href)
            if not match:raise ValueError('UI25 invalid episode order URL')
            rel=href[1:];token=match[1]
            old=targets.get(rel)
            if old and old[:2]!=(ident,token):raise ValueError('UI25 episode order ownership mismatch')
            targets[rel]=(ident,token,(old[2] if old else False) or not ep[2])
    return targets

def link_catalog_order(s,ident,episode,missing):
    anchors=list(ORDER_ANCHOR.finditer(s))
    if len(anchors)!=1:raise ValueError('UI25 expected precisely one existing order action')
    anchor=anchors[0].group()
    if anchor.count('href="'+DEST+'"')!=1:raise ValueError('UI25 original order destination mismatch')
    href='/orders.html?work='+ident+('&amp;episode='+episode if episode else '')
    label=('Заказать недостающие кадры серии' if missing else 'Заказать кадры серии') if episode else ('Заказать недостающие кадры' if missing else 'Заказать кадры')
    new=anchor.replace('href="'+DEST+'"','href="'+href+'"',1).replace(' target="_blank"','').replace(' rel="noopener noreferrer"','')
    new=re.sub(r'>[^<]+</a>$',lambda _: '>'+label+'</a>',new)
    return one(s,anchor,new)

def apply_catalog_order_links(root,data):
    targets=catalog_order_targets(data)
    for rel,args in targets.items():
        path=safe_file(root,rel)
        old=path.read_text(encoding='utf-8')
        path.write_text(link_catalog_order(old,*args),encoding='utf-8')
    return len(targets)

def apply_orders(root,rows,episodes,episode_pages,aliases,special_groups,vk_urls,material_ready,js):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI25 expects public')
    home=safe_file(root,'index.html');services=safe_file(root,'services.html')
    h=home.read_text(encoding='utf-8');s=services.read_text(encoding='utf-8')
    data=build_data(rows,episodes,episode_pages,aliases,special_groups,vk_urls,material_ready,terms(s))
    template=safe_file(root,'collections.html').read_text(encoding='utf-8')
    new_h=one(h,HOME_ANCHOR,HOME_ANCHOR+HOME_LINK);new_s=enhance_services(s,terms(s))
    outputs={'orders.html':page(template,data),'assets/sc-orders.css':CSS,'assets/sc-orders.js':js}
    for rel in outputs:
        p=root/rel
        if p.exists() or p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('UI25 unsafe output')
    for rel,value in outputs.items():(root/rel).write_text(value,encoding='utf-8')
    home.write_text(new_h,encoding='utf-8');services.write_text(new_s,encoding='utf-8')
    linked=apply_catalog_order_links(root,data)
    print('UI25: contextual order links on',linked,'canonical cards',flush=True)
    print('UI25:',len(data['works']),'works;',sum(len(w['episodes']) for w in data['works']),'episode positions;',len(data['terms']),'published service terms; destination',DEST,flush=True)
    return data
