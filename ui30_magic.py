"""Christmas 2026 editorial theme, generated from the existing published catalogue."""
from pathlib import Path
import base64, html, re, unicodedata
from urllib.parse import urlencode

PAGE='/collection-harry-potter.html'
ART='/assets/sc-magic-banner.webp'
SOURCE='https://press.wbd.com/us/media-release/hbo-original-series-harry-potter-and-philosophers-stone-debut-around-world-christmas'
# Match exact original title and year; never create catalog IDs or guess another adaptation.
FILMS=[
    ('2001','Гарри Поттер и философский камень',("Harry Potter and the Sorcerer's Stone","Harry Potter and the Philosopher's Stone")),
    ('2002','Гарри Поттер и Тайная комната',('Harry Potter and the Chamber of Secrets',)),
    ('2004','Гарри Поттер и узник Азкабана',('Harry Potter and the Prisoner of Azkaban',)),
    ('2005','Гарри Поттер и Кубок огня',('Harry Potter and the Goblet of Fire',)),
    ('2007','Гарри Поттер и Орден Феникса',('Harry Potter and the Order of the Phoenix',)),
    ('2009','Гарри Поттер и Принц-полукровка',('Harry Potter and the Half-Blood Prince',)),
    ('2010','Гарри Поттер и Дары Смерти: Часть I',('Harry Potter and the Deathly Hallows - Part 1',)),
    ('2011','Гарри Поттер и Дары Смерти: Часть II',('Harry Potter and the Deathly Hallows - Part 2',)),
]
BEASTS=[
    ('2016','Фантастические твари и где они обитают',('Fantastic Beasts and Where to Find Them',)),
    ('2018','Фантастические твари: Преступления Грин-де-Вальда',('Fantastic Beasts: The Crimes of Grindelwald',)),
    ('2022','Фантастические твари: Тайны Дамблдора',('Fantastic Beasts: The Secrets of Dumbledore',)),
]
SPECIAL=('2022','Гарри Поттер 20 лет спустя: Возвращение в Хогвартс',('Harry Potter 20th Anniversary: Return to Hogwarts',))
SERIES=('2026','Гарри Поттер и философский камень',('Harry Potter',"Harry Potter and the Philosopher's Stone"))
def esc(x):return html.escape(str(x),quote=True)
def norm(x):return ''.join(ch for ch in unicodedata.normalize('NFKC',str(x)).casefold() if ch.isalnum())
def match(rows,slot,category):
    year,_,aliases=slot
    keys={norm(x) for x in aliases}
    candidates=[r for cat,r in rows if cat==category and str(r.get('Год выпуска',''))==year and norm(r.get('Оригинальное название','')) in keys and str(r.get('Статус','')).casefold()=='опубликовано']
    return candidates[0] if len(candidates)==1 else None
def resolve(root,rows):
    def get(slot,cat):
        r=match(rows,slot,cat)
        if r and re.fullmatch(r'[A-Za-z0-9_-]+',r.get('ID','')) and (root/'films'/f"{r['ID']}.html").is_file():return r
        return None
    return (get(SERIES,'Сериалы'),[(slot,get(slot,'Фильмы')) for slot in FILMS],[(slot,get(slot,'Фильмы')) for slot in BEASTS],[(SPECIAL,get(SPECIAL,'Фильмы'))])
def link(r):return '/films/'+r['ID']+'.html'
def hero(home=False):
    title='<h2 id="sc-magic-title">Гарри Поттер</h2>' if home else '<h1 id="sc-magic-title">Гарри Поттер</h1>'
    actions=f'<a class="sc-magic-button" href="{PAGE}">Открыть коллекцию →</a><a class="sc-magic-secondary" href="#search">Каталог</a>' if home else '<a class="sc-magic-button" href="#sc-magic-premiere">Новый сериал →</a><a class="sc-magic-secondary" href="#sc-magic-films">Все фильмы</a>'
    categories=''
    if home:
        categories='<div class="sc-home-links sc-magic-categories">'+''.join(f'<a href="/?{esc(urlencode({"category":c}))}#search">{c}</a>' for c in ('Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы'))+'</div>'
    return f'<section class="sc-magic-hero {"sc-home-intro" if home else ""}" aria-labelledby="sc-magic-title"><div class="sc-magic-copy"><p class="sc-magic-eyebrow">Премьера · 25 декабря 2026</p>{title}<p class="sc-magic-subtitle">Магия возвращается</p><p>Новый сериал HBO, классические фильмы и мир «Фантастических тварей». Кино в кадрах — от первой истории до нового поколения.</p><div class="sc-magic-actions">{actions}</div>{categories}</div></section>'
def card(slot,r,poster_for):
    year,title,_=slot
    if not r:
        return f'<article class="sc-magic-card sc-magic-missing"><div class="sc-magic-placeholder" aria-hidden="true">✦</div><div class="sc-magic-card-copy"><small>{year}</small><strong>{esc(title)}</strong><span>Пока нет в каталоге</span></div></article>'
    poster=poster_for(r) or '/assets/posters/placeholder.svg'
    cat='Фильмы'
    return f'<a class="sc-theme-card sc-magic-card" data-work-id="{esc(r["ID"])}" data-category="{cat}" data-search="{esc(r["Русское название"]+" "+r.get("Оригинальное название",""))}" href="{link(r)}"><img src="{esc(poster)}" alt="" width="180" height="270" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=&#39;/assets/posters/placeholder.svg&#39;"><div class="sc-magic-card-copy"><small>{year}</small><strong>{esc(r["Русское название"])}</strong><span>Открыть карточку →</span></div></a>'
def section(ident,title,slots,poster_for):
    count=sum(bool(r) for _,r in slots)
    return f'<section class="sc-magic-shelf" id="{ident}"><div class="sc-magic-heading"><h2>{esc(title)}</h2><span>{count} из {len(slots)} в каталоге</span></div><div class="sc-magic-grid">'+''.join(card(slot,r,poster_for) for slot,r in slots)+'</div></section>'
def collection_body(data,poster_for):
    series,films,beasts,special=data
    if series:
        available=f'<a class="sc-theme-card sc-magic-series-link" data-work-id="{esc(series["ID"])}" data-category="Сериалы" data-search="{esc(series["Русское название"])}" href="{link(series)}">Открыть карточку сериала и эпизоды →</a>'
        state='Карточка сериала в каталоге'
    else:
        available='<p class="sc-magic-wait">Скриншоты появятся после добавления сериала в каталог.</p>'
        state='Сериал пока не добавлен в каталог'
    return f'<section id="sc-theme" data-theme-slug="harry-potter" class="sc-magic-collection" style="--sc-theme-accent:#e8c887;--sc-theme-bg:#111b26"><a class="sc-theme-back" href="/collections.html">← Все коллекции</a>{hero()}<section class="sc-magic-premiere" id="sc-magic-premiere"><div class="sc-magic-premiere-top"><span>Новый сериал HBO</span><span>2026 · 1 сезон · 8 серий</span></div><h2>Гарри Поттер и философский камень</h2><p class="sc-magic-english">Harry Potter and the Philosopher’s Stone</p><p>25 декабря вышли первые две серии. Новая телевизионная адаптация начинает историю с первого года обучения в Хогвартсе.</p><p class="sc-magic-state">{state}</p>{available}<a class="sc-magic-source" href="{SOURCE}" target="_blank" rel="noopener noreferrer">О премьере на официальном сайте HBO ↗</a></section>{section("sc-magic-films","Классическая киносерия",films,poster_for)}{section("sc-magic-beasts","Фантастические твари",beasts,poster_for)}{section("sc-magic-special","Спецвыпуск",special,poster_for)}</section>'
def replace_once(s,old,new):
    if s.count(old)!=1:raise ValueError('UI30 unexpected anchor: '+old[:100])
    return s.replace(old,new,1)
def update_index(s):
    pattern=r'<section class="sc-home-intro" aria-labelledby="sc-winter-title">.*?</section>'
    s,n=re.subn(pattern,lambda _:hero(True),s,count=1,flags=re.S)
    if n!=1:raise ValueError('UI30 home hero missing')
    return replace_once(s,'<a href="/christmas.html">❄ Новогодняя</a><a href="/hunger-games.html">Голодные игры</a>',f'<a href="{PAGE}" class="sc-magic-home-link">✦ Гарри Поттер</a><a href="/christmas.html">❄ Новогодняя</a>')
def update_directory(s,count):
    pattern=r'<a class="sc-collection-tile" data-collection="harry-potter"[^>]*>.*?</a>'
    matches=list(re.finditer(pattern,s,re.S))
    if len(matches)!=1:raise ValueError('UI30 expected existing Potter tile')
    tile=f'<a class="sc-collection-tile sc-magic-tile" data-collection="harry-potter" data-theme="curated" data-count="{count}" href="{PAGE}" style="--sc-theme-accent:#e8c887;--sc-theme-bg:#111b26"><img class="sc-cover" src="{ART}" alt="" width="1440" height="960" loading="lazy" decoding="async"><div class="sc-collection-copy"><div class="sc-collection-meta"><span>К премьере сериала 2026</span><span class="sc-collection-count">{count} в каталоге</span></div><h2>Гарри Поттер</h2><p>Новая экранизация HBO, восемь классических фильмов, «Фантастические твари» и спецвыпуск.</p><span class="sc-collection-open">Открыть коллекцию →</span></div></a>'
    # Keep both established collection links and all other curated tiles, with the new feature first.
    m=matches[0];s=s[:m.start()]+s[m.end():]
    anchor='<section class="sc-collections-grid" aria-label="Тематические коллекции">'
    s=replace_once(s,anchor,anchor+tile)
    # Give every cover the same fixed 16:9 frame regardless of its intrinsic dimensions.
    return re.sub(r'(<img class="sc-cover"[^>]*>)',r'<div class="sc-cover-frame">\1</div>',s)
CSS=r"""
/* UI30: premiere theme. Only applied to ordinary pages, never Panem or Christmas. */
html[data-sc-magic="on"]:not([data-sc-pref-theme]){--sc-magic-gold:#e8c887;--sc-winter-gold:#e8c887;--sc-winter-line:#3b4a57;--sc-winter-panel:#15232e;--sc-winter-text:#f2eee5;--sc-winter-muted:#c1cbd2}
html[data-sc-magic="on"]:not([data-sc-pref-theme]) body{background:radial-gradient(ellipse at 70% 0%,#263744 0,transparent 36rem),#0b141e;color:#f2eee5}
html[data-sc-magic="on"]:not([data-sc-pref-theme]) header{background:#101b25;border-color:#48505a}
html[data-sc-magic="on"]:not([data-sc-pref-theme]) header .brand span,html[data-sc-magic="on"]:not([data-sc-pref-theme]) header a,html[data-sc-magic="on"]:not([data-sc-pref-theme]) main a:not(.vk){color:#e8c887}
html[data-sc-magic="on"]:not([data-sc-pref-theme]) header .sc-primary a[aria-current="page"]{background:#28333b;box-shadow:inset 0 -2px #e8c887}
html[data-sc-magic="on"]:not([data-sc-pref-theme]) :is(.panel,.movie,.episode-card,.sc-number,.sc-numbers){background:#15232e;border-color:#3b4a57}
html[data-sc-magic="on"]:not([data-sc-pref-theme]) :is(button,input,select){background:#202e39;border-color:#46525b}
html[data-sc-magic="on"]:not([data-sc-pref-theme]) :is(button.active,button:hover){background:#39434a;border-color:#e8c887}
html[data-sc-magic="on"]:not([data-sc-pref-theme]) :is(.sc-number strong,.stats b){color:#e8c887}
html[data-sc-magic="on"]:not([data-sc-pref-theme]) #cards .movie:hover{border-color:#e8c887}
html[data-sc-magic="on"]:not([data-sc-pref-theme]) #cards .movie{color:#f2eee5}
#sc-magic-toggle{font-size:.875rem;white-space:normal}
#sc-magic-toggle::before{content:"✦";color:#e8c887;font-size:1.15rem}
.sc-magic-hero,#sc-home .sc-magic-hero.sc-home-intro{position:relative;overflow:hidden;isolation:isolate;min-height:290px;display:flex;align-items:center;border:1px solid #6f6248;border-radius:20px;padding:clamp(22px,5vw,62px);background:linear-gradient(90deg,rgba(8,15,23,.98) 0%,rgba(8,15,23,.9) 34%,rgba(8,15,23,.26) 72%,rgba(8,15,23,.14)),url('/assets/sc-magic-banner.webp') center 53%/cover no-repeat,#101b26;color:#f5f0e5}
#sc-home .sc-magic-hero.sc-home-intro:before{display:none}
.sc-magic-copy{position:relative;max-width:560px;z-index:1}
.sc-magic-hero .sc-magic-eyebrow{color:#e8c887;font-size:12px;letter-spacing:.14em;text-transform:uppercase;font-weight:650;margin:0 0 16px}
#sc-home .sc-magic-hero h2,.sc-magic-hero h1,#sc-theme .sc-magic-hero h1{font:500 clamp(43px,8vw,82px)/.98 Georgia,serif;letter-spacing:-.035em;color:#fff4d8;margin:0 0 12px;text-shadow:0 2px 20px #0008}
.sc-magic-hero .sc-magic-subtitle{color:#e8c887;font:italic 500 clamp(21px,4vw,32px)/1.2 Georgia,serif;margin:0 0 14px}
.sc-magic-copy>p:not(.sc-magic-eyebrow):not(.sc-magic-subtitle){color:#e0e5e6;line-height:1.6;margin:0 0 24px;max-width:470px}
.sc-magic-actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.sc-magic-actions a,.sc-magic-series-link{display:inline-flex;align-items:center;justify-content:center;min-height:46px;padding:12px 20px;border-radius:8px;font-weight:650;text-decoration:none}
.sc-magic-actions .sc-magic-button,html[data-sc-magic="on"] main .sc-magic-actions .sc-magic-button{background:#e8c887;color:#16202a;border:1px solid #e8c887}
.sc-magic-actions .sc-magic-secondary{color:#fff4d8;border:1px solid #b6a37b;background:#141d27a0}
.sc-magic-categories{margin-top:20px}
#sc-home .sc-magic-categories a{color:#f5e4bd;background:#172431b0;border-color:#6a6558}
#sc-home .sc-home-collection{grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr))}
#sc-home .sc-home-collection .sc-magic-home-link{background:#202b36;border-color:#b99a61;color:#e8c887}
#sc-collections .sc-magic-tile .sc-cover{object-fit:cover;object-position:center 55%}
#sc-collections .sc-magic-tile{background:#14212c;border-color:#a98d59}
#sc-theme.sc-magic-collection{display:grid;gap:26px}
.sc-magic-premiere{padding:clamp(20px,4vw,36px);background:linear-gradient(135deg,#20303d,#101b26);border:1px solid #6f6248;border-radius:16px}
.sc-magic-premiere-top,.sc-magic-heading{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px}
.sc-magic-premiere-top{font-size:.85rem;color:#e8c887}
.sc-magic-premiere h2,.sc-magic-heading h2{color:#f5f0e5;font:500 clamp(25px,4vw,37px)/1.2 Georgia,serif;margin:14px 0 8px}
.sc-magic-premiere p{color:#d4dde2}
.sc-magic-premiere .sc-magic-english{color:#aab8bf;font-size:.95rem;margin-top:0}
.sc-magic-premiere .sc-magic-state{font-weight:bold;color:#e8c887}
.sc-magic-premiere .sc-magic-source{display:inline-block;color:#d9c191;font-size:.85rem;margin-top:8px}
#sc-theme .sc-magic-series-link,html[data-sc-magic="on"] main a.sc-magic-series-link{display:inline-flex;width:fit-content;background:#e8c887;color:#111b26;border:0}
.sc-magic-heading{margin-bottom:14px;color:#e8c887}
.sc-magic-heading h2{margin:0}
.sc-magic-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
#sc-theme .sc-magic-card{display:flex;flex-direction:column;min-width:0;background:#14212c;border:1px solid #43505a;border-radius:12px;overflow:hidden;color:#f2eee5;text-decoration:none}
#sc-theme .sc-magic-card img{width:100%;aspect-ratio:2/3;object-fit:cover;background:#101b26}
#sc-theme .sc-magic-card .sc-magic-card-copy{display:grid;gap:8px;padding:14px;min-width:0;align-content:start;flex:1}
.sc-magic-card strong{line-height:1.35;color:#f5f0e5;overflow-wrap:anywhere}
.sc-magic-card span,.sc-magic-card small{font-size:.85rem;color:#e3c787}
.sc-magic-missing .sc-magic-placeholder{aspect-ratio:2/3;display:grid;place-items:center;background:radial-gradient(circle,#354352,#111b26 70%);font-size:48px;color:#a38b5d}
.sc-magic-missing span{color:#a9b5bf}
.sc-magic-hero a:focus-visible,.sc-magic-collection a:focus-visible,#sc-magic-toggle:focus-visible{outline:2px solid #f5d490;outline-offset:3px}
@media(max-width:850px){.sc-magic-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:620px){.sc-magic-hero,#sc-home .sc-magic-hero.sc-home-intro{min-height:340px;padding:24px 18px;background-image:linear-gradient(90deg,#08101add,#08101aaa),url('/assets/sc-magic-banner.webp');background-position:62% center;border-radius:14px}.sc-magic-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}#sc-theme .sc-magic-card .sc-magic-card-copy{padding:11px}.sc-magic-premiere{padding:16px}.sc-magic-heading{align-items:flex-start}}
"""
FESTIVE_LINK='<link rel="stylesheet" href="/assets/sc-magic-festive.css">'
FESTIVE_CSS=r"""
/* Christmas at Hogwarts: equal covers and a shared, accessible winter palette. */
#sc-collections .sc-cover-frame{width:100%;aspect-ratio:16/9;position:relative;overflow:hidden;flex:none;background:#101b2a}
#sc-collections .sc-cover-frame .sc-cover{position:absolute;inset:0;display:block;width:100%;height:100%;max-height:none;aspect-ratio:auto;object-fit:cover;object-position:center}
#sc-collections .sc-magic-tile .sc-cover-frame .sc-cover{object-position:center 45%}
#sc-collections .sc-collection-tile[data-collection="harry-potter"]{--sc-accent:#e8c887}
#sc-collections .sc-collection-tile[data-collection="christmas"]{--sc-accent:#d9ebf7}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]){
  --sc-winter-gold:#e9c989;--sc-winter-text:#f8f2e7;--sc-winter-muted:#c6d3db;--sc-winter-line:#53606a;--sc-winter-panel:#14232e;
}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) body{
  color:#f8f2e7;background-color:#0b141f;
  background-image:radial-gradient(circle at 15px 20px,#e6eefb22 0 1px,transparent 2px),radial-gradient(circle at 48px 65px,#e9c98930 0 1px,transparent 2px),radial-gradient(ellipse at 70% 0%,#304653 0,transparent 46rem),linear-gradient(180deg,#111f2a,#0b141f 38rem);
  background-size:87px 113px,137px 159px,100% 100%,100% 100%;
}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header{
  background-color:#10202a;
  background-image:linear-gradient(90deg,#0d1b25 0%,#10202af2 55%,#10202a60 100%),url('/assets/sc-magic-banner.webp');
  background-size:100% 100%,540px auto;background-position:right center,right 43%;background-repeat:no-repeat;
  border-top:2px solid #d5b578;border-bottom:1px solid #a68a54;box-shadow:0 3px 22px #0005;
}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header::before{
  content:"";display:block;width:100%;height:8px;pointer-events:none;
  background:radial-gradient(circle at 12px 0,#fff0b4 0 1px,#e6ab5688 2px,transparent 5px) 0 0/72px 8px repeat-x,
             radial-gradient(circle at 48px 0,#dceeff 0 1px,#89b7e488 2px,transparent 5px) 0 0/72px 8px repeat-x;
}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header .brand{color:#fff3dc;text-shadow:0 1px 14px #cba86e44}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header .brand span{color:#e9c989}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header :is(.sc-primary,.sc-utility){border-color:#b69b6b55}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header :is(.sc-primary,.sc-utility) a{color:#f0dfba}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header :is(.sc-primary,.sc-utility) a[aria-current="page"]{background:#324437;box-shadow:inset 0 -2px #e9c989;color:#fff4d8}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header :is(.sc-primary,.sc-utility) a:hover{background:#314048;color:#fff4d8}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header .sc-utility button{background:#263c36;border-color:#6e8062;color:#fff1d2}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header .sc-utility :is(a,button)::before{color:#e9c989}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header .sc-utility #sc-magic-toggle::before{content:"✦";color:#e9c989}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) main :is(h1,h2,h3){color:#fff1d8}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) main :is(.panel,.movie,.episode-card,.sc-number,.sc-numbers,#sc-pref-panel){background:#152630;border-color:#46575f}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) main :is(button,input,select){background:#22343d;color:#f8f2e7;border-color:#657178}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) main :is(button.active,button:hover){background:#394839;border-color:#e9c989}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) main a:not(.vk){color:#efd49c}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) main :is(.sc-magic-button,.sc-magic-series-link){color:#14232e}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) main a.vk{background:#29496d;color:#eaf2ff}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) footer{background:#101f29;border-top:1px solid #796b4f;color:#c6d3db}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) footer a{color:#e9c989}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) :focus-visible{outline-color:#f5d490}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) #sc-collections .sc-collection-tile[data-collection="christmas"]{background:#20332e;border-color:#64785e}
html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) #sc-collections .sc-magic-tile{background:#202b39;border-color:#b69b65}
@media(max-width:620px){
 html:not([data-sc-magic="off"]):not([data-sc-pref-theme]) header{background-image:linear-gradient(90deg,#10202af8,#10202abb),url('/assets/sc-magic-banner.webp');background-size:100% 100%,370px auto}
}
"""
# Strip only promotional collection links, never titles or links to individual films.
PANEM_LINK=re.compile(r'<a\b(?=[^>]*\bhref=["\'](?:https://screencaps\.github\.io)?/?hunger-games\.html(?:[?#][^"\']*)?["\'])[^>]*>.*?</a>',re.I|re.S)
PANEM_THEME=re.compile(r'<link\b[^>]*href="/assets/hunger-games/theme\.css"[^>]*>\s*<script>(?:(?!</script>).)*?</script>',re.S)
def festive_page(s,rel):
    if rel=='hunger-games.html' or re.search(r'<meta\b[^>]*http-equiv=["\']refresh["\']',s,re.I) or '<header' not in s or '</head>' not in s:return s
    s=PANEM_LINK.sub(lambda m: m.group() if rel=='collections.html' and re.search(r'data-collection=[\"\']panem[\"\']',m.group().split('>',1)[0]) else '',s)
    # Legacy pages may still use the old promotional theme; preserve it on its own collection only.
    s=PANEM_THEME.sub('',s)
    if FESTIVE_LINK not in s:s=s.replace('</head>',FESTIVE_LINK+'</head>',1)
    return s
JS=r"""
;(()=>{'use strict';
const key='screencaps-magic-theme-v1';
function setup(){
  if(!document.querySelector('link[href="/assets/sc-winter.css"],link[href="/assets/sc-magic-festive.css"]')||location.pathname==='/hunger-games.html')return;
  const html=document.documentElement;
  let active=true;try{active=localStorage.getItem(key)!=='off'}catch(e){}
  const b=document.createElement('button');b.type='button';b.id='sc-magic-toggle';
  function paint(){html.dataset.scMagic=active?'on':'off';b.textContent=active?'Обычное оформление':'Рождество в Хогвартсе';b.setAttribute('aria-pressed',String(active));}
  b.addEventListener('click',()=>{active=!active;try{localStorage.setItem(key,active?'on':'off')}catch(e){}paint()});
  const nav=document.querySelector('header .sc-utility');if(nav&&!document.getElementById(b.id))nav.append(b);
  paint();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',setup,{once:true});else setup();
})();
"""
def apply_magic(root,rows,poster_for):
    root=Path(root).resolve()
    if root.name!='public':raise ValueError('UI30 requires generated public directory')
    data=resolve(root,rows);series,*groups=data
    count=int(bool(series))+sum(bool(r) for group in groups for _,r in group)
    home=root/'index.html';directory=root/'collections.html';collection=root/PAGE[1:]
    winter=root/'assets/sc-winter.css';config=root/'vk-config.js';art=root/ART[1:]
    new_home=update_index(home.read_text(encoding='utf-8'))
    new_directory=update_directory(directory.read_text(encoding='utf-8'),count)
    old=collection.read_text(encoding='utf-8')
    # Preserve generated site shell, metadata, footer, consent and navigation.
    m=re.search(r'<main(?:\s[^>]*)?>.*?</main>',old,re.S)
    if not m:raise ValueError('UI30 collection main missing')
    start=old.index('>',m.start())+1
    new_collection=old[:start]+collection_body(data,poster_for)+old[m.end()-7:]
    new_collection=replace_once(new_collection,'<script defer src="/assets/sc-themes.js"></script>','')
    new_collection=re.sub(r'<meta name="description" content="[^"]*">','<meta name="description" content="Гарри Поттер: новый сериал HBO 2026, классические фильмы и Фантастические твари — коллекция SCREENCAPS.">',new_collection,count=1)
    new_collection=re.sub(r'<meta property="og:description" content="[^"]*">','<meta property="og:description" content="Гарри Поттер: новый сериал HBO 2026 и классические фильмы.">',new_collection,count=1)
    css=winter.read_text(encoding='utf-8');js=config.read_text(encoding='utf-8')
    if 'UI30: premiere theme' in css or 'screencaps-magic-theme-v1' in js or art.exists():raise ValueError('UI30 duplicate output')
    image=base64.b64decode((Path(__file__).parent/'magic-banner.webp.b64').read_text(encoding='ascii').strip(),validate=True)
    if image[:4]!=b'RIFF' or image[8:12]!=b'WEBP' or len(image)>400000:raise ValueError('UI30 invalid image')
    for p,s in [(home,new_home),(directory,new_directory),(collection,new_collection),(winter,css+'\n'+CSS),(config,js+'\n'+JS)]:p.write_text(s,encoding='utf-8')
    art.write_bytes(image)
    (root/'assets/sc-magic-festive.css').write_text(FESTIVE_CSS,encoding='utf-8')
    changed=0
    for p in root.rglob('*.html'):
        if p.is_symlink() or not p.resolve().is_relative_to(root):continue
        rel=p.relative_to(root).as_posix()
        old=p.read_text(encoding='utf-8')
        new=festive_page(old,rel)
        if new!=old:
            p.write_text(new,encoding='utf-8')
            changed+=1
    print('UI30 festive: updated',changed,'pages; Panem collection preserved',flush=True)
    print('UI30: Harry Potter premiere theme;',count,'verified catalogue links; series present:',bool(series),flush=True)
