"""UI12: presentation-only seasons, episodes and navigation."""
import re
from pathlib import Path

LINK='<link rel="stylesheet" href="/assets/sc-seasons.css">'
HEADING='<h3 style="clear:both">Сезоны и серии</h3>'
START='<div class="sc-season-section">'
END='</div><!--sc-ui12-section-end-->'
ACTIONS='<div class="sc-work-actions">'
SEASON=re.compile(r'<details( open)?><summary>Сезон (\d+) · ([^<]+)</summary><div class="episode-grid">(.*?)</div></details>',re.S)
CARD=re.compile(r'<a class="episode-card" href="[^"]+"><strong>([^<]+)</strong><small class="(episode-ready|)">(Добавлена|Ожидается)</small></a>')
PROGRESS=re.compile(r'<!--sc-ui12-progress-->.*?<!--/sc-ui12-progress-->',re.S)
NAV=re.compile(r'<!--sc-ui12-nav-->.*?<!--/sc-ui12-nav-->',re.S)
SEASON_ID=re.compile(r' id="sc-ui12-season-\d+"')
CSS="""/* UI12: only canonical episodic work pages and episode details. */
#detail .sc-season-section{clear:both;margin:24px 0;min-width:0}
#detail .sc-season-section>h3{font-size:clamp(21px,3vw,26px);margin:0 0 8px}
#detail .sc-season-section>p{color:var(--sc-winter-text,#EAF2FF);line-height:1.55}
#detail .sc-season-section .sc-season-jump{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 18px;align-items:center}
#detail .sc-season-section .sc-season-jump a{display:inline-flex;align-items:center;min-height:44px;padding:0 10px;border:1px solid #40536D;border-radius:8px;background:#202D40;color:#EAF2FF;text-decoration:none}
#detail .sc-season-section details{margin:12px 0;padding:0 14px;border:1px solid #334155;border-radius:12px;background:#162334;min-width:0;scroll-margin-top:16px}
#detail .sc-season-section details:target{outline:2px solid #8EC5FF}
#detail .sc-season-section summary{padding:14px 0;cursor:pointer;font-weight:650;line-height:1.5;overflow-wrap:anywhere;min-height:44px}
#detail .sc-season-section summary:focus-visible,#detail .sc-season-section a:focus-visible,#detail .episode-nav a:focus-visible{outline:2px solid #8EC5FF;outline-offset:3px}
#detail .sc-season-progress{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin:6px 0 0 18px;font-size:13px;font-weight:500;color:#C3D2E5}
#detail .sc-season-progress progress{width:min(140px,100%);height:8px;accent-color:#8EC5FF}
#detail .sc-season-section .episode-grid{grid-template-columns:repeat(auto-fill,minmax(min(150px,100%),1fr));gap:10px;margin:0 0 14px;min-width:0}
#detail .sc-season-section .episode-card{min-width:0;min-height:72px;overflow-wrap:anywhere;align-content:start;padding:12px;border:1px solid #40536D;background:#202D40;border-radius:10px}
#detail .sc-season-section a.episode-card:has(.episode-ready){border-left:3px solid #84CBA2}
#detail .sc-season-section a.episode-card:not(:has(.episode-ready)){border-left:3px solid #94A3B8}
#detail .sc-season-section a.episode-card:hover{border-color:#8EC5FF;background:#29405D}
#detail .sc-season-section .episode-card small{color:#C3D2E5;font-size:12px;line-height:1.4}
#detail .sc-season-section .episode-card .episode-ready{color:#A8E3BF;font-weight:650}
#detail .sc-season-section details[id^="specials-"] .episode-grid{grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr))}
#detail .sc-season-section article.episode-card a.vk{max-width:100%;min-width:0;white-space:normal;overflow-wrap:anywhere}
#detail .episode-nav{clear:both;display:flex;flex-wrap:wrap;gap:10px;padding-top:16px;border-top:1px solid #334155}
#detail .episode-nav a{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:8px 12px;border:1px solid #40536D;border-radius:8px;background:#202D40;color:#EAF2FF;text-decoration:none;overflow-wrap:anywhere;max-width:100%;text-align:center}
#detail .episode-nav a:hover{border-color:#8EC5FF}
@media(max-width:600px){
 #detail .sc-season-section details{padding:0 10px}
 #detail .sc-season-section .episode-grid{grid-template-columns:repeat(auto-fill,minmax(min(108px,100%),1fr));gap:8px}
 #detail .sc-season-section .episode-card{padding:10px}
 #detail .episode-nav a{flex:1 1 145px}
}
"""

def once(s,old,new):
    if s.count(old)!=1:
        raise ValueError('UI12 unexpected anchor: '+old)
    return s.replace(old,new,1)

def enhance_series(s):
    if LINK in s or START in s: raise ValueError('UI12 already applied')
    begin=s.index(HEADING)
    end=s.index(ACTIONS,begin)
    section=s[begin:end]
    total=re.search(r'<p>Добавлено (\d+) из (\d+) серий</p>',section)
    if not total: raise ValueError('UI12 missing total')
    counts=[0,0]
    seasons=[]
    def decorate(m):
        number=int(m[2])
        if number in seasons: raise ValueError('UI12 duplicate season')
        seasons.append(number)
        cards=list(CARD.finditer(m[4]))
        if not cards or ''.join(x[0] for x in cards)!=m[4]:
            raise ValueError('UI12 unexpected episode markup')
        ready=length=0
        for card in cards:
            label=card[1]
            merged=re.fullmatch(r'Серии (\d+)–(\d+) — объединённый эпизод',label)
            size=int(merged[2])-int(merged[1])+1 if merged else 1
            if size<1 or (not merged and not re.fullmatch(r'Серия \d+(?: — Бонусная серия)?',label)):
                raise ValueError('UI12 unknown episode label')
            if bool(card[2])!=(card[3]=='Добавлена'):
                raise ValueError('UI12 status conflict')
            length+=size
            ready+=size if card[2] else 0
        counts[0]+=ready
        counts[1]+=length
        progress=(f'<!--sc-ui12-progress--><span class="sc-season-progress">'
                  f'<span>Добавлено {ready} из {length}</span>'
                  f'<progress value="{ready}" max="{length}" aria-label="Заполненность сезона {number}"></progress>'
                  f'</span><!--/sc-ui12-progress-->')
        return (f'<details{m[1] or ""} id="sc-ui12-season-{number}"><summary>Сезон {m[2]} · {m[3]}'
                +progress+'</summary><div class="episode-grid">'+m[4]+'</div></details>')
    enhanced=SEASON.sub(decorate,section)
    if counts!=[int(total[1]),int(total[2])]:
        raise ValueError('UI12 season counts differ from existing total: '+str(counts))
    if len(seasons)>1:
        nav='<!--sc-ui12-nav--><nav class="sc-season-jump" aria-label="Переход к сезону">'
        nav+=''.join(f'<a href="#sc-ui12-season-{n}">Сезон {n}</a>' for n in seasons)
        nav+='</nav><!--/sc-ui12-nav-->'
        enhanced=once(enhanced,total[0],total[0]+nav)
    return once(s[:begin]+START+enhanced+END+s[end:],'</head>',LINK+'</head>')

def enhance_episode(s):
    if LINK in s or '<nav class="episode-nav"' not in s:
        raise ValueError('UI12 unexpected episode page')
    return once(s,'</head>',LINK+'</head>')

def restore(s):
    s=once(s,LINK,'')
    if START in s:
        s=once(once(s,START,''),END,'')
        s=SEASON_ID.sub('',s)
        s=PROGRESS.sub('',s)
        s=NAV.sub('',s)
    return s

def apply_episodes(root,rows):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir(): raise ValueError('UI12 expects public')
    asset=root/'assets/sc-seasons.css'
    if asset.exists(): raise ValueError('UI12 unexpected asset')
    changes={}
    def add(path,old,new):
        if path.is_symlink() or not path.resolve().is_relative_to(root) or path in changes:
            raise ValueError('UI12 unsafe path')
        if restore(new)!=old: raise ValueError('UI12 original content changed: '+str(path))
        changes[path]=new
    for cat,row in rows:
        if cat not in {'Сериалы','Дорамы','Мультсериалы'}: continue
        ident=row['ID']
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',ident): raise ValueError('UI12 unsafe ID')
        path=root/'films'/f'{ident}.html'
        old=path.read_text(encoding='utf-8')
        add(path,old,enhance_series(old))
    series=len(changes)
    for path in (root/'episodes').glob('*.html'):
        old=path.read_text(encoding='utf-8')
        # Redirects, including combined aliases and transferred specials, are never touched.
        if '<nav class="episode-nav"' in old:
            add(path,old,enhance_episode(old))
    asset.write_text(CSS,encoding='utf-8')
    for path,new in changes.items(): path.write_text(new,encoding='utf-8')
    print(f'UI12: {series} episodic works, {len(changes)-series} canonical episodes',flush=True)
