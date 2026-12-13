"""UI20: generated home-only search extension, no source changes or network calls."""
import json,re
from pathlib import Path

LINK='<link rel="stylesheet" href="/assets/sc-smart-search.css">'
OLD='<input id="search" list="sc-search-suggestions" autocomplete="off" placeholder="Поиск по русскому или оригинальному названию" aria-label="Поиск"><datalist id="sc-search-suggestions"></datalist>'
NEW='<div id="sc-smart-wrap"><div class="sc-smart-row"><input id="search" type="search" autocomplete="off" maxlength="160" placeholder="Название, режиссёр, жанр…" aria-label="Поиск" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="sc-smart-options"><label class="sc-smart-mode-label" for="sc-smart-mode">Область поиска <select id="sc-smart-mode"><option value="smart">Умный поиск</option><option value="all">Все поля</option></select></label></div><div id="sc-smart-popup" hidden><div class="sc-smart-head"><strong id="sc-smart-heading">Подсказки</strong><button type="button" id="sc-smart-clear" hidden>Очистить историю</button></div><div id="sc-smart-options" role="listbox" aria-label="Подсказки поиска"></div></div><p id="sc-smart-status" role="status" hidden></p></div>'
CSS="""/* UI20 local search; no layout shift on opening suggestions. */
#sc-smart-wrap{position:relative;min-width:0;max-width:100%;margin:0 0 8px}
.sc-smart-row{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,210px);gap:10px;align-items:end}
#sc-smart-wrap #search{box-sizing:border-box;min-width:0;width:100%;min-height:44px;margin:0;font-size:16px}
.sc-smart-mode-label{display:grid;gap:4px;min-width:0;font-size:13px;color:inherit}
#sc-smart-mode{box-sizing:border-box;width:100%;min-width:0;min-height:44px}
#sc-smart-popup{position:absolute;z-index:20;bottom:100%;left:0;right:0;box-sizing:border-box;padding:10px;background:#182638;color:#EAF2FF;border:1px solid #40536D;border-radius:12px;box-shadow:0 8px 24px #0006;max-height:min(350px,48vh);overflow:auto;overscroll-behavior:contain}
#sc-smart-popup[hidden],#sc-smart-clear[hidden],#sc-smart-status[hidden]{display:none!important}
.sc-smart-head{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:6px}
#sc-smart-clear{min-height:44px;white-space:normal}
#sc-smart-options{display:grid;gap:4px}
#sc-smart-options [role=option]{box-sizing:border-box;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;text-align:left;width:100%;min-height:44px;min-width:0;padding:8px 10px;border:1px solid transparent;border-radius:8px;background:#202D40;color:#EAF2FF;text-decoration:none;overflow-wrap:anywhere;white-space:normal}
#sc-smart-options small{color:#AFC0D6;max-width:100%;overflow-wrap:anywhere}
#sc-smart-options [role=option]:hover,#sc-smart-options [aria-selected=true]{background:#29496D;border-color:#8EC5FF}
#sc-smart-status{margin:6px 0 0;color:#AFC0D6;font-size:14px;overflow-wrap:anywhere}
@media(max-width:600px){.sc-smart-row{grid-template-columns:minmax(0,1fr)}.sc-smart-mode-label{grid-template-columns:1fr 1fr;align-items:center}}
"""
ALIAS_KEYS=('Альтернативное название','Альтернативные названия','Другие названия','Другие названия (рус.)')
ACTOR_KEYS=('Актёры','Актеры','В ролях','Актёрский состав','Актерский состав')
def extras(rows):
    result={}
    for _,r in rows:
        ident=r['ID']
        if not re.fullmatch(r'[A-Za-z0-9_-]+',ident):raise ValueError('UI20 invalid work ID')
        x={}
        for label,keys in [('aliases',ALIAS_KEYS),('actors',ACTOR_KEYS)]:
            values=list(dict.fromkeys(str(r.get(k) or '').strip()[:1000] for k in keys if str(r.get(k) or '').strip()))
            if values:x[label]=values
        if x:result[ident]=x
    return result

def one(s,a,b):
    if s.count(a)!=1:raise ValueError('UI20 missing or duplicate anchor: '+a[:120])
    return s.replace(a,b,1)

def enhance(s,extra,js):
    if LINK in s or 'id="sc-smart-wrap"' in s:raise ValueError('UI20 already applied')
    payload=json.dumps(extra,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
    if len(payload.encode())>500000:raise ValueError('UI20 optional metadata exceeds size budget')
    if js.count('EXTRA_DATA')!=1 or '</script' in js.lower():raise ValueError('UI20 unsafe search module')
    s=one(s,OLD,NEW)
    s=one(s,'</head>',LINK+'</head>')
    s=one(s,'function render(){navigation();scSyncFilters();',js.replace('EXTRA_DATA',payload)+'\nfunction render(){navigation();scSyncFilters();')
    s=one(s,'&&scMatches(f,q)});let sort=', '});rows=sc20Find(rows,q,$("sc-smart-mode").value);let sort=')
    s=one(s,"scSuggestions(rows,q);$('count').textContent=", "sc20Update(rows,q);$('count').textContent=")
    s=one(s,"sort:$('sort').value,readyOnly:", "sort:$('sort').value,searchMode:$('sc-smart-mode').value,readyOnly:")
    s=one(s,"function applyCatalog(state){if(!state)return;", "function applyCatalog(state){if(!state)return;$('sc-smart-mode').value=state.searchMode==='all'?'all':'smart';")
    s=one(s,"function clearFilters(){$('sc-ready-only').checked=false;", "function clearFilters(){$('sc-smart-mode').value='smart';sc20Closed=true;$('sc-ready-only').checked=false;")
    s=one(s,"e.preventDefault();saveCatalog();const state=catalogState();","e.preventDefault();sc20Remember();saveCatalog();const state=catalogState();")
    s=one(s,"options();scInitFilters();render();route();","options();scInitFilters();sc20Init();render();route();")
    return s

def apply_search(root,rows,js):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI20 expects public')
    index=root/'index.html';asset=root/'assets/sc-smart-search.css'
    if index.is_symlink() or asset.exists() or asset.is_symlink():raise ValueError('UI20 unsafe target')
    old=index.read_text(encoding='utf-8');extra=extras(rows);new=enhance(old,extra,js)
    index.write_text(new,encoding='utf-8');asset.write_text(CSS,encoding='utf-8')
    print('UI20:',len(rows),'works;',sum('aliases' in x for x in extra.values()),'with explicit aliases;',sum('actors' in x for x in extra.values()),'with actor metadata; home-only, no extra data requests',flush=True)
