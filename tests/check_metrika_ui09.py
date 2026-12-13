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
        allowed=["Sampled report","Incomplete report","Report changed during pagination","Unexpected period","Unexpected report structure","Totals changed","Truncated report","Unexpected row","Invalid or duplicate row","Excess rows","Report totals mismatch"]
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
    return 0

if __name__=='__main__':sys.exit(main())
