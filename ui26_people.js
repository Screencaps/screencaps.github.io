/* UI26 local filters, no network. Complete HTML remains available without JS. */
(function(){
'use strict';
const root=document.getElementById('sc-people');if(!root)return;
const $=s=>document.getElementById('sc-person-'+s);
const cards=[...root.querySelectorAll('.sc-person-card')],directory=root.dataset.view==='directory';
const norm=s=>String(s||'').normalize('NFKC').toLocaleLowerCase('ru').replace(/ё/g,'е').trim();
const size=48;let page=0;
function match(c){
 const q=norm($('search').value);
 if(q&&!norm(c.dataset.name).includes(q))return false;
 if(directory)return (!$('role').value||c.dataset.role===$('role').value)&&(!$('letter').value||c.dataset.letter===$('letter').value);
 return (!$('category').value||c.dataset.category===$('category').value)&&(!$('year').value||c.dataset.year===$('year').value);
}
function render(){
 const matches=cards.filter(match),pages=Math.max(1,Math.ceil(matches.length/size));
 page=Math.min(Math.max(0,page),pages-1);
 const visible=new Set(directory?matches.slice(page*size,(page+1)*size):matches);
 for(const c of cards)c.hidden=!visible.has(c);
 $('count').textContent=(directory?'Записей имён: ':'Произведений: ')+matches.length;
 $('empty').hidden=matches.length!==0;
 if(directory){$('pages').hidden=pages<=1;$('page').textContent='Страница '+(page+1)+' из '+pages;$('prev').disabled=page===0;$('next').disabled=page===pages-1}
}
const filters=directory?['search','role','letter']:['search','category','year'];
for(const k of filters)$(k).addEventListener(k==='search'?'input':'change',()=>{page=0;render()});
$('reset').addEventListener('click',()=>{for(const k of filters)$(k).value='';page=0;render();$('search').focus()});
if(directory){$('prev').addEventListener('click',()=>{page--;render();$('count').scrollIntoView({block:'start'})});$('next').addEventListener('click',()=>{page++;render();$('count').scrollIntoView({block:'start'})})}
root.querySelector('.sc-person-controls').hidden=false;render();
})();
