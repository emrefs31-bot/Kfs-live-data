import unittest
from unittest.mock import Mock
import update as u
from supplement import recover


class Recovery(unittest.TestCase):
    def setUp(self):
        self.p = dict(checked_at=u.NOW, raw_items=[])
        self.c = dict(source='x', name='A', kind='prices', ok=False, reason='network_error')
        self.r = dict(checked_at=u.NOW, environment='github-actions', checks=[self.c])

    def scan(self, fetch):
        return recover(self.p,self.r,[['A','x','unknown']],{'TRY':1},fetch)

    def test_skip_success(self):
        self.c['ok']=True
        fetch=Mock()
        self.assertFalse(self.scan(fetch))
        fetch.assert_not_called()

    def test_age(self):
        self.p['checked_at']=self.r['checked_at']='2020-01-01T00:00:00+00:00'
        with self.assertRaises(ValueError):
            self.scan(Mock())

    def test_failure(self):
        self.p['raw_items']=[dict(source='x',region='TR',diamonds=66,stale=True,stock='in_stock',price_try=1)]
        self.scan(Mock(side_effect=u.requests.Timeout))
        self.assertFalse(self.p['items'])
        self.assertEqual(self.r['prices']['stale'],1)

    def test_stock(self):
        html='<div>Kung Fu Saga 66 Elmas 23 TL Stokta yok</div><div>Kung Fu Saga 330 Elmas 95 TL Stokta</div>'
        self.scan(lambda _:u.BeautifulSoup(html,'html.parser'))
        self.assertEqual([x['diamonds'] for x in self.p['items']],[330])
        self.assertEqual(len(self.p['out_of_stock']),1)
        self.assertEqual(self.c['primary_failure']['reason'],'network_error')

class SecondarySources(unittest.TestCase):
    def test_catalog(self):
        from supplement import epinova
        soup=lambda t:u.BeautifulSoup(t,'html.parser')
        catalog=soup('<urlset><url><loc>https://bad.example/kung-fu-saga-c-1</loc></url><url><loc>https://www.epinovasystems.com/kung-fu-saga-elmas-c-99</loc></url></urlset>')
        page=soup('<h1>Kung Fu Saga</h1><div>66 Elmas 40 TL Stokta</div>')
        meta={}
        rows=epinova(['Epinova','x','unknown'],{'TRY':1},Mock(side_effect=[catalog,page]),meta)
        self.assertEqual(len(meta['candidates']),1)
        self.assertEqual(rows[0]['price'],40)
        self.assertEqual(epinova([],{},lambda _:soup('<urlset></urlset>'),meta),[])
        self.assertEqual(meta['reason'],'not_listed_in_category_map')

    def test_code_recovery(self):
        from supplement import recover_codes
        report=dict(checked_at=u.NOW,checks=[dict(kind='codes',source='x',name='MrGuider',ok=False)])
        data=dict(checked_at=u.NOW,raw_items=[])
        src=[['MrGuider','x','community']]
        page=u.BeautifulSoup('<h2>Kung Fu Saga Codes</h2><ul><li><code>TEST777</code> = Rewards</li></ul>','html.parser')
        self.assertTrue(recover_codes(data,report,src,lambda _:page))
        self.assertFalse(data['items'][0]['verified_in_game'])
        self.assertEqual(data['items'][0]['code'],'TEST777')

    def test_noepin(self):
        page=u.BeautifulSoup('<div>KungFu Saga 1400 Elmas 582.46 TL 600.00 TL Stok Tükendi</div>','html.parser')
        row=u.prices(page,['Noepin','x','unknown'],{'TRY':1})[0]
        self.assertEqual((row['price'],row['stock']),(582.46,'out_of_stock'))
