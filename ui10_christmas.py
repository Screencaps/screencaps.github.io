"""Christmas collection: read-only selection from approved IDs and explicit festive titles."""
import json,re
from collections import Counter
from pathlib import Path
from ui09_popularity import poster_sources,PLACEHOLDER

HOLIDAY=re.compile(r'рождеств|новогод|нов(?:ый|ого|ому|ым) год|christmas|xmas|new year|yuletide',re.I)
EP_CATEGORY={'Сериалы':'Серии сериалов','Мультсериалы':'Серии мультсериалов','Дорамы':'Серии дорам'}
def festive(row):
    return any(HOLIDAY.search(str(row.get(k,'') or '')) for k in ('Русское название','Оригинальное название'))

def build_christmas(root,rows,sheets,episode_pages,combined_labels,special_groups,transferred,poster_for,material_ready,approvals):
    if root.resolve().name!='public':raise ValueError('Expected generated public folder')
    parents={r['ID']:(category,r) for category,r in rows}
    eps={e['ID серии']:e for e in sheets.get('Серии',[]) if e.get('ID серии')}
    posters=poster_sources(rows,poster_for)
    records=[];seen=set()
    def add(parent,href,category,**extra):
        if href in seen or parent not in parents:return False
        path,_,fragment=href.partition('#')
        if not re.fullmatch(r'/(films|episodes)/[A-Za-z0-9_-]+\.html',path):return False
        target=root/path.lstrip('/')
        if not target.is_file():return False
        if fragment and ('id="'+fragment+'"') not in target.read_text(encoding='utf-8'):return False
        _,r=parents[parent]
        seen.add(href)
        records.append(dict(href=href,category=category,title=r['Русское название'],original=r.get('Оригинальное название',''),year=r.get('Год выпуска',''),country=r.get('Страна',''),added=r.get('Дата добавления',''),poster=posters.get(parent,PLACEHOLDER),**extra))
        return True
    for category,r in rows:
        if category in ('Фильмы','Мультфильмы') and festive(r):
            add(r['ID'],'/films/'+r['ID']+'.html',category)
    specials={item['ID спецвыпуска']:(parent,season,item) for parent,groups in special_groups.items() for season,items in groups.items() for item in items}
    missing=0;matched=0
    for a in approvals:
        parent,eid=a['parent'],a['episode']
        if parent not in parents or parents[parent][0] not in EP_CATEGORY or eid not in eps or eps[eid].get('ID произведения')!=parent:
            missing+=1;continue
        if eid in transferred:
            owner,sid=transferred[eid]
            if owner!=parent or sid not in specials:missing+=1;continue
            _,season,item=specials[sid]
            href='/films/'+parent+'.html#'+sid
            label='Специальный выпуск'+(' · сезон '+str(season) if season else '')
            if add(parent,href,'Спецвыпуски',episode=label,episodeTitle=item['Русское название'],available=True) or href in seen:matched+=1
            else:missing+=1
            continue
        ep=eps[eid]
        href=episode_pages.get(eid,'')
        if not href.startswith('/episodes/'):missing+=1;continue
        canonical=href.rsplit('/',1)[-1].removesuffix('.html')
        actual=eps.get(canonical)
        if not actual or actual.get('ID произведения')!=parent:missing+=1;continue
        if str(ep.get('Статус','')).casefold() not in ('опубликовано','ожидается'):missing+=1;continue
        num=actual.get('Номер серии','')
        if canonical in combined_labels:
            first,last=combined_labels[canonical];num=f'{first}–{last}'
        label='Сезон '+str(actual.get('Сезон',''))+' · серия '+str(num)
        if add(parent,href,EP_CATEGORY[parents[parent][0]],episode=label,episodeTitle=a.get('title',''),available=bool(material_ready(actual))) or href in seen:matched+=1
        else:missing+=1
    for sid,(parent,season,item) in specials.items():
        if festive(item):
            add(parent,'/films/'+parent+'.html#'+sid,'Спецвыпуски',episode='Специальный выпуск'+(' · сезон '+str(season) if season else ''),episodeTitle=item['Русское название'],available=True)
    records.sort(key=lambda r:(r['category'],r['title'].casefold(),r['href']))
    (root/'christmas-data.json').write_text(json.dumps(records,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('CHRISTMAS DATA:',json.dumps(dict(records=len(records),approved=len(approvals),matched=matched,unmatched=missing,categories=dict(Counter(r['category'] for r in records))),ensure_ascii=False),flush=True)
    return records
