"""UI05 post-build presentation only; never edits source data or deploys."""
import html
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import quote, urljoin, urlsplit
from PIL import Image, ImageDraw, ImageFont

SITE = 'https://screencaps.github.io'
NS = 'http://www.sitemaps.org/schemas/sitemap/0.9'
SHARE = SITE + '/assets/sc-share.png'
INFO_PAGES = ('index.html', 'services.html', 'about.html', 'privacy.html', 'team.html', 'updates.html', 'hunger-games.html', 'collections.html', 'christmas.html', 'faq.html', 'rights.html')
ROOT_PAGES = set(INFO_PAGES) | {'404.html', 'report.html', 'favorites.html', 'history.html'}
SEARCH = "// SC_UI05: normalized, cached search.\nconst scSearchCache = new WeakMap();\nconst scSearchNorm = s => String(s||'').normalize('NFKC').toLowerCase().replace(/ё/g,'е').replace(/[^\\p{L}\\p{N}]+/gu,' ').trim();\nfunction scOneEdit(a,b){\n if(a===b)return true;\n if(Math.abs(a.length-b.length)>1)return false;\n if(a.length===b.length){let d=[];for(let i=0;i<a.length;i++)if(a[i]!==b[i])d.push(i);return d.length===1||(d.length===2&&d[1]===d[0]+1&&a[d[0]]===b[d[1]]&&a[d[1]]===b[d[0]]);}\n if(a.length>b.length)[a,b]=[b,a];let i=0,j=0,d=0;while(i<a.length&&j<b.length){if(a[i]===b[j]){i++;j++;}else{if(++d>1)return false;j++;}}return true;\n}\nlet scLastQuery=null,scLastTokens=[];\nfunction scMatches(f,q){\n if(!q)return true;if(q!==scLastQuery){scLastQuery=q;scLastTokens=q.split(' ');}\n let h=scSearchCache.get(f);if(!h){const full=scSearchNorm((f.title||'')+' '+(f.original||''));h={full,words:full.split(' ')};scSearchCache.set(f,h);}\n return scLastTokens.every(t=>h.full.includes(t)||(t.length>=5&&h.words.some(w=>w.length>=4&&scOneEdit(t,w))));\n}\nfunction scSuggestions(rows,q){const list=document.getElementById('sc-search-suggestions');if(!list)return;list.replaceChildren();if(q.length<2)return;const seen=new Set();for(const f of rows){const t=f.title;if(!t||seen.has(t))continue;seen.add(t);const o=document.createElement('option');o.value=t;if(f.original)o.label=f.original;list.append(o);if(seen.size===8)break;}}\n"
CSS = "<style id=\"sc-ui03-responsive\">\n#catalog .filters label,#catalog .results label,#catalog .movie,#catalog .info{min-width:0} #catalog .info{overflow-wrap:anywhere} #catalog select{max-width:100%} #catalog .poster img{display:block} #catalog .bar button{max-width:100%;overflow-wrap:anywhere} #catalog .movie .info{min-width:0}\n@media(max-width:600px){#catalog .filters{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}#catalog .filters select{min-width:0;width:100%}#catalog #genres{min-width:0}#catalog #cards{gap:10px}#catalog .info{padding:9px}#catalog .info strong{font-size:15px}#catalog #search{font-size:16px}#catalog .bar button,#catalog .pager button{min-height:44px}#catalog .results label{max-width:100%}header .topnav,footer .topnav{gap:10px}header .topnav a,footer .topnav a{overflow-wrap:anywhere}}\n@media(max-width:340px){#catalog .filters{grid-template-columns:minmax(0,1fr)}#catalog #cards{grid-template-columns:repeat(2,minmax(0,1fr))}}\n</style>"
REPL = [
    ("function render(){navigation();let q=$('search').value.trim().toLowerCase()", SEARCH + "\nfunction render(){navigation();let q=scSearchNorm($('search').value)"),
    ("(`${f.title} ${f.original||''}`.toLowerCase().includes(q))", "scMatches(f,q)"),
    ("$('count').textContent='Найдено: '+rows.length;", "scSuggestions(rows,q);$('count').textContent='Найдено: '+rows.length;"),
    ("id=\"search\" placeholder=", "id=\"search\" list=\"sc-search-suggestions\" autocomplete=\"off\" placeholder="),
    ("aria-label=\"Поиск\"><nav id=\"categories\"", "aria-label=\"Поиск\"><datalist id=\"sc-search-suggestions\"></datalist><nav id=\"categories\""),
]

class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.canonical = []
        self.redirect = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'link' and 'canonical' in a.get('rel', '').lower().split():
            self.canonical.append(a.get('href', ''))
        if tag == 'meta':
            if a.get('http-equiv', '').lower() == 'refresh':
                self.redirect = True
            k = a.get('property') or a.get('name')
            if k:
                self.meta.setdefault(k.lower(), []).append(a.get('content', ''))

def head(s):
    h = Head()
    h.feed(s)
    return h

def escaped(x):
    return html.escape(x, quote=True)

def replace_once(s, a, b):
    if s.count(a) != 1:
        raise ValueError('UI05 missing or duplicate anchor: ' + a[:100])
    return s.replace(a, b, 1)

def patch_search(s):
    if 'scSearchCache' in s or 'sc-ui03-responsive' in s:
        raise ValueError('UI05 search already present')
    for a, b in REPL:
        s = replace_once(s, a, b)
    return replace_once(s, '</head>', CSS + '\n</head>')

def render_share(path):
    if path.exists():
        raise ValueError('Existing sharing image requires review')
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new('RGB', (1200, 630), '#171c26')
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((76,76,1124,554), radius=28, fill='#202530', outline='#b9a06a', width=3)
    d.rounded_rectangle((504,130,696,244), radius=10, outline='#b9a06a', width=6)
    d.line((504,164,696,164), fill='#b9a06a', width=5)
    for x in (534,590,644):
        d.line((x,130,x+22,164), fill='#b9a06a', width=5)
    def font(name, size):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            return ImageFont.load_default(size=size)
    d.text((600,342), 'SCREENCAPS', font=font('DejaVuSans-Bold.ttf', 70), fill='#e8e3da', anchor='mm')
    d.text((600,420), 'Кино в кадрах', font=font('DejaVuSans.ttf', 34), fill='#e0c58f', anchor='mm')
    im.save(path, optimize=True)

def apply_ui05(root):
    # The caller supplies only the disposable generated public directory.
    root = root.resolve()
    if root.name != 'public' or not root.is_dir():
        raise ValueError('UI05 expects generated public directory')
    for name in ('404.html','faq.html','report.html','rights.html','index.html','robots.txt','sitemap.xml'):
        if not (root/name).is_file():
            raise ValueError('UI05 missing ' + name)
    changes = {}
    # Leave old templates and search-engine verification files untouched.
    files = [*sorted(p for p in root.glob('*.html') if p.name in ROOT_PAGES), *sorted((root/'films').glob('*.html')), *sorted((root/'episodes').glob('*.html'))]
    for p in files:
        if p.is_symlink() or not p.resolve().is_relative_to(root):
            raise ValueError('Unsafe generated path')
        old = p.read_text(encoding='utf-8')
        s = old
        rel = p.relative_to(root).as_posix()
        h = head(s)
        if h.redirect:
            continue
        if rel == 'index.html':
            s = patch_search(s)
        if rel not in ('404.html','faq.html'):
            def nav(m):
                n = m.group()
                if (root/'collections.html').is_file() and 'href="/collections.html"' not in n:
                    n = n.replace('</nav>', '<a href="/collections.html">Коллекции</a></nav>', 1)
                return n if 'href="/faq.html"' in n else n.replace('</nav>', '<a href="/faq.html">Помощь</a></nav>', 1)
            s = re.sub(r'<nav\b[^>]*class="[^"]*\btopnav\b[^"]*"[^>]*>.*?</nav>', nav, s, flags=re.S)
        work = rel.startswith(('films/','episodes/'))
        url = SITE + ('/' if rel == 'index.html' else '/'+rel)
        if work:
            if not re.fullmatch(r'(films|episodes)/[A-Za-z0-9_-]{1,150}\.html', rel) or h.canonical != [url]:
                raise ValueError('Unexpected work canonical or path: ' + rel)
            if 'data-sc-ui04-report' in s:
                raise ValueError('Existing report link: ' + rel)
            link = '/report.html?page=' + quote('/'+rel, safe='')
            s = replace_once(s, '</main>', '<p class="panel"><a data-sc-ui04-report href="'+link+'">Сообщить об ошибке</a></p></main>')
        if rel != '404.html' and s.count('</footer>') == 1 and 'data-sc-ui04-footer' not in s:
            s = s.replace('</footer>', '<p data-sc-ui04-footer><a href="/rights.html">Правообладателям</a> · <a href="/report.html">Сообщить об ошибке</a></p></footer>', 1)
        if rel in INFO_PAGES:
            h = head(s)
            title = re.search(r'<title>(.*?)</title>', s, re.S|re.I)
            desc = h.meta.get('description',[])
            if not title or len(desc)!=1 or not desc[0] or (h.canonical and h.canonical != [url]):
                raise ValueError('Unexpected metadata: '+rel)
            if any('noindex' in v.lower() for v in h.meta.get('robots',[])):
                raise ValueError('Unexpected noindex: '+rel)
            tags = []
            if not h.canonical:
                tags.append('<link rel="canonical" href="'+url+'">')
            vals = {'og:type':'website','og:title':html.unescape(title.group(1)), 'og:description':desc[0],'og:url':url,'og:image':SHARE}
            for k,v in vals.items():
                current = h.meta.get(k,[])
                if len(current)>1 or (k=='og:url' and current and current != [url]):
                    raise ValueError('Conflicting metadata: '+rel+' '+k)
                if not current:
                    tags.append('<meta property="'+k+'" content="'+escaped(v)+'">')
            if tags:
                s=replace_once(s,'</head>','\n'+'\n'.join(tags)+'\n</head>')
        # Preserve every existing real poster; fix relative OG URLs and only the known placeholder.
        def og(m):
            value=html.unescape(m.group(1))
            absolute=urljoin(SITE+'/',value)
            if absolute == SITE+'/assets/posters/placeholder.svg':
                absolute=SHARE
            if urlsplit(absolute).scheme!='https':
                return m.group()
            return '<meta property="og:image" content="'+escaped(absolute)+'">'
        s=re.sub(r'<meta property="og:image" content="([^"]*)">',og,s)
        def decode(m):
            t=m.group()
            if re.search(r'\bloading\s*=\s*["\']lazy["\']',t,re.I) and not re.search(r'\bdecoding\s*=',t,re.I):
                return t[:-2]+' decoding="async" />' if t.endswith('/>') else t[:-1]+' decoding="async">'
            return t
        s=re.sub(r'<img\b[^>]*>',decode,s,flags=re.I)
        if rel=='index.html' and s.count("im.loading='lazy';")==1 and 'im.decoding' not in s:
            s=s.replace("im.loading='lazy';","im.loading='lazy';im.decoding='async';",1)
        if rel in ('404.html','report.html') and not any('noindex' in v.lower() for v in head(s).meta.get('robots',[])):
            raise ValueError('Noindex required: '+rel)
        if s != old:
            changes[p]=s
    sm=root/'sitemap.xml'
    tree=ET.parse(sm)
    locs=[x.text for x in tree.findall(f'{{{NS}}}url/{{{NS}}}loc')]
    if tree.getroot().tag!=f'{{{NS}}}urlset' or len(locs)!=len(set(locs)):
        raise ValueError('Invalid sitemap or duplicate URLs')
    if any(SITE+'/'+p in locs for p in ('404.html','report.html')):
        raise ValueError('Noindex page in sitemap')
    for name in ('faq.html','rights.html','collections.html','christmas.html'):
        if (root/name).is_file() and SITE+'/'+name not in locs:
            ET.SubElement(ET.SubElement(tree.getroot(),f'{{{NS}}}url'),f'{{{NS}}}loc').text=SITE+'/'+name
    ET.register_namespace('', NS)
    render_share(root/'assets/sc-share.png')
    for p,s in changes.items():
        p.write_text(s,encoding='utf-8')
    tree.write(sm,encoding='utf-8',xml_declaration=True)
    print('UI05: presentation updated; changed HTML:',len(changes))
