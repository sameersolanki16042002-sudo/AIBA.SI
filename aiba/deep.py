import re, json, io, csv, math
from datetime import date
from . import sources as s, fundamentals as f
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

def metrics(block):
    sections=block.get('sections',{})
    by={k:{v['period']:v for v in rows} for k,rows in sections.items()}
    out=[]; flags=[]
    for day,i in sorted(by.get('income',{}).items(),reverse=True):
        b=by.get('balance',{}).get(day,{})
        c=by.get('cashflow',{}).get(day,{})
        prev=next((v for k,v in by.get('balance',{}).items() if 350<=(date.fromisoformat(day)-date.fromisoformat(k)).days<=380),{})
        def avg(key):
            x,y=b.get(key),prev.get(key)
            if x and y and min(x,y)>0:return (x+y)/2
        def capital(row):
            if row.get('TotalAssets') is not None and row.get('CurrentLiabilities') is not None:return row['TotalAssets']-row['CurrentLiabilities']
        x,y=capital(b),capital(prev)
        profit=i.get('NetIncome'); op=i.get('OperatingIncome'); cf=c.get('OperatingCashFlow')
        cover=f.ratio(op,i.get('InterestExpense'))
        out.append([day,f.ratio(profit,avg('StockholdersEquity')),f.ratio(op,(x+y)/2 if x and y and min(x,y)>0 else None),cover,f.ratio(cf,profit)])
        if profit and profit>0 and cf is not None and cf<0: flags.append(day+' • Positive earnings with negative operating cash flow')
        if cover is not None and cover<1:flags.append(day+' • Operating profit below interest expense')
        if b.get('StockholdersEquity',1) is not None and b.get('StockholdersEquity',1)<=0:flags.append(day+' • Non-positive equity')
    return out,flags

topics={'Audit opinion':'qualified opinion|adverse opinion|disclaimer of opinion|unmodified opinion|true and fair view','Management & background':'appointed as|years of experience|board of directors|managing director','Related parties':'related party|related parties|key managerial personnel','Notes to accounts':'contingent liabilit|accounting polic|notes to the financial|impairment','Risk disclosures':'material uncertainty|going concern|fraud|internal financial control|litigation','Ownership':'encumbrance|pledged|promoter holding|foreign portfolio investor','Business outlook':'management discussion|business outlook|capital expenditure|revenue growth'}
def extract(pages):
    chunks=[]
    for n,p in enumerate(pages,1):
        clean=' '.join(p.split())
        chunks.extend((n,clean[j:j+520]) for j in range(0,len(clean),410) if clean[j:j+520].strip())
        if len(chunks)>5500:break
    if not chunks:raise ValueError('No readable text. Use a text PDF or paste a transcript.')
    result={}
    for name,pat in topics.items():
        matches=[(n,t) for n,t in chunks if re.search(pat,t,re.I)]
        if not matches:continue
        matrix=TfidfVectorizer(stop_words='english',max_features=12000).fit_transform([pat.replace('|',' ')]+[t for n,t in matches])
        scores=linear_kernel(matrix[:1],matrix[1:])[0]
        result[name]=[matches[j] for j in scores.argsort()[::-1][:3]]
    return result

def sentiment(items):
    pos=['profit rises','growth','wins order','upgrade','beats estimates','record profit','gains','surges','expansion']
    neg=['loss widens','decline','downgrade','misses estimates','fraud','falls','slumps','penalty','default']
    titles=list(dict.fromkeys(h['title'] for feed in items for h in feed.get('items',[])))
    if not titles:return []
    from sklearn.linear_model import LogisticRegression
    vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5))
    model=LogisticRegression().fit(vec.fit_transform(pos+neg),[1]*len(pos)+[0]*len(neg))
    return [[title,'Positive' if p>.54 else 'Negative' if p<.46 else 'Unclear'] for title,p in zip(titles,model.predict_proba(vec.transform(titles))[:,1])]

def ownership(body):
    rows=[];seen=set()
    for r in csv.DictReader(io.StringIO(body)):
        day=date.fromisoformat(r['period'])
        if day>date.today() or day in seen:raise ValueError('Duplicate or future date')
        seen.add(day)
        vals=[float(r[k]) if r[k].strip() else None for k in ['promoter','fii','dii','pledged_of_promoter']]
        if not any(x is not None for x in vals) or any(x is not None and not 0<=x<=100 for x in vals) or sum(x or 0 for x in vals[:3])>100.05:raise ValueError('Check ownership percentages')
        rows.append([str(day),*vals])
    if not 1<=len(rows)<=160:raise ValueError('Use 1–160 periods')
    return sorted(rows,reverse=True)

def enrich(r):
    info=r['fundamentals']['info']
    r['analysis']={k:metrics(r[k]) for k in ('fundamentals','imported_financials') if r.get(k)}
    r['tone']=sentiment((r.get('company_news') or [])[:1])
    r['leaders']=info.get('leaders',[])
    r['evidence']={}
    for kind in ('ownership','report','events'):
        path=s.DATA/(r['symbol']+'.'+kind+'.json')
        if path.exists():r['evidence'][kind]=json.loads(path.read_text())
    return r
