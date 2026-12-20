from pathlib import Path
import re, json, time, os
import pandas as pd
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
DATA=Path(os.environ.get('AIBA_DATA_DIR', str(ROOT/'data'))).resolve()
DATA.mkdir(parents=True,exist_ok=True)
# Explicit universe, not a historical Nifty 50 membership list.
COMPANIES={
'RELIANCE':('Reliance Industries','Energy / diversified','^CNXENERGY'), 'TCS':('Tata Consultancy Services','IT','^CNXIT'), 'INFY':('Infosys','IT','^CNXIT'), 'WIPRO':('Wipro','IT','^CNXIT'), 'HCLTECH':('HCL Technologies','IT','^CNXIT'), 'TECHM':('Tech Mahindra','IT','^CNXIT'), 'HDFCBANK':('HDFC Bank','Banking','^NSEBANK'), 'ICICIBANK':('ICICI Bank','Banking','^NSEBANK'), 'SBIN':('State Bank of India','Banking','^NSEBANK'), 'AXISBANK':('Axis Bank','Banking','^NSEBANK'), 'KOTAKBANK':('Kotak Mahindra Bank','Banking','^NSEBANK'), 'MARUTI':('Maruti Suzuki','Automobile','^CNXAUTO'), 'M&M':('Mahindra & Mahindra','Automobile','^CNXAUTO'), 'BAJAJ-AUTO':('Bajaj Auto','Automobile','^CNXAUTO'), 'EICHERMOT':('Eicher Motors','Automobile','^CNXAUTO'), 'SUNPHARMA':('Sun Pharmaceutical','Pharmaceuticals','^CNXPHARMA'), 'CIPLA':('Cipla','Pharmaceuticals','^CNXPHARMA'), 'DRREDDY':('Dr Reddy’s Laboratories','Pharmaceuticals','^CNXPHARMA'), 'ITC':('ITC','FMCG / diversified','^CNXFMCG'), 'HINDUNILVR':('Hindustan Unilever','FMCG','^CNXFMCG'), 'NESTLEIND':('Nestlé India','FMCG','^CNXFMCG'), 'TATACONSUM':('Tata Consumer Products','FMCG','^CNXFMCG'), 'TATASTEEL':('Tata Steel','Metals','^CNXMETAL'), 'HINDALCO':('Hindalco','Metals','^CNXMETAL'), 'JSWSTEEL':('JSW Steel','Metals','^CNXMETAL'), 'LT':('Larsen & Toubro','Infrastructure','^CNXINFRA'), 'NTPC':('NTPC','Power','^CNXENERGY'), 'POWERGRID':('Power Grid Corporation','Power','^CNXENERGY'), 'ONGC':('Oil and Natural Gas Corporation','Energy','^CNXENERGY'), 'COALINDIA':('Coal India','Energy','^CNXENERGY'), 'BHARTIARTL':('Bharti Airtel','Telecom',None), 'ADANIPORTS':('Adani Ports','Infrastructure','^CNXINFRA'), 'BAJFINANCE':('Bajaj Finance','Financial services','^CNXFIN'), 'BAJAJFINSV':('Bajaj Finserv','Financial services','^CNXFIN'), 'TITAN':('Titan Company','Consumer discretionary',None), 'ASIANPAINT':('Asian Paints','Consumer discretionary',None), 'ULTRACEMCO':('UltraTech Cement','Cement','^CNXINFRA'), 'GRASIM':('Grasim Industries','Diversified',None), 'TRENT':('Trent','Retail',None), 'BEL':('Bharat Electronics','Defence',None), 'HAL':('Hindustan Aeronautics','Defence',None), 'IRCTC':('Indian Railway Catering and Tourism Corporation','Travel',None), 'ZOMATO':('Zomato (legacy ticker; verify current symbol)','Food delivery',None), 'ETERNAL':('Eternal','Consumer internet',None), 'TATAMOTORS':('Tata Motors (verify current listing after corporate actions)','Automobile','^CNXAUTO')}
COMPANIES['MRF']=('MRF Limited','Tyres / Auto components','^CNXAUTO')
ALIASES={'sbi':'SBIN','state bank':'SBIN','hdfc bank':'HDFCBANK','icici bank':'ICICIBANK','infosys':'INFY','reliance industries':'RELIANCE','reliance':'RELIANCE','tata consultancy services':'TCS','tata motors':'TATAMOTORS','l&t':'LT','airtel':'BHARTIARTL','maruti suzuki':'MARUTI','mahindra':'M&M','hul':'HINDUNILVR'}
SOURCES=[{'name':'NSE historical reports','url':'https://www.nseindia.com/resources/historical-reports-capital-market-daily-monthly-archives','scope':'Exchange archive; manual import / licensed integration'}, {'name':'SEBI market data directory','url':'https://www.sebi.gov.in/curation/equity_cash_market.html','scope':'Official market data index'}, {'name':'RBI DBIE','url':'https://data.rbi.org.in','scope':'Macroeconomics; connector pending'}, {'name':'Union Budget','url':'https://www.indiabudget.gov.in','scope':'Fiscal policy; connector pending'}, {'name':'Press Information Bureau','url':'https://pib.gov.in','scope':'Government releases; connector pending'}, {'name':'BSE','url':'https://www.bseindia.com','scope':'Filings and market reports; connector pending'}, {'name':'Yahoo Finance / yfinance','url':'https://github.com/ranaroussi/yfinance','scope':'Personal research feed; availability and licensing limitations'}]

def resolve(query):
    q=query.strip(); u=q.upper()
    if u in COMPANIES: return u+'.NS'
    if q.lower() in ALIASES: return ALIASES[q.lower()]+'.NS'
    if re.fullmatch(r'[A-Z0-9&_-]{1,24}\.(NS|BO)',u): return u
    # Longest matches first; reject multi-company requests instead of silently choosing.
    matches=set()
    for alias,s in {**{v[0].lower():k for k,v in COMPANIES.items()},**ALIASES,**{k.lower():k for k in COMPANIES}}.items():
        if re.search(r'(?<![\w])'+re.escape(alias)+r'(?![\w])',q.lower()): matches.add(s)
    if len(matches)==1: return matches.pop()+'.NS'
    if len(matches)>1: raise ValueError('Multiple companies detected. Analyse one company at a time in this release.')
    if re.fullmatch(r'[A-Z0-9&_-]{2,24}',u) and ' ' not in q: return u+'.NS'
    raise ValueError('Company not resolved. Enter an NSE symbol such as RELIANCE or a BSE ticker such as 500325.BO.')

def clean_prices(df):
    df=df.copy(); df.columns=[str(c).strip().lower().replace(' ','_') for c in df.columns]
    if 'date' in df: df.index=pd.to_datetime(df.pop('date'),errors='raise')
    elif not isinstance(df.index,pd.DatetimeIndex): raise ValueError('Missing date column.')
    df.index=pd.to_datetime(df.index,errors='raise')
    if df.index.tz is not None: df.index=df.index.tz_localize(None)
    df.index=df.index.normalize()
    cols=['open','high','low','close','volume']
    if not set(cols)<=set(df): raise ValueError('Required columns: date, open, high, low, close, volume.')
    df=df[cols].apply(pd.to_numeric,errors='coerce').sort_index()
    if df.index.has_duplicates: raise ValueError('Duplicate trading dates; resolve before import.')
    if not np.isfinite(df.to_numpy()).all() or (df[['open','high','low','close']]<=0).any().any() or (df.volume<0).any(): raise ValueError('Invalid prices or volume.')
    if ((df.high<df[['open','close','low']].max(axis=1)) | (df.low>df[['open','close','high']].min(axis=1))).any(): raise ValueError('Inconsistent OHLC values.')
    if len(df)<2: raise ValueError('Insufficient observations.')
    if df.index.max()>pd.Timestamp.now(tz='Asia/Kolkata').tz_localize(None).normalize(): raise ValueError('Future dates are invalid.')
    return df

def provider(symbol):
    import yfinance as yf
    ticker=yf.Ticker(symbol)
    d=ticker.history(period='max',interval='1d',auto_adjust=True,actions=False,timeout=15,raise_errors=True)
    d=clean_prices(d)
    # Current session may be incomplete: use completed days only, conservatively discard today's row.
    today=pd.Timestamp.now(tz='Asia/Kolkata').tz_localize(None).normalize()
    return d[d.index<today]

def get_prices(symbol,refresh=False):
    if not re.fullmatch(r'[A-Z0-9&_.^-]{1,32}',symbol): raise ValueError('Invalid ticker')
    cache=DATA/(symbol+'.csv'); meta=DATA/(symbol+'.json')
    if cache.exists() and meta.exists():
        m=json.loads(meta.read_text()); age=time.time()-m['fetched']
        if m['kind']=='import' or (not refresh and age<21600): return clean_prices(pd.read_csv(cache)),m
    try:
        d=provider(symbol)
        m={'kind':'provider','source':'Yahoo Finance via yfinance, adjusted OHLC','fetched':time.time(),'adjusted':True,'stale_fallback':False}
        d.to_csv(cache,index_label='date'); meta.write_text(json.dumps(m))
        return d,m
    except Exception as e:
        if cache.exists() and meta.exists():
            m=json.loads(meta.read_text()); m['stale_fallback']=True
            return clean_prices(pd.read_csv(cache)),m
        raise ValueError(f'No price data for {symbol}. Provider unavailable or ticker unsupported. Import verified CSV in Data Vault. ({type(e).__name__})') from e

def import_prices(symbol,body,source,adjusted):
    from io import StringIO
    if not re.fullmatch(r'[A-Z0-9&_-]{1,24}\.(NS|BO)|\^[A-Z0-9]{1,24}',symbol): raise ValueError('Invalid symbol; use RELIANCE.NS or ^NSEI.')
    if not source.strip(): raise ValueError('Source attribution required.')
    d=clean_prices(pd.read_csv(StringIO(body)))
    d=d[d.index<pd.Timestamp.now(tz='Asia/Kolkata').tz_localize(None).normalize()]
    if len(d)<2: raise ValueError('Insufficient completed sessions.')
    d.to_csv(DATA/(symbol+'.csv'),index_label='date')
    m={'kind':'import','source':source[:500],'fetched':time.time(),'adjusted':bool(adjusted),'stale_fallback':False}
    (DATA/(symbol+'.json')).write_text(json.dumps(m)); return len(d)
