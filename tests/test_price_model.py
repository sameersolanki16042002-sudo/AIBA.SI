import numpy as np
import pandas as pd
import pytest
from aiba.price_model import price_features, close_target, price_forecast

@pytest.fixture
def data():
    rng=np.random.default_rng(7); i=pd.bdate_range('2000-01-03',periods=1600); c=100*np.exp(np.cumsum(rng.normal(.0003,.012,len(i)))); o=c*.999
    return pd.DataFrame(dict(open=o,high=c*1.02,low=o*.98,close=c,volume=rng.integers(1000,10000,len(i))),index=i)

def test_features_causal(data):
    pd.testing.assert_frame_equal(price_features(data,data,data).iloc[:900],price_features(data.iloc[:900],data.iloc[:900],data.iloc[:900]))

@pytest.mark.parametrize('h',[1,2,3,5,30])
def test_target(data,h):
    assert close_target(data,h).iloc[0]==pytest.approx(data.close.iloc[h]/data.close.iloc[0]-1)
    assert close_target(data,h).tail(h).isna().all()

def test_price_output(data):
    r=price_forecast(data,data,3,data,stale=True)
    assert r['status']=='evaluated'; assert not r['gate']; assert r['price']==pytest.approx(r['reference']*(1+r['return'])); assert r['low_price']<=r['high_price']; assert r['holdout_n']>40; assert 0<=r['interval_coverage']<=1

def test_abstain(data):
    assert price_forecast(data.iloc[:100],data.iloc[:100],2)['status']=='insufficient'
    assert price_forecast(data,data.iloc[:-1],2)['status']=='insufficient'
