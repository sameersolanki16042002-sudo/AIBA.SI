import pandas as pd
import pytest
from aiba.archive import path, adjusted

def test_paths():
    assert path('RELIANCE.NS')=='data/NSE/RELIANCE_NS.parquet'
    assert path('500325.BO')=='data/BSE/500325_BO.parquet'
    assert path('^NSEI')=='data/INDICES/NIFTY_50.parquet'
    with pytest.raises(ValueError): path('../secret')
def test_adjusted():
    d=pd.DataFrame({'Open':[10,12],'High':[11,13],'Low':[9,11],'Close':[10,12],'Adj Close':[5,12],'Volume':[100,200]},index=pd.date_range('2020-01-01',periods=2))
    assert list(adjusted(d).close)==[5,12]
    assert list(adjusted(d).high)==[5.5,13]
    with pytest.raises(ValueError): adjusted(d.drop(columns='Adj Close'))
def test_fallback(tmp_path, monkeypatch):
    from aiba import sources, archive
    monkeypatch.setattr(sources,'DATA',tmp_path)
    monkeypatch.setenv('AIBA_PERSONAL_ARCHIVE','1')
    def fail(s): raise OSError('offline')
    monkeypatch.setattr(sources,'provider',fail)
    d=pd.DataFrame({'Open':[10,12],'High':[11,13],'Low':[9,11],'Close':[10,12],'Adj Close':[5,12],'Volume':[100,200]},index=pd.date_range('2020-01-01',periods=2))
    monkeypatch.setattr(archive,'fetch',lambda s:d)
    result,meta=sources.get_prices('ABC.NS')
    assert len(result)==2 and 'Aswin' in meta['source']
