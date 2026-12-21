import pandas as pd
# Event dates are anchors, not causal labels; returns are calculated from the retrieved series.
EVENTS=[('2008-09-15','Lehman Brothers bankruptcy','Global financial crisis','https://www.federalreservehistory.org/essays/lehman-brothers'),('2016-11-08','Demonetisation announcement (after close)','Currency policy','https://pib.gov.in'),('2017-07-01','GST implementation','Tax policy','https://www.gst.gov.in'),('2019-09-20','Corporate tax reduction announcement','Tax policy','https://pib.gov.in'),('2020-03-24','Nationwide lockdown announcement (after close)','Public policy','https://pib.gov.in'),('2024-06-04','Lok Sabha election results','Election','https://results.eci.gov.in')]

def event_study(d,m,extra=()):
    out=[]
    for date,name,kind,url in EVENTS+list(extra):
        t=pd.Timestamp(date); after='after close' in name
        # first session on/after date, strictly after for after-close announcements.
        pos=d.index.searchsorted(t,side='right' if after else 'left')
        if pos<1 or pos>=len(d) or (d.index[pos]-t).days>7: continue
        base=d.index[pos-1]; row={'date':date,'name':name,'kind':kind,'source':url,'session':str(d.index[pos].date()),'returns':{}}
        for h in [1,5,20]:
            end=pos+h-1
            if end>=len(d): continue
            stop=d.index[end]; stock=float(d.close.iloc[end]/d.close.iloc[pos-1]-1)
            bench=float(m.loc[stop,'close']/m.loc[base,'close']-1) if m is not None and base in m.index and stop in m.index else None
            row['returns'][str(h)]={'stock':stock,'market':bench,'excess':stock-bench if bench is not None else None}
        out.append(row)
    return out
