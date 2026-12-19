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
