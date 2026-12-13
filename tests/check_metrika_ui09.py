"""Read-only authenticated smoke test; print only aggregate counts or HTTP status."""
import os
import sys
import urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ui09_popularity as p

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
