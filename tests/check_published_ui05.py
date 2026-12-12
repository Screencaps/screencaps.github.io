"""Read-only live catalog build. No deployment, no poster/API downloads, no source writes."""
import hashlib
import re
import sys
import urllib.request
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import generate_catalog as gen
import ui05_site as ui

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def urls(path):
    return [x.text for x in ET.parse(path).getroot().findall('.//{*}loc')]

def vk_links(s):
    return re.findall(r'href="https://(?:m\.)?vk\.(?:ru|com)/[^"]+"', s)

def snapshot(root):
    links={}
    redirects={}
    protected={}
    for p in root.rglob('*'):
        if not p.is_file():
            continue
        name=p.relative_to(root).as_posix()
        if p.suffix=='.html':
            s=p.read_text(encoding='utf-8')
            if ui.head(s).redirect:
                redirects[name]=sha(p)
            links[name]=vk_links(s)
        if name in ('robots.txt','sc-library.js') or re.fullmatch(r'(?:index \(\d+\)|google[^/]+|yandex_[^/]+)\.html',name):
            protected[name]=sha(p)
    return links,redirects,protected

def audit(root, before):
    links,redirects,protected=snapshot(root)
    assert links==before[0], 'VK links or generated HTML paths changed'
    assert redirects==before[1], 'Redirects changed'
    assert protected==before[2], 'Protected files changed'
    locs=urls(root/'sitemap.xml')
    assert len(locs)==len(set(locs)) and len(locs)>10
    for url in locs:
        assert url.startswith(ui.SITE+'/'), 'Unexpected sitemap host'
        path=urlsplit(url).path.lstrip('/') or 'index.html'
        file=root/path
        assert file.resolve().is_relative_to(root.resolve()) and file.is_file(), path
        h=ui.head(file.read_text(encoding='utf-8'))
        assert h.canonical==[url], ('canonical',path,h.canonical)
        assert not h.redirect and not any('noindex' in v.lower() for v in h.meta.get('robots',[])), path
        assert h.meta.get('og:url')==[url], ('og:url',path)
        assert len(h.meta.get('og:image',[]))==1 and h.meta['og:image'][0].startswith('https://'), ('og:image',path)
    for name in ('404.html','report.html'):
        assert ui.SITE+'/'+name not in locs
        assert any('noindex' in v.lower() for v in ui.head((root/name).read_text(encoding='utf-8')).meta.get('robots',[]))
    for name in ('faq.html','rights.html','collections.html','christmas.html'):
        assert ui.SITE+'/'+name in locs, name
    assert (root/'assets/sc-share.png').is_file()
    assert 'scSearchCache' in (root/'index.html').read_text(encoding='utf-8')
    print(f'PASS: published snapshot; {len(locs)} indexable URLs; {len(redirects)} unchanged redirects; {len(links)} unchanged VK link lists; protected files preserved',flush=True)

def main():
    allowed={str(x) for x in gen.SHEETS.values()}|{str(gen.COMBINED_GID),str(gen.SPECIAL_GID)}
    real_open=urllib.request.urlopen
    def read_only(req,*a,**kw):
        url=req.full_url if hasattr(req,'full_url') else str(req)
        q=parse_qs(urlsplit(url).query)
        method=req.get_method() if hasattr(req,'get_method') else 'GET'
        if method!='GET' or url.split('?',1)[0]!=gen.BASE or q.get('output')!=['csv'] or q.get('gid',[''])[0] not in allowed:
            raise AssertionError('Network request outside published CSV allowlist')
        return real_open(req,*a,**kw)
    original_apply=ui.apply_ui05
    def audited_apply(root):
        before=snapshot(root)
        original_apply(root)
        audit(root,before)
    with patch('urllib.request.urlopen',side_effect=read_only), patch.object(gen,'prepare_posters',return_value={}), patch.object(ui,'apply_ui05',side_effect=audited_apply):
        sheets={name:gen.read_sheet(name) for name in gen.SHEETS}
        sheets['Объединённые серии']=gen.read_combined_sheet()
        sheets['Специальные выпуски']=gen.read_special_sheet()
        print('Published CSV row counts:',{k:len(v) for k,v in sheets.items()},flush=True)
        gen.build(sheets,(ROOT/'index.html').read_text(encoding='utf-8'))
    print('No poster downloads, deployment or sheet writes performed.',flush=True)

if __name__=='__main__':
    main()
