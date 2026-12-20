"""UI25: local request composer, published availability, confirmed service terms only."""
import html,json,re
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
    return {'schema':1,'generatedAt':datetime.now(timezone.utc).isoformat(),'destination':DEST,'works':sorted(works.values(),key=lambda w:(w['title'].casefold(),w['id'])),'terms':cards}
def body():
    options=''.join(f'<option>{esc(c)}</option>' for c in TYPES)
    return '''<section id="sc-orders"><section class="sc-order-panel"><small>SCREENCAPS · ИНДИВИДУАЛЬНЫЕ ЗАКАЗЫ</small><h1>Заказать скриншоты</h1><p>Подготовьте текст заказа, проверьте материалы каталога и отправьте его самостоятельно в личные сообщения сообщества.</p><p><a href="/services.html">Услуги и действующие цены</a> · <a href="/">Каталог</a></p><p>Оформление заявки не означает её принятия или оплаты. Итоговые условия подтверждает администратор ВКонтакте.</p><noscript><p>Для выбора произведений и подготовки текста включите JavaScript. Вы можете <a href="https://vk.me/screencaps" target="_blank" rel="noopener noreferrer">написать сообществу напрямую</a>.</p></noscript><p id="sc-order-load" role="status">Загрузка формы…</p></section><div id="sc-order-form" hidden><section class="sc-order-panel"><h2>1. Произведение и услуга</h2><div class="sc-order-fields"><label>Категория<select id="sc-order-category">'''+options+'''</select></label><label>Услуга<select id="sc-order-service"><option value="standard">Индивидуальный заказ</option><option value="archive">Архив</option><option value="group">Загрузка в вашу группу</option></select></label><label>Название / оригинальное название<input id="sc-order-search" type="search" maxlength="200" autocomplete="off" placeholder="Начните вводить название"></label><label>Год (для уточнения)<input id="sc-order-year" maxlength="30" autocomplete="off" placeholder="Необязательно"></label></div><p id="sc-order-results-status" role="status"></p><div class="sc-order-list" id="sc-order-results" aria-label="Найденные произведения"></div><label><span><input type="checkbox" id="sc-order-manual"> Моего произведения нет в каталоге / хочу указать название вручную</span></label><div id="sc-order-selected" role="status"></div></section><section class="sc-order-panel" id="sc-order-episode-panel" hidden><h2>2. Сезоны и серии</h2><p id="sc-order-availability"></p><div id="sc-order-known" hidden><label>Сезон<select id="sc-order-season"></select></label><div class="sc-order-actions"><button type="button" id="sc-order-missing">Выбрать недостающие в сезоне</button><button type="button" id="sc-order-all">Выбрать все в сезоне</button><button type="button" id="sc-order-clear">Очистить выбор</button></div><div class="sc-order-list" id="sc-order-episodes" aria-label="Серии выбранного сезона"></div><p id="sc-order-selection" role="status"></p></div><label>Другие сезоны / серии (если нет в списке)<textarea id="sc-order-extra" rows="2" maxlength="400" placeholder="Например, сезон 4, серии 1–5"></textarea></label><p class="sc-order-muted">Ручной список не проверяется автоматически. Совпадение с каталогом и доступность уточняются в переписке.</p></section><section class="sc-order-panel"><h2>3. Условия и пожелания</h2><div id="sc-order-terms"></div><p id="sc-order-warning" class="sc-order-warning" role="status"></p><label>Комментарий<textarea id="sc-order-note" rows="3" maxlength="800" placeholder="Уточнения к заказу"></textarea></label></section><section class="sc-order-panel"><h2>4. Готовый текст заказа</h2><label>Предпросмотр<textarea id="sc-order-preview" rows="9" readonly></textarea></label><p id="sc-order-copy-status" role="status"></p><div class="sc-order-actions"><button type="button" id="sc-order-copy" disabled>Скопировать заказ</button><a class="sc-order-primary" id="sc-order-vk" href="https://vk.me/screencaps" target="_blank" rel="noopener noreferrer">Открыть личные сообщения ВК</a></div><p>Вставьте скопированный текст в сообщения сообщества и отправьте его сами. Сайт не передаёт текст заказа во ВКонтакте, не сохраняет его на сервере и не отправляет сообщений автоматически.</p></section></div></section>'''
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
def apply_orders(root,rows,episodes,episode_pages,aliases,special_groups,vk_urls,material_ready,js):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI25 expects public')
    home=safe_file(root,'index.html');services=safe_file(root,'services.html')
    h=home.read_text(encoding='utf-8');s=services.read_text(encoding='utf-8')
    data=build_data(rows,episodes,episode_pages,aliases,special_groups,vk_urls,material_ready,terms(s))
    template=safe_file(root,'collections.html').read_text(encoding='utf-8')
    new_h=one(h,HOME_ANCHOR,HOME_ANCHOR+HOME_LINK);new_s=one(s,SERVICE_ANCHOR,SERVICE_ANCHOR+SERVICE_LINK)
    outputs={'orders.html':page(template,data),'assets/sc-orders.css':CSS,'assets/sc-orders.js':js}
    for rel in outputs:
        p=root/rel
        if p.exists() or p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('UI25 unsafe output')
    for rel,value in outputs.items():(root/rel).write_text(value,encoding='utf-8')
    home.write_text(new_h,encoding='utf-8');services.write_text(new_s,encoding='utf-8')
    print('UI25:',len(data['works']),'works;',sum(len(w['episodes']) for w in data['works']),'episode positions;',len(data['terms']),'published service terms; destination',DEST,flush=True)
    return data
