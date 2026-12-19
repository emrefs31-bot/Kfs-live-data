# KFS Live Data V2.0

Deneysel veri motoru; HTML uygulamasi dahil degildir. GitHub Free public repository icin tasarlanmistir. Her gun 06:17 UTC (Turkiye 09:17), zamanlama gecikebilir.

## Kurulum
1. ZIP'i acin. Dosyalari ve gizli `.github/workflows/update.yml` yolunu deponun kokune yukleyin. GitHub mobil arayuzunde gizli klasor yuklenmezse Add file > Create new file ile bu tam yolu olusturun ve YAML icerigini yapistirin.
2. Actions > KFS Daily Data V2 > Run workflow. Actions izinlerini kontrol edin. Test ve calisma loglarini inceleyin.
3. prices.json, codes.json, report.json, history.json, fx.json, discovery.json dosyalarini kontrol edin. Raw GitHub URL'leri ileride HTML'e baglanabilir; telefon tarayicisi/CORS testi gereklidir. Pages zorunlu degildir.

## Veri kurallari
- Kaynaklar sources.json dosyasinda. Yedi satici URL'si ve iki kod kaynagi; yabanci siteler ve ek kod siteleri arama adayi. Adaylar discovery.json'a yazilir, elle incelenmeden taramaya alinmaz. Arama RSS erisimi garanti degildir.
- Satici fiyatlari odeme ekraninda dogrulanmis degildir. Stok ve bolge bilinmiyorsa unknown. TR ve Global ayri siralanir; guncel/stokta olanlar once gelir. Fiyatlar paket bazinda siralanir. Kampanya yalniz acik indirim isareti varsa hesaplanir.
- Frankfurter doviz kuru referans niteligindedir; banka komisyonu dahil degildir. Kur tarihi fx.json'da; basarisiz kur cekiminde eski kur korunur.
- Kodlar kaynak bildirimidir; oyun ici dogrulama yoktur. Buyuk/kucuk harf korunur. Celiskiler isaretlenir. Kaynakta artik gorunmeyen kodun gecersiz oldugu varsayilmaz. Kaynak guveni siniflandirmasi baslangic seviyesindedir. Bolge ve bitis tarihi bilinmiyorsa bos kalir.
- Basarisiz kaynaklarin eski verileri stale olarak korunur. Basarili taramada o kaynagin anlik listesi yenilenir. Fiyat gecmisi son 20.000 kayitla sinirlidir. report.json son tarama raporudur; Git gecmisi eski raporlari saklar.
- robots.txt kurallarina uyulur; site kosullari ayrica kontrol edilmelidir. Giris/CAPTCHA/engeller asilmamalidir. Facebook/Discord ve resmi kaynaklar bagli degildir. Yabanci saticilar henuz aktif fiyat adaptoru degildir.
- Yerel birim testleri yapildi; canli kaynak, GitHub ve telefon testi yapilmadi. Bos baslangic JSON'lari gercek veri uydurmaz. Ucretsiz kota ve hizmet kosullari degisebilir. Public depoya kisisel veri veya sifre koymayin.
