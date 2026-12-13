"""Offline test; synthetic inputs never reach published site."""
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, date
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui09_popularity as p

class TestRanking(unittest.TestCase):
    def setUp(self):
        self.rows=[('Фильмы',{'ID':'F1','Русское название':'<Film & test>'}),('Сериалы',{'ID':'S1','Русское название':'Series'}),('Мультсериалы',{'ID':'MS00058','Русское название':'Animation'})]
        self.sheets={'Серии':[{'ID серии':'S1-S01E01','ID произведения':'S1'},{'ID серии':'MS00058-S02E01','ID произведения':'MS00058'}]}
        self.epmap={'S1-S01E01':'/episodes/S1-S01E01.html','MS00058-S02E01':'/episodes/MS00058-S02E01.html'}
        self.works,self.eps=p.mappings(self.rows,self.sheets,self.epmap,{'S1-S01E03':('S1','SP1')})
        self.start,self.end=p.period(datetime(2026,12,13,12,tzinfo=ZoneInfo('Europe/Moscow')))
    def test_rank(self):
        base='https://screencaps.github.io'
        report=[(base+'/films/F1.html?utm_source=x',4),(base+'/?film=F1',6),
                (base+'/films/S1.html',3),(base+'/episodes/S1-S01E01.html?scBack=1',4),
                (base+'/?film=S1&episode=S1-S01E01',5),(base+'/episodes/S1-S01E03.html',1),
                (base+'/films/MS00059.html',2),(base+'/episodes/MS00059-S01E01.html',3),
                (base+'/?film=F1&episode=S1-S01E01',999),('https://evil.test/films/F1.html',999),
                (base+'/faq.html',999),(base+'/films/MISSING.html',999)]
        r=p.rank(report,self.works,self.eps)
        self.assertEqual([(i,n) for i,_,n in r['Все']],[('S1',13),('F1',10),('MS00058',5)])
        self.assertEqual(r['Дорамы'],[])
        self.assertEqual((self.start,self.end),(date(2026,11,13),date(2026,12,12)))
        s=p.render(r,{'F1':'https://screencaps.github.io/assets/posters/F1.webp','S1':'javascript:alert(1)'})
        self.assertIn('&lt;Film &amp; test&gt;',s)
        self.assertNotIn('utm_source',s)
        self.assertNotIn('evil.test',s)
        self.assertEqual(s.count('<details>'),6)
        self.assertIn('src="/assets/posters/F1.webp"',s)
        self.assertIn('src="/assets/posters/placeholder.svg"',s)
        self.assertNotIn('javascript:',s)
        self.assertNotIn('Метрик',s)
        self.assertNotIn('просмотров',s)
        self.assertNotIn('13.11.2026',s)
        self.assertIn('loading="lazy"',s)
        self.assertIn('href="/films/F1.html"',s)
    def test_limit(self):
        works={f'F{i:02}':('Фильмы',str(i)) for i in range(25)}
        report=[('https://screencaps.github.io/films/'+i+'.html',1) for i in works]
        result=p.rank(report,works,{})
        self.assertEqual(len(result['Все']),20)
        self.assertEqual(result['Все'][0][0],'F00')
    def test_api_pagination_and_sampling(self):
        def payload(names,sampled=False):
            return {'sampled':sampled,'sample_share':1,'contains_sensitive_data':False,'total_rows':3,'query':{'date1':str(self.start),'date2':str(self.end)},'totals':[6],
                    'data':[{'dimensions':[{'name':name}],'metrics':[n]} for name,n in names]}
        vals=[payload([('a',1),('b',2)]),payload([('c',3)])]
        def opener(req,timeout):
            self.assertTrue(req.full_url.startswith(p.API+'?'))
            self.assertEqual(req.get_method(),'GET')
            self.assertEqual(req.get_header('Authorization'),'OAuth test-only')
            return io.BytesIO(json.dumps(vals.pop(0)).encode())
        with patch.object(p,'LIMIT',2),patch.object(p.urllib.request,'urlopen',side_effect=opener):
            self.assertEqual(p.get_report('test-only',self.start,self.end),[('a',1),('b',2),('c',3)])
        with patch.object(p.urllib.request,'urlopen',return_value=io.BytesIO(json.dumps(payload([('a',1)],True)).encode())):
            with self.assertRaises(ValueError):p.get_report('test-only',self.start,self.end)
    def test_privacy_and_missing_totals(self):
        for restricted,total in ((True,6),(False,7)):
            payload={'sampled':False,'sample_share':1,'contains_sensitive_data':restricted,
                     'total_rows':1,'query':{'date1':str(self.start),'date2':str(self.end)},'totals':[total],
                     'data':[{'dimensions':[{'name':'https://screencaps.github.io/films/F1.html'}],'metrics':[6]}]}
            with patch.object(p.urllib.request,'urlopen',return_value=io.BytesIO(json.dumps(payload).encode())):
                with self.assertRaises(ValueError):p.get_report('test-only',self.start,self.end)
    def test_hide_and_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'public';root.mkdir()
            path=root/'index.html';original='<head></head><nav id="pager" class="pager" aria-label="Страницы каталога"></nav>'
            path.write_text(original,encoding='utf-8')
            other=root/'protected.txt';other.write_bytes(b'unchanged')
            with patch.dict(os.environ,{'SC_METRIKA_READ_TOKEN':''}),patch.object(p,'get_report',side_effect=AssertionError('Network forbidden')):
                p.apply_popularity(root,self.rows,self.sheets,self.epmap,{})
            self.assertEqual(path.read_text(encoding='utf-8'),original)
            with patch.dict(os.environ,{'SC_METRIKA_READ_TOKEN':'test-only'}),patch.object(p,'get_report',side_effect=ValueError('bad report')):
                p.apply_popularity(root,self.rows,self.sheets,self.epmap,{})
            self.assertEqual(path.read_text(encoding='utf-8'),original)
            with patch.dict(os.environ,{'SC_METRIKA_READ_TOKEN':'test-only'}),patch.object(p,'get_report',return_value=[('https://screencaps.github.io/films/F1.html',7)]):
                p.apply_popularity(root,self.rows,self.sheets,self.epmap,{})
            generated=path.read_text(encoding='utf-8')
            self.assertTrue(generated.replace(p.STYLE,'').startswith(original))
            self.assertIn('class="sc-pop-card"',generated)
            self.assertNotIn('7 просмотров',generated)
            self.assertEqual(other.read_bytes(),b'unchanged')

if __name__=='__main__':unittest.main(verbosity=2)
