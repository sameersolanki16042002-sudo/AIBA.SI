"""Company research: reported periods with missingness, no predictions or invented values."""
import io, json, math, re, time
from datetime import datetime, timezone
import pandas as pd
from . import sources

FIELDS={
 'income': {'Revenue':'TotalRevenue','Operating profit':'OperatingIncome','Net income':'NetIncome','Diluted EPS':'DilutedEPS','Interest expense':'InterestExpense'},
 'balance': {'Total assets':'TotalAssets','Total liabilities':'TotalLiabilitiesNetMinorityInterest','Equity':'StockholdersEquity','Total debt':'TotalDebt','Cash and equivalents':'CashAndCashEquivalents','Current assets':'CurrentAssets','Current liabilities':'CurrentLiabilities'},
 'cashflow': {'Operating cash flow':'OperatingCashFlow','Investing cash flow':'InvestingCashFlow','Financing cash flow':'FinancingCashFlow','Capital expenditure':'CapitalExpenditure','Free cash flow':'FreeCashFlow'},
 'quarterly': {'Revenue':'TotalRevenue','Operating profit':'OperatingIncome','Net income':'NetIncome','Diluted EPS':'DilutedEPS'}
}
INFO_KEYS=['longName','sector','industry','longBusinessSummary','website','financialCurrency','currency','marketCap','trailingPE','priceToBook','dividendYield','heldPercentInsiders','heldPercentInstitutions']
def number(v):
    try:
        x=float(v)
        return x if math.isfinite(x) else None
    except (TypeError,ValueError,OverflowError): return None

def block(frame,kind):
    result=[]
    if frame is None or frame.empty: return result
    for col in frame.columns:
        date=pd.to_datetime(col,errors='coerce')
        if pd.isna(date) or not (pd.Timestamp('1900-01-01')<=date.tz_localize(None)<=pd.Timestamp.now().normalize()): continue
        row={'period':str(date.date())}
        for label,key in FIELDS[kind].items():
            row[key]=number(frame.at[key,col]) if key in frame.index else None
        if any(v is not None for k,v in row.items() if k!='period'): result.append(row)
    return sorted(result,key=lambda r:r['period'],reverse=True)[:(40 if kind=='quarterly' else 10)]

def fetch(symbol):
    import yfinance as yf
    t=yf.Ticker(symbol); result={'info':{},'sections':{},'errors':{}}
    try:
        raw=t.get_info()
        leaders=[[str(x.get("name",""))[:100],str(x.get("title",""))[:150]] for x in (raw.get("companyOfficers") or [])[:12]]
        result['info']={k:(str(raw[k])[:3500] if isinstance(raw[k],str) else number(raw[k])) for k in INFO_KEYS if k in raw}
        result["info"]["leaders"]=leaders
    except Exception: result['errors']['profile']='Provider unavailable'
    for kind,method,freq in [('income','get_income_stmt','yearly'),('balance','get_balance_sheet','yearly'),('cashflow','get_cashflow','yearly'),('quarterly','get_income_stmt','quarterly')]:
        try:
            rows=block(getattr(t,method)(freq=freq),kind)
            result['sections'][kind]=rows
            if not rows: result['errors'][kind]='No usable reported periods'
        except Exception: result['errors'][kind]='Provider unavailable'; result['sections'][kind]=[]
    return result

def ratio(a,b):
    return number(a/b) if a is not None and b is not None and b>0 else None

def ratios(sections):
    i={r['period']:r for r in sections.get('income',[])}; b={r['period']:r for r in sections.get('balance',[])}
    result=[]
    for day in sorted(set(i)|set(b),reverse=True):
        p=i.get(day,{}); bs=b.get(day,{})
        result.append({'period':day,'net_margin':ratio(p.get('NetIncome'),p.get('TotalRevenue')),'operating_margin':ratio(p.get('OperatingIncome'),p.get('TotalRevenue')),'debt_equity':ratio(bs.get('TotalDebt'),bs.get('StockholdersEquity')),'current_ratio':ratio(bs.get('CurrentAssets'),bs.get('CurrentLiabilities'))})
    return result

def get(symbol,refresh=False):
    if not re.fullmatch(r'[A-Z0-9&_-]{1,24}\.(NS|BO)',symbol): raise ValueError('Invalid symbol')
    path=sources.DATA/(symbol+'.fundamentals.json')
    try: cached=json.loads(path.read_text())
    except (OSError,ValueError): cached=None
    if cached and not refresh and time.time()-cached['fetched_epoch']<21600:
        return {**cached,'status':'cached','checked_at':datetime.now(timezone.utc).isoformat()}
    try: result=fetch(symbol)
    except Exception: result={'sections':{},'info':{},'errors':{'provider':'Unavailable'}}
    stamp=datetime.now(timezone.utc).isoformat()
    if not any(result['sections'].values()) and not result['info'] and cached:
        return {**cached,'status':'cached_fallback','checked_at':stamp}
    sections=result['sections']; result.update(source='Yahoo Finance via yfinance (provider reported; not audited against filings)',checked_at=stamp,fetched_epoch=time.time(),status='partial' if result['errors'] else 'retrieved',basis='Provider reporting basis not independently verified',ratios=ratios(sections))
    if not any(sections.values()) and not result['info']: result['status']='unavailable'
    result['coverage']={k:len(sections.get(k,[])) for k in FIELDS}
    if result['status']!='unavailable':
        tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(result,allow_nan=False)); tmp.replace(path)
    return result

def import_annual(symbol,body,source,basis):
    if not re.fullmatch(r'[A-Z0-9&_-]{1,24}\.(NS|BO)',symbol): raise ValueError('Use an exchange ticker')
    if not source.strip(): raise ValueError('Source attribution required')
    if basis not in ('consolidated','standalone'): raise ValueError('Select a reporting basis')
    frame=pd.read_csv(io.StringIO(body))
    if 'period' not in frame or not 1<=len(frame)<=10: raise ValueError('Use period and 1–10 annual rows')
    days=pd.to_datetime(frame.period,format='%Y-%m-%d',errors='raise')
    if days.duplicated().any() or (days>pd.Timestamp.now().normalize()).any(): raise ValueError('Invalid or duplicate period')
    keys=set().union(*(x.values() for k,x in FIELDS.items() if k!='quarterly'))
    if not keys.intersection(frame.columns): raise ValueError('No supported financial field')
    for key in keys.intersection(frame.columns):
        frame[key]=pd.to_numeric(frame[key],errors='raise')
    sections={}
    for kind in ('income','balance','cashflow'):
        records=[]
        for j,day in enumerate(days):
            row={'period':str(day.date()),**{k:number(frame.iloc[j][k]) if k in frame else None for k in FIELDS[kind].values()}}
            if any(v is not None for k,v in row.items() if k!='period'): records.append(row)
        sections[kind]=sorted(records,key=lambda r:r['period'],reverse=True)
    if not any(sections.values()): raise ValueError('No numeric records')
    record={'source':source,'basis':basis,'currency':'INR','sections':sections,'ratios':ratios(sections),'imported_at':datetime.now(timezone.utc).isoformat()}
    path=sources.DATA/(symbol+'.annual-import.json'); tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(record,allow_nan=False)); tmp.replace(path)
    return record

def imported(symbol):
    try: return json.loads((sources.DATA/(symbol+'.annual-import.json')).read_text())
    except (OSError,ValueError): return None
