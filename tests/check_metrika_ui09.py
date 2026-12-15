"""Read-only authenticated smoke test; print only aggregate counts or HTTP status."""
import os
import sys
import urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui09_popularity as p

def probes(token,start,end):
    import json
    import urllib.request
    from urllib.parse import urlencode,urlsplit
    from collections import Counter
    # Compare supported reporting dimensions; never output any actual address.
    for name,dim,filters in (
        ('full_path','ym:pv:URLPathFull',"ym:pv:URLDomain=='screencaps.github.io' AND ym:s:isRobot=='No'"),
        ('path','ym:pv:URLPath',"ym:pv:URLDomain=='screencaps.github.io' AND ym:s:isRobot=='No'"),
        ('url_without_robot_filter','ym:pv:URL',"ym:pv:URLDomain=='screencaps.github.io'"),
    ):
        params={'ids':p.COUNTER,'metrics':'ym:pv:pageviews','dimensions':dim,'date1':str(start),'date2':str(end),
                'timezone':'+03:00','accuracy':'full','include_undefined':'true','filters':filters,
                'limit':10000,'offset':1,'sort':'-ym:pv:pageviews,'+dim}
        try:
            req=urllib.request.Request(p.API+'?'+urlencode(params),headers={'Authorization':'OAuth '+token,'Accept':'application/json'})
            with urllib.request.urlopen(req,timeout=20) as r:payload=json.load(r)
            counts=Counter()
            for row in payload.get('data',[]):
                value=row['metrics'][0]
                u=row['dimensions'][0].get('name') or ''
                path=urlsplit(u).path
                if path.startswith('/films/'):kind='films'
                elif path.startswith('/episodes/'):kind='episodes'
                elif path in ('/','/index.html',''):kind='home_or_undefined'
                else:kind='other'
                counts[kind]+=value
            print('METRIKA PROBE',name,json.dumps({'rows':len(payload.get('data',[])),'total_rows':payload.get('total_rows'),'sampled':payload.get('sampled'),'sample_share':payload.get('sample_share'),'totals':payload.get('totals'),'row_sum':sum(counts.values()),'aggregate_path_groups':dict(counts),'contains_sensitive_data':payload.get('contains_sensitive_data') is True}),flush=True)
        except urllib.error.HTTPError as e:print('METRIKA PROBE',name,'HTTP',e.code,flush=True)
        except Exception as e:print('METRIKA PROBE',name,type(e).__name__,flush=True)

def main():
    token=os.environ.get('SC_METRIKA_READ_TOKEN','').strip()
    if not token:
        print('METRIKA CHECK: secret missing or unavailable',flush=True)
        return 1
    os.environ['SC_METRIKA_DIAGNOSTICS']='1'
    start,end=p.period()
    try:
        report=p.get_report(token,start,end)
    except urllib.error.HTTPError as e:
        print('METRIKA CHECK: HTTP',e.code,flush=True)
        return 1
    except ValueError as e:
        allowed=["Privacy restricted report","Sampled report","Incomplete report","Report changed during pagination","Unexpected period","Unexpected report structure","Totals changed","Truncated report","Unexpected row","Invalid or duplicate row","Excess rows","Report totals mismatch"]
        reason=str(e) if str(e) in allowed else 'Unknown validation error'
        print('METRIKA CHECK: authenticated response validation failed:',reason,flush=True)
        probes(token,start,end)
        return 1
    except Exception as e:
        print('METRIKA CHECK: connection or response failed:',type(e).__name__,flush=True)
        return 1
    print('METRIKA CHECK: authenticated full report PASS',flush=True)
    print('Period:',start.isoformat(),end.isoformat(),'Moscow UTC+03:00',flush=True)
    print('Distinct reported URLs:',len(report),'total recorded pageviews:',sum(n for _,n in report),flush=True)
    print('No raw URLs or credentials printed. No publication.',flush=True)
    os.environ.pop('SC_METRIKA_READ_TOKEN',None)
    return validate_rank(report,start,end)

def validate_rank(report,start,end):
    import json
    from unittest.mock import patch
    from urllib.parse import parse_qs,urlsplit
    import urllib.request
    import generate_catalog as gen
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import check_published_ui05 as audit
    original=p.apply_popularity
    real_open=urllib.request.urlopen
    allowed={str(x) for x in gen.SHEETS.values()}|{str(gen.COMBINED_GID),str(gen.SPECIAL_GID)}
    allowed_xlsx={str(gen.SHEETS[name]) for name in list(gen.SHEETS)[:5]}
    def read_only(req,*a,**kw):
        url=req.full_url if hasattr(req,'full_url') else str(req)
        q=parse_qs(urlsplit(url).query)
        method=req.get_method() if hasattr(req,'get_method') else 'GET'
        csv_ok=q.get('output')==['csv'] and q.get('gid',[''])[0] in allowed
        xlsx_ok=(set(q)=={'gid','single','output'} and q.get('output')==['xlsx']
                 and q.get('single')==['true'] and len(q.get('gid',[]))==1
                 and q['gid'][0] in allowed_xlsx)
        if method!='GET' or url.split('?',1)[0]!=gen.BASE or not (csv_ok or xlsx_ok):
            raise AssertionError('Network outside published read-only export allowlist')
        return real_open(req,*a,**kw)
    checked=[]
    def verify(root,rows,sheets,episode_pages,transferred,poster_for=None):
        before=(root/'index.html').read_bytes()
        protection=audit.snapshot(root)
        sitemap=(root/'sitemap.xml').read_bytes()
        assets={q.name:q.read_bytes() for q in (root/'assets').glob('catalog-index-*.json')}
        works,eps=p.mappings(rows,sheets,episode_pages,transferred)
        ranks=p.rank(report,works,eps)
        counts={}
        for url,n in report:
            ident=p.match(url,works,eps)
            if ident and n:counts[ident]=counts.get(ident,0)+n
        assert counts and ranks['Все'],'No eligible ranked works'
        for category,items in ranks.items():
            expected=sorted((i for i in counts if category=='Все' or works[i][0]==category),key=lambda i:(-counts[i],i))[:20]
            assert [i for i,_,_ in items]==expected
            for ident,title,n in items:
                assert n==counts[ident] and title==works[ident][1]
                assert (root/'films'/f'{ident}.html').is_file()
        with patch.dict(os.environ,{'SC_METRIKA_READ_TOKEN':'local-verified-report'}),patch.object(p,'get_report',return_value=report),patch.object(p,'period',return_value=(start,end)):
            original(root,rows,sheets,episode_pages,transferred,poster_for)
        after=(root/'index.html').read_bytes()
        posters=p.poster_sources(rows,poster_for)
        block=p.render(ranks,posters).encode()
        assert block and after.count(block)==1 and after.count(p.STYLE.encode())==1 and after.replace(block,b'',1).replace(p.STYLE.encode(),b'',1)==before
        assert 'Метрик'.encode() not in block and 'просмотров'.encode() not in block
        assert block.count(b'loading="lazy"')==sum(len(v) for v in ranks.values())
        assert audit.snapshot(root)==protection
        assert (root/'sitemap.xml').read_bytes()==sitemap
        assert {q.name:q.read_bytes() for q in (root/'assets').glob('catalog-index-*.json')}==assets
        assert len(block)+len(p.STYLE.encode())<=60000
        assert b'<script' not in block and b'iframe' not in block
        print('UI09 REAL RANK VERIFIED: eligible works',len(counts),'eligible views',sum(counts.values()),'excluded views',sum(n for _,n in report)-sum(counts.values()),flush=True)
        print('UI09 CATEGORY COUNTS:',json.dumps({c:len(items) for c,items in ranks.items()},ensure_ascii=False),flush=True)
        print('UI09 HTML added bytes:',len(block),'UI08 snapshot, VK links, redirects and sitemap unchanged',flush=True)
        summary={}
        for category in p.CATEGORIES:
            ids=[i for i in counts if works[i][0]==category]
            summary[category]={'works':len(ids),'views':sum(counts[i] for i in ids),'ranked':len(ranks[category]),'ranked_views':sum(n for _,_,n in ranks[category])}
        assert sum(v['works'] for v in summary.values())==len(counts)
        assert sum(v['views'] for v in summary.values())==sum(counts.values())
        print('UI09 CATEGORY TOTALS:',json.dumps(summary,ensure_ascii=False),flush=True)
        from test_ui09_browser import compare
        compare(root,before,ranks,posters)
        checked.append(True)
    try:
        with patch('urllib.request.urlopen',side_effect=read_only),patch.object(gen,'prepare_posters',return_value={}),patch.object(p,'apply_popularity',side_effect=verify):
            sheets={name:gen.read_sheet(name) for name in gen.SHEETS}
            sheets['Объединённые серии']=gen.read_combined_sheet()
            sheets['Специальные выпуски']=gen.read_special_sheet()
            gen.build(sheets,(Path(__file__).resolve().parents[1]/'index.html').read_text(encoding='utf-8'))
        assert checked==[True]
    except Exception as e:
        print('UI09 REAL RANK FAILED:',type(e).__name__,flush=True)
        import traceback
        # Only filenames and line numbers, never exception contents or report data.
        for frame in traceback.extract_tb(e.__traceback__):
            print('UI09 failure location:',Path(frame.filename).name,frame.lineno,frame.name,flush=True)
        return 1
    print('UI09 REAL RANK PASS — generated locally, no upload or deployment',flush=True)
    return 0

if __name__=='__main__':sys.exit(main())
