"""Retry failed price feeds after a completed GitHub scan, in a separate environment."""
from datetime import datetime, timedelta
import update as u


def recover(p, report, sources, rates, fetch=u.fetch):
    stamp = p['checked_at']
    if stamp != report['checked_at'] or report.get('environment') != 'github-actions':
        raise ValueError('Mismatched primary scan')
    age = datetime.fromisoformat(u.NOW) - datetime.fromisoformat(stamp)
    if not timedelta() <= age < timedelta(hours=6):
        raise ValueError('Require a recent primary scan')
    rows = p['raw_items']
    by_url = {s[1]: s for s in sources}
    attempts = []
    for check in report['checks']:
        if check['kind'] != 'prices' or check['ok']:
            continue
        url = check['source']
        src = by_url[url]
        if src[0] != check['name']:
            raise ValueError('Source mismatch')
        result = dict(name=src[0], source=url, checked_at=u.NOW)
        attempts.append(result)
        try:
            found = u.prices(fetch(url), src, rates)
            if not found:
                raise ValueError('No records parsed')
        except Exception as exc:
            result.update(ok=False, reason=u.failure_reason(exc))
            check['secondary'] = result
            continue
        for row in found:
            row.update(stale=False, origin='secondary')
        keys = {(r['diamonds'], r['region']) for r in found}
        rows = [r for r in rows if r['source'] != url or
                (r['diamonds'], r['region']) not in keys] + found
        result.update(ok=True, count=len(found))
        check['primary_failure'] = {k: check.pop(k) for k in ('reason','error') if k in check}
        check.update(ok=True, count=len(found), last_seen=u.NOW, secondary=result,
                     verified=len(u.split_prices(found)[0]))
    if not attempts:
        return False
    rows.sort(key=lambda r: (r['region'], r['diamonds'], r['price_try'] or float('inf')))
    verified, other = u.split_prices(rows)
    p.update(raw_items=rows, items=verified, verified_in_stock_items=verified,
             unverified_items=other, secondary_checked_at=u.NOW,
             source_checks=[c for c in report['checks'] if c['kind']=='prices'])
    for key, stock in [('stock_unknown','unknown'), ('out_of_stock','out_of_stock')]:
        p[key] = [r for r in other if not r['stale'] and r['stock']==stock]
    if any(a['ok'] for a in attempts):
        p['last_success_at'] = u.NOW
    failed = sum(not c['ok'] for c in report['checks'])
    stale = sum(r['stale'] for r in rows)
    report.update(secondary_checked_at=u.NOW, status='partial' if failed else 'complete',
                  summary=dict(successful=len(report['checks'])-failed, failed=failed),
                  prices=dict(fresh=len(rows)-stale, verified=len(verified), stale=stale))
    return True


if __name__ == '__main__':
    p, report = u.load('prices.json', {}), u.load('report.json', {})
    if recover(p, report, u.load('sources.json', {})['prices'], u.load('fx.json', {})['rates']):
        u.save('prices.json', p)
        u.save('report.json', report)
        print(report['prices'])
        for c in report['checks']:
            if 'secondary' in c:
                print(c['name'], c['secondary'].get('count', c['secondary'].get('reason')))
