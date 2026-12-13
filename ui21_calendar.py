"""UI21: augment the generated UI14 history, not the source catalogue."""
from pathlib import Path
from datetime import datetime
from collections import Counter
from ui14_updates import new_signatures, DAY, SCRIPT, OLD_COUNT

LINK='<link rel="stylesheet" href="/assets/sc-calendar.css">'
PANEL="""<section id="sc-calendar" class="panel" aria-labelledby="sc-cal-title" hidden><h3 id="sc-cal-title">Календарь обновлений</h3><p class="sc-cal-note">Даты добавления в каталог, не даты выхода. Число в ячейке — количество записей обновлений по выбранным фильтрам, включая объединённые серии как одну запись.</p><div class="sc-cal-modes" role="group" aria-label="Период обновлений"><button type="button" data-cal-mode="all" aria-pressed="true">Вся история</button><button type="button" data-cal-mode="day" aria-pressed="false">День</button><button type="button" data-cal-mode="week" aria-pressed="false">Неделя</button><button type="button" data-cal-mode="month" aria-pressed="false">Месяц</button></div><div class="sc-cal-nav"><button type="button" id="sc-cal-prev" aria-label="Предыдущий месяц">←</button><h4 id="sc-cal-month" aria-live="polite"></h4><button type="button" id="sc-cal-next" aria-label="Следующий месяц">→</button></div><div class="sc-cal-weekdays" aria-hidden="true"><span>Пн</span><span>Вт</span><span>Ср</span><span>Чт</span><span>Пт</span><span>Сб</span><span>Вс</span></div><div id="sc-cal-grid" role="group" aria-label="Даты обновлений"></div><p id="sc-cal-summary" role="status"></p></section>"""
CSS="""/* UI21: calendar only. Existing feed remains the source of truth. */
#sc-calendar[hidden]{display:none!important}
#sc-calendar{min-width:0;max-width:100%;margin:12px 0 16px;padding:clamp(9px,2.5vw,24px);box-sizing:border-box}
#sc-calendar h3{margin:0 0 8px;color:#EAF2FF}
#sc-calendar .sc-cal-note,#sc-cal-summary{font-size:14px;color:#C3D2E5;overflow-wrap:anywhere}
.sc-cal-modes{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}
#sc-calendar button{box-sizing:border-box;min-width:0;min-height:44px;max-width:100%;border:1px solid #40536D;background:#202D40;color:#EAF2FF;border-radius:8px;padding:8px 10px;font:inherit;white-space:normal;overflow-wrap:anywhere;cursor:pointer}
#sc-calendar button[aria-pressed=true]{background:#29496D;border-color:#8EC5FF}
#sc-calendar button:disabled{opacity:.45;cursor:default}
#sc-calendar button:focus-visible{outline:2px solid #8EC5FF;outline-offset:2px}
.sc-cal-nav{display:grid;grid-template-columns:44px minmax(0,1fr) 44px;gap:8px;align-items:center;margin:10px 0}
#sc-cal-month{margin:0;text-align:center;font-size:clamp(16px,3vw,22px);overflow-wrap:anywhere}
.sc-cal-weekdays,#sc-cal-grid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px;min-width:0}
.sc-cal-weekdays span{text-align:center;color:#AFC0D6;font-size:12px;padding:6px 0}
#sc-cal-grid button{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;padding:5px 1px;min-height:52px;font-variant-numeric:tabular-nums}
#sc-cal-grid button small{font-size:clamp(10px,2.4vw,13px);max-width:100%;overflow-wrap:anywhere;color:#C3D2E5;line-height:1.05}
#sc-cal-grid button[data-count="0"] small{opacity:.75}
#sc-cal-grid button[data-selected=true]{box-shadow:inset 0 0 0 2px #AFC0D6}
#sc-cal-summary{margin:12px 0 0}
@media(max-width:400px){.sc-cal-weekdays,#sc-cal-grid{gap:2px}.sc-cal-modes button{flex:1 1 40%;font-size:13px}}
"""
def one(s,a,b):
    if s.count(a)!=1:raise ValueError('UI21 unexpected anchor: '+a[:100])
    return s.replace(a,b,1)

def enhance_page(s):
    if LINK in s or 'id="sc-calendar"' in s:raise ValueError('UI21 already applied')
    before=new_signatures(s)
    for date in DAY.findall(s):
        parsed=datetime.strptime(date,'%d.%m.%Y')
        if parsed.strftime('%d.%m.%Y')!=date:raise ValueError('UI21 noncanonical date')
    s=one(s,'</head>',LINK+'</head>')
    s=one(s,OLD_COUNT,PANEL+OLD_COUNT)
    if new_signatures(s)!=before:raise ValueError('UI21 history changed')
    return s

def enhance_js(s,calendar):
    if 'const calRowDate=' in s:raise ValueError('UI21 already applied')
    s=one(s,'  matched=rows.filter(r=>','  const period=calRange(calSelected,calMode);\n  matched=rows.filter(r=>calMatches(r,period)&&')
    s=one(s,'  show();\n}\nkind.addEventListener','  show();calRender();\n}\nkind.addEventListener')
    s=one(s,'filter();\n})();',calendar+'\nfilter();\n})();')
    return s

def apply_calendar(root,calendar):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI21 expects public')
    page=root/'updates.html';js=root/'assets/sc-updates.js';css=root/'assets/sc-calendar.css'
    for p in (page,js,css):
        if p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('UI21 unsafe target')
    if css.exists():raise ValueError('UI21 existing CSS')
    old=page.read_text(encoding='utf-8')
    new=enhance_page(old);script=enhance_js(js.read_text(encoding='utf-8'),calendar)
    page.write_text(new,encoding='utf-8');js.write_text(script,encoding='utf-8');css.write_text(CSS,encoding='utf-8')
    print('UI21:',sum(new_signatures(new).values()),'entries;',len(DAY.findall(new)),'actual dates; no duplicated entries or extra data requests',flush=True)
