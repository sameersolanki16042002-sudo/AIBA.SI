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
    def bridge(path,opts):
        res=client.request(opts.get('method','GET'),path,headers=opts.get('headers',{}),content=opts.get('body',''))
        return {'ok':res.is_success,'data':res.json()}
    root=Path(__file__).resolve().parents[1]/'static'
    html=(root/'index.html').read_text().replace('<link rel="stylesheet" href="/static/style.css?v=04-refresh1">','<style>'+ (root/'style.css').read_text()+'</style>').replace('<script src="/static/app.js?v=04-refresh1" defer></script>','')
    js=(root/'app.js').read_text().replace("sessionStorage.getItem('aibaToken')", "''").replace("sessionStorage.setItem('aibaToken',t);",'')
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.environ.get('AIBA_CHROMIUM') or None,args=['--no-sandbox']);
        for w,h in [(1440,900),(390,844)]:
            page=b.new_page(viewport={'width':w,'height':h},device_scale_factor=1); errors=[]; page.on('pageerror',lambda e:errors.append(str(e))); page.expose_function('bridge',bridge); page.set_content(html); page.evaluate("() => {window.fetch=async (p,o)=>{let r=await window.bridge(p,o);return {ok:r.ok,json:async()=>r.data}}}"); page.add_script_tag(content=js); page.locator('#update-data').click(); page.locator('#update-details').wait_for(); assert 'Partial update' in page.locator('#update-status').inner_text(); page.locator('#query').fill('Reliance'); page.locator('#send').click(); page.locator('.verdict').wait_for(timeout=60000); assert 'INSUFFICIENT DATA' in page.locator('.verdict').inner_text(); assert page.locator('.probabilitygrid .metric').count()==6; assert page.locator('.pricecard').count()==6; page.locator('.budget').fill('3000'); assert 'share' in page.locator('.rupee-scenario').first.inner_text(); assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'); page.locator('[data-days="0"]').click(); assert page.locator('.plot svg').count()==1; page.locator('nav [data-page="history"]').click(); page.locator('.archiveitem button').first.click(); page.locator('.verdict').last.wait_for(); assert not errors,errors; print(f'PASS {w}x{h}: research, chart, archive, no overflow or JS error'); page.close()
        b.close()

