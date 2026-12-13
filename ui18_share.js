/* UI18 share menu; no network requests before user chooses an external service. */
(function(){
'use strict';
const SITE='https://screencaps.github.io',pathRe=/^\/(?:(?:films|episodes)\/[A-Za-z0-9_-]{1,150}\.html|(?:collections|christmas|hunger-games|updates)\.html)?$/;
const meta=k=>document.querySelector('meta[property="'+k+'"]')?.content||'';
function clean(value){
 if(typeof value!=='string'||!value.trim())return '';
 try{const u=new URL(value,SITE);if(u.origin!==SITE||u.username||u.password||!pathRe.test(u.pathname))return '';
  const fragment=/^\/films\//.test(u.pathname)&&/^#[A-Za-z0-9_-]{1,100}$/.test(u.hash)&&document.getElementById(u.hash.slice(1))?.matches('article.episode-card[id]')?u.hash:'';
  return SITE+u.pathname+fragment;
 }catch{return ''}
}
function isHome(){return location.pathname==='/'||location.pathname==='/index.html'}
function current(){
 const p=new URLSearchParams(location.search);
 if(isHome()&&(p.has('film')||location.hash.startsWith('#film/'))){
  try{const id=p.get('film')||decodeURIComponent(location.hash.slice(6)),ep=p.get('episode');
   return clean(ep?episodePages.get(ep):staticPages.get(id));
  }catch{return ''}
 }
 return clean(document.querySelector('link[rel=canonical]')?.href||'');
}
function make(tag,text,cls){const e=document.createElement(tag);if(text)e.textContent=text;if(cls)e.className=cls;return e}
function button(text,fn){const b=make('button',text);b.type='button';b.addEventListener('click',fn);return b}
function titleFor(url){
 if(url.includes('#')){const id=url.split('#')[1],name=document.getElementById(id)?.querySelector('strong')?.textContent;if(name)return (document.querySelector('#detail h2')?.textContent||'')+' — '+name+' — SCREENCAPS'}
 return isHome()&&url!==SITE+'/'?document.title:meta('og:title')||document.title;
}
async function copy(url,success,fail){
 try{if(!navigator.clipboard?.writeText)throw Error('Clipboard unavailable');await navigator.clipboard.writeText(url);success()}
 catch{fail()}
}
let dialog,source;
function open(url,trigger){
 if(!url)return;
 const title=titleFor(url);
 if(dialog?.open)dialog.close();
 if(dialog)dialog.remove();
 source=trigger;
 dialog=make('dialog','', 'sc-share-dialog');dialog.setAttribute('aria-labelledby','sc-share-title');
 const h=make('h2','Поделиться');h.id='sc-share-title';
 const close=button('Закрыть',()=>dialog.close());close.className='sc-share-close';
 const name=make('p',title,'sc-share-name'),desc=make('p',meta('og:description'),'sc-share-desc');
 const field=make('input');field.type='url';field.readOnly=true;field.value=url;field.setAttribute('aria-label','Чистая ссылка');
 const status=make('p','','sc-share-status');status.setAttribute('role','status');
 const actions=make('div','','sc-share-actions');
 const shareLinks=[
  ['ВКонтакте','https://vk.com/share.php?url='+encodeURIComponent(url)],
  ['Telegram','https://t.me/share/url?url='+encodeURIComponent(url)+'&text='+encodeURIComponent(title)],
  ['WhatsApp','https://wa.me/?text='+encodeURIComponent(title+'\n'+url)]
 ];
 for(const [label,href] of shareLinks){const a=make('a',label);a.href=href;a.target='_blank';a.rel='noopener noreferrer';actions.append(a)}
 const copyBtn=button('Скопировать ссылку',()=>copy(url,()=>{status.textContent='Ссылка скопирована'},()=>{field.focus();field.select();status.textContent='Выделена чистая ссылка. Скопируйте её вручную.'}));
 actions.append(copyBtn);
 if(typeof navigator.share==='function')actions.append(button('Системное меню',async()=>{
  try{await navigator.share({title,url});status.textContent='Ссылка передана'}
  catch(e){if(e.name!=='AbortError')status.textContent='Системное меню недоступно. Воспользуйтесь копированием.'}
 }));
 const qrArea=make('div','','sc-share-qr');qrArea.hidden=true;
 const qrBtn=button('QR-код',()=>{
  qrArea.hidden=!qrArea.hidden;qrBtn.setAttribute('aria-expanded',String(!qrArea.hidden));
  if(qrArea.hidden||qrArea.firstChild)return;
  try{const matrix=window.scQrMatrix(url),n=matrix.length,scale=6,canvas=make('canvas');canvas.width=canvas.height=(n+8)*scale;canvas.setAttribute('aria-label','QR-код ссылки');canvas.setAttribute('role','img');
   const c=canvas.getContext('2d');c.fillStyle='#fff';c.fillRect(0,0,canvas.width,canvas.height);c.fillStyle='#000';
   for(let y=0;y<n;y++)for(let x=0;x<n;x++)if(matrix[y][x])c.fillRect((x+4)*scale,(y+4)*scale,scale,scale);
   qrArea.append(canvas);const save=make('a','Скачать QR-код PNG');save.href=canvas.toDataURL('image/png');save.download='screencaps-qr.png';qrArea.append(save);
  }catch{qrArea.hidden=true;qrBtn.setAttribute('aria-expanded','false');status.textContent='QR-код недоступен. Скопируйте ссылку.'}
 });qrBtn.setAttribute('aria-expanded','false');actions.append(qrBtn);
 dialog.append(h,close,name);if(desc.textContent)dialog.append(desc);dialog.append(field,actions,qrArea,status);document.body.append(dialog);
 dialog.addEventListener('close',()=>{if(source?.isConnected)source.focus()});
 dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close()}});
 if(typeof dialog.showModal==='function')dialog.showModal();else{dialog.setAttribute('open','');close.onclick=()=>{dialog.removeAttribute('open');source?.focus()}}
 copyBtn.focus();
}
function add(parent,getUrl,kind='page'){
 if(!parent||parent.querySelector(':scope > [data-sc-share]'))return;
 const b=button('Поделиться',()=>open(getUrl(),b));b.dataset.scShare=kind;parent.append(b);
}
function mount(){
 const url=current();if(!url)return;
 const detail=document.querySelector('#detail:not([hidden]) article.panel,#detail:not([hidden]) > .panel');
 if(detail){
  const original=[...detail.querySelectorAll('button')].find(b=>b.textContent.trim()==='Скопировать ссылку на карточку');
  add(original?.parentElement||detail.querySelector('.sc-work-actions')||detail,current);
  for(const card of detail.querySelectorAll('article.episode-card[id]'))if(/^[A-Za-z0-9_-]{1,100}$/.test(card.id))add(card,()=>clean(current()+'#'+card.id),'special');
 }else if(!new URLSearchParams(location.search).has('film')&&!location.hash.startsWith('#film/')){
  const host=document.querySelector('#sc-collections .sc-collections-intro')||document.querySelector('#sc-home .sc-home-intro')||document.querySelector('main');
  add(host,current);
 }
}
// Preserve the old copy control but ensure canonical links, even for legacy query routes.
document.addEventListener('click',e=>{
 const b=e.target.closest?.('button');if(!b||!b.closest('#detail')||!['Скопировать ссылку на карточку','Ссылка скопирована'].includes(b.textContent.trim()))return;
 const url=current();if(!url)return;e.preventDefault();e.stopImmediatePropagation();
 copy(url,()=>{b.textContent='Ссылка скопирована'},()=>{open(url,b);const f=dialog?.querySelector('input');f?.focus();f?.select()});
},true);
document.addEventListener('DOMContentLoaded',()=>{
 mount();
 if(isHome()){
  const detail=document.getElementById('detail');
  if(detail)new MutationObserver(mount).observe(detail,{childList:true,subtree:true,attributes:true,attributeFilter:['hidden']});
 }
});
})();
