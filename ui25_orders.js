/* UI25: local request composition only, never sends requests to VK or Sheets. */
(function(){
'use strict';
const $=id=>document.getElementById('sc-order-'+id),src=$('data');if(!src)return;
let data;try{data=JSON.parse(src.textContent);if(data.schema!==1||data.destination!=='https://vk.me/screencaps'||!Array.isArray(data.works)||!Array.isArray(data.terms))throw Error('data')}catch(e){$('load').textContent='Не удалось загрузить каталог. Напишите сообществу через страницу услуг.';return}
const serial=new Set(['Сериалы','Дорамы','Мультсериалы']),selected=new Set();
const norm=s=>String(s||'').normalize('NFKC').toLocaleLowerCase('ru').replace(/ё/g,'е').trim();
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
const btn=(text,fn)=>{const n=el('button',text);n.type='button';n.addEventListener('click',fn);return n};
const key=e=>e[0]+':'+e[1];
let work=null;
function clearWork(){work=null;selected.clear();$('extra').value='';$('duration').value='';$('manual-count').value=''}
function matches(){
 const q=norm($('search').value),y=norm($('year').value);
 if(!q)return [];
 return data.works.filter(w=>w.category===$('category').value&&(!y||norm(w.year)===y)&&(norm(w.title).includes(q)||norm(w.original).includes(q))).sort((a,b)=>Number(norm(b.title)===q||norm(b.original)===q)-Number(norm(a.title)===q||norm(a.original)===q)||a.title.localeCompare(b.title,'ru'));
}
function renderResults(){
 const all=matches(),list=$('results');list.replaceChildren();
 if($('manual').checked){$('results-status').textContent='Ручное название: наличие материалов неизвестно.';return}
 $('results-status').textContent=$('search').value.trim()?('Найдено: '+all.length+(all.length>30?' · показано 30, уточните запрос':'')):'Введите название для поиска по каталогу.';
 for(const w of all.slice(0,30)){
  const b=btn(w.title+(w.year?' · '+w.year:'')+(w.original&&w.original!==w.title?' · '+w.original:''),()=>{clearWork();work=w;$('manual').checked=false;renderResults();renderWork();update()});
  b.dataset.workId=w.id;b.setAttribute('aria-pressed',String(work?.id===w.id));list.append(b);
 }
}
function renderWork(){
 const box=$('selected');box.replaceChildren();
 if(work){
  const a=el('a',work.title+(work.year?' ('+work.year+')':''));a.href='/films/'+encodeURIComponent(work.id)+'.html';
  box.append(el('strong','Выбрано: '),a);
  if(!serial.has(work.category))box.append(el('p',work.ready?'В каталоге уже есть ссылки на материалы.':'В каталоге нет ссылок на материалы.'));
 }else if($('manual').checked)box.append(el('p','Произведение указано вручную; наличие материалов не подтверждено.'));
 else box.append(el('p','Выберите карточку или отметьте ручной ввод.'));
 const isSerial=serial.has($('category').value);$('episode-panel').hidden=!isSerial;
 $('known').hidden=!(isSerial&&work&&work.episodes.length);
 if(isSerial){
  if(work){
   const n=work.episodes.filter(e=>e[2]).length;
   $('availability').textContent=work.episodes.length?'В каталоге: '+n+' из '+work.episodes.length+' учтённых серий с материалами. '+(work.specials?'Спецвыпуски: '+work.specials+' (см. карточку). ':'')+'Объединённые серии могут вести на одну страницу.':'Список серий не опубликован. Укажите нужные сезоны и серии вручную.';
  }else $('availability').textContent='Список серий не подтверждён. Укажите запрос вручную.';
 }
 if(isSerial&&work&&work.episodes.length){
  const seasons=[...new Set(work.episodes.map(e=>e[0]))];$('season').replaceChildren(...seasons.map(n=>{let o=el('option','Сезон '+n);o.value=String(n);return o}));
 }
 renderEpisodes();
}
function renderEpisodes(){
 const list=$('episodes');list.replaceChildren();if(!work||!serial.has(work.category))return;
 const eps=work.episodes.filter(e=>String(e[0])===$('season').value);
 for(const e of eps){
  const row=el('div',undefined,'sc-order-episode'),check=el('input'),label=el('label','Серия '+e[1]+(e[1]===0?' (бонусная)':'')+' — '+(e[2]?'материалы есть':'ожидается'));
  check.type='checkbox';check.id='sc-order-ep-'+e[0]+'-'+e[1];check.checked=selected.has(key(e));check.dataset.ready=String(e[2]);check.dataset.episode=key(e);label.htmlFor=check.id;
  check.addEventListener('change',()=>{if(check.checked)selected.add(key(e));else selected.delete(key(e));update()});
  const a=el('a','Карточка');a.href=e[3];row.append(check,label,a);list.append(row);
 }
}
function bulk(missing){if(!work)return;for(const e of work.episodes)if(String(e[0])===$('season').value&&(!missing||!e[2]))selected.add(key(e));renderEpisodes();update()}
function applicableTerms(){
 const service=$('service').value,cat=$('category').value,isSerial=serial.has(cat);
 const group=service==='archive'?'Архив':service==='group'?'Загрузка в вашу группу':isSerial?'Сериалы':'Фильмы';
 return data.terms.filter(t=>t.group===group&&(isSerial?/серии|сезона/i.test(t.title):/фильма/i.test(t.title)));
}
function selectedTariff(){return applicableTerms().find(t=>t.key&&t.key===$('tariff').value)}
function tariffLabel(t){return t.title+' · '+t.description+' — '+t.price}
function prefillTariff(){
 const code=new URLSearchParams(location.search).get('tariff');
 if(!code||!/^[a-f0-9]{16}$/.test(code))return '';
 const t=data.terms.find(t=>t.key===code);
 if(!t)return '';
 const isSerial=/серии|сезона/i.test(t.title);
 $('category').value=isSerial?'Сериалы':'Фильмы';
 $('service').value=t.group==='Архив'?'archive':t.group==='Загрузка в вашу группу'?'group':'standard';
 return t.key;
}
function prefillWork(){
 const params=new URLSearchParams(location.search),id=params.get('work'),episode=params.get('episode');
 const bad=message=>({message});
 if(!id)return episode?bad('Не удалось определить произведение из ссылки. Выберите его в каталоге формы.'):null;
 if(!/^[A-Za-z0-9_-]{1,100}$/.test(id))return bad('Не удалось определить произведение из ссылки. Выберите его в каталоге формы.');
 const w=data.works.find(w=>w.id===id);
 if(!w)return bad('Произведение из ссылки не найдено в текущем каталоге. Укажите его вручную.');
 $('category').value=w.category;
 $('search').value=w.title;
 $('year').value=w.year||'';
 $('manual').checked=false;
 work=w;
 if(!episode)return {message:'Произведение выбрано по ссылке из каталога.'};
 const wanted=/^[A-Za-z0-9_-]{1,150}$/.test(episode)&&serial.has(w.category)?w.episodes.filter(e=>e[3]==='/episodes/'+episode+'.html'):[];
 if(!wanted.length)return bad('Произведение выбрано, но серия из ссылки не найдена. Выберите её вручную.');
 if(wanted.some(e=>e[0]!==wanted[0][0]))return bad('Произведение выбрано. Уточните сезон вручную.');
 for(const e of wanted)selected.add(key(e));
 return {season:wanted[0][0],message:wanted.length>1?'По ссылке выбраны все части объединённого эпизода.':'Произведение, сезон и серия выбраны по ссылке из каталога.'};
}
function serviceTerms(preferred){
 const service=$('service').value,cat=$('category').value,isSerial=serial.has(cat);
 let group=service==='archive'?'Архив':service==='group'?'Загрузка в вашу группу':isSerial?'Сериалы':'Фильмы';
 const terms=applicableTerms();
 const select=$('tariff'),old=typeof preferred==='string'?preferred:select.value;
 const first=el('option','Уточнить стоимость в переписке');first.value='';
 select.replaceChildren(first,...terms.filter(t=>t.key).map(t=>{const o=el('option',tariffLabel(t));o.value=t.key;return o}));
 select.value=terms.some(t=>t.key&&t.key===old)?old:'';
 const node=$('terms');node.replaceChildren(el('p','Опубликованные условия раздела «'+group+'»'+(cat==='Фильмы'||cat==='Сериалы'?'': ' (применимость к выбранной категории уточняет администратор)')+':'));
 const ul=el('ul');for(const t of terms)ul.append(el('li',tariffLabel(t)));node.append(ul);
 if(!terms.length)node.append(el('p','Условия для этого варианта не указаны.'));
}
const rub=n=>n.toLocaleString('ru-RU')+' ₽';
function whole(raw,max){const n=Number(raw);return /^\d+$/.test(raw)&&Number.isSafeInteger(n)&&n>=1&&n<=max?n:null}
function estimate(t,context,terms){
 const no=message=>({message});
 const yes=(amount,detail)=>({amount,detail});
 if(!t||!t.calc)return no('Выберите тариф для расчёта.');
 const r=t.calc,{serial:isSerial,duration:minutes,counts,extra,manualCount,category}=context;
 if(category!=='Фильмы'&&category!=='Сериалы')return no('Применимость тарифа к этой категории и стоимость уточнит администратор.');
 if(context.invalidDuration)return no('Укажите длительность целым числом минут.');
 if(!isSerial){
  if(r.kind==='film-tier'&&minutes!==null&&(minutes<r.min||r.max!==null&&minutes>r.max))return no('Длительность не соответствует выбранному тарифу фильма. Выберите подходящий тариф.');
  if(r.kind!=='film-flat'&&r.kind!=='film-tier')return no('Уточните применимость тарифа.');
  return yes(r.base,t.title+' — '+rub(r.base)+(minutes===null&&r.kind==='film-tier'?' (при соответствии длительности выбранному тарифу)':''));
 }
 if(extra&&counts.length)return no('Есть дополнительные серии вручную: их количество и отсутствие дублей нужно уточнить.');
 const ns=counts.length?counts:extra&&manualCount!==null?[manualCount]:[];
 if(!ns.length)return no('Выберите серии или укажите количество серий одного сезона вручную.');
 if(r.kind==='episode-unit'){
  const n=ns.reduce((a,b)=>a+b,0);
  if(minutes!==null&&minutes>60){
   if(t.group==='Загрузка в вашу группу')return no('Стоимость серии свыше 60 минут для загрузки в вашу группу уточняется отдельно.');
   const films=terms.filter(x=>x.title==='Заказ фильма'&&x.calc&&(t.group==='Архив'?x.group==='Архив':x.group==='Фильмы')&&(x.calc.kind==='film-flat'||minutes>=x.calc.min&&(x.calc.max===null||minutes<=x.calc.max)));
   if(films.length!==1)return no('Серия свыше часа считается как фильм. На границе тарифов стоимость уточняется.');
   return yes(n*films[0].calc.base,n+' × '+rub(films[0].calc.base)+' (серия свыше 60 минут — тариф фильма)');
  }
  if(minutes!==null&&r.min!==null&&minutes<r.min)return no('Длительность ниже указанного диапазона. Условия уточнит администратор.');
  return yes(n*r.base,n+' × '+rub(r.base)+' за серию');
 }
 if(r.kind==='season'){
  if(minutes!==null&&(minutes>60||t.group==='Сериалы'&&minutes<20))return no('Для серий нестандартной длительности стоимость пакета уточнит администратор.');
  const amounts=ns.map(n=>r.base+Math.max(0,n-r.limit)*r.extra);
  return yes(amounts.reduce((a,b)=>a+b,0),ns.map(n=>rub(r.base)+(n>r.limit?' + '+(n-r.limit)+' × '+rub(r.extra):'')+' ('+n+' сер.)').join(' + ')+(ns.length>1?' · пакет на каждый выбранный сезон':''));
 }
 return no('Стоимость уточняется.');
}
function renderEstimate(t,chosen,isSerial){
 const manual=$('extra').value.trim(),canCount=isSerial&&!!manual&&!chosen.length;
 $('manual-count-label').hidden=!canCount;
 $('duration-label').hidden=!(isSerial||t?.calc?.kind==='film-tier');
 const d=$('duration').value.trim(),duration=whole(d,10000),rawCount=$('manual-count').value.trim();
 const counts=new Map();for(const e of chosen)counts.set(e[0],(counts.get(e[0])||0)+1);
 const result=estimate(t,{serial:isSerial,category:$('category').value,duration,invalidDuration:!!d&&duration===null,counts:[...counts.values()],extra:isSerial&&!!manual,manualCount:canCount?whole(rawCount,1000):null},data.terms);
 const node=$('estimate');node.replaceChildren();
 if(t?.conditions)node.append(el('p',t.conditions));
 if(result.amount!==undefined){
  node.append(el('strong',rub(result.amount)),el('p',result.detail));
  if(isSerial&&duration===null)node.append(el('p','Расчёт для обычных серий; если длительность отличается, укажите её (одинаковую для выбранных серий).'));
  if(isSerial&&canCount)node.append(el('p','Расчёт по указанному вручную количеству серий одного сезона.'));
  node.append(el('p','Это предварительный расчёт, не счёт к оплате. Итог подтверждает администратор.'));
 }else node.append(el('p',result.message));
 return result;
}
function update(){
 const cat=$('category').value,isSerial=serial.has(cat),chosen=work&&isSerial?work.episodes.filter(e=>selected.has(key(e))):[];
 const ready=chosen.filter(e=>e[2]).length,missing=chosen.length-ready;
 $('selection').textContent='Выбрано: '+chosen.length+' · есть материалы: '+ready+' · ожидается: '+missing;
 const notes=[];
 if(!work&&$('manual').checked)notes.push('Наличие материалов и условия ручного запроса не проверены.');
 if(ready||work&&!isSerial&&work.ready)notes.push('Часть выбранных материалов уже доступна; проверьте карточки перед заказом.');
 // Package overages are included in the live estimate, not rejected.
 if(isSerial&&$('extra').value.trim())notes.push('Ручные номера сезонов и серий не проверены.');
 const tariff=selectedTariff(),quote=renderEstimate(tariff,chosen,isSerial);
 if(tariff)notes.push('Выбранный тариф справочный: итоговая стоимость зависит от заказа и подтверждается администратором.');
 notes.push('Лимит количества сезонов для личных сообщений не указан в разделе услуг. Итоговая стоимость и условия — по согласованию.');
 $('warning').textContent=notes.join(' ');
 const title=work?work.title:$('search').value.trim(),year=work?work.year:$('year').value.trim(),manual=$('manual').checked;
 let valid=!!title&&(!!work||manual)&&(!isSerial||chosen.length>0||!!$('extra').value.trim());
 const service=$('service').selectedOptions[0].textContent;
 const lines=['Здравствуйте! Хочу заказать скриншоты.','Услуга: '+service,'Категория: '+cat,'Название: '+title+(year?' ('+year+')':'')];
 if(tariff)lines.push('Выбранный тариф (для уточнения): '+tariffLabel(tariff));
 if(quote.amount!==undefined)lines.push('Предварительная стоимость: '+rub(quote.amount)+' — '+quote.detail);
 if($('duration').value.trim()&&!$('duration-label').hidden)lines.push('Длительность (мин): '+$('duration').value.trim());
 if(!$('manual-count-label').hidden&&whole($('manual-count').value.trim(),1000)!==null)lines.push('Количество серий одного сезона (вручную): '+$('manual-count').value.trim());
 if(work)lines.push('Карточка: https://screencaps.github.io/films/'+work.id+'.html');
 if(isSerial){
  const seasons=new Map();for(const e of chosen){if(!seasons.has(e[0]))seasons.set(e[0],[]);seasons.get(e[0]).push(e[1])}
  for(const [s,ns] of seasons)lines.push('Сезон '+s+': серии '+ns.join(', '));
  if($('extra').value.trim())lines.push('Дополнительно (указано вручную): '+$('extra').value.trim());
  if(chosen.length)lines.push('По каталогу: выбрано '+chosen.length+', с материалами '+ready+', ожидается '+missing+'.');
 }else if(work)lines.push(work.ready?'По каталогу материалы уже есть.':'По каталогу ссылки на материалы отсутствуют.');
 if($('note').value.trim())lines.push('Комментарий: '+$('note').value.trim());
 lines.push('Подскажите, пожалуйста, условия и стоимость заказа.');
 $('preview').value=valid?lines.join('\n'):'';
 $('copy').disabled=!valid;$('copy-status').textContent='';
}
$('category').addEventListener('change',()=>{clearWork();$('manual').checked=false;renderResults();renderWork();serviceTerms();update()});
for(const id of ['search','year'])$(id).addEventListener('input',()=>{clearWork();renderResults();renderWork();update()});
$('manual').addEventListener('change',()=>{clearWork();renderResults();renderWork();update()});
$('service').addEventListener('change',()=>{$('duration').value='';serviceTerms();update()});
 $('tariff').addEventListener('change',update);
$('season').addEventListener('change',renderEpisodes);
$('missing').addEventListener('click',()=>bulk(true));$('all').addEventListener('click',()=>bulk(false));
$('clear').addEventListener('click',()=>{selected.clear();renderEpisodes();update()});
for(const id of ['extra','note','duration','manual-count'])$(id).addEventListener('input',update);
$('copy').addEventListener('click',async()=>{
 if($('copy').disabled)return;
 try{await navigator.clipboard.writeText($('preview').value);$('copy-status').textContent='Текст скопирован. Вставьте его в личные сообщения сообщества.'}
 catch(e){$('preview').focus();$('preview').select();$('copy-status').textContent='Выделен текст заказа. Скопируйте его вручную.'}
});
$('load').textContent='Каталог загружен. Данные о наличии материалов актуальны на момент сборки сайта.';
const initialTariff=prefillTariff(),initialWork=prefillWork();
$('form').hidden=false;renderResults();renderWork();
if(initialWork?.season!==undefined){$('season').value=String(initialWork.season);renderEpisodes()}
if(initialWork?.message)$('load').textContent+=' '+initialWork.message;
serviceTerms(initialTariff);update();
})();
