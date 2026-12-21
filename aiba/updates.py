"""Bounded on-demand market/news refresh for personal research, not a live tick feed."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import threading
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from . import sources
import pandas as pd

TTL = 900
MAX_XML = 2_000_000
TIMEOUT = 8
NEWS_LIMIT = 8
_cache_lock = threading.Lock()
_market_snapshot = None

def now():
    return datetime.now(timezone.utc).isoformat()

def google_url(query):
    return 'https://news.google.com/rss/search?' + urlencode(
        {'q': query, 'hl': 'en-IN', 'gl': 'IN', 'ceid': 'IN:en'})

MARKET_FEEDS = (
    ('India market headlines', google_url('India stock market NSE Nifty when:3d')),
    ('RBI press releases', 'https://rbi.org.in/pressreleases_rss.xml'),
    ('PIB government releases', 'https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1'),
)

def safe_link(value):
    if not value: return None
    try:
        u = urlsplit(value.strip())
        return value.strip() if u.scheme == 'https' and u.hostname and not u.username and not u.password else None
    except ValueError:
        return None

def parse_date(value):
    try:
        d = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        try: d = datetime.fromisoformat(value.replace('Z', '+00:00'))
        except (TypeError, ValueError, AttributeError): return None
    if d.tzinfo is None: return None
    return d.astimezone(timezone.utc).isoformat()

def parse_feed(body, source):
    # Ignore XML with custom DTD/entity definitions; only accept bounded public RSS.
    if len(body)>MAX_XML or b'<!DOCTYPE' in body.upper() or b'<!ENTITY' in body.upper():
        raise ValueError('Unsupported or oversized feed')
    root=ET.fromstring(body)
    if root.tag.rsplit('}',1)[-1].lower() not in {'rss','rdf'}:
        raise ValueError('Not an RSS feed')
    items=[]; seen=set()
    for node in root.findall('.//{*}item'):
        title=' '.join((node.findtext('{*}title') or '').split())[:350]
        url=safe_link(node.findtext('{*}link'))
        published=parse_date(node.findtext('{*}pubDate') or node.findtext('{*}date') or '')
        publisher=' '.join((node.findtext('{*}source') or source).split())[:150]
        if not title or not url or title.casefold() in seen: continue
        seen.add(title.casefold())
        items.append({'title':title,'url':url,'published_at':published,'publisher':publisher})
    items.sort(key=lambda item:item['published_at'] or '',reverse=True)
    return items[:NEWS_LIMIT]

def feed(source, url):
    try:
        request=Request(url,headers={'User-Agent':'AIBA-SI personal research RSS reader/0.5','Accept':'application/rss+xml, application/xml, text/xml'})
        with urlopen(request,timeout=TIMEOUT) as response:
            body=response.read(MAX_XML+1)
        items=parse_feed(body,source)
        items=[i for i in items if not i['published_at'] or i['published_at']<=now()]
        return {'source':source,'status':'retrieved' if items else 'empty','checked_at':now(),'newest_published_at':next((i['published_at'] for i in items if i['published_at']),None),'items':items}
    except Exception as e:
        return {'source':source,'status':'unavailable','checked_at':now(),'items':[],
                'detail':f'Feed unavailable ({type(e).__name__}).'}

def market_prices():
    try:
        d, meta=sources.get_prices('^NSEI',refresh=True)
        asof=str(d.index[-1].date())
        age=(pd.Timestamp.now(tz='Asia/Kolkata').date()-d.index[-1].date()).days
        status='cached_fallback' if meta.get('stale_fallback') else 'manual_import' if meta.get('kind')=='import' else 'stale' if age>4 or age<0 else 'retrieved'
        return {'symbol':'^NSEI','name':'Nifty 50','status':status,
                'latest_session':asof,'age_days':age,'adjusted_close':float(d.close.iloc[-1]),
                'source':meta.get('source','Unknown'),'checked_at':now()}
    except Exception as e:
        return {'symbol':'^NSEI','name':'Nifty 50','status':'unavailable','checked_at':now(),
                'detail':f'Market feed unavailable ({type(e).__name__}).'}

def refresh_market():
    # Snapshot is temporary on free hosting; all requests report what actually succeeded.
    global _market_snapshot
    started=now()
    with ThreadPoolExecutor(max_workers=4) as pool:
        p=pool.submit(market_prices)
        pending=[pool.submit(feed,*f) for f in MARKET_FEEDS]
        result={'started_at':started,'checked_at':now(),'market':p.result(),
                'feeds':[f.result() for f in pending]}
    result['checked_at']=now()
    states=[result['market']['status']]+[f['status'] for f in result['feeds']]
    result['status']='retrieved' if all(s=='retrieved' for s in states) else ('unavailable' if all(s=='unavailable' for s in states) else 'partial')
    with _cache_lock: _market_snapshot=(time.monotonic(),result)
    return result

def get_market(force=False):
    with _cache_lock: saved=_market_snapshot
    if not force and saved and time.monotonic()-saved[0]<TTL: return saved[1]
    return refresh_market()

def peek_market():
    with _cache_lock: saved=_market_snapshot
    if saved is None: return {'status':'not_checked'}
    return {**saved[1], 'refresh_due':time.monotonic()-saved[0]>=TTL}

def company_news(name, sector):
    feeds=[('Company news',google_url(f'"{name}" stock India when:7d'))]
    if sector and sector!='Unverified':
        feeds.append(('Sector news',google_url(f'"{sector}" India stocks when:7d')))
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending=[pool.submit(feed,*f) for f in feeds]
        return [f.result() for f in pending]
