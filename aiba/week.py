"""Display close estimates separately from next-open trade probabilities."""
from datetime import datetime
from zoneinfo import ZoneInfo
import json

def weekly(rows,stale,sector_ok):
    previous=None
    for row in rows:
        m=row['price_model']
        if row['horizon']>5: continue
        if m.get('status')!='evaluated':
            previous=None
            continue
        base=m['reference'] if row['horizon']==1 else previous
        m['day_change']=m['price']/base-1 if base and base>0 else None
        previous=m['price']
    final=next(r for r in rows if r['horizon']==5)
    price=final['price_model']
    missing=[]
    if stale: missing.append('stale or mismatched market data')
    if not sector_ok: missing.append('missing or outdated sector history')
    if not price.get('gate'): missing.append('five-session price test failed or unavailable')
    if not final.get('validated_gate'): missing.append('net-profit probability test failed or unavailable')
    if missing: return 'INSUFFICIENT DATA','Five-session signal withheld. '+', '.join(missing)+'.'
    p=final['probability']
    # Apply the classifier's pre-existing 60% threshold. A negative view is
    # descriptive only as there is no separately trained short strategy.
    if p>=.60 and price['return']>final['cost'] and price['directional_accuracy']>max(price['always_up_accuracy'],1-price['always_up_accuracy']):
        return 'BUY','Both historical tests passed. Estimated net profit probability is at least 60%, with positive closing-price movement above assumed costs. Loss remains possible.'
    if p<=.40 and price['return']<0:
        return 'AVOID','Estimated net profit probability is at most 40% and the closing-price estimate is lower. This rule has no separate performance validation.'
    return 'WAIT','Historical tests passed, but the five-session estimates do not meet the signal criteria.'

def past_checks(conn,symbol,d):
    seen=set()
    checks=[]
    for stamp,body in conn.execute('SELECT stamp,body FROM reports WHERE symbol=? ORDER BY id',(symbol,)):
        old=json.loads(body)
        if old.get('kind')=='company' or not old.get('stats') or not old.get('source'): continue
        date=old['stats']['latest_date']
        if date in seen or date not in d.index or not old['source'].get('adjusted'): continue
        pos=d.index.get_loc(date)
        made=datetime.fromisoformat(stamp)
        if not made.tzinfo or pos+1>=len(d): continue
        # Conservatively exclude reports made on or after the first target date.
        if made.astimezone(ZoneInfo('Asia/Kolkata')).date()>=d.index[pos+1].date(): continue
        seen.add(date)
        for f in old['forecast']:
            h=f['horizon']; m=f.get('price_model',{})
            if h>5 or pos+h>=len(d) or m.get('status')!='evaluated': continue
            actual=float(d.close.iloc[pos+h]/d.close.iloc[pos]-1)
            checks.append(dict(origin=date,end=str(d.index[pos+h].date()),h=h,estimate=m['return'],actual=actual))
    return {'by_horizon':[{ 'days':h,'n':len(rows),'accuracy':sum((x['actual']>0)==(x['estimate']>0) for x in rows)/len(rows),'up':sum(x['actual']>0 for x in rows)/len(rows)} for h in range(1,6) if (rows:=[x for x in checks if x['h']==h])], 'count':len(checks),'latest':checks[-10:],
            'mae':sum(abs(c['actual']-c['estimate']) for c in checks)/len(checks) if checks else None,
            'baseline':sum(abs(c['actual']) for c in checks)/len(checks) if checks else None}
