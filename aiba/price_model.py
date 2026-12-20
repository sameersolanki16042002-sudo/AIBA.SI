"""Point-in-time close-to-close adjusted price research. No market claims without evaluation."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import TimeSeriesSplit
from .quant import features
from .intelligence import augment

HORIZONS=(1,2,3,4,5,30)

def price_features(d, market, sector=None,macro=None):
    x=features(d,market); c=d.close; r=c.pct_change(fill_method=None)
    for k in (2,3,10,120,252): x[f'return{k}']=c.pct_change(k,fill_method=None)
    x['overnight']=d.open/c.shift()-1
    x['intraday']=c/d.open-1
    x['vol5']=r.rolling(5).std(); x['vol10']=r.rolling(10).std()
    x['drawdown60']=c/c.rolling(60).max()-1
    x['volume5']=np.log1p(d.volume.rolling(5).mean())-np.log1p(d.volume.rolling(60).mean())
    if sector is not None:
        # Compute on native sector sessions, then align; never backfill.
        for k in (1,5,20,60): x[f'sector{k}']=sector.close.pct_change(k,fill_method=None).reindex(d.index)
        x['sector_relative20']=x.r20-x.sector20
    return augment(x,d,market,sector,macro)

def close_target(d,h):
    return d.close.shift(-h)/d.close-1

def candidate(name):
    if name=='ridge': return make_pipeline(SimpleImputer(strategy='constant',fill_value=0,add_indicator=True),StandardScaler(),Ridge(alpha=100))
    if name=='historical_analog': return make_pipeline(SimpleImputer(strategy='constant',fill_value=0,add_indicator=True),StandardScaler(),KNeighborsRegressor(n_neighbors=50,weights='distance',algorithm='brute',n_jobs=1))
    if name=='ridge_strong': return make_pipeline(SimpleImputer(strategy='constant',fill_value=0,add_indicator=True),StandardScaler(),Ridge(alpha=1000))
    return HistGradientBoostingRegressor(max_iter=50,max_leaf_nodes=7,l2_regularization=5,min_samples_leaf=45,random_state=42)

def predict(name,X,y,Z):
    if name=='unchanged': return np.zeros(len(Z))
    if name=='historical_mean': return np.full(len(Z),y.mean())
    model=candidate(name); model.fit(X,y); return model.predict(Z)

def price_forecast(d,market,h,sector=None,stale=False,macro=None):
    if h not in HORIZONS: raise ValueError('Unsupported horizon')
    x=price_features(d,market,sector,macro)
    # Optional features may be missing. Require core price and benchmark inputs.
    core=['r1','r5','r20','r60','vol20','market5','market20']
    usable=x[core].notna().all(axis=1)
    target=close_target(d,h)
    v=x.loc[usable].join(target.rename('target')).dropna(subset=['target'])
    n=len(v); end=int(n*.8); dev_end=end-h
    if n<700 or not usable.iloc[-1] or market.index[-1]!=d.index[-1]:
        return {'status':'insufficient','reason':'Need 700 aligned labelled sessions and a matching latest benchmark session.'}
    X=v.drop(columns='target').to_numpy(); y=v.target.to_numpy(); latest=x.iloc[[-1]].to_numpy()
    names=('unchanged','historical_mean','ridge','ridge_strong','historical_analog','histogram_boosting')
    oof={name:[] for name in names}; actual=[]
    for tr,va in TimeSeriesSplit(n_splits=4,gap=h).split(X[:dev_end]):
        # Evaluate disjoint holding intervals within each fold.
        va=va[::h]; actual.extend(y[va]);
        for name in names: oof[name].extend(predict(name,X[tr],y[tr],X[va]))
    actual=np.asarray(actual)
    scores={name:float(np.mean(np.abs(actual-np.asarray(oof[name])))) for name in names}
    chosen=min(names,key=lambda name:scores[name]); errors=actual-np.asarray(oof[chosen]); lo,hi=np.quantile(errors,[.1,.9]);
    ix=np.arange(end,n,h); truth=y[ix]; pred=predict(chosen,X[:dev_end],y[:dev_end],X[ix]);
    mae=float(np.mean(abs(truth-pred))); base=float(np.mean(abs(truth))); rmse=float(np.sqrt(np.mean((truth-pred)**2))); base_rmse=float(np.sqrt(np.mean(truth**2))); coverage=float(np.mean((truth>=pred+lo)&(truth<=pred+hi)))
    directional=float(np.mean(np.sign(pred)==np.sign(truth))); direction_base=float(np.mean(truth>0))
    mean_base=float(np.mean(np.abs(truth-y[:dev_end].mean())))
    passed=bool(mae<mean_base and chosen not in ('unchanged','historical_mean') and len(ix)>=40 and len(errors)>=40 and mae<base and rmse<base_rmse and coverage>=.70 and not stale)
    # Freeze candidate selection before holdout, then refit same method on all known labels.
    estimate=float(predict(chosen,X,y,latest)[0]); lower=float(max(-.999,estimate+lo)); upper=float(max(lower,estimate+hi)); ref=float(d.close.iloc[-1]);
    return {'status':'evaluated','model':chosen,'gate':passed,'stale':bool(stale),'reference':ref,'return':estimate,'price':ref*(1+estimate),'low_return':lower,'high_return':upper,'low_price':ref*(1+lower),'high_price':ref*(1+upper),'mae':mae,'baseline_mae':base,'historical_mean_baseline_mae':mean_base,'rmse':rmse,'baseline_rmse':base_rmse,'interval_coverage':coverage,'directional_accuracy':directional,'always_up_accuracy':direction_base,'holdout_n':len(ix),'calibration_n':len(errors),'train_n':n,'development_n':dev_end,'first_date':str(v.index[0].date()),'test_start':str(v.index[ix[0]].date()),'test_end':str(v.index[ix[-1]].date()),'cv_mae':scores,'sector_features':sector is not None and bool(x.filter(regex='^sector').notna().any().any()),'note':'Adjusted close-to-close estimate, not an executable quote. Approximate 80% empirical residual interval; not a guarantee. Return model is separate from next-open net profit classifier.'}
