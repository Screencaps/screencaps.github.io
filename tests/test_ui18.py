import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from PIL import Image
import qrcode
from qrcode.util import QRData,MODE_8BIT_BYTE
from qrcode.constants import ERROR_CORRECT_L
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui18_share as u

ROOT=Path(__file__).resolve().parents[1]
def page(rel,image='/assets/posters/placeholder.svg'):
    url=u.SITE+('/' if rel=='index.html' else '/'+rel)
    return '<html><head><title>Карточка</title><link rel="canonical" href="'+url+'"><meta name="description" content="Описание"><meta property="og:title" content="Карточка"><meta property="og:description" content="Описание"><meta property="og:url" content="'+url+'"><meta property="og:image" content="'+image+'"></head><body>Содержание</body></html>'
class TestUI18(unittest.TestCase):
    def test_scope_and_covers(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public';(root/'assets/posters').mkdir(parents=True);(root/'assets/hunger-games').mkdir();(root/'films').mkdir();(root/'episodes').mkdir()
            for f in ('assets/sc-share.png','assets/sc-christmas-banner.webp','assets/hunger-games/banner.png','assets/posters/F1.jpg'):
                Image.new('RGB',(90,60),'red').save(root/f)
            paths=[*u.ROOTS,'films/F1.html','episodes/S1-E1.html']
            for rel in paths:(root/rel).write_text(page(rel,'/assets/posters/F1.jpg' if rel=='films/F1.html' else '/assets/posters/placeholder.svg'),encoding='utf-8')
            redirect='<html><head><meta http-equiv="refresh" content="0;url=/films/F1.html"></head><body>redirect</body></html>'
            (root/'films/old.html').write_text(redirect,encoding='utf-8')
            (root/'library.html').write_text('private',encoding='utf-8')
            (root/'sitemap.xml').write_text('unchanged',encoding='utf-8')
            u.apply_share(root,'menu','qr')
            for rel in paths:
                s=(root/rel).read_text(encoding='utf-8')
                self.assertIn(u.TAG,s);self.assertEqual(s.split('</head>')[1],'</body>'.join(['<body>Содержание','</html>']))
                meta=u.parse_head(s.split('</head>')[0])
                self.assertEqual(meta.meta['og:title'],['Карточка']);self.assertEqual(meta.meta['og:description'],['Описание'])
                self.assertEqual(len(meta.meta['og:image']),1)
                self.assertTrue(u.local_image(root,meta.meta['og:image'][0]))
            self.assertIn('/assets/posters/F1.jpg',(root/'films/F1.html').read_text())
            self.assertIn('/assets/sc-share-christmas.jpg',(root/'christmas.html').read_text())
            self.assertEqual((root/'films/old.html').read_text(),redirect)
            self.assertEqual((root/'library.html').read_text(),'private')
            self.assertEqual((root/'sitemap.xml').read_text(),'unchanged')
            for _,dest in u.COVERS.values():
                with Image.open(root/dest.lstrip('/')) as im:self.assertEqual(im.size,(1200,630))
    def test_qr_reference(self):
        values=[u.SITE+'/',u.SITE+'/episodes/S00001-S01E01.html',u.SITE+'/films/'+'A'*120+'.html','a'*78,'a'*79,'a'*271']
        script='require('+json.dumps(str(ROOT/'ui18_qr.js'))+');console.log(JSON.stringify('+json.dumps(values)+'.map(scQrMatrix)))'
        matrices=json.loads(subprocess.check_output(['node','-e',script]))
        for s,m in zip(values,matrices):
            q=qrcode.QRCode(version=(len(m)-17)//4,error_correction=ERROR_CORRECT_L,box_size=1,border=0,mask_pattern=0)
            q.add_data(QRData(s,mode=MODE_8BIT_BYTE),optimize=0);q.make(fit=False)
            self.assertEqual(m,q.get_matrix())
if __name__=='__main__':unittest.main()
