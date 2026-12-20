"""Run from repository root: python -m verification.market_backtest TCS.NS ^CNXIT
Requires internet or previously imported adjusted histories. No deployment changes.
"""
import json,sys
from aiba.sources import get_prices
from aiba.price_model import price_forecast
from aiba.quant import forecast

def main():
    symbol=sys.argv[1] if len(sys.argv)>1 else 'TCS.NS'
    sector_symbol=sys.argv[2] if len(sys.argv)>2 else '^CNXIT'
    d,dm=get_prices(symbol,True); m,mm=get_prices('^NSEI',True)
    if not dm['adjusted'] or not mm['adjusted']: raise ValueError('Adjusted series required')
    def optional(t):
        try:
            v,meta=get_prices(t,True)
            return v if meta.get('adjusted') else None
        except ValueError: return None
    sec=optional(sector_symbol); macro={k:v for k,t in [('oil','CL=F'),('usd_inr','INR=X'),('us_market','^GSPC')] if (v:=optional(t)) is not None}
    stale=bool(dm.get('stale_fallback') or mm.get('stale_fallback') or d.index[-1]!=m.index[-1])
    result={'symbol':symbol,'source':dm,'last_session':str(d.index[-1]),'observations':len(d),'macro':list(macro),'sector':sector_symbol if sec is not None else None,'results':[]}
    for h in (1,2,3,4,5):
        result['results'].append({'horizon':h,'price':price_forecast(d,m,h,sec,stale,macro),'probability':forecast(d,m,h,.003,sec,macro)})
    with open('market_backtest.json','w') as f: json.dump(result,f,indent=2,allow_nan=False)
    print('Saved market_backtest.json')
if __name__=='__main__': main()
