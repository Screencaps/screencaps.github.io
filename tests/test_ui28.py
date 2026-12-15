import sys,tempfile,json,unittest
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui28_pwa as u
class Test(unittest.TestCase):
    def test_build(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/'public';root.mkdir()
            home='<html><head></head><body><div id="cards"></div></body></html>'
            (root/'index.html').write_text(home)
            u.apply_pwa(root,'// js','// __VERSION__')
            self.assertEqual((root/'index.html').read_text().replace(u.PANEL,'').replace(u.LINK,''),home)
            m=json.loads((root/'manifest.webmanifest').read_text());self.assertEqual(m['start_url'],'/')
            for i in m['icons']:
                with Image.open(root/i['src'].lstrip('/')) as im:self.assertEqual(im.size,tuple(map(int,i['sizes'].split('x'))))
            self.assertIn('noindex,follow',(root/'offline.html').read_text())
            self.assertNotIn('__VERSION__',(root/'sw.js').read_text())
            with self.assertRaises(ValueError):u.apply_pwa(root,'// js','// __VERSION__')
if __name__=='__main__':unittest.main()
