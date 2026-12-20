"""Resume-friendly local collection; no automatic bulk download on free Render.
Run python -m verification.collect_history TCS.NS RELIANCE.NS
Use only data you are entitled to download/store. No redistribution implied.
"""
import argparse,json,time
from aiba import sources
from aiba.directory import load

def main():
    p=argparse.ArgumentParser(); p.add_argument('symbols',nargs='*'); p.add_argument('--directory',action='store_true'); p.add_argument('--limit',type=int,default=20); p.add_argument('--refresh',action='store_true'); args=p.parse_args()
    symbols=list(args.symbols)
    if args.directory:
        directory=load(sources.DATA,True)
        symbols.extend(r['symbol'] for k in ('nse','bse') for r in directory.get(k,{}).get('rows',[]))
    symbols=list(dict.fromkeys(['^NSEI','^BSESN','CL=F','INR=X','^GSPC']+symbols))[:max(5,args.limit)]
    path=sources.DATA/'collection_manifest.json'
    try: manifest=json.loads(path.read_text())
    except (OSError,ValueError): manifest={}
    for symbol in symbols:
        try:
            d,m=sources.get_prices(symbol,args.refresh)
            manifest[symbol]={'status':'cached_fallback' if m.get('stale_fallback') else 'available','rows':len(d),'first':str(d.index[0].date()),'last':str(d.index[-1].date()),'years':(d.index[-1]-d.index[0]).days/365.25,'source':m['source']}
        except Exception as e: manifest[symbol]={'status':'unavailable','error':type(e).__name__}
        path.write_text(json.dumps(manifest,indent=2)); print(symbol,manifest[symbol],flush=True); time.sleep(1)
if __name__=='__main__': main()
