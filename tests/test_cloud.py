import json, subprocess, sys, os
from fastapi.testclient import TestClient
from aiba import app as api

def test_cloud_public_shell_private_api(monkeypatch):
    monkeypatch.setattr(api,'TOKEN','x'*48); monkeypatch.setattr(api,'CLOUD',True)
    c=TestClient(api.app)
    assert c.get('/healthz').json()=={'status':'ok'}
    assert c.get('/').status_code==200
    assert c.get('/api/session').status_code==401
    assert c.get('/api/history').headers['cache-control']=='no-store, private'
    assert c.get('/api/session',headers={'x-aiba-token':'x'*48}).json()['cloud']
    assert c.get('/api/session',headers={'x-aiba-token':'wrong'}).status_code==401

def test_pwa_assets():
    c=TestClient(api.app); m=c.get('/manifest.webmanifest'); assert m.status_code==200
    d=m.json(); assert d['display']=='standalone' and d['scope']=='/'
    for icon in d['icons']: assert c.get(icon['src']).headers['content-type']=='image/png'
    assert c.get('/sw.js').status_code==200
    assert c.get('/static/offline.html').status_code==200

def test_shared_watchlist_and_export(tmp_path,monkeypatch):
    monkeypatch.setattr(api,'DB',tmp_path/'db.sqlite3'); monkeypatch.setattr(api,'TOKEN','secret')
    c1=TestClient(api.app,headers={'x-aiba-token':'secret'}); c2=TestClient(api.app,headers={'x-aiba-token':'secret'})
    for _ in range(2): assert c1.post('/api/watchlist',json={'query':'Reliance'}).status_code==200
    assert c2.get('/api/watchlist').json()==['RELIANCE.NS']
    assert c2.get('/api/export').json()['watchlist']==['RELIANCE.NS']
    assert c2.delete('/api/watchlist/RELIANCE.NS').status_code==200
    assert c1.get('/api/watchlist').json()==[]
    assert TestClient(api.app).get('/api/export').status_code==401

def test_busy_gate(monkeypatch):
    monkeypatch.setattr(api,'TOKEN',''); c=TestClient(api.app)
    with api.WORK_LOCK:
        assert c.post('/api/research',json={'query':'Reliance'}).status_code==429

def test_cloud_fails_closed_without_token(tmp_path):
    env={**os.environ,'AIBA_CLOUD':'1','AIBA_TOKEN':'','AIBA_DATA_DIR':str(tmp_path)}
    p=subprocess.run([sys.executable,'-c','import aiba.app'],env=env,capture_output=True,text=True,timeout=30)
    assert p.returncode!=0 and 'Cloud mode requires' in p.stderr
