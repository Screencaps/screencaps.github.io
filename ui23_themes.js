/* UI23: search and category filter, no extra requests. */
(function(){
'use strict';
const root=document.getElementById('sc-theme');if(!root)return;
const q=document.getElementById('sc-theme-search'),cat=document.getElementById('sc-theme-category'),count=document.getElementById('sc-theme-count'),empty=document.getElementById('sc-theme-empty'),reset=document.getElementById('sc-theme-reset');
const cards=[...root.querySelectorAll('.sc-theme-card')];
const norm=s=>s.normalize('NFKC').toLocaleLowerCase('ru').replace(/ё/g,'е').trim();
const entries=cards.map(card=>({card,title:norm(card.dataset.search)}));
function render(){
 const query=norm(q.value).split(/\s+/).filter(Boolean);
 let n=0;
 for(const {card,title} of entries){card.hidden=!!((cat.value&&card.dataset.category!==cat.value)||!query.every(t=>title.includes(t)));if(!card.hidden)n++}
 count.textContent='Найдено: '+n;empty.hidden=n!==0;
}
q.addEventListener('input',render);cat.addEventListener('change',render);
reset.addEventListener('click',()=>{q.value='';cat.value='';render();q.focus()});
root.querySelector('.sc-theme-filters').hidden=false;render();
})();
