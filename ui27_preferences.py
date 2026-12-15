"""UI27: scoped, local-only catalogue display preferences."""
from pathlib import Path
from ui15_collections import safe_file
LINK='<link rel="stylesheet" href="/assets/sc-preferences.css"><script defer src="/assets/sc-preferences.js"></script>'
ANCHOR='<div id="cards"></div>'
PANEL='''<details id="sc-pref-panel" hidden><summary>Настроить отображение каталога</summary><div class="sc-pref-controls"><label>Оформление<select id="sc-pref-theme"><option value="default">Как на сайте</option><option value="graphite">Графит</option><option value="black">Чёрное</option></select></label><label>Режим<select id="sc-pref-density"><option value="default">Обычный</option><option value="compact">Компактный</option><option value="expanded">Расширенный</option></select></label><label>Размер карточек<select id="sc-pref-size"><option value="default">Обычный</option><option value="small">Маленький</option><option value="large">Большой</option></select></label><button type="button" id="sc-pref-reset">Сбросить оформление</button></div><p id="sc-pref-status" role="status">Настройки хранятся только в этом браузере.</p></details>'''
CSS='''#sc-pref-panel{border:1px solid #40536D;background:#182638;color:#EAF2FF;border-radius:12px;padding:12px;margin:12px 0;min-width:0}
#sc-pref-panel summary{cursor:pointer;min-height:44px;display:list-item;padding:10px 0}
#sc-pref-panel .sc-pref-controls{display:flex;flex-wrap:wrap;gap:12px;align-items:end}
#sc-pref-panel label{display:grid;gap:5px;flex:1 1 160px;min-width:0}
#sc-pref-panel select,#sc-pref-panel button{min-height:44px;max-width:100%;background:#202D40;border:1px solid #526881;color:#EAF2FF}
#sc-pref-status{font-size:13px;color:#B7C7DA}
html[data-sc-pref-theme="graphite"] body{background:#15171a!important;color:#edf0f3}
html[data-sc-pref-theme="graphite"] :is(header,.panel,.sc-numbers,#cards .movie,#sc-pref-panel){background:#202328!important;border-color:#494d54!important}
html[data-sc-pref-theme="black"] body{background:#08090b!important;color:#edf0f3}
html[data-sc-pref-theme="black"] :is(header,.panel,.sc-numbers,#cards .movie,#sc-pref-panel){background:#111317!important;border-color:#424650!important}
html[data-sc-pref-theme="graphite"] #cards .info,html[data-sc-pref-theme="black"] #cards .info{background:transparent!important;color:#edf0f3}
html[data-sc-pref-density="compact"] #cards{gap:9px!important}
html[data-sc-pref-density="compact"] #cards .info{padding:9px!important;gap:4px!important}
html[data-sc-pref-density="compact"] #cards .info strong{font-size:14px!important}
html[data-sc-pref-density="expanded"] #cards{gap:22px!important}
html[data-sc-pref-density="expanded"] #cards .info{padding:16px!important;gap:9px!important}
html[data-sc-pref-size="small"] #cards{grid-template-columns:repeat(auto-fill,minmax(min(100%,135px),1fr))!important}
html[data-sc-pref-size="large"] #cards{grid-template-columns:repeat(auto-fill,minmax(min(100%,235px),1fr))!important}
#cards .movie{min-width:0;overflow-wrap:anywhere}
@media(max-width:500px){
html[data-sc-pref-size="small"] #cards{grid-template-columns:repeat(2,minmax(0,1fr))!important}
html[data-sc-pref-size="large"] #cards{grid-template-columns:minmax(0,1fr)!important}
#sc-pref-panel .sc-pref-controls>*{flex:1 1 100%}
}
'''
def transform(s):
    if s.count(ANCHOR)!=1 or s.count('</head>')!=1 or 'id="sc-pref-panel"' in s:raise ValueError('UI27 unexpected home anchors')
    return s.replace(ANCHOR,PANEL+ANCHOR,1).replace('</head>',LINK+'</head>',1)
def apply_preferences(root,js):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI27 expects public')
    home=safe_file(root,'index.html')
    out={'assets/sc-preferences.css':CSS,'assets/sc-preferences.js':js}
    s=transform(home.read_text(encoding='utf-8'))
    for rel in out:
        p=root/rel
        if p.exists() or p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('UI27 unsafe output')
    for rel,value in out.items():
        p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value,encoding='utf-8')
    home.write_text(s,encoding='utf-8')
    print('UI27: local catalogue preferences; only home and two assets',flush=True)
