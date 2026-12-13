"""UI17: extend generated library script and add a private local-only library page."""
import re
from pathlib import Path

LINK='<link rel="stylesheet" href="/assets/sc-library-v2.css">'
MAIN=re.compile(r'(<main>).*?(</main>)',re.S)
BODY='<section id="sc-lib"><h2>Моя библиотека</h2><p>Избранное, история и личные подборки. Данные хранятся в этом браузере, без регистрации и синхронизации с сервером.</p><p id="sc-lib-storage" hidden role="alert">Хранилище браузера недоступно или содержит повреждённые данные. Проверьте настройки браузера.</p><nav class="sc-lib-tabs" aria-label="Разделы библиотеки"><button type="button" data-sc-lib-tab="favorites">Избранное <span>0</span></button><button type="button" data-sc-lib-tab="history">История <span>0</span></button><button type="button" data-sc-lib-tab="watch">Посмотреть позже <span>0</span></button><button type="button" data-sc-lib-tab="groups">Личные подборки <span>0</span></button></nav><div id="sc-lib-group-controls" hidden><label>Подборка <select id="sc-lib-group"></select></label><button type="button" id="sc-lib-create">Создать подборку</button><button type="button" id="sc-lib-delete">Удалить подборку</button></div><div class="sc-lib-controls"><label>Поиск <input id="sc-lib-search" type="search" placeholder="Название произведения"></label><label>Категория <select id="sc-lib-category"><option value="">Все категории</option><option>Фильмы</option><option>Сериалы</option><option>Мультфильмы</option><option>Дорамы</option><option>Мультсериалы</option></select></label><label>Сортировка <select id="sc-lib-sort"><option value="new">Сначала последние</option><option value="old">Сначала ранние</option><option value="az">По названию</option></select></label><button type="button" id="sc-lib-clear">Очистить текущий список</button></div><p id="sc-lib-count" aria-live="polite"></p><p id="sc-lib-missing"></p><p id="sc-lib-empty" hidden>В этом списке пока ничего нет или нет совпадений.</p><div id="sc-lib-grid" class="sc-library-grid"></div><section class="sc-lib-transfer"><h3>Перенос библиотеки</h3><p>Экспорт сохраняет списки в JSON. Импорт объединяет записи с текущими списками, не заменяя их. Файл обрабатывается только в браузере.</p><button type="button" id="sc-lib-export">Экспорт JSON</button><label>Импорт JSON <input type="file" id="sc-lib-import" accept=".json,application/json"></label><p id="sc-lib-status" role="status" aria-live="polite"></p></section><p><a href="/favorites.html">Отдельное избранное</a> · <a href="/history.html">Отдельная история</a></p><noscript>Для работы библиотеки включите JavaScript.</noscript></section>'
CSS="""#sc-lib{min-width:0}#sc-lib h2{font-size:clamp(24px,4vw,36px);margin:12px 0}
#sc-lib .sc-lib-tabs,#sc-lib .sc-lib-controls,#sc-lib-group-controls{display:flex;flex-wrap:wrap;gap:10px;align-items:end;margin:16px 0}
#sc-lib button,#sc-lib select,#sc-lib input{min-height:44px;max-width:100%;font:inherit}
#sc-lib button{white-space:normal;overflow-wrap:anywhere}
#sc-lib [data-sc-lib-tab]{flex:1 1 155px;text-align:left}
#sc-lib [data-sc-lib-tab][aria-pressed=true]{background:#29496D;color:#EAF2FF;border-color:#8EC5FF}
#sc-lib [data-sc-lib-tab] span{font-weight:bold;display:block;font-size:20px}
#sc-lib label{display:flex;flex-direction:column;gap:5px;min-width:0}
#sc-lib .sc-lib-controls label:first-child{flex:1 1 200px}
#sc-lib input[type=search]{width:100%}
#sc-lib-grid .sc-card-wrap{min-width:0}
#sc-lib-grid .sc-lib-watch,#sc-lib-grid .sc-lib-remove,#sc-lib-grid .sc-lib-choose select,#sc-lib-grid .sc-lib-choose button{width:100%;min-width:0;font-size:13px}
#sc-lib-grid .sc-lib-choose{display:grid;gap:5px;min-width:0}
#sc-lib-grid .sc-lib-watch[aria-pressed=true]{border-color:#8EC5FF;color:#8EC5FF}
#sc-lib .sc-lib-transfer{margin:24px 0;padding:16px;border:1px solid #40536D;border-radius:12px;background:#182638;overflow-wrap:anywhere}
#sc-lib .sc-lib-transfer label{margin-top:12px}
#sc-lib [hidden]{display:none!important}
#sc-lib :focus-visible{outline:2px solid #8EC5FF;outline-offset:2px}
@media(max-width:600px){#sc-lib .sc-lib-controls label,#sc-lib .sc-lib-controls button,#sc-lib-group-controls label{flex:1 1 100%;width:100%}#sc-lib .sc-lib-tabs button{flex:1 1 120px}}
"""

def enhance_script(old,extension):
    anchor='\n})();\n'
    if not old.endswith(anchor) or old.count("const keys={favorites:'sc_favorites_v1',history:'sc_history_v1'}")!=1 or 'sc_library_v2' in old:
        raise ValueError('UI17 unexpected legacy library script')
    return old[:-len(anchor)]+'\n'+extension.rstrip()+anchor

def render_page(old):
    if old.count('</head>')!=1 or len(MAIN.findall(old))!=1 or 'id="sc-library-grid"' not in old or 'noindex,follow' not in old:
        raise ValueError('UI17 unexpected favorites template')
    result=MAIN.sub(lambda m:m[1]+BODY+m[2],old,count=1)
    result=result.replace('<title>Избранное — SCREENCAPS</title>','<title>Моя библиотека — SCREENCAPS</title>',1)
    if '<title>Моя библиотека — SCREENCAPS</title>' not in result:raise ValueError('UI17 missing title')
    return result.replace('</head>',LINK+'</head>',1)

def apply_library(root,extension):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI17 expects public')
    legacy=root/'sc-library.js';fav=root/'favorites.html';page=root/'library.html';asset=root/'assets/sc-library-v2.css'
    for p in (legacy,fav,page,asset):
        if p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('UI17 unsafe path')
    if page.exists() or asset.exists():raise ValueError('UI17 unexpected existing files')
    js=enhance_script(legacy.read_text(encoding='utf-8'),extension)
    html=render_page(fav.read_text(encoding='utf-8'))
    legacy.write_text(js,encoding='utf-8')
    page.write_text(html,encoding='utf-8')
    asset.write_text(CSS,encoding='utf-8')
    print('UI17: local library added; legacy pages unchanged; old storage keys preserved',flush=True)
