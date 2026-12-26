/* UI22 extension inside existing library closure. Local-only state. */
const subKey='sc_subscriptions_v1',subMax=100000,subEventKey=/^[a-f0-9]{24}$/;
let subFailure=false,subRaw=null,subMemory=[],subIndex=new Map(),subPromise=null,subError='',subLimit=40;
let subLoaded=new Set(),subFull=false;
const subBucket=id=>[...canonical(id)].reduce((n,c,i)=>n+(i+1)*c.charCodeAt(0),0)%64;
const subBuckets=ids=>[...new Set(ids.map(canonical).filter(id=>byId.has(id)).map(subBucket))];
const subReady=state=>subFull||subBuckets(state.map(r=>r.id)).every(b=>subLoaded.has(b));
const subPage=!!libPage;
function subValidate(value){
 if(!Array.isArray(value)||value.length>libLimit)throw Error('Недопустимый список подписок');
 const out=new Map();let total=0;
 for(const r of value){
  if(!r||typeof r.id!=='string'||!libId.test(r.id)||!Number.isSafeInteger(r.at)||r.at<0||r.at>8640000000000000||!Array.isArray(r.seen)||r.seen.length>subMax)throw Error('Недопустимая подписка');
  total+=r.seen.length;if(total>subMax)throw Error('Слишком много записей подписок');
  if(r.seen.some(k=>typeof k!=='string'||!subEventKey.test(k)))throw Error('Недопустимый ключ обновления');
  const id=canonical(r.id),prev=out.get(id);
  out.set(id,{id,at:prev?Math.min(prev.at,r.at):r.at,seen:[...new Set([...(prev?.seen||[]),...r.seen])].sort()});
 }
 const result=[...out.values()].sort((a,b)=>b.at-a.at||a.id.localeCompare(b.id));
 if(JSON.stringify(result).length>maxFile)throw Error('Список подписок слишком большой');
 return result;
}
function subMerge(a,b){return subValidate([...a,...b])}
function subRead(){
 try{
  const raw=localStorage.getItem(subKey)||'[]';
  if(raw!==subRaw||subFailure){subMemory=subValidate(JSON.parse(raw));subRaw=raw}
  subFailure=false;
 }catch{subFailure=true}
 return subMemory;
}
function subStatus(s){
 const p=document.getElementById('sc-sub-status');if(p)p.textContent=s;else if(s)alert(s);
}
function subWrite(value){
 subRead();
 if(subFailure){subStatus('Не удалось сохранить подписки: хранилище недоступно или повреждено.');return false}
 try{const v=subValidate(value),raw=JSON.stringify(v);localStorage.setItem(subKey,raw);subMemory=v;subRaw=raw}
 catch(e){subStatus('Не удалось сохранить подписки: '+e.message);return false}
 subRefresh();return true;
}
function subParseIndex(obj){
 if(!obj||obj.schema!==1||!Array.isArray(obj.events)||obj.events.length>200000)throw Error('Недопустимая лента');
 const byWork=new Map(),keys=new Set();
 for(const e of obj.events){
  if(!Array.isArray(e)||e.length!==6)throw Error('Недопустимое обновление');
  const [id,key,day,kind,href,label]=e;
  if(typeof id!=='string'||!libId.test(id)||!byId.has(canonical(id))||typeof key!=='string'||!subEventKey.test(key)||keys.has(key)||typeof day!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(day)||!['work','episode'].includes(kind)||typeof href!=='string'||!/^\/(films|episodes)\/[A-Za-z0-9_-]+\.html$/.test(href)||typeof label!=='string'||label.length>3000)throw Error('Недопустимое обновление');
  const d=new Date(day+'T00:00:00Z');
  if(!Number.isFinite(d.getTime())||d.toISOString().slice(0,10)!==day)throw Error('Недопустимая дата');
  if(kind==='work'&&href!==byId.get(canonical(id)).href)throw Error('Недопустимая ссылка произведения');
  if(kind==='episode'&&(!href.startsWith('/episodes/')||canonical(episodes[href.slice(10,-5)])!==canonical(id)))throw Error('Недопустимая ссылка серии');
  keys.add(key);
  const ident=canonical(id),list=byWork.get(ident)||[];
  list.push({id:ident,key,day,kind,href,label});byWork.set(ident,list);
 }
 return byWork;
}
async function subFetch(path){
 const r=await fetch(path,{cache:'no-cache',credentials:'same-origin'});
 if(!r.ok)throw Error('HTTP '+r.status);
 return subParseIndex(await r.json());
}
async function subLoad(extra=[]){
 const ids=[...subRead().map(r=>r.id),...extra];
 const needed=subBuckets(ids).filter(b=>!subLoaded.has(b));
 if(subFull||!needed.length)return subIndex;
 if(subPromise){const result=await subPromise;return result?subLoad(extra):null}
 subError='';
 subPromise=(async()=>{
  // Small personal libraries download only their buckets. Large ones use the
  // compatible full feed rather than making many HTTP requests.
  if(needed.length<=8){
   try{
    const chunks=await Promise.all(needed.map(async b=>{
     const map=await subFetch('/assets/sc-subscription-shards/'+b+'.json');
     if([...map.keys()].some(id=>subBucket(id)!==b))throw Error('Неверная часть ленты');
     return [b,map];
    }));
    for(const [b,map] of chunks){
     for(const [id,list] of map)subIndex.set(id,list);
     subLoaded.add(b);
    }
    return subIndex;
   }catch{/* Old deployments or unavailable shards: use validated full feed. */}
  }
  subIndex=await subFetch('/assets/sc-subscription-feed.json');subFull=true;
  return subIndex;
 })().catch(()=>{subError='Не удалось загрузить историю обновлений. Повторите попытку при посещении сайта.';return null}).finally(()=>{subPromise=null});
 return subPromise;
}
function subEvents(state){
 if(!subReady(state))return [];
 return state.flatMap(r=>{
  const seen=new Set(r.seen);
  return (subIndex.get(r.id)||[]).map(e=>({...e,unread:!seen.has(e.key)}));
 }).sort((a,b)=>b.day.localeCompare(a.day)||a.id.localeCompare(b.id)||a.key.localeCompare(b.key));
}
function subPaint(b,state){
 const on=state.some(r=>r.id===b.dataset.scSub);
 b.textContent=on?'✓ Отслеживается':'🔔 Подписаться';b.setAttribute('aria-pressed',String(on));
 b.setAttribute('aria-label',on?'Отписаться от произведения':'Подписаться на произведение');
}
function subButton(id){
 const b=node('button','','sc-sub-button');b.type='button';b.dataset.scSub=canonical(id);
 subPaint(b,subRead());b.onclick=async()=>{
  if(b.disabled)return;b.disabled=true;
  try{await subToggle(b.dataset.scSub)}finally{b.disabled=false}
 };return b;
}
async function subToggle(id){
 id=canonical(id);let state=subRead();
 if(subFailure){subStatus('Не удалось изменить подписки: хранилище недоступно.');return}
 if(state.some(r=>r.id===id)){subWrite(state.filter(r=>r.id!==id));return}
 if(!byId.has(id))return;
 const index=await subLoad([id]);
 if(!index){subStatus(subError);return}
 state=subRead();if(subFailure){subStatus('Не удалось сохранить подписки.');return}
 if(state.some(r=>r.id===id))return;
 // Baseline is exactly the events already present when the user subscribes.
 // New events with older source dates can still be detected on the next visit.
 subWrite([...state,{id,at:Date.now(),seen:(index.get(id)||[]).map(e=>e.key)}]);
}
function subMark(id,key){
 const state=subRead();if(subFailure||!subReady(state))return;
 const updates=state.map(r=>r.id===id?{...r,seen:[...new Set([...r.seen,key])]}:r);subWrite(updates);
}
function subMarkAll(){
 const state=subRead();if(subFailure||!subReady(state))return;
 subWrite(state.map(r=>({...r,seen:[...new Set([...r.seen,...(subIndex.get(r.id)||[]).map(e=>e.key)])]})));
}
function subNav(){
 for(const nav of document.querySelectorAll('header .sc-utility,header .topnav:not(.sc-primary)')){
  if(nav.querySelector('[data-sc-sub-nav]'))continue;
  const a=node('a','🔔 Подписки ');a.href='/library.html#sc-subscriptions';a.dataset.scSubNav='1';
  const badge=node('span','0','sc-sub-badge');badge.dataset.scSubBadge='1';a.append(badge);nav.append(a);
 }
}
function subRender(state,events){
 const badges=document.querySelectorAll('[data-sc-sub-badge]');
 const unread=events.filter(e=>e.unread).length,unavailable=subFailure||!subReady(state);
 for(const b of badges){b.textContent=unavailable?'…':String(unread);b.parentElement.setAttribute('aria-label',unavailable?'Мои подписки, обновления недоступны':'Мои подписки, непрочитанных: '+unread)}
 document.querySelectorAll('[data-sc-sub]').forEach(b=>subPaint(b,state));
 const list=document.getElementById('sc-sub-list'),feed=document.getElementById('sc-sub-feed');if(!list||!feed)return;
 const cat=document.getElementById('sc-sub-category').value,only=document.getElementById('sc-sub-unread').checked;
 const eligible=id=>!cat||byId.get(id)?.category===cat;
 const counts=new Map();for(const e of events)if(e.unread)counts.set(e.id,(counts.get(e.id)||0)+1);
 const subscriptions=state.filter(r=>eligible(r.id));
 list.replaceChildren();feed.replaceChildren();
 document.getElementById('sc-sub-read-all').disabled=!!unavailable||!unread;
 document.getElementById('sc-sub-status').textContent=subFailure?'Хранилище подписок недоступно или повреждено.':subError|| (unavailable?'Загрузка обновлений…':'Подписок: '+state.length+' · Непрочитанных: '+unread);
 for(const r of subscriptions){
  const work=byId.get(r.id),row=node('div',undefined,'sc-sub-row'),text=node('div');
  if(work){const a=node('a',work.title);a.href=work.href;text.append(a,node('small',work.category+' · '+(unavailable?'Обновления недоступны':'Новых: '+(counts.get(r.id)||0))))}
  else{text.append(node('strong','Недоступное произведение: '+r.id),node('small','Подписка сохранена в экспорте'))}
  const b=libBtn('Отписаться',()=>subToggle(r.id));b.disabled=subFailure;row.append(text,b);list.append(row);
 }
 if(!subscriptions.length)list.append(node('p',state.length?'Нет подписок в выбранной категории.':'Подпишитесь на произведение в каталоге или его карточке.'));
 const filtered=events.filter(e=>eligible(e.id)&&(!only||e.unread));
 for(const e of filtered.slice(0,subLimit)){
  const row=node('div',undefined,'sc-sub-row');row.dataset.unread=String(e.unread);row.dataset.subEvent=e.key;
  const text=node('div'),a=node('a',e.label);a.href=e.href;text.append(a,node('small',e.day.split('-').reverse().join('.')+' · '+(e.kind==='work'?'Произведение':'Материалы серии')+(e.unread?' · Новое':'')));
  row.append(text);if(e.unread)row.append(libBtn('Прочитано',()=>subMark(e.id,e.key)));feed.append(row);
 }
 if(!filtered.length)feed.append(node('p',unavailable?'Лента пока недоступна.':only?'Нет непрочитанных обновлений.':'Нет обновлений по выбранным подпискам.'));
 const more=document.getElementById('sc-sub-more');more.hidden=filtered.length<=subLimit;
}
function subRefresh(){
 const state=subRead();subRender(state,subEvents(state));
 if(!subFailure&&state.length&&!subReady(state)&&!subPromise&&!subError)subLoad().then(result=>{if(result)subRefresh();else{const x=subRead();subRender(x,subEvents(x))}});
}
const subOldCard=window.scLibraryCard;
window.scLibraryCard=function(a,id){
 id=canonical(id);const wrap=subOldCard(a,id);if(byId.has(id))wrap.append(subButton(id));return wrap;
};
const subOldDetail=window.scLibraryDetail;
window.scLibraryDetail=function(box,id){
 subOldDetail(box,id);id=canonical(id);
 if(!byId.has(id)||box.querySelector('[data-sc-sub]'))return;
 const wrap=box.querySelector('.sc-lib-detail-actions');if(wrap)wrap.append(subButton(id));
};
function subInit(){
 if(!document.querySelector('link[href="/assets/sc-subscriptions.css"]')){
  const css=node('link');css.rel='stylesheet';css.href='/assets/sc-subscriptions.css';document.head.append(css);
 }
 subNav();
 if(subPage){
  for(const id of ['sc-sub-category','sc-sub-unread'])document.getElementById(id).addEventListener('change',()=>{subLimit=40;subRefresh()});
  document.getElementById('sc-sub-more').onclick=()=>{subLimit+=40;subRefresh()};
  document.getElementById('sc-sub-read-all').onclick=subMarkAll;
 }
 subRefresh();
}
document.addEventListener('DOMContentLoaded',subInit);
window.addEventListener('pageshow',e=>{if(e.persisted){subIndex=new Map();subLoaded.clear();subFull=false;subError=''}subRefresh()});
window.addEventListener('storage',e=>{if(e.key===subKey||e.key===null)subRefresh()});
