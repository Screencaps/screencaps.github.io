"""UI08: build-time catalogue snapshot, preserve all original routes and fallback."""
import hashlib
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

TYPES=('Фильмы','Сериалы','Мультфильмы','Дорамы','Мультсериалы')
SERIAL={'Сериалы','Дорамы','Мультсериалы'}
def put(root,stem,obj):
    content=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    digest=hashlib.sha256(content).hexdigest()[:20]
    path=root/'assets'/f'{stem}-{digest}.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(content)
    return '/assets/'+path.name,len(content)

def snapshot(rows,sheets,vk_urls):
    albums=set()
    ready=set()
    counts={c:0 for c in TYPES}
    parents={r['ID']:c for c,r in rows}
    def album_keys(raw):
        keys=set()
        for u in vk_urls(raw):
            m=re.fullmatch(r'/album(-?\d+_\d+)/?',urlsplit(u).path,re.I)
            if m:keys.add(m[1])
        return keys
    def date_key(v):
        m=re.fullmatch(r'(\d{1,2})[./](\d{1,2})[./](\d{4})',v or '')
        return f'{m[3]}-{m[2].zfill(2)}-{m[1].zfill(2)}' if m else v or ''
    def year(v):
        try:
            n=float(v)
            return int(n) if n.is_integer() and n else n or ''
        except (ValueError,TypeError):
            return ''
    works=[]
    for c,r in rows:
        counts[c]+=1
        if c not in SERIAL:albums.update(album_keys(r.get('Альбом ВК','')))
        works.append(dict(id=r['ID'],title=r['Русское название'],type=c,original=r.get('Оригинальное название',''),
            year=year(r.get('Год выпуска','')),endYear=r.get('Год окончания',''),country=r.get('Страна',''),
            director=r.get('Режиссёр',''),duration=r.get('Продолжительность',''),seasons=r.get('Количество сезонов',''),
            total=r.get('Количество серий',''),genres=r.get('Жанры',''),poster=r.get('Постер',''),
            added=date_key(r.get('Дата добавления','')),episodes=[]))
    for r in sheets['Серии']:
        if r.get('Статус','').strip().lower()!='опубликовано' or parents.get(r.get('ID произведения','').strip()) not in SERIAL:continue
        ident=r.get('ID серии','').strip()
        season=r.get('Сезон','').strip()
        number=r.get('Номер серии','').strip()
        if not ident or not re.fullmatch(r'[0-9]+',season) or not re.fullmatch(r'[0-9]+',number):continue
        if not 1<=int(season)<=9007199254740991 or not 0<=int(number)<=9007199254740991:continue
        keys=album_keys(r.get('Альбом ВК',''))
        if keys:
            ready.add(ident)
            albums.update(keys)
    for r in sheets.get('Специальные выпуски', []):
        if r.get('Статус','').strip().lower() == 'опубликовано' and r.get('ID произведения') in parents:
            albums.update(album_keys(r.get('Альбом ВК','')))
    stats=[['Всего произведений',len(works)],['Загружено серий',len(ready)],['Фильмов',counts['Фильмы']],
           ['Сериалов',counts['Сериалы']],['Мультфильмов',counts['Мультфильмы']],['Мультсериалов',counts['Мультсериалы']],
           ['Дорам',counts['Дорамы']],['Фотоальбомов',len(albums)]]
    return dict(schema=1,generatedAt=datetime.now(timezone.utc).isoformat(),works=works,
                genres=[r['Жанр'] for r in sheets['Жанры'] if r.get('Жанр')],stats=stats)

def one(s,a,b):
    if s.count(a)!=1:raise ValueError('UI08 unexpected anchor: '+a[:120])
    return s.replace(a,b,1)

def apply_speed(root,rows,sheets,episode_pages,vk_urls):
    if root.resolve().name!='public':raise ValueError('Expected generated public folder')
    index=root/'index.html'
    s=index.read_text(encoding='utf-8')
    size_before=len(s.encode('utf-8'))
    manifest=snapshot(rows,sheets,vk_urls)
    fast,fast_size=put(root,'catalog-index',manifest)
    ep,ep_size=put(root,'episode-pages',episode_pages)
    # Large legacy episode lookup is unnecessary for the default catalogue view.
    pattern=r'const episodePages=new Map\(Object\.entries\((\{[^\n]*?\})\)\);const episodeURL='
    found=list(re.finditer(pattern,s))
    if len(found)!=1 or json.loads(found[0].group(1))!=episode_pages:
        raise ValueError('UI08 unexpected episode map')
    s=s[:found[0].start()]+'let episodePages=new Map();const episodeURL='+s[found[0].end():]
    # Share the original finish path for both data sources.
    finish="loading=false;options();const countries=new Map();"
    s=one(s,finish,"finishLoad(failed);}\nfunction finishLoad(failed){"+finish)
    s=one(s,"async function load(){const entries=","async function loadLegacy(){const entries=")
    s=one(s,"renderCatalogNumbers(failed);recent();initCatalogNav();","renderCatalogNumbers(failed);recent();initCatalogNav();")
    s=one(s,"catalogNumbers(data).map(([label,value])", "(scFastStats||catalogNumbers(data)).map(([label,value])")
    s=one(s,".format(new Date())+' (МСК). Обновляются при загрузке каталога.'", ".format(scSnapshotTime?new Date(scSnapshotTime):new Date())+(scSnapshotTime?' (МСК). Снимок последней сборки сайта.':' (МСК). Обновляются при загрузке каталога.')")
    loader=r"""
let scFastStats=null,scSnapshotTime=null,scSnapshotActive=false,scLegacyPromise=null;
const scFastPath=FAST_PATH,scEpisodePath=EP_PATH;
async function scJSON(path,ms){
 const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),ms);
 try{const r=await fetch(path,{signal:ctrl.signal});if(!r.ok)throw Error('HTTP '+r.status);return await r.json()}finally{clearTimeout(timer)}
}
function scLegacy(){
 if(scLegacyPromise)return scLegacyPromise;
 scSnapshotActive=false;scFastStats=null;scSnapshotTime=null;loading=true;
 scLegacyPromise=Promise.all([scJSON(scEpisodePath,8000).then(m=>{episodePages=new Map(Object.entries(m))}).catch(()=>{}),Promise.resolve()]).then(()=>loadLegacy());
 return scLegacyPromise;
}
async function load(){
 if(!isCatalogURL())return scLegacy();
 try{
  const x=await scJSON(scFastPath,8000);
  if(!x||x.schema!==1||!Array.isArray(x.works)||x.works.length!==staticPages.size||!Array.isArray(x.genres)||!Array.isArray(x.stats)||x.stats.length!==8||!Number.isFinite(Date.parse(x.generatedAt)))throw Error('Invalid snapshot');
  const ids=new Set();
  for(const f of x.works){if(!f||!staticPages.has(f.id)||ids.has(f.id)||typeof f.title!=='string'||!cats.slice(1).includes(f.type)||!Array.isArray(f.episodes))throw Error('Invalid work');ids.add(f.id)}
  if(x.stats.some(v=>!Array.isArray(v)||v.length!==2||typeof v[0]!=='string'||!Number.isSafeInteger(v[1])||v[1]<0)||x.stats[0][1]!==x.works.length)throw Error('Invalid statistics');
  if(!isCatalogURL())return scLegacy();
  data=x.works;genreList=x.genres;scFastStats=x.stats;scSnapshotTime=x.generatedAt;scSnapshotActive=true;
  finishLoad([]);
 }catch(e){return scLegacy()}
}
"""
    loader=loader.replace('FAST_PATH',json.dumps(fast)).replace('EP_PATH',json.dumps(ep))
    # Variables are declared before any initial render or route can run.
    s=one(s,"let data=[],category=",loader+"\nlet data=[],category=")
    s=one(s,"function route(){try{routeContent();", "function route(){if(scSnapshotActive&&!isCatalogURL()){scLegacy().catch(()=>{$('status').textContent='Не удалось загрузить каталог. Обновите страницу.'});return}try{routeContent();")
    # Keep all filter and search semantics; skip re-creating unchanged nav.
    s=one(s,"function navigation(){", "let scNavData=null,scNavCategory=null,scNavLetter=null;function navigation(){if(scNavData===data&&scNavCategory===category&&scNavLetter===letter)return;scNavData=data;scNavCategory=category;scNavLetter=letter;")
    # Poster decoding is configured directly in the generator's poster function.
    index.write_text(s,encoding='utf-8')
    print(f'UI08: home HTML {size_before} -> {len(s.encode("utf-8"))} bytes; snapshot {fast_size} bytes, deferred legacy map {ep_size} bytes; {len(rows)} works',flush=True)
