"""UI16: home-only filter controls; preserve original index and route semantics."""
import json,re
from pathlib import Path
from ui13_related import records

LINK='<link rel="stylesheet" href="/assets/sc-filters.css">'
OLD='<div class="filters"><label>Год от<select id="from"></select></label><label>Год до<select id="to"></select></label><label>Жанры (Ctrl для нескольких)<select id="genres" multiple size="4"></select></label><label>Страна<select id="country"><option value="">Все страны</option></select></label></div><button id="reset" style="margin-top:15px">Сбросить фильтры</button>'
NEW='<details id="sc-filter-panel" open><summary>Фильтры каталога <span id="sc-filter-badge" aria-live="polite"></span></summary><div class="sc-filter-grid"><label>Год от<select id="from"></select></label><label>Год до<select id="to"></select></label><label>Страна<select id="country"><option value="">Все страны</option></select></label><div class="sc-genre-field"><label for="genres">Жанры</label><select id="genres" multiple size="4"></select><details id="sc-genre-menu" hidden><summary id="sc-genre-summary">Выбрать жанры</summary><div id="sc-genre-options" role="group" aria-label="Жанры"></div></details><small>Совпадение по всем выбранным жанрам</small></div><label class="sc-ready-field"><input type="checkbox" id="sc-ready-only"> Только произведения с кадрами</label></div></details><div class="sc-filter-actions"><div id="sc-active-filters" aria-label="Активные фильтры"></div><button type="button" id="reset">Сбросить фильтры</button></div>'
CSS="""/* UI16 catalogue only. */
#sc-filter-panel{padding:12px 0;border:0;margin:6px 0}
#sc-filter-panel>summary{font-size:17px;font-weight:600;min-height:44px;display:list-item;padding:10px 0;cursor:pointer}
#sc-filter-badge{font-size:13px;font-weight:400;color:#AFC0D6;margin-left:6px}
.sc-filter-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;align-items:start}
.sc-filter-grid label,.sc-genre-field{display:flex;flex-direction:column;gap:6px;min-width:0}
.sc-filter-grid select{width:100%;min-height:44px;max-width:100%}
#sc-genre-menu{margin:0;padding:0;border:1px solid #40536D;border-radius:8px;min-width:0;background:#202D40}
#sc-genre-menu summary{min-height:44px;padding:10px;overflow-wrap:anywhere}
#sc-genre-options{display:grid;gap:2px;max-height:250px;overflow:auto;padding:6px}
#sc-genre-options label,.sc-filter-grid .sc-ready-field{display:flex;flex-direction:row;align-items:center;min-height:44px;gap:9px;overflow-wrap:anywhere;cursor:pointer}
#sc-genre-options label{padding:4px 6px}
#sc-genre-options input,.sc-ready-field input{width:18px;height:18px;flex-shrink:0;accent-color:#8EC5FF}
.sc-filter-grid .sc-ready-field{grid-column:1/-1}
.sc-filter-actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between}
#sc-active-filters{display:flex;flex-wrap:wrap;gap:7px;min-width:0}
#sc-active-filters button{min-height:44px;max-width:100%;white-space:normal;overflow-wrap:anywhere;border:1px solid #40536D;background:#223650;color:#EAF2FF;font-size:13px;text-align:left}
#reset{min-height:44px}
#sc-filter-panel :focus-visible,#sc-active-filters button:focus-visible,#reset:focus-visible{outline:2px solid #8EC5FF;outline-offset:2px}
@media(max-width:850px){.sc-filter-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:400px){.sc-filter-grid{grid-template-columns:minmax(0,1fr)}}
"""
JS=r"""
const scReadyIds=new Set(READY_IDS);
function scHasFrames(f){
  if(staticPages.has(f.id))return scReadyIds.has(f.id);
  return serial(f)?(f.episodes||[]).some(s=>s.items.some(ep=>ep.ready)):!!(vkURLs(f.album).length||vkURLs(f.post).length);
}
let scFilterOptionsKey='',scFilterChipsKey='';
function scSyncFilters(){
  const genres=$('genres'),menu=$('sc-genre-menu'),choices=$('sc-genre-options');
  const opts=Array.from(genres.options),key=JSON.stringify(opts.map(o=>[o.value,o.text]));
  if(key!==scFilterOptionsKey){
    scFilterOptionsKey=key;choices.replaceChildren();
    for(const o of opts){
      const label=document.createElement('label'),input=document.createElement('input');
      input.type='checkbox';input.value=o.value;
      input.addEventListener('change',()=>{
        for(const opt of genres.options)if(opt.value===input.value)opt.selected=input.checked;
        page=1;render();
      });
      label.append(input,document.createTextNode(o.text));choices.append(label);
    }
  }
  const selected=new Set(Array.from(genres.selectedOptions,o=>o.value));
  for(const input of choices.querySelectorAll('input'))input.checked=selected.has(input.value);
  genres.hidden=true;menu.hidden=false;
  $('sc-genre-summary').textContent=selected.size?'Выбрано жанров: '+selected.size:'Выбрать жанры';
  const chips=[];
  const add=(id,label,remove)=>chips.push({id,label,remove});
  if(category!=='Все')add('category',category,()=>{category='Все'});
  if(letter!=='Все')add('letter','Буква: '+letter,()=>{letter='Все'});
  if($('search').value.trim())add('search','Поиск: '+$('search').value,()=>{$('search').value=''});
  if($('from').value)add('from','От '+$('from').value,()=>{$('from').value=''});
  if($('to').value)add('to','До '+$('to').value,()=>{$('to').value=''});
  if($('country').value)add('country',$('country').value,()=>{$('country').value=''});
  for(const value of selected)add('genre:'+value,value,()=>{for(const o of genres.options)if(o.value===value)o.selected=false});
  if($('sc-ready-only').checked)add('ready','Кадры доступны',()=>{$('sc-ready-only').checked=false});
  if($('sort').value!=='az')add('sort','Сортировка: '+$('sort').selectedOptions[0].text,()=>{$('sort').value='az'});
  const chipKey=JSON.stringify(chips.map(c=>[c.id,c.label]));
  if(chipKey!==scFilterChipsKey){
    scFilterChipsKey=chipKey;
    $('sc-active-filters').replaceChildren(...chips.map(c=>{
      const b=document.createElement('button');b.type='button';b.dataset.filter=c.id;b.textContent=c.label+' ×';
      b.setAttribute('aria-label','Убрать фильтр: '+c.label);
      b.onclick=()=>{c.remove();page=1;render();};return b;
    }));
  }
  $('sc-filter-badge').textContent=chips.length?'· '+chips.length+' активных':'';
}
function scInitFilters(){
  if(window.matchMedia('(max-width: 700px)').matches)$('sc-filter-panel').open=false;
  $('sc-filter-panel').addEventListener('toggle',saveCatalog);
  $('sc-ready-only').addEventListener('change',()=>{page=1;render()});
  scSyncFilters();
}
"""
def one(s,a,b):
    if s.count(a)!=1:raise ValueError('UI16 unexpected anchor: '+a[:120])
    return s.replace(a,b,1)

def enhance(s,ready):
    if LINK in s or 'id="sc-filter-panel"' in s:raise ValueError('UI16 already applied')
    s=one(s,OLD,NEW)
    s=one(s,'</head>',LINK+'</head>')
    s=one(s,'function catalogState(){',JS.replace('READY_IDS',json.dumps(sorted(ready),ensure_ascii=True))+'\nfunction catalogState(){')
    s=one(s,"sort:$('sort').value,scroll:window.scrollY","sort:$('sort').value,readyOnly:$('sc-ready-only').checked,filterOpen:$('sc-filter-panel').open,scroll:window.scrollY")
    s=one(s,"function applyCatalog(state){if(!state)return;","function applyCatalog(state){if(!state)return;$('sc-ready-only').checked=state.readyOnly===true;if(typeof state.filterOpen==='boolean')$('sc-filter-panel').open=state.filterOpen;")
    s=one(s,"function clearFilters(){category=letter='Все';","function clearFilters(){$('sc-ready-only').checked=false;category=letter='Все';")
    s=one(s,"return(category==='Все'||f.type===category)","return(!$('sc-ready-only').checked||scHasFrames(f))&&(category==='Все'||f.type===category)")
    s=one(s,"function render(){navigation();","function render(){navigation();scSyncFilters();")
    s=one(s,"options();render();route();$('status').textContent='Загрузка каталога…';","options();scInitFilters();render();route();$('status').textContent='Загрузка каталога…';")
    return s

def apply_filters(root,rows,sheets,special_groups,material_ready,vk_urls):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI16 expects public')
    index=root/'index.html';asset=root/'assets/sc-filters.css'
    if index.is_symlink() or asset.exists() or asset.is_symlink() or not index.resolve().is_relative_to(root) or not asset.resolve().is_relative_to(root):raise ValueError('UI16 unsafe target')
    items=records(rows,sheets,special_groups,material_ready,vk_urls)
    ready={ident for ident,r in items.items() if r['ready']}
    old=index.read_text(encoding='utf-8')
    new=enhance(old,ready)
    if len(new.encode())-len(old.encode())>100000:raise ValueError('UI16 home size budget exceeded')
    index.write_text(new,encoding='utf-8')
    asset.write_text(CSS,encoding='utf-8')
    print('UI16:',len(ready),'works with materials out of',len(items),'no extra data requests',flush=True)
