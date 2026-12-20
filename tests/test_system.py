import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from aiba import sources as s
from aiba.quant import features,labels,forecast,stats
from aiba.events import event_study
from aiba import app as api

@pytest.fixture
def prices():
    rng=np.random.default_rng(42); idx=pd.bdate_range('2005-01-03',periods=1800); c=100*np.exp(np.cumsum(rng.normal(.0004,.015,len(idx)))); o=c*np.exp(rng.normal(0,.003,len(c)))
    return pd.DataFrame({'open':o,'high':np.maximum(o,c)*1.01,'low':np.minimum(o,c)*.99,'close':c,'volume':rng.integers(100,100000,len(c))},index=idx)

def test_symbols():
    assert s.resolve('analyse HDFC Bank completely')=='HDFCBANK.NS'
    assert s.resolve('500325.BO')=='500325.BO'
    with pytest.raises(ValueError): s.resolve('compare TCS and Infosys')

def test_duplicate_rejected(prices):
    with pytest.raises(ValueError): s.clean_prices(pd.concat([prices,prices.iloc[[-1]]]))

def test_bad_ohlc_rejected(prices):
    prices.iloc[0,1]=0
    with pytest.raises(ValueError): s.clean_prices(prices)

def test_no_future_feature_leak(prices):
    a=features(prices,prices); b=features(prices.iloc[:1000],prices.iloc[:1000]); pd.testing.assert_frame_equal(a.iloc[:1000],b)

def test_execution_label(prices):
    r=labels(prices,5,.003); assert r.iloc[0]==pytest.approx(prices.close.iloc[5]/prices.open.iloc[1]-1-.003); assert r.tail(5).isna().all()

def test_forecast_and_holdout(prices):
    r=forecast(prices,prices,5); assert r['status']=='evaluated'; assert 0<=r['probability']<=1; assert r['nonoverlap_n']<=r['test_n']; assert r['test_n']>100; assert 0<=r['brier']<=1

def test_small_dataset_abstains(prices):
    assert forecast(prices.iloc[:200],prices.iloc[:200],30)['status']=='insufficient'

def test_event_returns(prices):
    result=event_study(prices,prices); assert result and all(abs(e['returns']['1']['excess'])<1e-10 for e in result)

def test_import_and_api(tmp_path,monkeypatch,prices):
    monkeypatch.setattr(api.updates,'feed',lambda source,url: dict(source=source,status='unavailable',items=[]))
    monkeypatch.setattr(s,'DATA',tmp_path); monkeypatch.setattr(api,'DB',tmp_path/'test.sqlite3'); monkeypatch.setattr(api,'TOKEN',''); monkeypatch.setattr(s,'provider',lambda _: (_ for _ in ()).throw(ValueError('offline')))
    client=TestClient(api.app); assert client.get('/').status_code==200
    body=prices.to_csv(index_label='date')
    for sym in ['RELIANCE.NS','^NSEI']:
        r=client.post('/api/import',json={'symbol':sym,'csv':body,'source':'SYNTHETIC TEST ONLY','adjusted':True}); assert r.status_code==200,r.text
    r=client.post('/api/research',json={'query':'Reliance'}); assert r.status_code==200,r.text; j=r.json(); assert j['verdict']=='INSUFFICIENT DATA'; assert len(j['forecast'])==6; assert not next(x for x in j['coverage'] if x['name']=='Point-in-time financial statements')['ok']; assert client.get('/api/history').json()[0]['symbol']=='RELIANCE.NS'; assert client.get('/api/history/'+str(j['id'])).status_code==200
    assert client.post('/api/research',json={'query':'INVALID.NS'}).status_code==422

def test_token(monkeypatch):
    monkeypatch.setattr(api,'TOKEN','test-secret'); c=TestClient(api.app); assert c.get('/api/catalog').status_code==401; assert c.get('/api/catalog',headers={'x-aiba-token':'test-secret'}).status_code==200
