import os,sys,asyncio,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aiba import live
from fastapi import HTTPException
key='NSE_EQ|INE000000001'
os.environ['AIBA_INSTRUMENTS']=json.dumps({'TEST.NS':key})
assert live.key_for('TEST.NS')==key
try:live.endpoint('TEST.NS',False);raise AssertionError()
except HTTPException as e:assert e.status_code==503
def packet(price=10,stamp=100000):
    return {'type':'live_feed','feeds':{key:{'ltpc':{'ltp':price,'ltt':str(stamp)}}}}
assert live.decode(packet(),key,120000)['age']==20000
for row in [packet(-1),packet(float('nan')),packet(1,130000),{}]:assert live.decode(row,key,120000) is None
class Mock:
    class Configuration:pass
    ApiClient=staticmethod(lambda x:x)
    class MarketDataStreamerV3:
        def __init__(self,*args):self.cb={}
        def auto_reconnect(self,x):pass
        def on(self,k,f):self.cb[k]=f
        def connect(self):self.cb['message'](packet());self.cb['close']()
        def disconnect(self):pass
async def test():
    rows=[json.loads(x) async for x in live.relay(Mock,'dummy',key)]
    assert rows[1]['price']==10 and 'error' in rows[2] and not live.lock.locked()
asyncio.run(test())
print('PASS simulated broker relay')
