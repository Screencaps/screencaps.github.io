/* UI21: calendar over the existing UI14 groups; never duplicate entries. */
const cal=document.getElementById('sc-calendar'),calGrid=document.getElementById('sc-cal-grid'),calMonth=document.getElementById('sc-cal-month'),calSummary=document.getElementById('sc-cal-summary'),calPrev=document.getElementById('sc-cal-prev'),calNext=document.getElementById('sc-cal-next');
const calModes=[...cal.querySelectorAll('[data-cal-mode]')];
const calISO=d=>d.toISOString().slice(0,10);
function calParse(s){
 const m=/^(\d{2})\.(\d{2})\.(\d{4})$/.exec(s);
 if(!m)throw Error('Invalid UI14 date');
 const iso=m[3]+'-'+m[2]+'-'+m[1],d=new Date(iso+'T00:00:00Z');
 if(!Number.isFinite(d.getTime())||calISO(d)!==iso)throw Error('Invalid UI14 date');
 return iso;
}
const calDate=s=>new Date(s+'T00:00:00Z');
const calShift=(s,n)=>{const d=calDate(s);d.setUTCDate(d.getUTCDate()+n);return calISO(d)};
function calMonthShift(s,n){
 const d=calDate(s),day=d.getUTCDate();d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()+n);
 const end=new Date(d);end.setUTCMonth(end.getUTCMonth()+1,0);d.setUTCDate(Math.min(day,end.getUTCDate()));return calISO(d);
}
function calRange(s,mode){
 if(mode==='all'||!s)return null;
 if(mode==='day')return [s,s];
 if(mode==='week'){const start=calShift(s,-((calDate(s).getUTCDay()+6)%7));return [start,calShift(start,6)]}
 if(mode==='month'){const start=s.slice(0,7)+'-01';return [start,calShift(calMonthShift(start,1),-1)]}
 throw Error('Unknown calendar mode');
}
const calRowDate=new Map(),calDates=[];
for(const day of days){
 const iso=calParse(day.dataset.date);calDates.push(iso);
 for(const row of day.querySelectorAll('.sc-update-group'))calRowDate.set(row,iso);
}
calDates.sort();
const calMin=calDates[0]||'',calMax=calDates[calDates.length-1]||'';
let calSelected=calMax,calMode='all';
const calMonthFormat=new Intl.DateTimeFormat('ru-RU',{month:'long',year:'numeric',timeZone:'UTC'});
const calDayFormat=new Intl.DateTimeFormat('ru-RU',{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'});
const calNumber=new Intl.NumberFormat('ru-RU');
function calMatches(row){
 const range=calRange(calSelected,calMode);
 const iso=calRowDate.get(row);
 return !range||(iso>=range[0]&&iso<=range[1]);
}
function calCounts(){
 const totals=new Map();
 for(const row of rows){
  if((kind.value&&row.dataset.kind!==kind.value)||(category.value&&row.dataset.category!==category.value))continue;
  const iso=calRowDate.get(row),v=totals.get(iso)||{work:0,episode:0};
  v[row.dataset.kind]+=Number(row.dataset.count);totals.set(iso,v);
 }
 return totals;
}
function calRender(){
 for(const b of calModes){b.setAttribute('aria-pressed',String(b.dataset.calMode===calMode));b.disabled=!calSelected&&b.dataset.calMode!=='all'}
 calGrid.replaceChildren();
 if(!calSelected){calMonth.textContent='Нет дат';calSummary.textContent='Нет подтверждённых дат обновления';calPrev.disabled=calNext.disabled=true;return}
 const month=calSelected.slice(0,7),start=month+'-01',end=calShift(calMonthShift(start,1),-1);
 const offset=(calDate(start).getUTCDay()+6)%7,range=calRange(calSelected,calMode),totals=calCounts();
 calMonth.textContent=calMonthFormat.format(calDate(start));
 calPrev.disabled=month<=calMin.slice(0,7);calNext.disabled=month>=calMax.slice(0,7);
 for(let i=0;i<offset;i++){const blank=document.createElement('span');blank.setAttribute('aria-hidden','true');calGrid.append(blank)}
 for(let iso=start;iso<=end;iso=calShift(iso,1)){
  const v=totals.get(iso)||{work:0,episode:0},n=v.work+v.episode;
  const b=document.createElement('button');b.type='button';b.dataset.calDate=iso;b.dataset.count=String(n);b.dataset.work=String(v.work);b.dataset.episode=String(v.episode);
  b.setAttribute('aria-label',calDayFormat.format(calDate(iso))+': '+n+' обновлений, произведений '+v.work+', материалов серий '+v.episode);
  b.setAttribute('aria-pressed',String(!!range&&iso>=range[0]&&iso<=range[1]));
  if(iso===calSelected)b.dataset.selected='true';
  const number=document.createElement('strong');number.textContent=String(Number(iso.slice(-2)));
  const count=document.createElement('small');count.textContent=calNumber.format(n);b.append(number,count);
  b.addEventListener('click',()=>{calSelected=iso;if(calMode==='all')calMode='day';filter();calGrid.querySelector('[data-cal-date="'+iso+'"]')?.focus({preventScroll:true})});
  calGrid.append(b);
 }
 const monthTotals={work:0,episode:0};
 for(const [iso,v] of totals)if(iso.slice(0,7)===month){monthTotals.work+=v.work;monthTotals.episode+=v.episode}
 const label=range?(range[0]===range[1]?calDayFormat.format(calDate(range[0])):calDayFormat.format(calDate(range[0]))+' — '+calDayFormat.format(calDate(range[1]))):'Вся история';
 let work=0,episode=0;
 for(const row of matched){if(row.dataset.kind==='work')work+=Number(row.dataset.count);else episode+=Number(row.dataset.count)}
 calSummary.textContent=label+' · '+calNumber.format(work+episode)+' обновлений (произведения: '+calNumber.format(work)+', материалы серий: '+calNumber.format(episode)+'). В этом месяце: '+calNumber.format(monthTotals.work+monthTotals.episode)+'.';
}
function calNavigate(n){calSelected=calMonthShift(calSelected,n);filter()}
calPrev.addEventListener('click',()=>calNavigate(-1));calNext.addEventListener('click',()=>calNavigate(1));
for(const b of calModes)b.addEventListener('click',()=>{calMode=b.dataset.calMode;filter()});
cal.hidden=false;
