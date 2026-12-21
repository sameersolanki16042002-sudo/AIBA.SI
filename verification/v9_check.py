import os, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['OMP_NUM_THREADS']='2'
import numpy as np, pandas as pd, uvicorn
from aiba import app, sources
app.updates.feed=lambda source,url: dict(source=source,status='unavailable',items=[])
from playwright.sync_api import sync_playwright
with tempfile.TemporaryDirectory() as tmp:
    sources.DATA=Path(tmp); app.DB=Path(tmp)/'test.db'
    sources.provider=lambda _: (_ for _ in ()).throw(ValueError('offline test'))
    rng=np.random.default_rng(8); idx=pd.bdate_range('2004-01-01',periods=1200); c=100*np.exp(np.cumsum(rng.normal(.0003,.013,len(idx)))); o=c*np.exp(rng.normal(0,.002,len(c)))
    d=pd.DataFrame({'open':o,'high':np.maximum(o,c)*1.01,'low':np.minimum(o,c)*.99,'close':c,'volume':rng.integers(100,50000,len(c))},index=idx)
    for symbol in ['RELIANCE.NS','^NSEI','^CNXENERGY']: sources.import_prices(symbol,d.to_csv(index_label='date'),'SYNTHETIC BROWSER TEST ONLY',True)
    from fastapi.testclient import TestClient
    client=TestClient(app.app)
    app.fundamentals.fetch=lambda _:dict(info={},sections={},errors={'provider':'test'})
    app.directory.load=lambda *a,**k:{x:{'status':'test','rows':[{'name':'Reliance','symbol':'RELIANCE.NS'}]} for x in ('nse','bse')}
    from aiba import deep
    assert deep.ownership('period,promoter,fii,dii,pledged_of_promoter\n2020-03-31,50,10,20,5')[0][1]==50
    assert 'Audit opinion' in deep.extract(['Qualified opinion and related party transactions'])
    assert deep.sentiment([{'items':[{'title':'profit rises'}]}])[0][1]=='Positive'
    import fitz,base64
    doc=fitz.open();doc.new_page().insert_text((60,60),'Qualified opinion and related party transactions')
    x=client.post('/api/evidence',json=dict(symbol='RELIANCE.NS',kind='report',source='test',body='data:application/pdf;base64,'+base64.b64encode(doc.tobytes()).decode()))
    assert 'Audit opinion' in x.json()['rows'],x.text
    print("PASS evidence PDF, ownership and sentiment")
    if "--backend" in sys.argv:sys.exit(0)
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        for w in (390,1440):
            page=b.new_page(viewport={'width':w,'height':844},service_workers='block')
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            def route(rt):
                req=rt.request
                res=client.request(req.method,req.url.replace('http://test',''),content=req.post_data)
                rt.fulfill(status=res.status_code,body=res.content,content_type=res.headers.get('content-type'))
            page.route('**/*',route);page.goto('http://test/')
            page.set_default_timeout(6000)
            page.fill('#query','Reliance');page.click('#findListing');page.locator('#matches button').first.click()
            page.wait_for_selector('.dcf')
            assert 'Audit opinion' in page.locator('.company-report').text_content()
            assert page.evaluate('dcf(100,0,.10,0,10)').__round__()==100
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
            page.click('#update-data');page.locator('.company-report').nth(1).wait_for()
            assert not errors,errors
            print('PASS',w);page.close()
        b.close()
