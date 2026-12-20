from aiba.directory import parse_nse,parse_bse,lookup,load
import pytest

def test_parse():
    a=parse_nse('SYMBOL,NAME OF COMPANY, SERIES,ISIN NUMBER\nABC,Example Limited,EQ,INE123\nBAD,Other,XX,INE456\n')
    b=parse_bse('[{"SCRIP_CD":500123,"Scrip_Name":"Example Ltd","ISIN_NUMBER":"INE123"}]')
    assert len(a)==len(b)==1
    assert lookup('Example',{'nse':{'rows':a},'bse':{'rows':b}})['symbol']=='ABC.NS'

def test_ambiguous():
    with pytest.raises(ValueError): lookup('Example',{'nse':{'rows':[{'name':'Example','symbol':'ABC.NS'},{'name':'Example','symbol':'XYZ.NS'}]}})

def test_offline(tmp_path,monkeypatch):
    from aiba import directory
    monkeypatch.setattr(directory,'download',lambda _: (_ for _ in ()).throw(OSError()))
    d=load(tmp_path); assert d['nse']['status']=='unavailable'; assert load(tmp_path)==d
