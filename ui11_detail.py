"""UI11: layout-only enhancement of generated canonical work pages."""
import re
from pathlib import Path

LINK='<link rel="stylesheet" href="/assets/sc-work-card.css">'
PANEL='<article class="panel">'
CARD='<article class="panel" data-sc-work-card>'
OVERVIEW='<div class="sc-work-overview">'
NO_POSTER='<div class="sc-work-overview sc-work-no-poster">'
INFO='<div class="sc-work-info">'
DESCRIPTION='<div class="sc-work-description">'
ACTIONS='<div class="sc-work-actions">'
END_OVERVIEW='</div></div><!--sc-ui11-overview-end-->'
END_DESCRIPTION='</div><!--sc-ui11-description-end-->'
END_ACTIONS='</div><!--sc-ui11-actions-end-->'
CSS="""/* UI11: canonical work cards only; use the winter theme variables. */
#detail article[data-sc-work-card]{padding:clamp(14px,3vw,30px);margin-top:16px;border-radius:16px;min-width:0}
#detail article[data-sc-work-card] .sc-work-overview{display:grid;grid-template-columns:minmax(0,200px) minmax(0,1fr);align-items:start;gap:clamp(12px,3vw,28px)}
#detail article[data-sc-work-card] .sc-work-no-poster{grid-template-columns:minmax(0,1fr)}
#detail article[data-sc-work-card] .sc-work-overview>.poster{float:none;width:100%;margin:0;border-radius:10px;border:1px solid var(--sc-winter-line,#334155);background:#202D40;aspect-ratio:2/3}
#detail article[data-sc-work-card] .sc-work-overview>.poster img{object-fit:contain}
#detail article[data-sc-work-card] .sc-work-info{min-width:0;overflow-wrap:anywhere}
#detail article[data-sc-work-card] .sc-work-info h2{margin:0 0 6px;font-size:clamp(23px,3.8vw,40px);line-height:1.13;letter-spacing:-.025em}
#detail article[data-sc-work-card] .sc-work-info p{margin:8px 0;line-height:1.55}
#detail article[data-sc-work-card] .sc-work-info p:empty{display:none}
#detail article[data-sc-work-card] .sc-work-info h2+p{font-size:clamp(14px,2vw,17px)}
#detail article[data-sc-work-card] .detailmeta{gap:6px;margin:12px 0}
#detail article[data-sc-work-card] .detailmeta .chip{display:inline-flex;align-items:center;margin:0;padding:5px 10px;min-height:32px;border:1px solid var(--sc-winter-line,#334155);border-radius:8px;background:#202D40;color:var(--sc-winter-text,#EAF2FF);text-decoration:none;font-size:13px;overflow-wrap:anywhere}
#detail article[data-sc-work-card] .detailmeta .chip:hover{border-color:var(--sc-winter-gold,#8EC5FF)}
#detail article[data-sc-work-card] .sc-work-info .sc-fav{min-height:44px;margin:8px 0 2px}
#detail article[data-sc-work-card] .sc-work-description{margin:24px 0;padding-top:20px;border-top:1px solid var(--sc-winter-line,#334155);overflow-wrap:anywhere}
#detail article[data-sc-work-card] .sc-work-description h3{margin:0 0 8px;font-size:20px}
#detail article[data-sc-work-card] .sc-work-description p{margin:0;line-height:1.7;color:var(--sc-winter-text,#EAF2FF);max-width:90ch}
#detail article[data-sc-work-card]>a.vk{background:var(--sc-winter-gold,#8EC5FF);color:#0F1722;font-weight:650;min-height:44px;max-width:100%;overflow-wrap:anywhere}
#detail article[data-sc-work-card] .sc-work-actions{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:24px;padding-top:16px;border-top:1px solid var(--sc-winter-line,#334155)}
#detail article[data-sc-work-card] .sc-work-actions p{margin:0;min-width:0;max-width:100%}
#detail article[data-sc-work-card] .sc-work-actions a.vk,#detail article[data-sc-work-card] .sc-work-actions button{margin:0;min-height:44px;max-width:100%;overflow-wrap:anywhere;white-space:normal}
#detail article[data-sc-work-card] .sc-work-actions a.vk{background:#29496D;color:var(--sc-winter-text,#EAF2FF)}
@media(max-width:600px){#detail article[data-sc-work-card] .sc-work-overview{grid-template-columns:minmax(0,112px) minmax(0,1fr);gap:12px}#detail article[data-sc-work-card] .sc-work-no-poster{grid-template-columns:minmax(0,1fr)}#detail article[data-sc-work-card] .sc-work-info h2{font-size:clamp(19px,5vw,25px)}#detail article[data-sc-work-card] .detailmeta .chip{padding:4px 7px;font-size:12px}#detail article[data-sc-work-card] .sc-work-description{margin:18px 0;padding-top:14px}#detail article[data-sc-work-card] .sc-work-actions p{flex:1 1 190px}#detail article[data-sc-work-card] .sc-work-actions a.vk,#detail article[data-sc-work-card] .sc-work-actions button{width:100%;text-align:center}}
@media(max-width:360px){#detail article[data-sc-work-card] .sc-work-overview{grid-template-columns:minmax(0,90px) minmax(0,1fr);gap:10px}#detail article[data-sc-work-card] .sc-work-no-poster{grid-template-columns:minmax(0,1fr)}}
"""

def once(s,old,new):
    if s.count(old)!=1: raise ValueError('UI11 unexpected anchor: '+old[:100])
    return s.replace(old,new,1)

def enhance(s):
    if CARD in s or LINK in s: raise ValueError('UI11 already applied')
    detail=s.index('<section id="detail">')
    start=s.index(PANEL,detail)+len(PANEL)
    end=s.index('</article></section>',start)
    body=s[start:end]
    title=body.index('<h2>')
    poster=body[:title]
    if poster and not re.fullmatch(r'<div class="poster"><img\b[^>]*></div>',poster,re.S):
        raise ValueError('UI11 unexpected poster markup')
    desc=body.index('<h3>Описание</h3>',title)
    desc_end=body.index('</p>',desc)+4
    actions=body.index('<p><a class="vk" id="orderFilm"',desc_end)
    if not body.endswith('</p>') or 'Скопировать ссылку на карточку' not in body[actions:]:
        raise ValueError('UI11 missing original actions')
    new_body=(OVERVIEW if poster else NO_POSTER)+poster+INFO+body[title:desc]+END_OVERVIEW+DESCRIPTION+body[desc:desc_end]+END_DESCRIPTION+body[desc_end:actions]+ACTIONS+body[actions:]+END_ACTIONS
    result=s[:start-len(PANEL)]+CARD+new_body+s[end:]
    return once(result,'</head>',LINK+'</head>')

def restore(s):
    for fragment in (LINK,INFO,END_OVERVIEW,DESCRIPTION,END_DESCRIPTION,ACTIONS,END_ACTIONS):
        s=once(s,fragment,'')
    s=once(s,NO_POSTER if NO_POSTER in s else OVERVIEW,'')
    return once(s,CARD,PANEL)

def apply_detail(root,rows):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir(): raise ValueError('UI11 expects generated public directory')
    asset=root/'assets/sc-work-card.css'
    if asset.exists(): raise ValueError('UI11 unexpected existing asset')
    changes={}
    for _,r in rows:
        ident=r['ID']
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',ident): raise ValueError('Invalid work ID')
        path=root/'films'/f'{ident}.html'
        if path.is_symlink() or not path.resolve().is_relative_to(root) or path in changes: raise ValueError('Unsafe work path')
        old=path.read_text(encoding='utf-8')
        new=enhance(old)
        if restore(new)!=old: raise ValueError('UI11 original card changed: '+ident)
        changes[path]=new
    asset.write_text(CSS,encoding='utf-8')
    for path,new in changes.items(): path.write_text(new,encoding='utf-8')
    print('UI11: redesigned canonical work cards:',len(changes),'CSS bytes:',len(CSS.encode('utf-8')),flush=True)
