import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui29_seo as u
def page(rel,body):
    return '<html lang="ru"><head><title>Пример — SCREENCAPS</title><link rel="canonical" href="'+u.absolute(rel)+'"><meta property="og:url" content="'+u.absolute(rel)+'"><meta name="description" content="Описание"><meta name="robots" content="noindex,follow"></head><body><main>'+body+'</main></body></html>'
class Test(unittest.TestCase):
    def test_eligibility(self):
        rel='collection-test.html'
        with self.assertRaises(ValueError):u.enable_index(page(rel,''),rel)
        self.assertIn('content="index,follow"',u.enable_index(page(rel,'<a class="sc-theme-card" href="/films/F1.html">A</a>'),rel))
        self.assertFalse(u.eligible('people/person.html','<a class="sc-person-card">A</a>'))
        self.assertFalse(u.eligible('orders.html','<a>Order</a>'))
    def test_breadcrumbs(self):
        crumbs=[('Каталог',u.SITE+'/'),('Фильм </script> & "x"',u.SITE+'/films/F1.html')]
        nav,ld=u.breadcrumbs(crumbs)
        self.assertIn('aria-current="page"',nav)
        self.assertNotIn('</script> &',ld)
        obj=json.loads(ld.split('>',1)[1].rsplit('<',1)[0])
        self.assertEqual(obj['itemListElement'][1]['name'],crumbs[1][0])
        self.assertEqual(obj['itemListElement'][1]['position'],2)
    def test_invalid(self):
        for url in ('http://screencaps.github.io/','https://other.example/','https://screencaps.github.io/?foo','https://screencaps.github.io/../x.html'):
            with self.assertRaises(ValueError):u.relpath(url)
if __name__=='__main__':unittest.main()
