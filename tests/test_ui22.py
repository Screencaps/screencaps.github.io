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
    def test_shards(self):
        events=[[ident,str(i),'2026-12-26','work','/films/'+ident+'.html','Test'] for i,ident in enumerate(['F1','S1','MS00058','MS00059','F2'])]
        shards=u.subscription_shards({'schema':1,'events':events})
        self.assertEqual(len(shards),64)
        self.assertEqual(sorted(e for x in shards for e in x['events']),sorted(events))
        self.assertEqual(u.subscription_bucket('MS00058'),u.subscription_bucket('MS00059'))
        for i,s in enumerate(shards):
            self.assertTrue(all(u.subscription_bucket(e[0])==i for e in s['events']))
    def test_selective_loading_and_fallback(self):
        code=r"""
const assert=require('node:assert/strict');
const libPage=false,libId=/^[A-Za-z0-9_-]{1,100}$/,canonical=id=>id==='MS00059'?'MS00058':id;
const byId=new Map(['F1','F2','S1','MS00058'].map(id=>[id,{href:'/films/'+id+'.html'}]));
const episodes={};let requests=[],fail=false;
const event=id=>[id,id==='F1'?'a'.repeat(24):'b'.repeat(24),'2026-12-26','work','/films/'+id+'.html','Test'];
const all=[event('F1'),event('F2')];
const fetch=async path=>{requests.push(path);return {ok:!fail||path.endsWith('feed.json'),status:404,json:async()=>({schema:1,events:path.endsWith('feed.json')?all:all.filter(e=>path.endsWith('/'+subBucket(e[0])+'.json'))})}};
"""+JS[JS.index('const subKey='):JS.index('function subValidate(')]+JS[JS.index('function subParseIndex('):JS.index('function subEvents(')]+r"""
let current=[];function subRead(){return current}
(async()=>{
 assert.equal(subBucket('MS00059'),subBucket('MS00058'));
 assert.equal(subBucket('F1'),40);
 assert.equal(subReady([]),true);
 await subLoad(['F1']);
 assert.equal(requests.length,1);assert.ok(requests[0].includes('shards/'));
 assert.equal(subIndex.get('F1')[0].key,'a'.repeat(24));
 assert.ok(subReady([{id:'F1'}]));assert.ok(!subReady([{id:'F2'}]));
 current=[{id:'F1'}];await subLoad(['F2']);
 assert.equal(requests.length,2);assert.ok(subReady([{id:'F1'},{id:'F2'}]));
 await subLoad(['F1']);assert.equal(requests.length,2);
 subIndex=new Map();subLoaded.clear();subFull=false;fail=true;requests=[];
 await subLoad();assert.equal(requests.length,2);assert.ok(requests[1].endsWith('feed.json'));
 assert.ok(subFull&&subReady([{id:'F1'},{id:'F2'}]));
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        subprocess.run(['node','-e',code],check=True)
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
