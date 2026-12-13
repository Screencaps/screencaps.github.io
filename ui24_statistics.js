/* UI24: local aggregate data and controls; no additional requests. */
(function(){
'use strict';
const root=document.getElementById('sc-statistics'),src=document.getElementById('sc-stat-data');
if(!root||!src)return;
let data;try{data=JSON.parse(src.textContent);if(data.schema!==1||!data.views||!data.views[''])return}catch(e){return}
const $=id=>document.getElementById(id);
const category=$('sc-stat-category'),period=$('sc-stat-period'),kind=$('sc-stat-kind'),reset=$('sc-stat-reset'),search=$('sc-stat-series-search');
const fmt=n=>Number(n).toLocaleString('ru-RU');
const pct=(n,d)=>d?(100*n/d).toLocaleString('ru-RU',{minimumFractionDigits:1,maximumFractionDigits:1})+'%':'—';
const norm=s=>String(s).normalize('NFKC').toLocaleLowerCase('ru').replace(/ё/g,'е');
function el(tag,cls,txt){const node=document.createElement(tag);if(cls)node.className=cls;if(txt!==undefined)node.textContent=txt;return node}
function chart(key,values){
 const node=root.querySelector('[data-stat-chart="'+key+'"]');
 const max=Math.max(1,...values.map(v=>v[1]));
 const frag=document.createDocumentFragment();
 for(const [label,n] of values){
  const row=el('div','sc-stat-row'),track=el('span','sc-stat-track'),bar=el('span','sc-stat-bar');
  track.setAttribute('aria-hidden','true');bar.style.width=100*n/max+'%';track.append(bar);
  row.append(el('span','',label),el('strong','',fmt(n)),track);frag.append(row);
 }
 if(!values.length)frag.append(el('p','','Нет данных'));
 node.replaceChildren(frag);
}
function series(){
 const v=data.views[category.value];const q=norm(search.value).trim();const frag=document.createDocumentFragment();let count=0;
 for(const [id,cat,title,total,ready] of v.series){
  if(q&&!norm(title).includes(q))continue;
  const tr=el('tr'),td=el('td'),a=el('a','',title);a.href='/films/'+encodeURIComponent(id)+'.html';
  td.append(a,el('br'),el('small','',cat));tr.append(td,el('td','',fmt(ready)+' / '+fmt(total)),el('td','',pct(ready,total)));frag.append(tr);count++;
 }
 $('sc-stat-series').replaceChildren(frag);$('sc-stat-series-empty').hidden=count!==0;
}
function render(){
 const v=data.views[category.value];if(!v)return;
 for(const node of root.querySelectorAll('[data-stat-kpi]'))node.textContent=fmt(v[node.dataset.statKpi]);
 for(const key of ['categories','genres','countries','years','fill'])chart(key,v[key]);
 chart('updates',v.history[period.value+'-'+kind.value]);
 $('sc-stat-ready').textContent=fmt(v.readySlots);$('sc-stat-total').textContent=fmt(v.episodeSlots);$('sc-stat-percent').textContent=pct(v.readySlots,v.episodeSlots);
 $('sc-stat-status').textContent='Выбрано: '+(category.value||'Все категории')+' · '+fmt(v.works)+' произведений';
 series();
}
category.addEventListener('change',render);period.addEventListener('change',render);kind.addEventListener('change',render);
search.addEventListener('input',series);
reset.addEventListener('click',()=>{category.value='';period.value='day';kind.value='all';search.value='';render();category.focus()});
root.querySelector('.sc-stat-controls').hidden=false;$('sc-stat-series-filter').hidden=false;
render();
})();
