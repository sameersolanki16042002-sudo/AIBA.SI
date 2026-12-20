import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import json, sqlite3, time, secrets, threading
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import pandas as pd
from . import sources as s
from .quant import stats, forecast
from .price_model import price_forecast, HORIZONS
from .events import event_study
from . import updates, week

app=FastAPI(title='AIBA.SI',docs_url=None,redoc_url=None)
app.mount('/static',StaticFiles(directory=s.ROOT/'static'),name='static')
DB=s.DATA/'research.sqlite3'
TOKEN=os.environ.get('AIBA_TOKEN','')
CLOUD=os.environ.get('AIBA_CLOUD','0')=='1'
PERSISTENT=os.environ.get('AIBA_PERSISTENT','0')=='1'
if CLOUD and (len(TOKEN)<32 or not TOKEN.isascii()):
    raise RuntimeError('Cloud mode requires a private ASCII AIBA_TOKEN of at least 32 characters.')
WORK_LOCK=threading.Lock()
@app.middleware('http')
async def protect(request:Request, call_next):
    private=request.url.path.startswith('/api/')
    if private and TOKEN and not secrets.compare_digest(request.headers.get('x-aiba-token','').encode('utf-8'),TOKEN.encode('utf-8')):
        response=JSONResponse({'detail':'Enter your private AIBA.SI access code.'},status_code=401)
    else:
        response=await call_next(request)
    if private:
        response.headers['Cache-Control']='no-store, private'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['X-Frame-Options']='DENY'
    return response

@app.get('/healthz')
def health(): return {'status':'ok'}
@app.get('/manifest.webmanifest')
def manifest(): return FileResponse(s.ROOT/'static'/'manifest.webmanifest',media_type='application/manifest+json',headers={'Cache-Control':'no-cache'})
@app.get('/sw.js')
def worker(): return FileResponse(s.ROOT/'static'/'sw.js',media_type='application/javascript',headers={'Cache-Control':'no-cache'})
@app.get('/api/session')
def session(): return {'cloud':CLOUD,'persistent':PERSISTENT,'protected':bool(TOKEN)}

def connect():
    c=sqlite3.connect(DB,timeout=15); c.execute('CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY, stamp TEXT, symbol TEXT, body TEXT)'); c.execute('CREATE TABLE IF NOT EXISTS watchlist (symbol TEXT PRIMARY KEY)'); return c

class Research(BaseModel):
    query:str=Field(min_length=1,max_length=250)
    cost_bps:float=Field(default=30,ge=0,le=500)
    refresh:bool=False
class Import(BaseModel):
    symbol:str=Field(max_length=32)
    csv:str=Field(max_length=4_000_000)
    source:str=Field(min_length=1,max_length=500)
    adjusted:bool=False

@app.get('/')
def home(): return FileResponse(s.ROOT/'static'/'index.html',headers={'Cache-Control':'no-cache'})
@app.get('/api/catalog')
def catalog(): return {'companies':[{'symbol':k,'name':v[0],'sector':v[1]} for k,v in s.COMPANIES.items()],'sources':s.SOURCES,'protected':bool(TOKEN)}
@app.post('/api/import')
def upload(p:Import):
    if not WORK_LOCK.acquire(blocking=False): raise HTTPException(429,'Another research or import is running. Try again shortly.')
    try: return {'rows':s.import_prices(p.symbol.upper().strip(),p.csv,p.source,p.adjusted)}
    except Exception as e: raise HTTPException(400,str(e))
    finally: WORK_LOCK.release()

def optional_prices(symbol,refresh):
    if not symbol: return None,None
    try: return s.get_prices(symbol,refresh)
    except ValueError: return None,None

@app.get('/api/updates')
def latest_updates(): return updates.peek_market()

@app.post('/api/updates')
def refresh_updates():
    if not WORK_LOCK.acquire(blocking=False): raise HTTPException(429,'Another research or refresh is running. Try again shortly.')
    try: return updates.get_market(force=True)
    finally: WORK_LOCK.release()

@app.post('/api/research')
def research(p:Research):
    if not WORK_LOCK.acquire(blocking=False): raise HTTPException(429,'Another research or import is running. Try again shortly.')
    try: return build_report(p)
    finally: WORK_LOCK.release()

def build_report(p:Research):
    try: symbol=s.resolve(p.query); d,meta=s.get_prices(symbol,p.refresh)
    except ValueError as e: raise HTTPException(422,str(e))
    name,sector,sector_symbol=s.COMPANIES.get(symbol.split('.')[0],(symbol,'Unverified',None))
    if name==symbol:
        from .directory import load
        directory=load(s.DATA)
        name=next((r['name'] for k in ('nse','bse') for r in directory.get(k,{}).get('rows',[]) if r['symbol']==symbol),symbol)
    current_market=updates.get_market()
    m,mm=optional_prices('^NSEI',False); sec,sm=optional_prices(sector_symbol,p.refresh)
    st=stats(d,m); now=pd.Timestamp.now(tz='Asia/Kolkata').tz_localize(None).normalize(); age=(now-d.index[-1]).days
    macro={}
    for key,ticker in [('oil','CL=F'),('usd_inr','INR=X'),('us_market','^GSPC')]:
        series,info=optional_prices(ticker,False)
        if series is not None and info.get('adjusted'): macro[key]=series
    sector_input=sec if sm and sm.get('adjusted') else None
    fs=[forecast(d,m,h,p.cost_bps/10000,sector_input,macro) for h in HORIZONS] if m is not None and meta['adjusted'] and mm['adjusted'] else [{'horizon':h,'status':'insufficient','reason':'Adjusted stock and benchmark series required.'} for h in HORIZONS]
    stale=bool(current_market['market']['status'] in ('unavailable','cached_fallback') or m is None or m.index[-1]!=d.index[-1] or age>4 or age<0 or meta.get('stale_fallback') or (mm and mm.get('stale_fallback')))
    for f in fs:
        if stale: f['validated_gate']=False
        f['price_model']=price_forecast(d,m,f['horizon'],sec if sm and sm.get('adjusted') else None,stale,macro) if m is not None and meta['adjusted'] and mm['adjusted'] else {'status':'insufficient','reason':'Adjusted stock and benchmark series required.'}
    event=event_study(d,m) if meta['adjusted'] else []
    sector_stats=stats(sec,None) if sec is not None else None
    gaps=[{'name':'Price history','ok':True,'detail':f"{st['observations']:,} sessions; {st['years']:.1f} years; {meta['source']}"},{'name':'30-year target','ok':st['years']>=29.9,'detail':'Coverage measured, not assumed; listing date not independently verified.'},{'name':'Adjusted data','ok':meta['adjusted'],'detail':'Provider or uploader assertion; corporate actions not independently reconciled.'},{'name':'Recent completed session','ok':age<=4 and not meta.get('stale_fallback'),'detail':f'Last observation {age} calendar days ago; exchange calendar not integrated.'},{'name':'Nifty benchmark','ok':m is not None,'detail':mm['source'] if mm else 'Not available'},{'name':'Sector proxy','ok':sec is not None,'detail':sector_symbol or 'No verified mapping'},{'name':'Historical policy anchors','ok':bool(event),'detail':f'{len(event)} covered events; conservative dated event features included; macro series: {len(macro)}/3. Not an exhaustive policy feed.'},{'name':'Point-in-time financial statements','ok':False,'detail':'Not integrated; no verified valuation or earnings inputs.'},{'name':'Current policy and macro releases','ok':False,'detail':'Recent RBI / PIB headlines fetched for context only; historical feature integration and verification pending.'},{'name':'News, filings and ownership','ok':False,'detail':'Recent headlines fetched for context only; not comprehensive, verified or model-integrated.'}]
    headlines=updates.company_news(name,sector)
    sector_ok=sec is not None and sec.index[-1]==d.index[-1] and sm.get('adjusted') and not sm.get('stale_fallback')
    signal,explanation=week.weekly(fs,stale,sector_ok)
    # Current feeds are contextual evidence, not trained model inputs or independently verified reports.
    # Comprehensive investment advice is deliberately blocked until coverage is complete.
    report={'symbol':symbol,'name':name,'sector':sector,'asof':datetime.now().astimezone().isoformat(),'stats':st,'sector_stats':sector_stats,'sector_symbol':sector_symbol,'forecast':fs,'events':event,'coverage':gaps,'verdict':'INSUFFICIENT EVIDENCE','reason':'Full investment conclusion withheld: point-in-time fundamentals, current policy, filings and news are not yet integrated. Price-model estimates are research signals only.','chart':[{'date':str(i.date()),'close':float(v)} for i,v in d.close.items()],'source':meta,'sources':s.SOURCES,'market_update':current_market,'company_news':headlines}
    with connect() as c:
        report.update(verdict=signal,reason=explanation,week_version=1)
        if meta['adjusted']: report['past_checks']=week.past_checks(c,symbol,d)
        cur=c.execute('INSERT INTO reports(stamp,symbol,body) VALUES (?,?,?)',(report['asof'],symbol,json.dumps(report,allow_nan=False))); report['id']=cur.lastrowid
    return report
@app.get('/api/history')
def history():
    with connect() as c: return [{'id':r[0],'stamp':r[1],'symbol':r[2]} for r in c.execute('SELECT id,stamp,symbol FROM reports ORDER BY id DESC LIMIT 100')]
@app.get('/api/history/{id}')
def old(id:int):
    with connect() as c: row=c.execute('SELECT body FROM reports WHERE id=?',(id,)).fetchone()
    if not row: raise HTTPException(404,'Not found')
    return {**json.loads(row[0]),'id':id}

class Watch(BaseModel):
    query:str=Field(min_length=1,max_length=250)
@app.get('/api/watchlist')
def watchlist():
    with connect() as c: return [r[0] for r in c.execute('SELECT symbol FROM watchlist ORDER BY symbol')]
@app.post('/api/watchlist')
def watch_add(p:Watch):
    try: symbol=s.resolve(p.query)
    except ValueError as e: raise HTTPException(400,str(e))
    with connect() as c:
        c.execute('INSERT OR IGNORE INTO watchlist(symbol) VALUES (?)',(symbol,))
    return {'symbol':symbol}
@app.delete('/api/watchlist/{symbol}')
def watch_delete(symbol:str):
    with connect() as c: c.execute('DELETE FROM watchlist WHERE symbol=?',(symbol,))
    return {'ok':True}
@app.get('/api/export')
def export_reports():
    with connect() as c:
        reports=[{'id':r[0],**json.loads(r[1])} for r in c.execute('SELECT id,body FROM reports ORDER BY id')]
        watch=[r[0] for r in c.execute('SELECT symbol FROM watchlist ORDER BY symbol')]
    return {'format':'aiba-research-export-v1','reports':reports,'watchlist':watch}
