"""Private, read-only Upstox LTPC relay. One active stream per process."""
import asyncio,json,math,os,re,time,threading
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
lock=threading.Lock()

def key_for(symbol):
    try:key=json.loads(os.getenv('AIBA_INSTRUMENTS','{}')).get(symbol,'')
    except Exception:key=''
    if not isinstance(key,str) or not re.fullmatch(r'(NSE|BSE)_EQ\|IN[A-Z0-9]{9}[0-9]',key) or not symbol.endswith('.NS' if key.startswith('NSE') else '.BO'):
        raise HTTPException(422,'No matching Upstox instrument. Verify the symbol and ISIN mapping on the server.')
    return key

def decode(data,key,now):
    try:
        tick=data['feeds'][key]['ltpc']
        ltp=float(tick['ltp']); stamp=int(tick['ltt'])
        if not math.isfinite(ltp) or ltp<=0 or stamp<=0 or stamp>now+2000:return
        return dict(price=ltp,stamp=stamp,age=max(0,now-stamp),kind='snapshot' if data.get('type')!='live_feed' else 'update',instrument=key)
    except (TypeError,KeyError,ValueError,OverflowError):return

def endpoint(symbol,protected):
    token=os.getenv('UPSTOX_ACCESS_TOKEN')
    if not protected or not token:raise HTTPException(503,'Private Upstox feed not configured. No live quote.')
    key=key_for(symbol)
    try:import upstox_client as sdk
    except ImportError:raise HTTPException(503,'Upstox SDK unavailable')
    if lock.locked():raise HTTPException(429,'Stop the existing stream first.')
    return StreamingResponse(relay(sdk,token,key),media_type='application/x-ndjson',headers={'X-Accel-Buffering':'no'})

async def relay(sdk,token,key):
    if not lock.acquire(False):
        yield '{"error":"Feed busy"}\n'
        return
    stream=None
    try:
        loop=asyncio.get_running_loop(); q=asyncio.Queue(256)
        def push(row):
            if q.full():q.get_nowait()
            q.put_nowait(row)
        def message(data,*args):
            row=decode(data,key,int(time.time()*1000))
            if row:loop.call_soon_threadsafe(push,row)
        def stop(*args):loop.call_soon_threadsafe(push,{'error':'Broker disconnected. Check access and reconnect.'})
        cfg=sdk.Configuration();cfg.access_token=token
        stream=sdk.MarketDataStreamerV3(sdk.ApiClient(cfg),[key],'ltpc')
        stream.auto_reconnect(False)
        for name,fn in [('message',message),('error',stop),('close',stop)]:stream.on(name,fn)
        await asyncio.to_thread(stream.connect)
        yield '{"state":"Waiting for broker data"}\n'
        last=loop.time()
        while loop.time()-last<90:
            try:row=await asyncio.wait_for(q.get(),10)
            except asyncio.TimeoutError:row={'state':'No recent broker update'}
            if 'stamp' in row:last=loop.time()
            yield json.dumps(row)+'\n'
            if 'error' in row:return
    except Exception:
        yield '{"error":"Feed unavailable. Verify broker access and instrument."}\n'
    finally:
        try:
            if stream:stream.disconnect()
        finally:lock.release()
