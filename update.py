import json,re,datetime,pathlib,time,urllib.robotparser,urllib.parse
import os
import requests
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
ROOT=pathlib.Path(__file__).parent
NOW=datetime.datetime.now(datetime.timezone.utc).isoformat(); DAY=NOW[:10]
UA='KFS-Live-Data/2.4'; S=requests.Session(); S.headers['User-Agent']=UA

# Retry temporary failures only. Respect access denials and crawl rules.
S.mount('https://', requests.adapters.HTTPAdapter(max_retries=Retry(
 total=2, backoff_factor=1, status_forcelist=(502,503,504),
 allowed_methods={'GET'},raise_on_status=False)))

def load(name,default):
 p=ROOT/name; return json.loads(p.read_text()) if p.exists() else default

def save(name,data):
 p=ROOT/name; tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n'); tmp.replace(p)

def fetch(url):
 u=urllib.parse.urlsplit(url); robots=u.scheme+'://'+u.netloc+'/robots.txt'; r=S.get(robots,timeout=15)
 if r.status_code!=404:
  r.raise_for_status(); rp=urllib.robotparser.RobotFileParser(); rp.parse(r.text.splitlines())
  if not rp.can_fetch(UA,url): raise ValueError('robots.txt disallows access')
  time.sleep(max(1,rp.crawl_delay(UA) or 1))
 r=S.get(url,timeout=25); r.raise_for_status(); return BeautifulSoup(r.text,'html.parser')

TITLE=re.compile(r'(?:Kung\s*Fu\s*Saga\s*[-–:]?\s*)?(\d[\d.,]*)\s*(?:Elmas|Diamonds?)',re.I)
MONEY=re.compile(r'(?:(USD|EUR|TRY|[$€₺])\s*(\d[\d.,]*)|(\d[\d.,]*)\s*(TL|TRY|USD|EUR|[$€₺]))',re.I)
def number(s):
 if ',' in s and '.' in s: return float(s.replace('.','').replace(',','.')) if s.rfind(',')>s.rfind('.') else float(s.replace(',','')) if s.count('.')==1 else float(s.replace('.','',s.count('.')-1))
 sep=',' if ',' in s else '.'
 if sep in s:
  a,b=s.rsplit(sep,1); return float(a.replace(sep,'')+'.'+b) if len(b)<=2 else float(s.replace(sep,''))
 return float(s)
def stock_status(t):
 if re.search(r'stok(?:ta|lar[ıi]|u)?\s*[:\-]?\s*(?:tükendi|yok|kalmadı|bulunmuyor|mevcut değil|değil|0\b)|out of stock|sold out|tükendi|tedarik aşamasında|not in stock',t,re.I):
  return 'out_of_stock'
 if re.search(r'\bstokta\b(?!\s*(?:görünenler|olunca|var mı))|\bin stock\b',t,re.I):
  return 'in_stock'
 return 'unknown'

def products(obj):
 if isinstance(obj,list):
  for child in obj: yield from products(child)
 elif isinstance(obj,dict):
  if obj.get('@type')=='Product': yield obj
  for child in obj.values(): yield from products(child)

def prices(s,src,rates):
 rows=legacy_prices(s,src,rates) if src[0]=='EPN Game' else card_prices(s,src,rates)
 for script in s.select('script[type="application/ld+json"]'):
  try: data=json.loads(script.string or '')
  except ValueError: continue
  for p in products(data):
   title=str(p.get('name',''))
   m=TITLE.search(title)
   if not m or not re.search(r'kung\s*fu\s*saga',title,re.I): continue
   qty=int(re.sub(r'\D','',m[1]))
   offer=p.get('offers')
   if not isinstance(offer,dict) or offer.get('@type')!='Offer': continue
   try: amount=round(float(offer['price']),2)
   except (KeyError,ValueError,TypeError): continue
   state=str(offer.get('availability')).split('/')[-1]
   for row in rows:
    if (qty,amount,offer.get('priceCurrency'))!=(row['diamonds'],row['price'],row['currency']): continue
    if state in ('OutOfStock','SoldOut','Discontinued','PreOrder','BackOrder'): row['stock']='out_of_stock'
    elif state=='InStock' and row['stock']=='unknown': row['stock']='in_stock'
 return rows

def split_prices(items):
 verified,other=[],[]
 for r in items:
  ok=not r['stale'] and r['stock']=='in_stock' and (r['price_try'] or 0)>0
  (verified if ok else other).append(r)
 return verified,other

def card_prices(s,src,rates):
 name,url,region=src; out={}
 if not re.search(r'kung\s*fu\s*saga',s.get_text(' ',strip=True),re.I): return []
 for el in s.find_all(['h1','h2','h3','h4','h5','a','span','div','td','label','button','p']):
  text=el.get_text(' ',strip=True)
  m=TITLE.match(text)
  if not m or len(text)>650: continue
  qty=int(re.sub(r'\D','',m[1]))
  if qty not in {66,330,740,1400,2160,3580,7080,15380,38980}: continue
  for block in [el,*list(el.parents)[:6]]:
   t=block.get_text(' ',strip=True)
   if len(t)>1200 or len({re.sub(r'\D','',x[1]) for x in TITLE.finditer(t)})>1: break
   vals=[]
   for v in MONEY.finditer(t):
    cur={'TL':'TRY','₺':'TRY','$':'USD','€':'EUR'}.get((v[1] or v[4]).upper(),(v[1] or v[4]).upper())
    try: vals.append((number(v[2] or v[3]),cur))
    except ValueError: pass
   if not vals: continue
   amount,cur=vals[0]; old=None
   if len(set(vals))>1:
    if name=='Epindigital' and len(vals)==2 and vals[1][1]==cur and vals[1][0]>amount: old=vals[1][0]
    elif name in ('Inovapin','Noepin') and len(vals)==2 and vals[1][1]==cur and vals[1][0]>amount: old=vals[1][0]
    else: break
   stock=stock_status(t)
   # A purchase button is not proof of stock.
   rate=rates.get(cur); tl=round(amount*rate,2) if rate else None
   if amount>0:
    row={'seller':name,'source':url,'diamonds':qty,'region':region,'stock':stock,'price':amount,'currency':cur,'price_try':tl,'try_per_diamond':round(tl/qty,6) if tl else None,'old_price':old,'discount_pct':round(100*(old-amount)/old,2) if old else None,'observed_at':NOW}
    score=(stock=='out_of_stock',stock!='unknown',old is not None)
    if re.search(r'\bGlobal\b',text,re.I): row['region']='Global'
    elif re.search(r'\bTR\b|yalnızca Türkiye',text,re.I): row['region']='TR'
    key=(qty,row['region'])
    if key not in out or score>out[key][0]: out[key]=(score,row)
   # Continue to the product card to capture stock, but not another product.
 return [v[1] for v in out.values()]

def legacy_prices(s,src,rates):
 name,url,region=src; out={}
 for el in s.find_all(['h1','h2','h3','h4','h5','a','span','div','td']):
  t=el.get_text(' ',strip=True); m=TITLE.fullmatch(t) or re.fullmatch(TITLE.pattern+r'\s*[-–]?\s*(?:Global|TR|Türkiye|Onaylı Satıcı)',t,re.I)
  if not m: continue
  if not re.search(r'kung\s*fu\s*saga',t,re.I) and name!='UlasGame': continue
  qty=int(re.sub(r'\D','',m[1])); p=el
  for _ in range(5):
   if p is None: break
   text=p.get_text(' ',strip=True); matches=list(TITLE.finditer(text)); vals=list(MONEY.finditer(text))
   if len({re.sub(r'\D','',x[1]) for x in matches})>1: break
   if vals and len(text)<1000:
    reg='Global' if re.search(r'\bglobal\b',text,re.I) else 'TR' if re.search(r'yalnızca Türkiye|Türkiye için geçerli',text,re.I) else region
    stock=stock_status(text)
    parsed=[]
    for v in vals:
     cur=(v[1] or v[4]).upper(); cur={'TL':'TRY','₺':'TRY','$':'USD','€':'EUR'}.get(cur,cur)
     try: parsed.append((number(v[2] or v[3]),cur))
     except ValueError: pass
    if not parsed: break
    if len({v[1] for v in parsed})>1: break
    amount,cur=parsed[0]; old=None
    # Only explicit discount or crossed-out old price is accepted.
    if len(parsed)>1 and parsed[1][1]==cur and re.search(r'%|indirim|discount',text,re.I) and parsed[1][0]>amount: old=parsed[1][0]
    elif len(set(parsed))>1: break
    rate=rates.get(cur); tl=round(amount*rate,2) if rate else None
    if amount>0 and qty>0: out[(qty,reg)]={'seller':name,'source':url,'diamonds':qty,'region':reg,'stock':stock,'price':amount,'currency':cur,'price_try':tl,'try_per_diamond':round(tl/qty,6) if tl else None,'old_price':old,'discount_pct':round(100*(old-amount)/old,2) if old else None,'observed_at':NOW}
    break
   p=p.parent
 return list(out.values())
def failure_reason(exc):
 response=getattr(exc,'response',None)
 status=getattr(response,'status_code',None)
 if status==403: return 'access_denied'
 if status==404: return 'not_found'
 if status==429: return 'rate_limited'
 if status and status>=500: return 'service_unavailable'
 if isinstance(exc, requests.RequestException): return 'network_error'
 if 'robots.txt' in str(exc): return 'robots_disallowed'
 if str(exc)=='No records parsed': return 'no_records'
 return 'unexpected_error'

def ucn_codes(s,src):
 name,url,trust=src
 result={}
 for table in s.select('table'):
  heading=table.find_previous(['h2','h3'])
  if not heading or heading.get_text(' ',strip=True).lower()!='new gift codes for kung fu saga': continue
  if [th.get_text(strip=True).upper() for th in table.select('thead th')]!=['CODE','REWARDS']: continue
  for tr in table.select('tbody tr'):
   cells=tr.find_all('td',recursive=False)
   if len(cells)!=2: continue
   code=cells[0].get_text(strip=True)
   if not re.fullmatch(r'[A-Za-z0-9_-]{4,32}',code): continue
   expired=tr.select_one('del,s,strike') or 'expired' in tr.get_text().lower()
   result[code]=dict(code=code,source=url,publisher=name,trust=trust,
     status='reported_expired' if expired else 'reported_active',
     region='unknown',expires_at=None,observed_at=NOW)
 return list(result.values())

def codes(s,src):
 if src[0]=='UCNGame': return ucn_codes(s,src)
 name,url,trust=src; out=[]; status=None
 for el in s.select('h2,h3,h4,h5,p,li'):
  t=el.get_text(' ',strip=True)
  if el.name=='p':
   continue
  if el.name!='li':
   status='reported_expired' if re.search(r'expired|invalid',t,re.I) and re.search(r'code',t,re.I) else 'reported_active' if re.fullmatch(r'(?:(?:working|active|new|latest|kung fu saga|gift|redeem)\s+)*codes\s*:?\s*',t,re.I) else None; continue
  if not status or not el.find_parent(['ul','ol']): continue
  token=el.find(['code','strong','b','del','s']); token=token.get_text(strip=True) if token else re.split(r'\s|[=:–—]',t)[0]
  if re.fullmatch(r'[A-Za-z0-9]{4,32}',token) and (re.fullmatch(r'[A-Za-z0-9]{4,32}(?:\s*\(New!\))?',t,re.I) or re.match(r'^[A-Za-z0-9]{4,32}\s*[=:–—]',t) or el.select_one('del,s,strike')): out.append({'code':token,'source':url,'publisher':name,'trust':trust,'status':'reported_expired' if el.select_one('del,s,strike') else status,'region':'unknown','expires_at':None,'observed_at':NOW})
 return out

def reviewed_codes(cfg,src):
 # Separately reviewed public search evidence, never direct access success.
 review=cfg.get('web_reviews',{}).get(src[0],{})
 if review.get('source')!=src[1] or review.get('method')!='public_web_search': return []
 try:
  observed=datetime.datetime.fromisoformat(review['checked_at'].replace('Z','+00:00'))
  now=datetime.datetime.fromisoformat(NOW)
  age=(now-observed).total_seconds()
  page_day=datetime.date.fromisoformat(review['page_checked_on'])
  page_age=(now.date()-page_day).days
  if not 0<=age<=86400 or not 0<=page_age<=2: return []
 except (KeyError,ValueError,TypeError,AttributeError): return []
 out={}
 for item in review.get('items',[]):
  code=item.get('code',''); status=item.get('status')
  if not re.fullmatch(r'[A-Za-z0-9_-]{4,32}',code) or status not in ('reported_active','reported_expired'): continue
  out[code]=dict(code=code,source=src[1],publisher=src[0],trust=src[2],status=status,
    region='unknown',expires_at=None,observed_at=review['checked_at'],
    method='public_web_search',source_added_at=item.get('source_added_at'))
 return list(out.values())

def merge_codes(rows):
 groups={}
 for r in rows: groups.setdefault(r['code'],[]).append(r)
 return [{'code':k,'status':next(iter(st)) if len(st:={r['status'] for r in v if not r.get('stale')})==1 else 'conflicting_reports' if st else 'unverified_stale','sources':v,'region':'unknown','expires_at':None,'source_count':len({r['source'] for r in v}), 'fresh_source_count':len({r['source'] for r in v if not r.get('stale')}), 'verified_in_game':False} for k,v in sorted(groups.items())]

def run():
 cfg=load('sources.json',{}); fx=load('fx.json',{'rates':{'TRY':1}})
 track_prices=cfg.get('track_prices',True)
 if not track_prices:
  sellers=[{'name':name,'url':url,'region':region} for name,url,region in cfg['prices']]
  save('sellers.json',{'items':sellers})
  save('prices.json',{'mode':'directory','items':[],'raw_items':[],'sellers':sellers})
  save('history.json',[])
  save('fx.json',{})
 try:
  if not track_prices: raise RuntimeError('Price tracking disabled')
  r=S.get('https://api.frankfurter.dev/v1/latest?base=TRY&symbols=USD,EUR,GBP',timeout=20); r.raise_for_status(); j=r.json(); fx={'date':j['date'],'rates':{'TRY':1,**{k:1/v for k,v in j['rates'].items() if v>0}},'source':r.url}; save('fx.json',fx)
 except Exception: pass
 report={'environment':'github-actions' if os.getenv('GITHUB_ACTIONS') else 'local','version':'2.5','checked_at':NOW,'checks':[]}; history=load('history.json',[])
 previous_report=load('report.json',{})
 for kind in (['prices','codes'] if track_prices else ['codes']):
  old=load(kind+'.json',{'raw_items':[]}); rows=old.get('raw_items',[]); success=False; reviewed_keys=set()
  if kind=='prices': rows=[r for r in rows if r['source'] in {src[1] for src in cfg[kind]}]
  for src in cfg[kind]:
   last_attempt=None; deferred=False
   if src[0]=='MrGuider':
    prior_check=next((c for c in previous_report.get('checks',[]) if c.get('source')==src[1]),{})
    last_attempt=prior_check.get('direct_attempt_at') or (previous_report.get('checked_at') if prior_check else None)
    try: deferred=0<=(datetime.datetime.fromisoformat(NOW)-datetime.datetime.fromisoformat(last_attempt)).total_seconds()<86400
    except (TypeError,ValueError): pass
   try:
    if deferred: raise RuntimeError('Daily direct request cooldown')
    if src[0]=='MrGuider': last_attempt=NOW
    page=fetch(src[1]); found=prices(page,src,fx['rates']) if kind=='prices' else codes(page,src)
    pending=[]
    if src[0]=='Inovapin':
     pending=[int(n) for n in re.findall(r'Kung\s*Fu\s*Saga\s+(\d+)\s+Elmas[^₺]{0,35}?\b0[.,]00\s+TL\s+Tedarik Aşamasında',page.get_text(' ',strip=True),re.I)]
    if not found and not pending: raise ValueError('No records parsed')
    keys={r['code'] for r in found} if kind=='codes' else set(); rows=[r for r in rows if r['source']!=src[1] or (kind=='codes' and r['code'] not in keys) or (kind=='prices' and (r['diamonds'],r['region']) not in {(f['diamonds'],f['region']) for f in found})]+found; success=True; report['checks'].append({'source':src[1],'name':src[0],'kind':kind,'ok':True,'count':len(found), 'pending_diamonds':pending})
   except Exception as e:
    check={'source':src[1],'name':src[0],'kind':kind,'ok':False,'reason':failure_reason(e),'error':str(e)[:200]}
    if deferred: check['reason']='daily_cooldown'
    report['checks'].append(check)
    if kind=='codes':
     reviewed=reviewed_codes(cfg,src)
     if reviewed:
      keys={r['code'] for r in reviewed}
      rows=[r for r in rows if r['source']!=src[1] or r['code'] not in keys]+reviewed
      reviewed_keys.update((r['source'],r['code']) for r in reviewed)
      check['web_review']={'method':'public_web_search','checked_at':reviewed[0]['observed_at'],'count':len(reviewed)}
      success=True
   if src[0]=='MrGuider': report['checks'][-1]['direct_attempt_at']=last_attempt
  for r in rows: r['stale']=(r['source'],r.get('code')) not in reviewed_keys if r.get('method')=='public_web_search' else r['observed_at']!=NOW
  items=merge_codes(rows) if kind=='codes' else sorted(rows,key=lambda r:(r['region'],r['diamonds'],r['stale'],r['stock']!='in_stock',r['price_try'] is None,r['price_try'] or float('inf')))
  payload={'checked_at':NOW,'last_success_at':NOW if success else old.get('last_success_at'),'raw_items':rows,'items':items,'fx_date':fx.get('date') if kind=='prices' else None}
  if kind=='codes':
   previous={r['code']:r for r in old.get('items',[])}
   for item in items:
    prior=previous.get(item['code'],{})
    observations=[r['observed_at'] for r in item['sources'] if r.get('observed_at')]
    item['first_seen_at']=prior.get('first_seen_at') or min(observations,default=NOW)
    item['published_at']=prior.get('published_at')
    item['newly_discovered']=bool(previous) and item['code'] not in previous
    item['publication_age']='unknown'
    active_sources={r['source'] for r in item['sources'] if not r.get('stale') and r['status']=='reported_active'}
    expired_sources={r['source'] for r in item['sources'] if not r.get('stale') and r['status']=='reported_expired'}
    item['cross_checked']=len(active_sources)>=2 and not expired_sources
    item['active_source_count']=len(active_sources)
    item['expired_source_count']=len(expired_sources)
    if item['code'] in {'11Nov','12Dec','7grmcbiii3nr','minuw6j4mlma'}:
     item['verified_in_game']=True
     item['verified_at']='2026-12-19'
    item['discovered_at']=prior.get('discovered_at') or (item['first_seen_at'] if item['newly_discovered'] else None)
   items.sort(key=lambda r:(not r['newly_discovered'],r['status']!='reported_active',r['code']))
   payload['newly_discovered_items']=[r for r in items if r['newly_discovered']]
   payload['active_items']=[r for r in items if r['status']=='reported_active']
   payload['expired_items']=[r for r in items if r['status']=='reported_expired']
   payload['conflicting_items']=[r for r in items if r['status']=='conflicting_reports']
   payload['stale_items']=[r for r in items if r['status']=='unverified_stale']
  if kind=='prices':
   verified,other=split_prices(items)
   for check in report['checks']:
    source_rows=[r for r in items if r['source']==check['source']]
    check['verified']=sum(r['source']==check['source'] for r in verified)
    check['last_seen']=max((r['observed_at'] for r in source_rows),default=None)
   payload['stock_unknown']=[r for r in other if not r['stale'] and r['stock']=='unknown']
   payload['out_of_stock']=[r for r in other if not r['stale'] and r['stock']=='out_of_stock']
   payload['source_checks']=list(report['checks'])
   payload.update(items=verified,verified_in_stock_items=verified,unverified_items=other)
   report['prices']={'fresh':sum(not r['stale'] for r in items),'verified':len(verified),'stale':sum(r['stale'] for r in items)}
  save(kind+'.json',payload)
  if kind=='prices':
   fresh=[{'day':DAY,**r} for r in rows if not r['stale']]
   def identity(r): return tuple(r.get(k) for k in ('day','source','diamonds','region'))
   keys={identity(r) for r in fresh}
   history=[r for r in history if identity(r) not in keys]+fresh
   save('history.json',history[-20000:])
 # Discovery via public search feed; candidates never auto-enabled.
 candidates=load('discovery.json',{'items':[]}); found=[]
 report['discovery']='enabled' if os.getenv('KFS_SKIP_DISCOVERY')!='1' else 'skipped'
 for domain in (cfg['discovery_domains'] if report['discovery']=='enabled' else []):
  try:
   q='site:'+domain+' "Kung Fu Saga"'; r=S.get('https://www.bing.com/search',params={'q':q,'format':'rss'},timeout=10); r.raise_for_status(); xml=BeautifulSoup(r.content,'xml')
   for item in xml.find_all('item')[:3]:
    link=item.find('link'); url=link.get_text(strip=True) if link else ''; host=urllib.parse.urlsplit(url).hostname or ''
    if host==domain or host.endswith('.'+domain): found.append({'url':url,'domain':domain,'status':'review_required'})
  except Exception: continue
 if found: candidates={'items':list({r['url']:r for r in candidates['items']+found}.values()),'checked_at':NOW}
 report['summary']={'successful':sum(c['ok'] for c in report['checks']),'failed':sum(not c['ok'] for c in report['checks'])}; save('discovery.json',candidates)
 report['status']='partial' if report['summary']['failed'] else 'complete'
 save('report.json',report)
 for check in report['checks']:
  if not check['ok']: print('::warning::',check['name'],check['reason'])
 if track_prices and not report['prices']['verified']: print('::warning::No verified offers')
if __name__=='__main__': run()

