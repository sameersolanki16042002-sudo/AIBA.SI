import tempfile,sys,os,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['OMP_NUM_THREADS']='1'
from aiba import app as a, updates as u, sources as s, week
from fastapi.testclient import TestClient
import pandas as pd, numpy as np
xml=b'<rss><channel><item><title>News</title><link>https://example.org</link><pubDate>Sun, 20 Dec 2026 10:30:00 GMT</pubDate></item><item><title>Unsafe</title><link>javascript:alert(1)</link></item></channel></rss>'
assert len(u.parse_feed(xml,'test'))==1
assert u.parse_feed(xml,'test')[0]['published_at'].endswith('+00:00')
with tempfile.TemporaryDirectory() as tmp:
 s.DATA=Path(tmp); a.DB=s.DATA/'tmp.db'; a.TOKEN='secret'
 c=TestClient(a.app,headers={'x-aiba-token':'secret'})
 assert TestClient(a.app).post('/api/updates').status_code==401
 with a.WORK_LOCK: assert c.post('/api/updates').status_code==429
 assert c.get('/api/updates').json()['status']=='not_checked'
 rng=np.random.default_rng(33); idx=pd.bdate_range(end=pd.Timestamp.now(tz='Asia/Kolkata').tz_localize(None).normalize(),periods=1100)
 close=100*np.exp(np.cumsum(rng.normal(0,.01,len(idx))))
 d=pd.DataFrame(dict(open=close*.999,high=close*1.02,low=close*.98,close=close,volume=rng.integers(100,10000,len(idx))),index=idx)
 s.provider=lambda symbol:d.copy()
 u.feed=lambda source,url:dict(source=source,status='retrieved',items=u.parse_feed(xml,source),checked_at=u.now())
 r=c.post('/api/updates').json()
 assert r['status']=='retrieved' and len(r['feeds'])==3 and not c.get('/api/updates').json()['refresh_due']
 j=c.post('/api/research',json={'query':'TCS','refresh':True}).json()
 assert j['verdict']=='INSUFFICIENT DATA' and len(j['company_news'])==2
 assert [f['horizon'] for f in j['forecast']]==[1,2,3,4,5,30]
 prev=close[-1]
 for f in j['forecast'][:5]:
  m=f['price_model']; assert abs(m['day_change']-(m['price']/prev-1))<1e-8;prev=m['price']
 assert c.get('/api/history/1').json()['week_version']==1
 assert c.get('/api/export').json()['reports'][0]['symbol']=='TCS.NS'
 with a.connect() as conn:
  conn.execute("UPDATE reports SET stamp=?",('2010-01-01T12:00:00+05:30',))
  later=d.copy(); later.index=pd.bdate_range(idx[-1]+pd.Timedelta(days=1),periods=len(d))
  new=pd.concat([d,later.iloc[:5]])
  assert week.past_checks(conn,'TCS.NS',new)['count']==5
 s.provider=lambda symbol:(_ for _ in ()).throw(ValueError('offline'))
 u.feed=lambda source,url:dict(source=source,status='unavailable',items=[])
 assert c.post('/api/updates').json()['market']['status']=='cached_fallback'
 s.import_prices('^NSEI',d.to_csv(index_label='date'),'test',True)
 assert c.post('/api/updates').json()['market']['status']=='manual_import'
 print('PASS: RSS, authentication, locking, refresh, fallback, imports, research, forecasts, archive and outcome comparison')
