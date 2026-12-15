"""Read exact addition times from existing published per-tab XLSX exports.
Only the work shelf uses these values. No writes or new credentials.
"""
import io
import re
import urllib.request
from datetime import date,datetime
from urllib.parse import urlencode

FIELD='_sc_added_timestamp'
MAX_BYTES=8*1024*1024

def parse(value,epoch=None):
    if isinstance(value,datetime):
        if value.tzinfo is not None:raise ValueError('Unexpected timezone in sheet')
        return value
    if isinstance(value,date):return datetime.combine(value,datetime.min.time())
    if isinstance(value,(int,float)) and not isinstance(value,bool):
        from openpyxl.utils.datetime import from_excel
        return parse(from_excel(value,epoch))
    if value is None or not str(value).strip():return None
    raw=str(value).strip()
    for fmt in ('%d.%m.%Y %H:%M:%S.%f','%d.%m.%Y %H:%M:%S','%d.%m.%Y %H:%M','%d.%m.%Y','%d/%m/%Y','%Y-%m-%d','%Y-%m-%d %H:%M:%S.%f','%Y-%m-%d %H:%M:%S'):
        try:return datetime.strptime(raw,fmt)
        except ValueError:pass
    try:
        dt=datetime.fromisoformat(raw)
        if dt.tzinfo is None:return dt
    except ValueError:pass
    raise ValueError('Unrecognized addition date')

def matches_display(value,exact):
    """Compare only components visible in CSV to the full XLSX timestamp."""
    raw=str(value or '').strip()
    if not raw:return exact is None
    if exact is None:return False
    try:
        shown=parse(raw)
    except ValueError:
        # Legacy formats observed in published sheets. Excel supplies the full year.
        m=re.fullmatch(r'(\d{1,2})\.(\d{1,2})',raw)
        if m:return (int(m[1]),int(m[2]))==(exact.day,exact.month)
        m=re.fullmatch(r'(\d{1,2})\s+([а-яё]+)\s+(\d{4})',raw.casefold())
        months=('января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря')
        if m and m[2] in months:
            return (int(m[1]),months.index(m[2])+1,int(m[3]))==(exact.day,exact.month,exact.year)
        return False
    if shown.date()!=exact.date():return False
    if ':' not in raw:return True
    if re.search(r':\d{2}\.\d+
    return str(value or '').strip().casefold()=='опубликовано'

def attach(rows,raw,name):
    from openpyxl import load_workbook
    wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_links=False)
    try:
        if wb.sheetnames!=[name]:raise ValueError('Unexpected XLSX tab scope: '+name)
        values=wb[name].values;headers=list(next(values,()))
        wanted=('ID','Русское название','Дата добавления','Статус')
        if any(headers.count(h)!=1 for h in wanted):raise ValueError('Missing or duplicate XLSX headers: '+name)
        i,t,d,s=[headers.index(h) for h in wanted]
        records={}
        for row in values:
            if len(row)<=max(i,t,d,s) or not published(row[s]):continue
            ident=str(row[i] or '').strip()
            if not ident or ident in records:raise ValueError('Duplicate or missing published XLSX ID: '+name)
            records[ident]=(str(row[t] or '').strip(),parse(row[d],wb.epoch))
        csv_rows={}
        for row in rows:
            if not published(row.get('Статус')):continue
            ident=row.get('ID','')
            if not ident or ident in csv_rows:raise ValueError('Duplicate or missing CSV ID: '+name)
            csv_rows[ident]=row
        if set(records)!=set(csv_rows):raise ValueError('CSV/XLSX published IDs differ: '+name)
        staged={}
        for ident,row in csv_rows.items():
            title,exact=records[ident]
            if title!=row.get('Русское название') or not matches_display(row.get('Дата добавления'),exact):
                raise ValueError('CSV/XLSX identity or date mismatch: '+name+' '+ident)
            if exact:staged[ident]=exact.isoformat(timespec='microseconds')
        for ident,value in staged.items():csv_rows[ident][FIELD]=value
        print('HOME TIMESTAMPS:',name,len(staged),'of',len(csv_rows),'published works; exact source matched',flush=True)
        return rows
    finally:wb.close()

def enrich(rows,base,gid,name):
    url=base+'?'+urlencode({'gid':gid,'single':'true','output':'xlsx'})
    req=urllib.request.Request(url,headers={'User-Agent':'SCREENCAPS catalog builder'})
    with urllib.request.urlopen(req,timeout=60) as response:raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('Published tab XLSX exceeds size limit: '+name)
    return attach(rows,raw,name)
,raw):return shown==exact
    if re.search(r':\d{2}:\d{2}
    return str(value or '').strip().casefold()=='опубликовано'

def attach(rows,raw,name):
    from openpyxl import load_workbook
    wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_links=False)
    try:
        if wb.sheetnames!=[name]:raise ValueError('Unexpected XLSX tab scope: '+name)
        values=wb[name].values;headers=list(next(values,()))
        wanted=('ID','Русское название','Дата добавления','Статус')
        if any(headers.count(h)!=1 for h in wanted):raise ValueError('Missing or duplicate XLSX headers: '+name)
        i,t,d,s=[headers.index(h) for h in wanted]
        records={}
        for row in values:
            if len(row)<=max(i,t,d,s) or not published(row[s]):continue
            ident=str(row[i] or '').strip()
            if not ident or ident in records:raise ValueError('Duplicate or missing published XLSX ID: '+name)
            records[ident]=(str(row[t] or '').strip(),parse(row[d],wb.epoch))
        csv_rows={}
        for row in rows:
            if not published(row.get('Статус')):continue
            ident=row.get('ID','')
            if not ident or ident in csv_rows:raise ValueError('Duplicate or missing CSV ID: '+name)
            csv_rows[ident]=row
        if set(records)!=set(csv_rows):raise ValueError('CSV/XLSX published IDs differ: '+name)
        staged={}
        for ident,row in csv_rows.items():
            title,exact=records[ident]
            displayed=parse(row.get('Дата добавления'))
            if title!=row.get('Русское название') or (exact is None)!=(displayed is None) or exact and exact.date()!=displayed.date():
                raise ValueError('CSV/XLSX identity or date mismatch: '+name+' '+ident)
            # If CSV already includes an explicit clock, verify it as well.
            if exact and ':' in str(row.get('Дата добавления','')) and exact.replace(microsecond=0)!=displayed.replace(microsecond=0):
                raise ValueError('CSV/XLSX clock mismatch: '+name+' '+ident)
            if exact:staged[ident]=exact.isoformat(timespec='microseconds')
        for ident,value in staged.items():csv_rows[ident][FIELD]=value
        print('HOME TIMESTAMPS:',name,len(staged),'of',len(csv_rows),'published works; exact source matched',flush=True)
        return rows
    finally:wb.close()

def enrich(rows,base,gid,name):
    url=base+'?'+urlencode({'gid':gid,'single':'true','output':'xlsx'})
    req=urllib.request.Request(url,headers={'User-Agent':'SCREENCAPS catalog builder'})
    with urllib.request.urlopen(req,timeout=60) as response:raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('Published tab XLSX exceeds size limit: '+name)
    return attach(rows,raw,name)
,raw):return shown==exact.replace(microsecond=0)
    return shown==exact.replace(second=0,microsecond=0)

def published(value):
    return str(value or '').strip().casefold()=='опубликовано'

def attach(rows,raw,name):
    from openpyxl import load_workbook
    wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_links=False)
    try:
        if wb.sheetnames!=[name]:raise ValueError('Unexpected XLSX tab scope: '+name)
        values=wb[name].values;headers=list(next(values,()))
        wanted=('ID','Русское название','Дата добавления','Статус')
        if any(headers.count(h)!=1 for h in wanted):raise ValueError('Missing or duplicate XLSX headers: '+name)
        i,t,d,s=[headers.index(h) for h in wanted]
        records={}
        for row in values:
            if len(row)<=max(i,t,d,s) or not published(row[s]):continue
            ident=str(row[i] or '').strip()
            if not ident or ident in records:raise ValueError('Duplicate or missing published XLSX ID: '+name)
            records[ident]=(str(row[t] or '').strip(),parse(row[d],wb.epoch))
        csv_rows={}
        for row in rows:
            if not published(row.get('Статус')):continue
            ident=row.get('ID','')
            if not ident or ident in csv_rows:raise ValueError('Duplicate or missing CSV ID: '+name)
            csv_rows[ident]=row
        if set(records)!=set(csv_rows):raise ValueError('CSV/XLSX published IDs differ: '+name)
        staged={}
        for ident,row in csv_rows.items():
            title,exact=records[ident]
            displayed=parse(row.get('Дата добавления'))
            if title!=row.get('Русское название') or (exact is None)!=(displayed is None) or exact and exact.date()!=displayed.date():
                raise ValueError('CSV/XLSX identity or date mismatch: '+name+' '+ident)
            # If CSV already includes an explicit clock, verify it as well.
            if exact and ':' in str(row.get('Дата добавления','')) and exact.replace(microsecond=0)!=displayed.replace(microsecond=0):
                raise ValueError('CSV/XLSX clock mismatch: '+name+' '+ident)
            if exact:staged[ident]=exact.isoformat(timespec='microseconds')
        for ident,value in staged.items():csv_rows[ident][FIELD]=value
        print('HOME TIMESTAMPS:',name,len(staged),'of',len(csv_rows),'published works; exact source matched',flush=True)
        return rows
    finally:wb.close()

def enrich(rows,base,gid,name):
    url=base+'?'+urlencode({'gid':gid,'single':'true','output':'xlsx'})
    req=urllib.request.Request(url,headers={'User-Agent':'SCREENCAPS catalog builder'})
    with urllib.request.urlopen(req,timeout=60) as response:raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('Published tab XLSX exceeds size limit: '+name)
    return attach(rows,raw,name)
