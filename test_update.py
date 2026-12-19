import unittest
from bs4 import BeautifulSoup
from update import prices,codes,merge_codes,number
class Test(unittest.TestCase):
 def test_price(self):
  s=BeautifulSoup('<div><h3>Kung Fu Saga 740 Elmas</h3>Stokta 310,38 TL</div>','html.parser'); r=prices(s,['A','https://example.com','TR'],{'TRY':1})[0]; self.assertEqual(r['price_try'],310.38); self.assertEqual(r['stock'],'in_stock')
 def test_codes(self):
  s=BeautifulSoup('<h3>Working Gift Codes:</h3><ul><li>ABC777</li></ul><h3>Expired Gift Codes:</h3><ul><li><del>OLD777</del></li></ul>','html.parser'); r=codes(s,['A','https://example.com','community']); self.assertEqual(len(r),2); self.assertEqual(merge_codes(r)[1]['status'],'reported_expired')
 def test_number(self):
  self.assertEqual(number('15.518.80'),15518.8); self.assertEqual(number('19.540'),19540); self.assertEqual(number('1.234,56'),1234.56)
 def test_ulas(self):
  s=BeautifulSoup('<div><h3>1.400 Diamonds</h3>₺1.291,99</div>','html.parser'); self.assertEqual(prices(s,['UlasGame','https://example.com','unknown'],{'TRY':1})[0]['price_try'],1291.99)
 def test_noise(self):
  s=BeautifulSoup('<h3>Working Gift Codes:</h3><ul><li>ABC777</li><li>Image of a reward</li></ul>','html.parser'); self.assertEqual(len(codes(s,['A','https://example.com','community'])),1)
 def test_stale(self):
  self.assertEqual(merge_codes([{'code':'ABC777','source':'x','status':'reported_active','stale':True}])[0]['status'],'unverified_stale')
if __name__=='__main__': unittest.main()
