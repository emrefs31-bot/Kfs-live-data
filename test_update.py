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
  s=BeautifulSoup('<h1>Kung Fu Saga</h1><div><h3>1.400 Diamonds</h3>₺1.291,99</div>','html.parser'); self.assertEqual(prices(s,['UlasGame','https://example.com','unknown'],{'TRY':1})[0]['price_try'],1291.99)
 def test_noise(self):
  s=BeautifulSoup('<h3>Working Gift Codes:</h3><ul><li>ABC777</li><li>Image of a reward</li></ul>','html.parser'); self.assertEqual(len(codes(s,['A','https://example.com','community'])),1)
 def test_stale(self):
  self.assertEqual(merge_codes([{'code':'ABC777','source':'x','status':'reported_active','stale':True}])[0]['status'],'unverified_stale')
 def test_epindigital(self):
  s=BeautifulSoup('<h1>Kung Fu Saga</h1><div><h3>Kung Fu Saga 330 Elmas</h3><span>168.00 TL</span><del>200.00 TL</del><button>Stok Tükendi</button></div>','html.parser'); r=prices(s,['Epindigital','x','unknown'],{'TRY':1})[0]; self.assertEqual((r['price'],r['old_price'],r['stock']),(168,200,'out_of_stock'))
 def test_zeyrek(self):
  s=BeautifulSoup('<div>KungFu Saga 66 Elmas 40,65 ₺ Hemen Al</div>','html.parser'); self.assertEqual(prices(s,['Zeyrek Store','x','unknown'],{'TRY':1})[0]['price'],40.65)
 def test_mas(self):
  s=BeautifulSoup('<h1>Kung Fu Saga</h1><button>66 Elmas 42,26 TL</button><button>330 Elmas 269,22 TL</button>','html.parser'); self.assertEqual(len(prices(s,['Mas4games','x','unknown'],{'TRY':1})),2)


class OfferTests(unittest.TestCase):
 def parse(self,html,name='Inovapin'):
  return prices(BeautifulSoup(html,'html.parser'),[name,'x','unknown'],{'TRY':1})
 def test_supply(self):
  self.assertEqual(self.parse('<div>Kung Fu Saga 2160 Elmas 0,00 TL Tedarik Aşamasında</div>'),[])
 def test_inova(self):
  html='<div>Kung Fu Saga 66 Elmas 42.22 TL 49.99 TL Sepete Ekle</div>'
  row=self.parse(html)[0]
  self.assertEqual((row['price'],row['old_price'],row['stock']),(42.22,49.99,'unknown'))
 def test_negatives(self):
  for label in ['Stokta yok','Stokta değil','Stok tükendi','Not in stock','Tedarik Aşamasında']:
   self.assertEqual(self.parse('<div>Kung Fu Saga 330 Elmas 50 TL '+label+'</div>')[0]['stock'],'out_of_stock')
 def test_product_match(self):
  html='<div>Kung Fu Saga 66 Elmas 42 TL</div><script type="application/ld+json">{"@type":"Product","name":"Kung Fu Saga 66 Elmas","offers":{"@type":"Offer","price":42,"priceCurrency":"TRY","availability":"https://schema.org/InStock"}}</script>'
  self.assertEqual(self.parse(html)[0]['stock'],'in_stock')
  self.assertEqual(self.parse(html.replace('42 TL','43 TL'))[0]['stock'],'unknown')
  self.assertEqual(self.parse(html.replace('42 TL','42 TL Stokta yok'))[0]['stock'],'out_of_stock')
 def test_ranking(self):
  from update import split_prices
  row=dict(stale=False,price_try=10,stock='in_stock')
  other=[dict(row,stale=True),dict(row,price_try=None),dict(row,stock='unknown'),dict(row,stock='out_of_stock')]
  self.assertEqual(split_prices([row]+other),([row],other))
 def test_regions(self):
  rows=self.parse('<div>Kung Fu Saga 66 Elmas TR 45 TL</div><div>Kung Fu Saga 66 Elmas Global 55 TL</div>')
  self.assertEqual({r['region'] for r in rows},{'TR','Global'})
if __name__=='__main__': unittest.main()
