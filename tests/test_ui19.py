"""UI19 regression: accessibility and audit reject deliberately broken fixtures."""
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui19_accessibility as a
import ui19_audit as q

def page(rel,body='',private=False):
    url=q.SITE+('/' if rel=='index.html' else '/'+rel)
    return '<html lang="ru"><head><title>Страница</title><link rel="canonical" href="'+url+'"><meta name="description" content="Описание"><meta property="og:url" content="'+url+'"><meta property="og:title" content="Название"><meta property="og:description" content="Описание"><meta property="og:image" content="'+q.SITE+'/assets/cover.png"><meta property="og:image:alt" content="Обложка">'+('<meta name="robots" content="noindex,follow">' if private else '')+'</head><body><main>'+body+'</main></body></html>'
class TestUI19(unittest.TestCase):
    def test_skip(self):
        old=page('index.html','<a href="#x" id="x">Ссылка</a>')
        new=a.enhance(old)
        self.assertIn(a.TAG,new);self.assertIn(a.SKIP,new)
        self.assertIn('<main id="sc-main-content" tabindex="-1">',new)
        self.assertIn('<a href="#x" id="x">Ссылка</a>',new)
        self.assertEqual(a.enhance('<head><meta http-equiv="refresh" content="0;url=/"></head><body></body>'),'<head><meta http-equiv="refresh" content="0;url=/"></head><body></body>')
    def test_audit_and_failures(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public';(root/'assets').mkdir(parents=True);(root/'films').mkdir();(root/'episodes').mkdir()
            (root/'assets/cover.png').write_bytes(b'fixture')
            for rel in ('index.html','films/F1.html','episodes/E1.html',*sorted(q.PRIVATE)):
                (root/rel).write_text(page(rel,'<a href="/films/F1.html#x">Карточка</a><p id="x">Якорь</p>',rel in q.PRIVATE),encoding='utf-8')
            (root/'episodes/alias.html').write_text('<html><head><meta http-equiv="refresh" content="0; url=/episodes/E1.html"></head><body></body></html>',encoding='utf-8')
            (root/'sitemap.xml').write_text('<urlset><url><loc>'+q.SITE+'/</loc></url><url><loc>'+q.SITE+'/films/F1.html</loc></url></urlset>',encoding='utf-8')
            a.apply_accessibility(root)
            result=q.audit(root);self.assertEqual(result['errors'],0,result)
            self.assertEqual(result['counts']['redirect_pages'],1)
            p=root/'films/F1.html'
            p.write_text(p.read_text(encoding='utf-8').replace('</main>','<a href="/missing.html">bad</a><a href="#not-found">bad</a><a href="javascript:alert(1)">bad</a></main>'),encoding='utf-8')
            result=q.audit(root)
            for code in ('missing_internal_target','missing_anchor','unsafe_url'):self.assertGreater(result['issues']['error:'+code],0)
            (root/'episodes/alias.html').write_text('<html><head><meta http-equiv="refresh" content="0;url=/episodes/alias.html"></head><body></body></html>',encoding='utf-8')
            self.assertGreater(q.audit(root)['issues']['error:redirect_cycle'],0)
if __name__=='__main__':unittest.main()
