import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui27_preferences as u
class PreferencesTest(unittest.TestCase):
    def test_exact(self):
        old='<html><head></head><body>'+u.ANCHOR+'</body></html>'
        new=u.transform(old)
        self.assertEqual(new.replace(u.LINK,'').replace(u.PANEL,''),old)
        self.assertRaises(ValueError,u.transform,new)
        self.assertRaises(ValueError,u.transform,'<head></head>')
    def test_output(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public';root.mkdir();(root/'index.html').write_text('<head></head>'+u.ANCHOR)
            (root/'keep.txt').write_text('unchanged')
            u.apply_preferences(root,'/*test*/')
            self.assertEqual((root/'keep.txt').read_text(),'unchanged')
            self.assertTrue((root/'assets/sc-preferences.css').is_file())
            self.assertTrue((root/'assets/sc-preferences.js').is_file())
            self.assertRaises(ValueError,u.apply_preferences,root,'/*test*/')
if __name__=='__main__':unittest.main()
