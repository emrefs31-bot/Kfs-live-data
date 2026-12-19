"""Retry failed price feeds after a completed GitHub scan, in a separate environment."""
from datetime import datetime, timedelta
import update as u


def describe(exc):
    response = getattr(exc, 'response', None)
    if response is None:
        return {'reason': u.failure_reason(exc)}
    return {'reason': u.failure_reason(exc), 'http_status': response.status_code,
            'stage': 'robots' if response.url.endswith('/robots.txt') else 'page'}


def epinova(src, rates, fetch, result):
    catalog = 'https://www.epinovasystems.com/sitemaps/kategoriler/sitemap.xml'
    root = fetch(catalog)
    if not root.find('urlset'):
        raise ValueError('Invalid category map')
    links = {x.get_text(strip=True) for x in root.select('url > loc')}
    matches = sorted(link for link in links if u.re.fullmatch(
        r'https://www[.]epinovasystems[.]com/kung-?fu-?saga(?:-[a-z0-9]+)*-c-[0-9]+/?', link))
    result.update(catalog=catalog, categories=len(links), candidates=matches)
    if not matches:
        result.update(ok=False, reason='not_listed_in_category_map')
        return []
    for link in matches[:3]:
        page = fetch(link)
        if not any(u.re.search(r'kung\s*fu\s*saga', e.get_text(' ',strip=True),u.re.I)
                   for e in page.select('h1,title')):
            continue
        found = u.prices(page,src,rates)
        if found:
            result['resolved_url']=link
            for row in found:
                row['product_page']=link
            return found
    raise ValueError('No records parsed')


def recover_codes(data,report,sources,fetch=u.fetch):
    if not data or data.get('checked_at')!=report['checked_at']:
        return False
    allowed={s[1]:s for s in sources}
    changed=False
    for c in report['checks']:
        if c['kind']!='codes' or c['ok'] or c['source'] not in allowed:
            continue
        src=allowed[c['source']]
        if src[0]!=c['name']:
            raise ValueError('Publisher mismatch')
        c['secondary']=dict(checked_at=u.NOW,ok=False)
        try:
            page=fetch(src[1])
            if not u.re.search(r'kung\s*fu\s*saga',page.get_text(' ',strip=True),u.re.I):
                raise ValueError('No records parsed')
            found=u.codes(page,src)
            if not found:
                raise ValueError('No records parsed')
        except Exception as exc:
            c['secondary'].update(describe(exc))
            continue
        keys={r['code'] for r in found}
        for row in found:
            row.update(stale=False,origin='secondary')
        rows=[r for r in data['raw_items'] if r['source']!=src[1] or r['code'] not in keys]+found
        data.update(raw_items=rows,items=u.merge_codes(rows),last_success_at=u.NOW)
        c['primary_failure']={k:c.pop(k) for k in ('reason','error') if k in c}
        c['secondary'].update(ok=True,count=len(found))
        c.update(ok=True,count=len(found))
        changed=True
    return changed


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
            if src[0]=='Epinova' and check.get('reason')=='not_found':
                found=epinova(src,rates,fetch,result)
                if not found:
                    check['secondary']=result
                    continue
            else:
                found = u.prices(fetch(url), src, rates)
            if not found:
                raise ValueError('No records parsed')
        except Exception as exc:
            result.update(ok=False, **describe(exc))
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
    cfg=u.load('sources.json', {})
    data=u.load('codes.json', {})
    scanned=recover(p,report,cfg['prices'],u.load('fx.json', {})['rates'])
    changed=recover_codes(data,report,cfg['codes'])
    if changed:
        u.save('codes.json',data)
    if scanned or changed or any(c.get('secondary',{}).get('checked_at')==u.NOW for c in report['checks']):
        failed=sum(not c['ok'] for c in report['checks'])
        report.update(secondary_checked_at=u.NOW,status='partial' if failed else 'complete',
                      summary=dict(successful=len(report['checks'])-failed,failed=failed))
        u.save('prices.json', p)
        u.save('report.json', report)
        print(report['prices'])
        for c in report['checks']:
            if 'secondary' in c:
                print(c['name'], c['secondary'].get('count', c['secondary'].get('reason')))
