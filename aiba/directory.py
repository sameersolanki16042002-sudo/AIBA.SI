"""Bounded exchange directory retrieval; cached data never masquerades as live."""
import csv, io, json, re, time, os
from urllib.request import Request, urlopen
from pathlib import Path
from threading import Lock
LOCK=Lock()
NSE='https://archives.nseindia.com/content/equities/EQUITY_L.csv'
BSE='https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w?Group=&Scripcode=&industry=&segment=Equity&status=Active'
def download(url):
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0','Referer':'https://www.bseindia.com/'}),timeout=8) as r:
        data=r.read(8_000_001)
    if len(data)>8_000_000: raise ValueError('Directory too large')
    return data.decode('utf-8-sig')
def parse_nse(body):
    result=[]
    for raw in csv.DictReader(io.StringIO(body)):
        row={k.strip().upper():str(v or '').strip() for k,v in raw.items() if k}
        sym=row.get('SYMBOL',''); name=row.get('NAME OF COMPANY','')
        if re.fullmatch(r'[A-Z0-9&_-]{1,24}',sym) and name and row.get('SERIES') in ('EQ','BE','SM','ST'):
            result.append({'symbol':sym+'.NS','name':name,'isin':row.get('ISIN NUMBER','')})
    return result
def parse_bse(body):
    result=[]
    for row in json.loads(body):
        sym=str(row.get('SCRIP_CD',row.get('Scripcode',''))); name=row.get('Scrip_Name',row.get('ScripName',''))
        if re.fullmatch(r'\d{6}',sym) and name: result.append({'symbol':sym+'.BO','name':str(name),'isin':str(row.get('ISIN_NUMBER',''))})
    return result
def load(data,refresh=False):
    path=Path(data)/'exchange_directory.json'
    with LOCK:
        try: saved=json.loads(path.read_text())
        except (OSError,ValueError): saved={}
        if not refresh and time.time()-saved.get('checked',0)<86400: return saved
        from concurrent.futures import ThreadPoolExecutor
        def fetch(pair):
            key,url,parser=pair
            try:
                try: rows=parser(download(url))
                except Exception:
                    if key!='nse' or os.environ.get('AIBA_PERSONAL_ARCHIVE','0')!='1': raise
                    from .archive import BASE
                    rows=parse_nse(download(BASE+'stock_list_nse.csv'))
                if len(rows)<100: raise ValueError('Incomplete directory')
                return key,{'rows':rows,'status':'retrieved','fetched':time.time()}
            except Exception:
                return key,{**saved.get(key,{'rows':[]}), 'status':'cached' if saved.get(key,{}).get('rows') else 'unavailable'}
        with ThreadPoolExecutor(max_workers=2) as pool: result=dict(pool.map(fetch,[('nse',NSE,parse_nse),('bse',BSE,parse_bse)]))
        result['checked']=time.time(); tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(result)); tmp.replace(path); return result
def normalize(s):
    return re.sub(r'[^a-z0-9]','',re.sub(r'\b(limited|ltd)\b','',s.lower()))
def lookup(query, directory):
    q=normalize(query); rows=[r for k in ('nse','bse') for r in directory.get(k,{}).get('rows',[])]
    exact=[r for r in rows if q in (normalize(r['name']),normalize(r['symbol'].split('.')[0]))]
    if not exact: return None
    if len(exact)==1: return exact[0]
    isins={r.get('isin') for r in exact}
    if len(isins)==1 and '' not in isins and None not in isins: return next((r for r in exact if r['symbol'].endswith('.NS')),exact[0])
    raise ValueError('Multiple listings match; enter the exact NSE or BSE ticker: '+', '.join(r['symbol'] for r in exact[:8]))
