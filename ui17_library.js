/* UI17 extension inside the existing sc-library.js closure. */
const libKey='sc_library_v2', libLimit=10000, maxGroups=100, maxFile=2000000;
const libId=/^[A-Za-z0-9_-]{1,100}$/;
let libFailure=false, libMemory={watch:[],groups:[]}, libTab='favorites', libGroup='';
const libPage=location.pathname==='/library.html';
function libEntries(a){
 if(!Array.isArray(a)||a.length>libLimit)throw Error('Недопустимый список');
 const m=new Map();
 for(const x of a){
  if(!x||typeof x.id!=='string'||!libId.test(x.id)||!Number.isSafeInteger(x.at)||x.at<0||x.at>8640000000000000)throw Error('Недопустимая запись');
  const id=canonical(x.id);m.set(id,Math.max(m.get(id)||0,x.at));
 }
 return [...m].map(([id,at])=>({id,at})).sort((a,b)=>b.at-a.at);
}
function libName(s){
 if(typeof s!=='string'||!s.trim()||s.trim().length>80||/[\u0000-\u001f\u007f]/.test(s))throw Error('Название должно содержать от 1 до 80 символов');
 return s.trim();
}
function libValidate(x){
 if(!x||!Array.isArray(x.groups)||x.groups.length>maxGroups)throw Error('Недопустимые подборки');
 const names=new Set(),groups=[];
 for(const g of x.groups){
  const name=libName(g.name);if(names.has(name))throw Error('Повторное название подборки');names.add(name);
  groups.push({name,entries:libEntries(g.entries)});
 }
 return {watch:libEntries(x.watch),groups};
}
function libRead(){
 try{if(!libFailure){const raw=localStorage.getItem(libKey);if(raw)libMemory=libValidate(JSON.parse(raw));else libMemory={watch:[],groups:[]};}}catch{libFailure=true}
 return libMemory;
}
function libStatus(s){const el=document.getElementById('sc-lib-status');if(el)el.textContent=s;else if(s.startsWith('Не удалось'))alert(s)}
function libWrite(x){
 if(libFailure){libStatus('Не удалось сохранить: сначала восстановите доступ к хранилищу.');return false}
 try{x=libValidate(x)}catch(e){libStatus('Не удалось сохранить: '+e.message);return false}
 try{localStorage.setItem(libKey,JSON.stringify(x));libFailure=false;libMemory=x;}
 catch{libStatus('Не удалось сохранить: хранилище недоступно или переполнено.');return false}
 libRefresh();return true;
}
function libMerge(a,b){return libEntries([...a,...b])}
function libToggleWatch(id){
 id=canonical(id);if(!byId.has(id))return;
 const x=libRead(),has=x.watch.some(r=>r.id===id);
 libWrite({...x,watch:has?x.watch.filter(r=>r.id!==id):libMerge(x.watch,[{id,at:Date.now()}])});
}
function libBtn(label,fn,cls){const b=node('button',label,cls);b.type='button';b.onclick=fn;return b}
function libWatchButton(id,watch){
 const b=libBtn('Посмотреть позже',()=>libToggleWatch(id),'sc-lib-watch');b.dataset.scWatch=id;libPaintWatch(b,watch);return b;
}
function libPaintWatch(b,watch){
 const on=(watch||new Set(libRead().watch.map(x=>x.id))).has(b.dataset.scWatch);
 b.textContent=on?'✓ В списке «Позже»':'Посмотреть позже';b.setAttribute('aria-pressed',String(on));
}
function libChooseGroup(id,groups){
 const wrap=node('div',undefined,'sc-lib-choose'),select=node('select');select.setAttribute('aria-label','Выберите личную подборку');
 select.append(new Option('Выберите подборку',''));
 for(const g of (groups||libRead().groups))select.append(new Option(g.name,g.name));
 const add=libBtn('В подборку',()=>{
  if(!select.value)return;
  const x=libRead(),groups=x.groups.map(g=>g.name===select.value?{name:g.name,entries:libMerge(g.entries,[{id,at:Date.now()}])}:g);
  if(libWrite({...x,groups}))libStatus('Добавлено в подборку.');
 });
 const create=libBtn('Новая подборка',()=>{
  const value=prompt('Название подборки');if(value===null)return;
  try{const name=libName(value),x=libRead();if(x.groups.some(g=>g.name===name))throw Error('Такая подборка уже есть');
   if(libWrite({...x,groups:[...x.groups,{name,entries:[{id,at:Date.now()}]}]})){select.append(new Option(name,name));select.value=name;libStatus('Подборка создана.');}
  }catch(e){if(libPage)libStatus(e.message);else alert(e.message)}
 });
 wrap.append(select,add,create);return wrap;
}
const libOldDetail=window.scLibraryDetail;
window.scLibraryDetail=function(box,id){
 libOldDetail(box,id);id=canonical(id);if(!byId.has(id)||box.querySelector('[data-sc-watch]'))return;
 const fav=box.querySelector('[data-sc-fav]');if(!fav)return;
 const wrap=node('div',undefined,'sc-lib-detail-actions');wrap.style.cssText='display:flex;flex-wrap:wrap;gap:8px;align-items:start;max-width:100%;margin:8px 0';const choose=libChooseGroup(id);choose.style.cssText='display:flex;flex-wrap:wrap;gap:8px;max-width:100%;min-width:0';choose.querySelector('select').style.maxWidth='100%';wrap.append(libWatchButton(id),choose);fav.after(wrap);
};
function libRefresh(){
 const watch=new Set(libRead().watch.map(x=>x.id));document.querySelectorAll('[data-sc-watch]').forEach(b=>libPaintWatch(b,watch));
 if(libPage)libRender();
}
function libNav(){
 for(const nav of document.querySelectorAll('header .sc-utility,header .topnav:not(.sc-primary)')){
  if(nav.querySelector('[data-sc-lib-nav]'))continue;
  const a=node('a','Моя библиотека');a.href='/library.html';a.dataset.scLibNav='1';
  if(libPage)a.setAttribute('aria-current','page');nav.append(a);
 }
}
function libList(x){
 if(libTab==='watch')return x.watch;
 if(libTab==='groups')return x.groups.find(g=>g.name===libGroup)?.entries||[];
 return read(libTab);
}
function libRemove(id){
 if(libTab==='watch'){libToggleWatch(id);return}
 if(libTab==='groups'){const x=libRead();libWrite({...x,groups:x.groups.map(g=>g.name===libGroup?{...g,entries:g.entries.filter(r=>r.id!==id)}:g)});return}
 write(libTab,read(libTab).filter(r=>r.id!==id));libRefresh();
}
function libRender(){
 const grid=document.getElementById('sc-lib-grid');if(!grid)return;
 const x=libRead(),group=document.getElementById('sc-lib-group');
 const prev=libGroup;group.replaceChildren(new Option('Выберите подборку',''));
 for(const g of x.groups)group.append(new Option(g.name,g.name));
 libGroup=x.groups.some(g=>g.name===prev)?prev:(x.groups[0]?.name||'');group.value=libGroup;
 document.getElementById('sc-lib-group-controls').hidden=libTab!=='groups';
 for(const b of document.querySelectorAll('[data-sc-lib-tab]')){
  b.setAttribute('aria-pressed',String(b.dataset.scLibTab===libTab));
  const k=b.dataset.scLibTab,n=k==='groups'?x.groups.length:k==='watch'?x.watch.length:read(k).length;
  b.querySelector('span').textContent=String(n);
 }
 const q=document.getElementById('sc-lib-search').value.trim().toLocaleLowerCase('ru'),cat=document.getElementById('sc-lib-category').value,sort=document.getElementById('sc-lib-sort').value;
 const all=libList(x),list=all.filter(r=>byId.has(r.id)).map(r=>({...byId.get(r.id),at:r.at})).filter(r=>(!cat||r.category===cat)&&(!q||(r.title+' '+(r.original||'')).toLocaleLowerCase('ru').includes(q)));
 if(sort==='az')list.sort((a,b)=>a.title.localeCompare(b.title,'ru'));if(sort==='old')list.sort((a,b)=>a.at-b.at);if(sort==='new')list.sort((a,b)=>b.at-a.at);
 document.getElementById('sc-lib-count').textContent='Найдено: '+list.length;
 document.getElementById('sc-lib-missing').textContent=all.filter(r=>!byId.has(r.id)).length?'Недоступные записи сохранены в библиотеке и экспорте: '+all.filter(r=>!byId.has(r.id)).length:'';
 document.getElementById('sc-lib-empty').hidden=!!list.length;
 grid.replaceChildren();const watch=new Set(x.watch.map(r=>r.id));
 for(const r of list){
  const a=node('a',undefined,'movie');a.href=r.href;
  const p=node('div',undefined,'poster'),im=node('img');im.alt='';im.loading='lazy';im.decoding='async';im.onerror=()=>{im.onerror=null;im.src='/assets/posters/placeholder.svg'};im.src=r.poster||'/assets/posters/placeholder.svg';p.append(im);
  const info=node('div',undefined,'info');info.append(node('strong',r.title),node('small',[r.year,r.category].filter(Boolean).join(' · ')));a.append(p,info);
  const wrap=window.scLibraryCard(a,r.id);wrap.append(libWatchButton(r.id,watch),libChooseGroup(r.id,x.groups),libBtn('Удалить из списка',()=>libRemove(r.id),'sc-lib-remove'));grid.append(wrap);
 }
 sync();
 document.getElementById('sc-lib-storage').hidden=!libFailure&&!failed.size;
}
function libExport(){
 const x=libRead(),obj={format:'SCREENCAPS_LIBRARY',version:2,favorites:read('favorites'),history:read('history'),watch:x.watch,groups:x.groups};
 if(libFailure||failed.size){libStatus('Не удалось экспортировать: хранилище недоступно.');return}
 const blob=new Blob([JSON.stringify(obj)],{type:'application/json'});if(blob.size>maxFile){libStatus('Файл превышает лимит 2 МБ. Уменьшите размер списков.');return}const url=URL.createObjectURL(blob),a=node('a');
 a.href=url;a.download='screencaps-library.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function libImport(raw){
 if(raw.length>maxFile)throw Error('Файл слишком большой');
 const p=JSON.parse(raw);
 if(!p||p.format!=='SCREENCAPS_LIBRARY'||p.version!==2)throw Error('Неподдерживаемый формат файла');
 const imported=libValidate(p),fav=libEntries(p.favorites),hist=libEntries(p.history),x=libRead();
 if(libFailure||failed.size)throw Error('Текущее хранилище недоступно');
 const existing=k=>libEntries(JSON.parse(localStorage.getItem(keys[k])||'[]'));
 const groups=x.groups.map(g=>({name:g.name,entries:g.entries}));
 for(const g of imported.groups){const old=groups.find(a=>a.name===g.name);if(old)old.entries=libMerge(old.entries,g.entries);else groups.push(g)}
 const merged=libValidate({watch:libMerge(x.watch,imported.watch),groups});
 const updates=[[keys.favorites,JSON.stringify(libMerge(existing('favorites'),fav))],[keys.history,JSON.stringify(libMerge(existing('history'),hist))],[libKey,JSON.stringify(merged)]];
 if(!confirm('Объединить данные из файла с текущей библиотекой? Существующие записи сохранятся.'))return false;
 // Validate the entire payload before writing; roll back previous keys if storage rejects a write.
 const backup=updates.map(([k])=>[k,localStorage.getItem(k)]),written=[];
 try{for(const [k,v] of updates){localStorage.setItem(k,v);written.push(k)}}
 catch(e){for(const [k,v] of backup.filter(([k])=>written.includes(k))){try{if(v===null)localStorage.removeItem(k);else localStorage.setItem(k,v)}catch{}}throw Error('Не удалось записать импорт. Проверьте доступность хранилища.')}
 failed.clear();libFailure=false;libMemory=merged;libRefresh();libStatus('Импорт завершён. Записи объединены без дубликатов.');return true;
}
function libInit(){
 libNav();if(!libPage)return;
 for(const b of document.querySelectorAll('[data-sc-lib-tab]'))b.onclick=()=>{libTab=b.dataset.scLibTab;libRender()};
 for(const id of ['sc-lib-search','sc-lib-category','sc-lib-sort'])document.getElementById(id).addEventListener(id==='sc-lib-search'?'input':'change',libRender);
 document.getElementById('sc-lib-group').onchange=e=>{libGroup=e.target.value;libRender()};
 document.getElementById('sc-lib-create').onclick=()=>{const v=prompt('Название подборки');if(v===null)return;try{const name=libName(v),x=libRead();if(x.groups.some(g=>g.name===name))throw Error('Такая подборка уже есть');libGroup=name;libWrite({...x,groups:[...x.groups,{name,entries:[]}]})}catch(e){libStatus(e.message)}};
 document.getElementById('sc-lib-delete').onclick=()=>{if(libGroup&&confirm('Удалить подборку «'+libGroup+'»? Остальные списки сохранятся.')){const x=libRead();libWrite({...x,groups:x.groups.filter(g=>g.name!==libGroup)})}};
 document.getElementById('sc-lib-export').onclick=libExport;
 document.getElementById('sc-lib-import').onchange=async e=>{const f=e.target.files[0];if(!f)return;try{if(f.size>maxFile)throw Error('Файл слишком большой');libImport(await f.text())}catch(err){libStatus('Импорт не выполнен: '+err.message)}finally{e.target.value=''}};
 document.getElementById('sc-lib-clear').onclick=()=>{if(!confirm('Очистить только текущий список?'))return;const x=libRead();if(libTab==='watch')libWrite({...x,watch:[]});else if(libTab==='groups')libWrite({...x,groups:x.groups.map(g=>g.name===libGroup?{...g,entries:[]}:g)});else{write(libTab,[]);libRefresh()}};
 libRender();
}
const libOldWrite=write;
write=function(k,a){libOldWrite(k,a);if(libPage)libRender()};
document.addEventListener('DOMContentLoaded',libInit);
window.addEventListener('pageshow',libRefresh);
window.addEventListener('storage',e=>{if(e.key===null||e.key===libKey||Object.values(keys).includes(e.key)){libFailure=false;libRefresh()}});
