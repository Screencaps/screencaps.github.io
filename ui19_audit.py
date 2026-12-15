"""UI19 whole-generated-site audit. No network, no input data changes."""
import argparse,collections,json,re,sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote,urljoin,urlsplit
from xml.etree import ElementTree as ET
from ui19_accessibility import targets

SITE='https://screencaps.github.io'
HOST=urlsplit(SITE).netloc
PRIVATE={'404.html','report.html','library.html','favorites.html','history.html'}
SHARE_ROOTS={'index.html','collections.html','christmas.html','hunger-games.html','updates.html'}
class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids=collections.Counter();self.refs=set();self.meta=collections.defaultdict(list);self.canonical=[]
        self.redirect=[];self.lang='';self.main=0;self.skip=0;self.bad=[];self.title='';self.in_title=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if a.get('id'):self.ids[a['id']]+=1
        if tag=='html':self.lang=a.get('lang','')
        if tag=='main':self.main+=1
        if tag=='title':self.in_title=True
        if tag=='meta':
            k=(a.get('property') or a.get('name') or '').lower()
            if k:self.meta[k].append(a.get('content',''))
            if a.get('http-equiv','').lower()=='refresh':
                m=re.search(r'(?:^|;)\s*url\s*=\s*(.+)',a.get('content',''),re.I)
                self.redirect.append(m[1].strip().strip('"\'') if m else '')
        if tag=='link' and 'canonical' in a.get('rel','').lower().split():self.canonical.append(a.get('href',''))
        if tag in ('a','link','script','img','source','iframe','video','audio','form'):
            key='href' if tag in ('a','link') else 'action' if tag=='form' else 'src'
            if a.get(key):self.refs.add((tag,a[key]))
        if tag=='a':
            if 'sc-skip' in a.get('class','').split():self.skip+=1
            if a.get('target','').lower()=='_blank' and not set(a.get('rel','').lower().split())&{'noopener','noreferrer'}:self.bad.append(('warning','external_blank_without_rel',a.get('href','')))
        if tag=='img' and 'alt' not in a:self.bad.append(('warning','image_missing_alt',a.get('src','')))
    def handle_data(self,data):
        if self.in_title:self.title+=data
    def handle_endtag(self,tag):
        if tag=='title':self.in_title=False

def path_of(url):
    path=unquote(urlsplit(url).path)
    if not path.startswith('/') or '\\' in path or '\x00' in path:return None
    if path.endswith('/'):path+='index.html'
    return path.lstrip('/')

def audit(root):
    root=Path(root).resolve()
    counts=collections.Counter();issues=collections.Counter();examples=collections.defaultdict(list)
    pages={};refs=[];redirects={};canon={}
    files={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    def issue(level,code,source,value=''):
        key=level+':'+code;issues[key]+=1
        if len(examples[key])<25:examples[key].append({'page':source,'value':str(value)[:300]})
    for p in [*targets(root),*sorted(root.glob('collection-*.html'))]:
        rel=p.relative_to(root).as_posix();base=SITE+('/' if rel=='index.html' else '/'+rel)
        h=Page();h.feed(p.read_text(encoding='utf-8'));h.close()
        pages[rel]=set(h.ids);counts['html_pages']+=1
        if h.redirect:
            counts['redirect_pages']+=1
            if len(h.redirect)!=1 or not h.redirect[0]:issue('error','redirect_invalid',rel)
            else:
                target=urljoin(base,h.redirect[0]);redirects[rel]=target;refs.append((rel,'redirect',target))
            continue
        counts['non_redirect_pages']+=1
        if rel.startswith(('films/','episodes/')):counts['work_pages' if rel.startswith('films/') else 'episode_pages']+=1
        if not h.lang:issue('warning','missing_lang',rel)
        if not h.title.strip():issue('error','missing_title',rel)
        if h.main:
            if h.main!=1:issue('warning','main_count',rel,h.main)
            if h.skip!=1:issue('error','missing_skip_link',rel)
            else:counts['skip_link_pages']+=1
        else:issue('warning','missing_main',rel)
        for ident,n in h.ids.items():
            if n>1:issue('warning','duplicate_id',rel,ident)
        for level,code,value in h.bad:issue(level,code,rel,value)
        robots=' '.join(h.meta.get('robots',[])).lower()
        if (rel in PRIVATE or rel=='offline.html') and 'noindex' not in robots:issue('error','private_noindex',rel)
        canon[rel]=(h.canonical,robots,h.meta.get('og:url',[]))
        share=rel in SHARE_ROOTS or rel.startswith(('films/','episodes/'))
        if share:
            counts['share_pages']+=1
            if h.canonical!=[base] or h.meta.get('og:url')!=[base]:issue('error','share_canonical',rel)
            for k in ('og:title','og:description','og:image','og:image:alt','description'):
                vals=h.meta.get(k,[])
                if len(vals)!=1 or not vals[0].strip():issue('error','missing_metadata',rel,k)
            for image in h.meta.get('og:image',[]):
                if urlsplit(image).scheme!='https':issue('error','og_image_scheme',rel,image)
                refs.append((rel,'og:image',image))
        for kind,ref in h.refs:
            try:refs.append((rel,kind,urljoin(base,ref)))
            except ValueError:issue('error','invalid_url',rel,ref)
    # Resolve each reference against the generated file inventory and actual anchor IDs.
    for rel,kind,url in refs:
        try:u=urlsplit(url)
        except ValueError:issue('error','invalid_url',rel,url);continue
        if u.scheme in ('javascript','vbscript') or (u.scheme=='data' and kind in ('a','form','script','iframe')):
            issue('error','unsafe_url',rel,url);continue
        if u.netloc!=HOST or u.scheme not in ('http','https'):
            if kind=='redirect':issue('error','external_redirect',rel,url)
            elif u.scheme=='http':issue('warning','insecure_http',rel,url)
            else:counts['external_or_other_references']+=1
            continue
        counts['internal_references']+=1
        target=path_of(url)
        if target not in files:issue('error','missing_internal_target',rel,url);continue
        if u.fragment and target in pages and target not in redirects:
            fragment=unquote(u.fragment)
            if fragment not in pages[target]:
                # Old root hash routes are JavaScript entry points, not DOM anchor IDs.
                if target=='index.html' and fragment.startswith('film/'):counts['legacy_routes']+=1
                else:issue('error','missing_anchor',rel,url)
    for rel,target in redirects.items():
        seen={rel};next_path=path_of(target)
        while next_path in redirects:
            if next_path in seen:issue('error','redirect_cycle',rel,target);break
            seen.add(next_path);next_path=path_of(redirects[next_path])
        if next_path not in files:issue('error','redirect_missing_target',rel,target)
    locs=[x.text or '' for x in ET.parse(root/'sitemap.xml').getroot().findall('.//{*}loc')]
    counts['sitemap_urls']=len(locs)
    if len(set(locs))!=len(locs):issue('error','sitemap_duplicate','sitemap.xml')
    for url in locs:
        u=urlsplit(url);p=path_of(url)
        if u.scheme!='https' or u.netloc!=HOST or u.query or u.fragment or p not in canon or p in PRIVATE:
            issue('error','sitemap_invalid','sitemap.xml',url);continue
        canonical,robots,og=canon[p]
        if canonical!=[url] or og!=[url] or 'noindex' in robots:issue('error','sitemap_metadata',p,url)
    for rel in PRIVATE:
        if rel not in pages:issue('error','missing_private_page',rel)
    if not counts['work_pages'] or not counts['episode_pages']:issue('error','empty_catalog','index.html')
    report={'schema':1,'counts':dict(counts),'issues':dict(sorted(issues.items())),'examples':dict(examples),'errors':sum(n for k,n in issues.items() if k.startswith('error:')),'warnings':sum(n for k,n in issues.items() if k.startswith('warning:')),'limitations':['External destinations and poster availability are not fetched.','Static HTML audit does not prove complete WCAG compliance or correctness of all VK materials.','Runtime regressions are checked separately in a browser.']}
    return report

def main():
    parser=argparse.ArgumentParser();parser.add_argument('root',type=Path);parser.add_argument('--report',type=Path,required=True);parser.add_argument('--strict',action='store_true');args=parser.parse_args()
    result=audit(args.root);args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('UI19 AUDIT:',json.dumps({k:v for k,v in result.items() if k not in ('examples','limitations')},ensure_ascii=False),flush=True)
    for k,items in result['examples'].items():print('UI19 FINDING',k,json.dumps(items[:3],ensure_ascii=False),flush=True)
    return int(args.strict and result['errors']>0)
if __name__=='__main__':sys.exit(main())
