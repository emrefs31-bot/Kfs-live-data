"""Import visible ByNoGame Global cards and an independently checked stock filter."""
import json
import sys
from datetime import datetime, timedelta
import update as u

URL='https://www.bynogame.com/tr/kung-fu-saga-c-416'

def merge(p,report,cards,available):
    now=datetime.fromisoformat(u.NOW)
    if report['checked_at']!=p['checked_at'] or not timedelta()<=now-datetime.fromisoformat(p['checked_at'])<timedelta(hours=6):
        raise ValueError('Invalid scan time')
    check=next(c for c in report['checks'] if c['source']==URL)
    if check['ok'] or not cards:
        raise ValueError('No missing feed or no visible cards')
    offers={}
    for qty,old,sale in cards:
        if any(type(v)!=int for v in (qty,old,sale)) or qty not in (66,330,740,1400,2160,3580,7080,15380,38980) or qty in offers or not 0<sale<=old:
            raise ValueError('Invalid card')
        stock='unknown' if available is None else ('in_stock' if qty in available else 'out_of_stock')
        offers[qty]=dict(seller='ByNoGame',source=URL,diamonds=qty,region='Global',stock=stock,
          price=sale/100,price_try=sale/100,currency='TRY',try_per_diamond=round(sale/100/qty,6),
          old_price=old/100 if old>sale else None,discount_pct=round(100*(old-sale)/old,2) if old>sale else None,
          observed_at=u.NOW,stale=False,origin='browser')
    if available is not None and (not isinstance(available,list) or not set(available)<=offers.keys()):
        raise ValueError('Mismatched filter')
    rows=[r for r in p['raw_items'] if r['source']!=URL]+list(offers.values())
    rows.sort(key=lambda r:(r['region'],r['diamonds'],r['price_try'] or float('inf')))
    good,other=u.split_prices(rows)
    check['primary_failure']={k:check.pop(k) for k in ('reason','error') if k in check}
    check.update(ok=True,origin='browser',last_seen=u.NOW,count=len(offers),verified=len(u.split_prices(offers.values())[0]))
    p.update(raw_items=rows,items=good,verified_in_stock_items=good,unverified_items=other,
             source_checks=[c for c in report['checks'] if c['kind']=='prices'],last_success_at=u.NOW)
    for key,value in [('stock_unknown','unknown'),('out_of_stock','out_of_stock')]:
        p[key]=[r for r in other if not r['stale'] and r['stock']==value]
    failed=sum(not c['ok'] for c in report['checks'])
    stale=sum(r['stale'] for r in rows)
    report.update(summary=dict(successful=len(report['checks'])-failed,failed=failed),
      status='partial' if failed else 'complete',prices=dict(fresh=len(rows)-stale,verified=len(good),stale=stale))

if __name__=='__main__':
    p,r=u.load('prices.json',{}),u.load('report.json',{})
    merge(p,r,**json.load(sys.stdin))
    u.save('prices.json',p)
    u.save('report.json',r)
