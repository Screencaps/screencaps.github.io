"""UI19 keyboard navigation, scoped to generated canonical pages."""
import re
from pathlib import Path
from ui05_site import head
from ui07_header import PAGES

TAG='<link rel="stylesheet" href="/assets/sc-quality.css">'
SKIP='<a class="sc-skip" href="#sc-main-content">Перейти к содержимому</a>'
CSS=""".sc-skip{position:fixed;left:12px;top:12px;z-index:10001;padding:12px 16px;max-width:calc(100% - 24px);background:#101B2A;color:#fff;border:2px solid #8EC5FF;border-radius:8px;transform:translateY(-200%);text-decoration:none}
.sc-skip:focus{transform:none}
:where(a,button,input,select,textarea,summary):focus-visible{outline:2px solid #8EC5FF;outline-offset:3px}
html[data-sc-theme="panem"] :where(a,button,input,select,textarea,summary):focus-visible{outline-color:#EFB866}
#sc-main-content:focus{outline:none}
/* Long Russian headings and action labels must reflow inside narrow support panels. */
@media(max-width:600px){
 main.sc-support-layout .panel{min-width:0;max-width:100%}
 main.sc-support-layout .panel :where(h1,h2,h3){overflow-wrap:anywhere;min-width:0;max-width:100%}
 main.sc-support-layout .panel :where(a.btn,button,.actions){box-sizing:border-box;min-width:0;max-width:100%;white-space:normal;overflow-wrap:anywhere}
 main.sc-support-layout .panel :where(a.btn,button){text-align:center;justify-content:center}
}
@media(prefers-reduced-motion:reduce){.sc-skip{transition:none}}
"""
def targets(root):
    return [*sorted(p for p in root.glob('*.html') if p.name in set(PAGES)|{'library.html','statistics.html','orders.html','people.html','offline.html'}),*sorted((root/'films').glob('*.html')),*sorted((root/'episodes').glob('*.html')),*sorted((root/'people').glob('*.html'))]

def enhance(s,rel=''):
    if head(s.split('</head>',1)[0]).redirect:return s
    if TAG in s or 'class="sc-skip"' in s:raise ValueError('UI19 already applied')
    m=re.search(r'<main(?:\s[^>]*)?>',s,re.I)
    if not m:return s
    if len(re.findall(r'<main(?:\s[^>]*)?>',s,re.I))!=1:raise ValueError('UI19 ambiguous main')
    opening=m.group()
    if rel in {'rights.html','report.html','faq.html'}:
        if re.search(r'\bclass=',opening):
            opening=re.sub(r'\bclass="([^"]*)"',lambda m:'class="'+m[1]+' sc-support-layout"',opening,count=1)
        else:opening=opening[:-1]+' class="sc-support-layout">'
    oldid=re.search(r'\bid="([^"]+)"',opening)
    skip=SKIP
    if oldid:skip=SKIP.replace('#sc-main-content','#'+oldid[1])
    else:opening=opening[:-1]+' id="sc-main-content">'
    if not re.search(r'\btabindex=',opening):opening=opening[:-1]+' tabindex="-1">'
    s=s[:m.start()]+opening+s[m.end():]
    s,n=re.subn(r'<body(?:\s[^>]*)?>',lambda m:m.group()+skip,s,count=1,flags=re.I)
    if n!=1 or s.count('</head>')!=1:raise ValueError('UI19 invalid layout')
    return s.replace('</head>',TAG+'</head>',1)

def apply_accessibility(root):
    root=Path(root).resolve()
    if root.name!='public' or not root.is_dir():raise ValueError('UI19 expects public')
    asset=root/'assets/sc-quality.css'
    if asset.exists():raise ValueError('UI19 asset already exists')
    count=0
    for p in targets(root):
        if p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('UI19 unsafe page')
        old=p.read_text(encoding='utf-8');new=enhance(old,p.relative_to(root).as_posix())
        if old!=new:p.write_text(new,encoding='utf-8');count+=1
    asset.write_text(CSS,encoding='utf-8')
    print('UI19 accessibility:',count,'pages with keyboard skip link; redirects unchanged',flush=True)
