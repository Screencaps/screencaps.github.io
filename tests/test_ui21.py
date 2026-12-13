"""UI21: preserve the exact UI14 history and validate date arithmetic."""
import subprocess,sys,unittest,tempfile
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui21_calendar as u
import ui14_updates as feed
ROOT=Path(__file__).resolve().parents[1]
JS=(ROOT/'ui21_calendar.js').read_text(encoding='utf-8')
class TestUI21(unittest.TestCase):
    def test_generated_scope(self):
        item=dict(date='29.02.2024',kind='work',category='Фильмы',href='/films/F1.html',label='Фильм')
        days={'29.02.2024':{('work',0):dict(kind='work',category='Фильмы',ident='F1',season=None,title='Фильм',entries=[(item,'Открыть произведение')])}}
        old='<html><head></head><body><main>'+feed.OLD_COUNT+feed.render(days,{})+'<nav id="sc-update-pages"></nav></main>'+feed.SCRIPT+'</body></html>'
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public';(root/'assets').mkdir(parents=True)
            (root/'updates.html').write_text(old,encoding='utf-8')
            (root/'index.html').write_text('untouched',encoding='utf-8')
            (root/'assets/sc-updates.js').write_text(feed.JS,encoding='utf-8')
            u.apply_calendar(root,JS)
            new=(root/'updates.html').read_text(encoding='utf-8')
            self.assertEqual(new.replace(u.LINK,'').replace(u.PANEL,''),old)
            self.assertEqual(feed.new_signatures(new),Counter({feed.signature(item):1}))
            self.assertIn('aria-labelledby="sc-cal-title" hidden',new)
            self.assertEqual((root/'index.html').read_text(encoding='utf-8'),'untouched')
            self.assertTrue((root/'assets/sc-calendar.css').is_file())
            subprocess.run(['node','--check',str(root/'assets/sc-updates.js')],check=True)
            self.assertRaises(ValueError,u.apply_calendar,root,JS)
            self.assertRaises(ValueError,u.enhance_page,old.replace('29.02.2024','29.02.2023'))
    def test_dates(self):
        code=JS[JS.index('const calISO='):JS.index('const calRowDate=')]+r"""
const assert=require('node:assert/strict');
assert.equal(calParse('29.02.2024'),'2024-02-29');
assert.throws(()=>calParse('29.02.2023'));
assert.throws(()=>calParse('31.04.2026'));
assert.throws(()=>calParse('2026-12-13'));
assert.deepEqual(calRange('2026-01-01','week'),['2025-12-29','2026-01-04']);
assert.deepEqual(calRange('2026-12-13','week'),['2026-12-07','2026-12-13']);
assert.deepEqual(calRange('2024-02-29','month'),['2024-02-01','2024-02-29']);
assert.deepEqual(calRange('2026-02-01','month'),['2026-02-01','2026-02-28']);
assert.deepEqual(calRange('2026-12-13','day'),['2026-12-13','2026-12-13']);
assert.equal(calRange('2026-12-13','all'),null);
assert.equal(calMonthShift('2024-01-31',1),'2024-02-29');
assert.equal(calMonthShift('2026-01-31',-1),'2025-12-31');
"""
        subprocess.run(['node','-e',code],check=True)
if __name__=='__main__':unittest.main()
