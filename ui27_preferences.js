(()=>{'use strict';
const key='screencaps-display-v1',defaults={theme:'default',density:'default',size:'default'},allowed={theme:['default','graphite','black'],density:['default','compact','expanded'],size:['default','small','large']};
const panel=document.getElementById('sc-pref-panel');if(!panel)return;
const status=document.getElementById('sc-pref-status'),fields=Object.keys(defaults);
let state={...defaults};
try{const raw=JSON.parse(localStorage.getItem(key)||'null');if(raw&&typeof raw==='object')for(const k of fields)if(allowed[k].includes(raw[k]))state[k]=raw[k]}catch{}
function apply(){for(const k of fields){const field=document.getElementById('sc-pref-'+k);field.value=state[k];if(state[k]==='default')document.documentElement.removeAttribute('data-sc-pref-'+k);else document.documentElement.setAttribute('data-sc-pref-'+k,state[k])}}
function save(){try{localStorage.setItem(key,JSON.stringify(state));status.textContent='Настройки сохранены в этом браузере.'}catch{status.textContent='Настройки применены только до перезагрузки: локальное хранилище недоступно.'}}
for(const k of fields){document.getElementById('sc-pref-'+k).addEventListener('change',e=>{if(!allowed[k].includes(e.target.value))return;state[k]=e.target.value;apply();save()})}
document.getElementById('sc-pref-reset').addEventListener('click',()=>{state={...defaults};apply();save()});
apply();panel.hidden=false;
})();