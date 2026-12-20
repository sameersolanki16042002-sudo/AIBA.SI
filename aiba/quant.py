import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit

FEATURES=['r1','r5','r20','r60','vol20','vol60','ma20','ma60','rsi','range','volume','market5','market20','relative20']

def features(d,market):
    c=d.close; r=c.pct_change(); x=pd.DataFrame(index=d.index)
    for k in [1,5,20,60]: x[f'r{k}']=c.pct_change(k)
    for k in [20,60]:
        x[f'vol{k}']=r.rolling(k).std()*np.sqrt(252); x[f'ma{k}']=c/c.rolling(k).mean()-1
    gain=r.clip(lower=0).rolling(14).mean(); loss=(-r.clip(upper=0)).rolling(14).mean()
    x['rsi']=100*gain/(gain+loss).replace(0,np.nan)
    x['range']=(d.high-d.low)/c; x['volume']=np.log1p(d.volume)-np.log1p(d.volume.rolling(20).median())
    # Do not fill missing benchmark sessions with future values.
    m=market.close.reindex(d.index)
    x['market5']=m.pct_change(5,fill_method=None); x['market20']=m.pct_change(20,fill_method=None); x['relative20']=x.r20-x.market20
    return x.replace([np.inf,-np.inf],np.nan)

def labels(d,h,cost):
    # Signal after close t, enter next open, exit close t+h.
    return d.close.shift(-h)/d.open.shift(-1)-1-cost

def models():
    return [make_pipeline(StandardScaler(),LogisticRegression(C=.3,max_iter=400)),HistGradientBoostingClassifier(max_iter=70,max_leaf_nodes=9,l2_regularization=3,min_samples_leaf=35,random_state=42)]

def fit_predict(x,y,z):
    if len(np.unique(y))<2: raise ValueError('Training sample has only one outcome class.')
    ps=[]
    for model in models():
        model.fit(x,y); ps.append(model.predict_proba(z)[:,1])
    return np.mean(ps,axis=0)

def forecast(d,market,h,cost=.003,sector=None,macro=None):
    from .intelligence import augment
    from sklearn.impute import SimpleImputer
    x=augment(features(d,market),d,market,sector,macro); ret=labels(d,h,cost)
    v=x.join(ret.rename('net')).dropna(subset=FEATURES+['net']); n=len(v)
    if n<700 or x[FEATURES].iloc[-1].isna().any(): return {'horizon':h,'status':'insufficient','reason':'Need at least 700 aligned labelled observations and complete latest features.'}
    X=v.drop(columns="net").fillna(0).to_numpy(); y=(v.net>0).astype(int).to_numpy(); net=v.net.to_numpy()
    # Date-index purge, not just row count: h rows is conservative when data have gaps.
    boundary=int(n*.8); dev_end=boundary-h; dev_X=X[:dev_end]; dev_y=y[:dev_end]
    oof=[]; outcomes=[]
    try:
        for tr,va in TimeSeriesSplit(n_splits=4,gap=h).split(dev_X):
            oof.extend(fit_predict(dev_X[tr],dev_y[tr],dev_X[va])); outcomes.extend(dev_y[va])
        if len(set(outcomes))<2: raise ValueError('Calibration requires both outcomes')
        cal=LogisticRegression(C=10,max_iter=300).fit(np.asarray(oof).reshape(-1,1),outcomes)
        p=cal.predict_proba(fit_predict(dev_X,dev_y,X[boundary:]).reshape(-1,1))[:,1]
        yt=y[boundary:]; base=np.full(len(yt),dev_y.mean()); brier=float(brier_score_loss(yt,p)); base_brier=float(brier_score_loss(yt,base))
        # Non-overlapping trades for evaluation; date spacing conservative with missing rows.
        ix=np.arange(0,len(p),h); selected=ix[p[ix]>=.6]; realized=net[boundary:][selected]
        bins=[]
        for lo in np.arange(0,1,.2):
            mask=(p>=lo)&(p<(lo+.2) if lo<.8 else p<=1)
            if mask.any(): bins.append({'predicted':float(p[mask].mean()),'observed':float(yt[mask].mean()),'n':int(mask.sum())})
        # Holdout results are not used to tune the threshold or model. Retrain on all known labels.
        final=float(cal.predict_proba(fit_predict(X,y,x.iloc[[-1]].fillna(0).to_numpy()).reshape(-1,1))[0,1])
        # Empirical outcome distribution from comparable holdout probability bucket; no fictional target.
        near=np.abs(p-final)<=.10; sample=net[boundary:][near]; enough=len(sample)>=30
        quantiles=[float(a) for a in np.quantile(sample,[.1,.5,.9])] if enough else None
        passed=bool(brier<base_brier and len(selected)>=20 and realized.mean()>0 and len(yt[ix])>=30)
        return {'horizon':h,'status':'evaluated','probability':final,'validated_gate':passed,'brier':brier,'baseline_brier':base_brier,'log_loss':float(log_loss(yt,p,labels=[0,1])),'auc':float(roc_auc_score(yt,p)) if len(set(yt))==2 else None,'accuracy':float(((p>=.5)==yt).mean()),'test_n':len(yt),'nonoverlap_n':len(ix),'train_n':dev_end,'test_start':str(v.index[boundary].date()),'test_end':str(v.index[-1].date()),'cost':cost,'selected_n':len(selected),'selected_mean':float(realized.mean()) if len(realized) else None,'selected_win':float((realized>0).mean()) if len(realized) else None,'quantiles':quantiles,'quantile_n':len(sample),'calibration':bins,'note':'Research-only model estimate. Overlapping labels reduce effective sample size; calibration and holdout are historical, not future guarantees.'}
    except ValueError as e: return {'horizon':h,'status':'insufficient','reason':str(e)}

def stats(d,market):
    c=d.close; r=c.pct_change(); draw=c/c.cummax()-1; m=market.close.pct_change().rename('m') if market is not None else None
    beta=None
    if m is not None:
        a=pd.concat([r.rename('r'),m],axis=1).dropna().tail(252)
        if len(a)>30 and a.m.var()>0: beta=float(a.r.cov(a.m)/a.m.var())
    def ret(k): return float(c.iloc[-1]/c.iloc[-k-1]-1) if len(c)>k else None
    return {'latest':float(c.iloc[-1]),'latest_date':str(c.index[-1].date()),'first_date':str(c.index[0].date()),'observations':len(d),'years':(c.index[-1]-c.index[0]).days/365.25,'r1':ret(1),'r5':ret(5),'r20':ret(20),'r252':ret(252),'volatility':float(r.tail(252).std()*np.sqrt(252)) if len(r)>3 else None,'max_drawdown':float(draw.min()),'beta':beta,'ma50':float(c.tail(50).mean()) if len(c)>=50 else None,'ma200':float(c.tail(200).mean()) if len(c)>=200 else None}
