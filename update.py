import json,re,datetime,pathlib,time,urllib.robotparser,urllib.parse
import requests
from bs4 import BeautifulSoup
ROOT=pathlib.Path(__file__).parent
NOW=datetime.datetime.now(datetime.timezone.utc).isoformat(); DAY=NOW[:10]
UA='KFS-Live-Data/2.2'; S=requests.Session(); S.headers['User-Agent']=UA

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
def prices(s,src,rates):
 # Keep the established EPN parser; other sources use bounded product blocks.
 if src[0] != 'EPN Game':
  return card_prices(s,src,rates)
 return legacy_prices(s,src,rates)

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
    elif name=='Inovapin' and len(vals)>=2 and vals[1][1]==cur and vals[1][0]>amount and re.search(r'%|indirim',t,re.I): old=vals[1][0]
    else: break
   stock='out_of_stock' if re.search(r'stok\s*(?:tükendi|yok)|out of stock|sold out',t,re.I) else 'in_stock' if re.search(r'\bstokta\b|\bin stock\b',t,re.I) else 'unknown'
   # A purchase button is not proof of stock.
   rate=rates.get(cur); tl=round(amount*rate,2) if rate else None
   if amount>0:
    row={'seller':name,'source':url,'diamonds':qty,'region':region,'stock':stock,'price':amount,'currency':cur,'price_try':tl,'try_per_diamond':round(tl/qty,6) if tl else None,'old_price':old,'discount_pct':round(100*(old-amount)/old,2) if old else None,'observed_at':NOW}
    score=(stock!='unknown',old is not None)
    if qty not in out or score>out[qty][0]: out[qty]=(score,row)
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
    stock='out_of_stock' if re.search(r'stok\s*(?:tükendi|yok)|out of stock|sold out|tükendi',text,re.I) else 'in_stock' if re.search(r'\bstokta\b|\bin stock\b',text,re.I) else 'unknown'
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
def codes(s,src):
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

def merge_codes(rows):
 groups={}
 for r in rows: groups.setdefault(r['code'],[]).append(r)
 return [{'code':k,'status':next(iter(st)) if len(st:={r['status'] for r in v if not r.get('stale')})==1 else 'conflicting_reports' if st else 'unverified_stale','sources':v,'region':'unknown','expires_at':None,'source_count':len({r['source'] for r in v}), 'fresh_source_count':len({r['source'] for r in v if not r.get('stale')}), 'verified_in_game':False} for k,v in sorted(groups.items())]

def run():
 cfg=load('sources.json',{}); fx=load('fx.json',{'rates':{'TRY':1}})
 try:
  r=S.get('https://api.frankfurter.dev/v1/latest?base=TRY&symbols=USD,EUR,GBP',timeout=20); r.raise_for_status(); j=r.json(); fx={'date':j['date'],'rates':{'TRY':1,**{k:1/v for k,v in j['rates'].items() if v>0}},'source':r.url}; save('fx.json',fx)
 except Exception: pass
 report={'version':'2.2','checked_at':NOW,'checks':[]}; history=load('history.json',[])
 for kind in ['prices','codes']:
  old=load(kind+'.json',{'raw_items':[]}); rows=old.get('raw_items',[]); success=False
  for src in cfg[kind]:
   try:
    page=fetch(src[1]); found=prices(page,src,fx['rates']) if kind=='prices' else codes(page,src)
    if not found: raise ValueError('No records parsed')
    keys={r['code'] for r in found} if kind=='codes' else set(); rows=[r for r in rows if r['source']!=src[1] or (kind=='codes' and r['code'] not in keys) or (kind=='prices' and (r['diamonds'],r['region']) not in {(f['diamonds'],f['region']) for f in found})]+found; success=True; report['checks'].append({'source':src[1],'ok':True,'count':len(found)})
   except Exception as e: report['checks'].append({'source':src[1],'ok':False,'error':str(e)[:200]})
  for r in rows: r['stale']=r['observed_at']!=NOW
  items=merge_codes(rows) if kind=='codes' else sorted(rows,key=lambda r:(r['region'],r['diamonds'],r['stale'],r['stock']!='in_stock',r['price_try'] is None,r['price_try'] or float('inf')))
  payload={'checked_at':NOW,'last_success_at':NOW if success else old.get('last_success_at'),'raw_items':rows,'items':items,'fx_date':fx.get('date') if kind=='prices' else None}
  if kind=='prices':
   payload['verified_in_stock_items']=[r for r in items if not r['stale'] and r['stock']=='in_stock' and r['price_try'] is not None]
   payload['unverified_items']=[r for r in items if r['stale'] or r['stock']!='in_stock' or r['price_try'] is None]
  save(kind+'.json',payload)
  if kind=='prices': history=[r for r in history if r['day']!=DAY]+[{'day':DAY,**r} for r in rows if not r['stale']]; save('history.json',history[-20000:])
 # Discovery via public search feed; candidates never auto-enabled.
 candidates=load('discovery.json',{'items':[]}); found=[]
 for domain in cfg['discovery_domains']:
  try:
   q='site:'+domain+' "Kung Fu Saga"'; r=S.get('https://www.bing.com/search',params={'q':q,'format':'rss'},timeout=10); r.raise_for_status(); xml=BeautifulSoup(r.content,'xml')
   for item in xml.find_all('item')[:3]:
    link=item.find('link'); url=link.get_text(strip=True) if link else ''; host=urllib.parse.urlsplit(url).hostname or ''
    if host==domain or host.endswith('.'+domain): found.append({'url':url,'domain':domain,'status':'review_required'})
  except Exception: continue
 if found: candidates={'items':list({r['url']:r for r in candidates['items']+found}.values()),'checked_at':NOW}
 report['summary']={'successful':sum(c['ok'] for c in report['checks']),'failed':sum(not c['ok'] for c in report['checks'])}; save('discovery.json',candidates); save('report.json',report)
if __name__=='__main__': run()
