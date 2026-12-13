"""UI22 stable history keys and backward-compatible library extension."""
import json,subprocess,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui22_subscriptions as u
ROOT=Path(__file__).resolve().parents[1]
JS=(ROOT/'ui22_subscriptions.js').read_text(encoding='utf-8')
class TestUI22(unittest.TestCase):
    def test_index(self):
        rows=[('Фильмы',{'ID':'F1','Русское название':'Фильм'}),('Сериалы',{'ID':'S1','Русское название':'Сериал'})]
        eps=[{'ID серии':'S1-S01E01','ID произведения':'S1','Сезон':'1'}]
        pages={'S1-S01E01':'/episodes/S1-S01E01.html'}
        a=dict(date='13.12.2026',kind='work',category='Фильмы',href='/films/F1.html',label='Фильм')
        b=dict(date='12.12.2026',kind='episode',category='Сериалы',href=pages['S1-S01E01'],label='Сериал — сезон 1, серия 1')
        x=u.event_index(rows,eps,pages,[a,b,a])
        self.assertEqual(len(x['events']),2)
        self.assertEqual(x['events'][0][0],'F1')
        self.assertEqual(x['events'][1][0],'S1')
        self.assertEqual(x['events'][0][1],u.event_index(rows,eps,pages,[{**a,'label':'Новое название'}])['events'][0][1])
        self.assertNotEqual(x['events'][0][1],u.event_index(rows,eps,pages,[{**a,'date':'14.12.2026'}])['events'][0][1])
        self.assertEqual(x,u.event_index(rows,eps,pages,[b,a]))
    def test_script_and_transfer(self):
        old='(function(){\n'+(ROOT/'ui17_library.js').read_text(encoding='utf-8')+'\n})();\n'
        new=u.enhance_script(old,JS)
        self.assertIn('subscriptions:subRead()',new)
        self.assertIn('p.subscriptions===undefined?null',new)
        self.assertIn('updates.push([subKey,JSON.stringify(mergedSubs)])',new)
        subprocess.run(['node','--check','-'],input=new,text=True,check=True)
        self.assertRaises(ValueError,u.enhance_script,new,JS)
    def test_validation(self):
        code=r"""
const assert=require('node:assert/strict');
const libLimit=10000,maxFile=2000000,libId=/^[A-Za-z0-9_-]{1,100}$/;
const libPage=false,canonical=id=>id==='MS00059'?'MS00058':id;
"""+JS[:JS.index('function subRead()')]+r"""
const a='a'.repeat(24),b='b'.repeat(24);
assert.deepEqual(subMerge([{id:'MS00059',at:100,seen:[a]}],[{id:'MS00058',at:200,seen:[b,a]}]),[{id:'MS00058',at:100,seen:[a,b]}]);
assert.deepEqual(subValidate([]),[]);
assert.throws(()=>subValidate([{id:'bad/id',at:1,seen:[]}]));
assert.throws(()=>subValidate([{id:'F1',at:1,seen:['bad']}]));
assert.throws(()=>subValidate([{id:'F1',at:-1,seen:[]}]));
"""
        subprocess.run(['node','-e',code],check=True)
if __name__=='__main__':unittest.main()
