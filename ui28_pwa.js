(()=>{'use strict';
const panel=document.getElementById('sc-pwa-panel');if(!panel)return;
const install=document.getElementById('sc-pwa-install'),update=document.getElementById('sc-pwa-update'),status=document.getElementById('sc-pwa-status');
let prompt=null,reg=null,reload=false;
window.addEventListener('beforeinstallprompt',event=>{event.preventDefault();prompt=event;install.hidden=false});
window.addEventListener('appinstalled',()=>{prompt=null;install.hidden=true;status.textContent='SCREENCAPS установлен.'});
install.addEventListener('click',async()=>{if(!prompt)return;const p=prompt;prompt=null;install.hidden=true;try{await p.prompt();const c=await p.userChoice;status.textContent=c.outcome==='accepted'?'Установка принята.':'Установка отменена.'}catch{status.textContent='Используйте меню браузера для установки.'}});
if(!('serviceWorker' in navigator)||!window.isSecureContext)return;
function waiting(){update.hidden=!(reg&&reg.waiting);if(!update.hidden)status.textContent='Доступно обновление приложения.'}
update.addEventListener('click',()=>{if(reg&&reg.waiting){reload=true;reg.waiting.postMessage('SC_PWA_ACTIVATE')}});
navigator.serviceWorker.addEventListener('controllerchange',()=>{if(reload){reload=false;location.reload()}});
function watch(worker){if(worker)worker.addEventListener('statechange',()=>{if(worker.state==='installed')waiting()})}
window.addEventListener('load',async()=>{try{reg=await navigator.serviceWorker.register('/sw.js',{scope:'/',updateViaCache:'none'});waiting();watch(reg.installing);reg.addEventListener('updatefound',()=>watch(reg.installing));await navigator.serviceWorker.ready;if(update.hidden)status.textContent='Офлайн-страница готова. Для каталога нужен интернет.'}catch{status.textContent='Офлайн-режим недоступен. Сайт работает как обычно.'}},{once:true});
})();
