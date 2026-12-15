"""UI29: canonical sitemap, accessible breadcrumbs and truthful structured data."""
import html,json,re
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from ui05_site import head
from ui15_collections import safe_file
SITE='https://screencaps.github.io'
NS='http://www.sitemaps.org/schemas/sitemap/0.9'
ROOTS={'collections.html','christmas.html','hunger-games.html','updates.html','statistics.html','people.html','about.html','services.html','team.html','privacy.html','faq.html','rights.html'}
NOINDEX={'404.html','report.html','library.html','favorites.html','history.html','offline.html','orders.html'}
ROBOTS=re.compile(r'<meta name="robots" content="[^"]*"\s*/?>',re.I)
MAIN=re.compile(r'<main(?:\s[^>]*)?>',re.I)
TITLE=re.compile(r'<title>(.*?)</title>',re.S|re.I)
CARD=re.compile(r'<a\b[^>]*\bclass="[^"]*\bsc-theme-card\b[^"]*"[^>]*>',re.I)
PERSON=re.compile(r'<a\b[^>]*\bclass="[^"]*\bsc-person-card\b[^"]*"[^>]*>',re.I)
COLLECTION=re.compile(r'collection-[a-z0-9-]+\.html')
WORK=re.compile(r'films/[A-Za-z0-9_-]+\.html')
EPISODE=re.compile(r'episodes/[A-Za-z0-9_-]+\.html')
def esc(x):return html.escape(str(x),quote=True)
def absolute(rel):return SITE+('/' if rel=='index.html' else '/'+rel)
def relpath(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.netloc!='screencaps.github.io' or u.query or u.fragment or not u.path.startswith('/') or '\\' in u.path or '%' in u.path:raise ValueError('UI29 invalid canonical URL: '+url)
    rel='index.html' if u.path=='/' else u.path[1:]
    if '..' in rel.split('/') or not rel.endswith('.html'):raise ValueError('UI29 invalid path: '+rel)
    return rel
def title(s):
    m=TITLE.search(s)
    if not m:raise ValueError('UI29 missing title')
    t=html.unescape(m[1]).strip()
    if t.endswith(' — SCREENCAPS'):t=t[:-len(' — SCREENCAPS')].strip()
    if not t:raise ValueError('UI29 empty title')
    return t
def valid(s,rel,allow_noindex=False):
    h=head(s)
    if h.redirect or h.canonical!=[absolute(rel)] or h.meta.get('og:url')!=[absolute(rel)] or len(h.meta.get('description',[]))!=1 or not h.meta['description'][0].strip():raise ValueError('UI29 invalid metadata: '+rel)
    if not allow_noindex and any('noindex' in v.lower() for v in h.meta.get('robots',[])):raise ValueError('UI29 unexpected noindex: '+rel)
    return h
def eligible(rel,s):
    if COLLECTION.fullmatch(rel):return bool(CARD.search(s))
    if rel=='people.html':return bool(PERSON.search(s))
    if rel=='statistics.html':return 'id="sc-statistics"' in s
    return False
def enable_index(s,rel):
    if not eligible(rel,s):raise ValueError('UI29 empty page: '+rel)
    h=valid(s,rel,True)
    if h.meta.get('robots')!=['noindex,follow'] or len(ROBOTS.findall(s))!=1:raise ValueError('UI29 invalid robots: '+rel)
    return ROBOTS.sub('<meta name="robots" content="index,follow">',s,count=1)
def jsonld(obj):
    # Prevent any source-derived text from terminating the script element.
    val=json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('&','\\u0026').replace('<','\\u003c').replace('>','\\u003e')
    return '<script type="application/ld+json" data-sc-seo="1">'+val+'</script>'
def breadcrumbs(crumbs):
    links=[]
    for i,(name,url) in enumerate(crumbs):
        if i==len(crumbs)-1:links.append('<li aria-current="page">'+esc(name)+'</li>')
        else:links.append('<li><a href="'+esc(url[len(SITE):])+'">'+esc(name)+'</a></li>')
    nav='<nav aria-label="Хлебные крошки" data-sc-breadcrumbs="1" style="margin:8px 0 16px;font-size:14px;overflow-wrap:anywhere"><ol style="display:flex;flex-wrap:wrap;gap:6px 12px;list-style:none;padding:0;margin:0">'+''.join(links)+'</ol></nav>'
    obj={'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':i,'name':name,'item':url} for i,(name,url) in enumerate(crumbs,1)]}
    return nav,jsonld(obj)
def transform(s,rel,crumbs=None):
    if 'data-sc-seo=' in s or 'data-sc-breadcrumbs=' in s or s.count('</head>')!=1:raise ValueError('UI29 repeated or invalid head: '+rel)
    if rel=='index.html':
        return s.replace('</head>',jsonld({'@context':'https://schema.org','@type':'WebSite','name':'SCREENCAPS','url':SITE+'/'})+'</head>',1)
    if not crumbs or len(MAIN.findall(s))!=1:raise ValueError('UI29 missing main/crumbs: '+rel)
    nav,ld=breadcrumbs(crumbs)
    s=MAIN.sub(lambda m:m[0]+nav,s,count=1)
    return s.replace('</head>',ld+'</head>',1)
def apply_seo(root):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI29 expects public')
    sitemap=safe_file(root,'sitemap.xml');tree=ET.parse(sitemap)
    if tree.getroot().tag!='{'+NS+'}urlset':raise ValueError('UI29 invalid sitemap namespace')
    locs=[x.text or '' for x in tree.getroot().findall('.//{*}loc')]
    if len(locs)!=len(set(locs)):raise ValueError('UI29 duplicate sitemap')
    old=set(locs)
    paths={relpath(x) for x in locs}
    if any(p in NOINDEX or p.startswith('people/') for p in paths):raise ValueError('UI29 private or ambiguous page in sitemap')
    add=[]
    for p in [*sorted(root.glob('collection-*.html')),root/'statistics.html',root/'people.html']:
        if not p.is_file():continue
        rel=p.relative_to(root).as_posix()
        s=safe_file(root,rel).read_text(encoding='utf-8')
        if not eligible(rel,s):continue
        if rel in paths:raise ValueError('UI29 unexpected prior addition')
        add.append(rel)
    paths.update(add)
    # Cache only parent titles in memory, not catalog/episode page bodies.
    parent_titles={}
    for rel in sorted(paths):
        if WORK.fullmatch(rel):
            parent_titles[rel]=title(safe_file(root,rel).read_text(encoding='utf-8'))
    changed=0
    for rel in sorted(paths):
        if not (rel=='index.html' or rel in ROOTS or COLLECTION.fullmatch(rel) or WORK.fullmatch(rel) or EPISODE.fullmatch(rel)):continue
        p=safe_file(root,rel);s=p.read_text(encoding='utf-8')
        if rel in add:s=enable_index(s,rel)
        valid(s,rel)
        crumbs=[('Каталог',SITE+'/')]
        if COLLECTION.fullmatch(rel) or rel in {'christmas.html','hunger-games.html'}:
            if 'collections.html' not in paths:raise ValueError('UI29 missing collection parent')
            crumbs.append(('Коллекции',SITE+'/collections.html'))
        elif EPISODE.fullmatch(rel):
            m=MAIN.search(s)
            parent=re.search(r'<a\b[^>]*\bhref="/(films/[A-Za-z0-9_-]+\.html)"',s[m.end():] if m else '')
            if not parent or parent[1] not in parent_titles:raise ValueError('UI29 missing canonical episode parent: '+rel)
            crumbs.append((parent_titles[parent[1]],absolute(parent[1])))
        crumbs.append((title(s),absolute(rel)))
        p.write_text(transform(s,rel,crumbs),encoding='utf-8');changed+=1
    for rel in add:
        ET.SubElement(ET.SubElement(tree.getroot(),'{'+NS+'}url'),'{'+NS+'}loc').text=absolute(rel)
    ET.register_namespace('',NS);tree.write(sitemap,encoding='utf-8',xml_declaration=True)
    print('UI29:',changed,'structured pages;',len(add),'new sitemap URLs;',len(old)+len(add),'total;',add,flush=True)
    return add
