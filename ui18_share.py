"""UI18: generated public-page sharing only; retain existing catalogue links and metadata."""
import html,re
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from PIL import Image,ImageOps
from ui05_site import head as parse_head

SITE='https://screencaps.github.io'
TAG='<link rel="stylesheet" href="/assets/sc-share-menu.css"><script defer src="/assets/sc-qr.js"></script><script defer src="/assets/sc-share-menu.js"></script>'
ROOTS=('index.html','collections.html','christmas.html','hunger-games.html','updates.html')
COVERS={'christmas.html':('/assets/sc-christmas-banner.webp','/assets/sc-share-christmas.jpg'),'hunger-games.html':('/assets/hunger-games/banner.png','/assets/sc-share-panem.jpg')}
CSS="""/* UI18 scoped share controls, including narrow/mobile screens. */
[data-sc-share]{min-height:44px;max-width:100%;margin:6px;white-space:normal}
.sc-share-dialog{box-sizing:border-box;width:min(520px,calc(100% - 24px));max-width:100%;max-height:calc(100% - 24px);overflow:auto;border:1px solid #40536D;border-radius:16px;background:#182638;color:#EAF2FF;padding:20px;position:fixed;inset:0;margin:auto;overflow-wrap:anywhere}
.sc-share-dialog::backdrop{background:#000b}
.sc-share-dialog h2{margin:0 0 16px;padding-right:90px;font-size:23px}
.sc-share-close{position:absolute;right:12px;top:12px}
.sc-share-name{font-weight:bold;font-size:17px;color:#EAF2FF}
.sc-share-desc{color:#C3D2E5;font-size:14px}
.sc-share-dialog input{width:100%;min-height:44px;min-width:0;margin:6px 0 12px;color:#EAF2FF;background:#101B2A}
.sc-share-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.sc-share-actions a,.sc-share-dialog button{display:flex;align-items:center;justify-content:center;text-align:center;min-height:44px;white-space:normal;color:#EAF2FF;background:#223650;border:1px solid #40536D;border-radius:8px;padding:8px;text-decoration:none}
.sc-share-actions a:hover,.sc-share-dialog button:hover{background:#29496D;border-color:#8EC5FF}
.sc-share-dialog :focus-visible,[data-sc-share]:focus-visible{outline:2px solid #8EC5FF;outline-offset:2px}
.sc-share-qr{display:grid;justify-items:center;gap:8px;margin-top:16px}
.sc-share-qr[hidden]{display:none!important}
.sc-share-qr canvas{display:block;width:min(100%,300px);height:auto;image-rendering:pixelated;background:#fff}
.sc-share-status{min-height:20px;color:#C3D2E5}
@media(max-width:350px){.sc-share-dialog{padding:12px}.sc-share-actions{grid-template-columns:1fr}}
"""

def esc(s):return html.escape(s,quote=True)
def local_image(root,url):
    u=urlsplit(url)
    if u.scheme!='https' or not u.hostname or u.username or u.password:return False
    if u.netloc!=urlsplit(SITE).netloc:return True
    p=root/u.path.lstrip('/')
    return p.resolve().is_relative_to(root) and p.is_file() and not p.is_symlink() and p.suffix.lower() in ('.png','.jpg','.jpeg','.webp','.gif')

def image_for(root,rel,current):
    if rel in COVERS:return SITE+COVERS[rel][1]
    absolute=urljoin(SITE+'/',current or '')
    if local_image(root,absolute):return absolute
    return SITE+'/assets/sc-share.png'

def enhance(root,rel,s):
    if s.count('</head>')!=1 or TAG in s:raise ValueError('UI18 head '+rel)
    h,body=s.split('</head>',1);meta=parse_head(h)
    if meta.redirect:return s
    expected=SITE+('/' if rel=='index.html' else '/'+rel)
    if meta.canonical!=[expected]:raise ValueError('UI18 canonical '+rel)
    for k in ('og:title','og:description','og:url','description'):
        if len(meta.meta.get(k,[]))!=1 or not meta.meta[k][0].strip():raise ValueError('UI18 missing or duplicate '+k+' '+rel)
    if meta.meta['og:url']!=[expected]:raise ValueError('UI18 OG url '+rel)
    images=meta.meta.get('og:image',[])
    if len(images)>1:raise ValueError('UI18 duplicate image '+rel)
    image=image_for(root,rel,images[0] if images else '')
    if images:
        pattern=r'<meta property="og:image" content="[^"]*">'
        h,n=re.subn(pattern,lambda m:f'<meta property="og:image" content="{esc(image)}">',h,count=1)
        if n!=1:raise ValueError('UI18 unexpected image markup '+rel)
    else:h+=f'<meta property="og:image" content="{esc(image)}">'
    # All previews have a nonempty image and alt; keep the existing title/description.
    if 'og:image:alt' not in meta.meta:h+=f'<meta property="og:image:alt" content="{esc(meta.meta["og:title"][0])}">'
    if 'twitter:card' not in meta.meta:h+='<meta name="twitter:card" content="summary_large_image">'
    return h+TAG+'</head>'+body

def apply_share(root,menu,qr):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI18 expects public')
    for source,dest in COVERS.values():
        src=root/source.lstrip('/');out=root/dest.lstrip('/')
        if not src.is_file() or src.is_symlink() or out.exists():raise ValueError('UI18 cover path')
        with Image.open(src) as im:
            cover=ImageOps.contain(im.convert('RGB'),(1200,630))
            canvas=Image.new('RGB',(1200,630),'#101218');canvas.paste(cover,((1200-cover.width)//2,(630-cover.height)//2));canvas.save(out,quality=88,optimize=True)
    for name,value in [('sc-share-menu.css',CSS),('sc-share-menu.js',menu),('sc-qr.js',qr)]:
        path=root/'assets'/name
        if path.exists() or path.is_symlink():raise ValueError('UI18 asset exists')
        path.write_text(value,encoding='utf-8')
    paths=[*(root/p for p in ROOTS),*sorted((root/'films').glob('*.html')),*sorted((root/'episodes').glob('*.html'))]
    count=redirects=0
    for p in paths:
        if p.is_symlink() or not p.resolve().is_relative_to(root) or not p.is_file():raise ValueError('UI18 unsafe page')
        rel=p.relative_to(root).as_posix()
        old=p.read_text(encoding='utf-8')
        if parse_head(old.split('</head>',1)[0]).redirect:
            redirects+=1;continue
        new=enhance(root,rel,old)
        if old.split('</head>',1)[1]!=new.split('</head>',1)[1]:raise ValueError('UI18 body changed')
        p.write_text(new,encoding='utf-8');count+=1
    print('UI18:',count,'canonical share pages;',redirects,'redirects unchanged; local QR and collection covers',flush=True)
