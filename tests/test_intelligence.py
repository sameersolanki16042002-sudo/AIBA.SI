import numpy as np
import pandas as pd
from aiba.price_model import price_features,price_forecast

def sample():
    rng=np.random.default_rng(60); idx=pd.bdate_range('2005-01-03',periods=1600); c=100*np.exp(np.cumsum(rng.normal(.0001,.015,len(idx))))
    return pd.DataFrame(dict(close=c,open=c*.999,high=c*1.01,low=c*.98,volume=rng.integers(100,1000,len(idx))),index=idx)

def test_macro_and_events_causal():
    d=sample(); a=price_features(d,d,d,{'oil':d}); b=price_features(d.iloc[:1000],d.iloc[:1000],d.iloc[:1000],{'oil':d.iloc[:1000]}); pd.testing.assert_frame_equal(a.iloc[:1000],b)
    assert a.loc['2008-09-15','event_Global financial crisis']==0
    assert a.loc['2008-09-16','event_Global financial crisis']==1
    assert np.isclose(a.loc[d.index[100],'macro_oil_1'],d.close.pct_change().iloc[99])

def test_benchmarks_and_stale_gate():
    d=sample(); r=price_forecast(d,d,5,d,True,{'oil':d}); assert not r['gate']; assert 'historical_analog' in r['cv_mae']; assert 'unchanged' in r['cv_mae']
