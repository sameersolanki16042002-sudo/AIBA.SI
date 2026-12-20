"""Optional personal research archive, not a live exchange feed."""
import io, re
from urllib.request import Request, urlopen
from urllib.parse import quote
import pandas as pd
BASE='https://raw.githubusercontent.com/aswinv90/indian-market-historical-data/main/'
INDICES={'^NSEI':'NIFTY_50','^BSESN':'SENSEX','^NSEBANK':'NIFTY_BANK','^CNXIT':'NIFTY_IT','^CNXPHARMA':'NIFTY_PHARMA','^INDIAVIX':'INDIA_VIX'}
def path(symbol):
    if symbol in INDICES: return 'data/INDICES/'+INDICES[symbol]+'.parquet'
    if not re.fullmatch(r'[A-Z0-9&_-]{1,24}\.(NS|BO)',symbol): raise ValueError('Archive ticker unavailable')
    s,ex=symbol.rsplit('.',1)
    return 'data/'+('NSE' if ex=='NS' else 'BSE')+'/'+quote(s,safe='')+'_'+ex+'.parquet'
def fetch(symbol):
    with urlopen(Request(BASE+path(symbol),headers={'User-Agent':'AIBA-personal-research'}),timeout=12) as r:
        body=r.read(12_000_001)
    if len(body)>12_000_000: raise ValueError('Archive file too large')
    return pd.read_parquet(io.BytesIO(body),engine='pyarrow')
def adjusted(frame):
    from .sources import clean_prices
    d=frame.copy(); d.columns=[str(c).strip().lower().replace(' ','_') for c in d.columns]
    if 'adj_close' not in d: raise ValueError('Archive adjusted close unavailable')
    factor=pd.to_numeric(d.adj_close,errors='raise')/pd.to_numeric(d.close,errors='raise')
    for c in ['open','high','low','close']: d[c]=pd.to_numeric(d[c],errors='raise')*factor
    d=clean_prices(d)
    d=d[d.index<pd.Timestamp.now(tz='Asia/Kolkata').tz_localize(None).normalize()]
    if len(d)<2: raise ValueError('Insufficient completed sessions')
    return d
