"""Research-first report. Each leg can fail independently."""
import pandas as pd
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from . import sources as s, fundamentals, updates
from .quant import stats
from .events import event_study

def attempt_price(symbol,refresh):
    if not symbol: return None,None
    try: return s.get_prices(symbol,refresh)
    except Exception: return None,None

def performance(d):
    if d is None: return []
    last=d.index[-1]; result=[]
    for yr in (1,3,5,10):
        target=last-pd.DateOffset(years=yr)
        j=d.index.searchsorted(target,side='right')-1
        if j<0 or (target-d.index[j]).days>7: continue
        start=d.index[j]; duration=(last-start).days/365.25
        if duration<=0: continue
        r=float(d.close.iloc[-1]/d.close.iloc[j])
        result.append({'years':yr,'start':str(start.date()),'end':str(last.date()),'total':r-1,'cagr':r**(1/duration)-1})
    return result

def report(symbol,refresh=False):
    name,sector,sector_symbol=s.COMPANIES.get(symbol.split('.')[0],(symbol,'Unverified',None))
    # Limit concurrent heavy requests for the small free hosting instance.
    with ThreadPoolExecutor(max_workers=2) as ex:
        f=ex.submit(fundamentals.get,symbol,refresh)
        d,meta=attempt_price(symbol,refresh)
        fundamental=f.result()
    info=fundamental.get('info',{}); name=info.get('longName') or name
    sector=info.get('sector') or sector
    market=updates.get_market(force=False)
    m,mm=attempt_price('^NSEI',False); sec,sm=attempt_price(sector_symbol,refresh)
    news=updates.company_news(name,sector)
    adjusted=bool(meta and meta.get('adjusted'))
    detail=stats(d,m if mm and mm.get('adjusted') and adjusted else None) if d is not None else None
    r={'kind':'company','symbol':symbol,'name':name,'sector':sector,'asof':datetime.now(timezone.utc).isoformat(),
       'fundamentals':fundamental,'imported_financials':fundamentals.imported(symbol),'peer_candidates':[{'symbol':k+'.NS','name':v[0]} for k,v in s.COMPANIES.items() if sector_symbol and v[2]==sector_symbol and k+'.NS'!=symbol][:6],'stats':detail,'source':meta,'performance':performance(d) if adjusted else [],
       'chart':[{'date':str(i.date()),'close':float(v)} for i,v in d.close.items()] if d is not None else [],
       'sector_performance':performance(sec) if sm and sm.get('adjusted') else [],
       'benchmark_performance':performance(m) if mm and mm.get('adjusted') else [],
       'events':event_study(d,m if mm and mm.get('adjusted') else None) if adjusted else [],
       'market_update':market,'company_news':news,
       'filings':[{'name':'NSE annual reports','url':'https://www.nseindia.com/companies-listing/corporate-filings-annual-reports'},{'name':'NSE shareholding filings','url':'https://www.nseindia.com/companies-listing/corporate-filings-shareholding-pattern'},{'name':'BSE corporate disclosures','url':'https://www.bseindia.com/'}]}
    from . import deep
    deep.enrich(r)
    if adjusted and 'events' in r['evidence']:
        r['events']=event_study(d,m if mm and mm.get('adjusted') else None,r['evidence']['events']['rows'])
    r['proxy']=sector_symbol
    return r
