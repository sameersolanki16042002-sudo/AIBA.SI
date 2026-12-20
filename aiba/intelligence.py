"""Causal event and regime features. Dates are conservative end-of-day anchors.
No headline sentiment is inferred from an incomplete historical news archive.
"""
import numpy as np
import pandas as pd
from .events import EVENTS

def augment(x,d,market,sector=None,macro=None):
    x=x.copy(); c=d.close; r=c.pct_change(fill_method=None)
    m=market.close.reindex(d.index); mr=m.pct_change(fill_method=None)
    for k in (5,20,60):
        x[f'beta{k}']=r.rolling(k).cov(mr)/mr.rolling(k).var()
        x[f'market_vol{k}']=mr.rolling(k).std()
    x['market_drawdown']=m/m.rolling(60).max()-1
    x['market_shock']=mr/mr.rolling(60).std().shift(1)
    x['relative_shock']=r-mr
    if sector is not None:
        sr=sector.close.pct_change(fill_method=None).reindex(d.index)
        for k in (1,5,20,60):
            x[f'sector_return{k}']=sector.close.pct_change(k,fill_method=None).reindex(d.index)
        x['sector_vol20']=sr.rolling(20).std()
    # All anchors become eligible only on a session strictly after the date.
    for kind in sorted({e[2] for e in EVENTS}):
        flag=pd.Series(0.,index=d.index)
        for date,_,category,_ in EVENTS:
            if category!=kind: continue
            t=pd.Timestamp(date); pos=d.index.searchsorted(t,side='right')
            if pos<len(d) and (d.index[pos]-t).days<=7: flag.iloc[pos]=1.
        x['event_'+kind]=flag.rolling(5,min_periods=1).sum()
    for name,series in (macro or {}).items():
        # Prior dated observation only: global closes may occur after Indian close.
        s=series.close.sort_index(); s.index=s.index.normalize()+pd.Timedelta(days=1)
        for k in (1,5,20):
            x[f'macro_{name}_{k}']=s.pct_change(k,fill_method=None).reindex(d.index,method='ffill',tolerance=pd.Timedelta(days=7))
    return x.replace([np.inf,-np.inf],np.nan)
