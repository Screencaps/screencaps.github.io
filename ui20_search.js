/* UI20: local title-first search; retain UI05 normalizer and edit-distance helper. */
const sc20Extra=EXTRA_DATA;
const sc20Cache=new WeakMap(),sc20HistoryKey='sc_search_history_v1';
let sc20Kind='',sc20Results=[],sc20Active=-1,sc20Closed=false,sc20History=[];
function sc20Fields(f){
 let h=sc20Cache.get(f);if(h)return h;
 const extra=sc20Extra[f.id]||{};
 const titles=[f.title,f.original,...(extra.aliases||[])].map(scSearchNorm).filter(Boolean);
 const meta=[f.director,f.country,f.genres,f.year,f.endYear,f.type,...(extra.actors||[])].map(scSearchNorm).filter(Boolean).join(' ');
 h={titles,joined:titles.join(' '),meta,words:[...new Set(titles.flatMap(t=>t.split(' ')))]};
 sc20Cache.set(f,h);return h;
}
function sc20Find(rows,q,mode){
 sc20Kind='';
 if(!q)return rows;
 const tokens=q.split(' ').filter(Boolean);
 const exact=rows.filter(f=>sc20Fields(f).joined.includes(q));
 const title=exact.length?exact:rows.filter(f=>tokens.every(t=>sc20Fields(f).joined.includes(t)));
 const metadata=()=>rows.filter(f=>tokens.every(t=>(sc20Fields(f).joined+' '+sc20Fields(f).meta).includes(t)));
 if(mode==='all'){
  const all=metadata();if(all.length){sc20Kind='all';return all}
 }else{
  if(title.length){sc20Kind='title';return title}
  const all=metadata();if(all.length){sc20Kind='metadata';return all}
 }
 // No broad correction for short strings or digits. At least one exact or near title token per query token.
 if(tokens.length>8||q.length>160)return [];
 const near=rows.filter(f=>{
  const h=sc20Fields(f);
  return tokens.every(t=>h.joined.includes(t)||(t.length>=5&&/\p{L}/u.test(t)&&h.words.some(w=>w.length>=4&&scOneEdit(t,w))));
 });
 if(near.length)sc20Kind='fuzzy';
 return near;
}
function sc20Read(){
 try{const x=JSON.parse(localStorage.getItem(sc20HistoryKey)||'[]');
  if(Array.isArray(x))sc20History=[...new Set(x.filter(v=>typeof v==='string'&&v.trim()&&v.length<=160))].slice(0,12);
 }catch{}
 return sc20History;
}
function sc20Write(){try{localStorage.setItem(sc20HistoryKey,JSON.stringify(sc20History))}catch{}}
function sc20Remember(){
 const v=$('search').value.trim().slice(0,160);
 if(!scSearchNorm(v))return;
 sc20Read();sc20History=[v,...sc20History.filter(x=>scSearchNorm(x)!==scSearchNorm(v))].slice(0,12);sc20Write();
}
function sc20Clear(){sc20History=[];try{localStorage.removeItem(sc20HistoryKey)}catch{}sc20Update(sc20Results,scSearchNorm($('search').value))}
function sc20Hide(){
 $('sc-smart-popup').hidden=true;$('search').setAttribute('aria-expanded','false');$('search').removeAttribute('aria-activedescendant');sc20Active=-1;
}
function sc20Select(i){
 const opts=[...$('sc-smart-options').children];sc20Active=i;
 opts.forEach((o,j)=>o.setAttribute('aria-selected',String(j===i)));
 if(i>=0&&opts[i]){$('search').setAttribute('aria-activedescendant',opts[i].id);opts[i].scrollIntoView({block:'nearest'})}
 else $('search').removeAttribute('aria-activedescendant');
}
function sc20Update(rows,q){
 sc20Results=rows;
 const status=$('sc-smart-status');
 const msg=sc20Kind==='fuzzy'?'Возможные совпадения с учётом опечаток':sc20Kind==='metadata'?'Совпадения в метаданных':sc20Kind==='all'?'Поиск по всем доступным полям':'';
 if(status.textContent!==msg)status.textContent=msg;status.hidden=!msg;
 if(document.activeElement!==$('search')||sc20Closed){sc20Hide();return}
 const list=$('sc-smart-options');list.replaceChildren();sc20Active=-1;
 const history=!q,entries=history?sc20Read().map(value=>({value})):
 q.length>=2?rows.slice().sort((a,b)=>{
  const rank=f=>{const h=sc20Fields(f);return h.titles.includes(q)?0:h.titles.some(t=>t.startsWith(q))?1:h.joined.includes(q)?2:3};
  return rank(a)-rank(b)||String(a.title).localeCompare(String(b.title),'ru')||String(a.id).localeCompare(String(b.id))
 }).slice(0,6).map(f=>({f})):[];
 $('sc-smart-heading').textContent=history?'Недавние запросы':'Подсказки';
 $('sc-smart-clear').hidden=!history||!entries.length;
 entries.forEach((item,i)=>{
  const o=document.createElement(item.f?'a':'button');o.id='sc-smart-option-'+i;o.setAttribute('role','option');o.setAttribute('aria-selected','false');o.tabIndex=-1;
  if(item.f){const f=item.f;o.href=filmURL(f);const label=document.createElement('strong');label.textContent=f.title;
   const small=document.createElement('small');small.textContent=[f.original,f.year,f.type].filter(Boolean).join(' · ');o.append(label,small);
   o.addEventListener('click',e=>{sc20Remember();sc20Closed=true;sc20Hide();openCatalogCard(e,f)});
  }else{o.type='button';o.textContent=item.value;o.addEventListener('click',()=>{$('search').value=item.value;sc20Remember();sc20Closed=true;page=1;render();$('search').focus();sc20Hide()})}
  o.addEventListener('pointerdown',e=>e.preventDefault());list.append(o);
 });
 $('sc-smart-popup').hidden=!entries.length;$('search').setAttribute('aria-expanded',String(!!entries.length));$('search').removeAttribute('aria-activedescendant');
}
function sc20Init(){
 const input=$('search'),popup=$('sc-smart-popup'),mode=$('sc-smart-mode');
 input.addEventListener('focus',()=>{sc20Closed=false;sc20Update(sc20Results,scSearchNorm(input.value))});
 input.addEventListener('input',()=>{sc20Closed=false},true);
 input.addEventListener('keydown',e=>{
  if(e.isComposing)return;
  if(e.key==='Escape'){sc20Closed=true;sc20Hide();e.preventDefault();return}
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
   if(popup.hidden){sc20Closed=false;sc20Update(sc20Results,scSearchNorm(input.value))}
   const n=$('sc-smart-options').children.length;if(!n)return;
   e.preventDefault();sc20Select(sc20Active<0?(e.key==='ArrowDown'?0:n-1):(sc20Active+(e.key==='ArrowDown'?1:-1)+n)%n);return;
  }
  if(e.key==='Enter'){
   e.preventDefault();const o=$('sc-smart-options').children[sc20Active];
   if(!popup.hidden&&o){o.click();return}
   sc20Remember();sc20Closed=true;sc20Hide();
  }
 });
 input.addEventListener('blur',e=>{if(!popup.contains(e.relatedTarget))sc20Hide()});
 popup.addEventListener('focusout',e=>{if(e.relatedTarget!==input&&!popup.contains(e.relatedTarget))sc20Hide()});
 $('sc-smart-clear').addEventListener('pointerdown',e=>e.preventDefault());
 $('sc-smart-clear').addEventListener('click',()=>{input.focus();sc20Clear()});
 mode.addEventListener('change',()=>{sc20Closed=true;page=1;render()});
 document.addEventListener('pointerdown',e=>{if(!$('sc-smart-wrap').contains(e.target)){sc20Closed=true;sc20Hide()}});
 window.addEventListener('storage',e=>{if(e.key===sc20HistoryKey||e.key===null){sc20History=[];sc20Read();if(document.activeElement===input)sc20Update(sc20Results,scSearchNorm(input.value))}});
}
