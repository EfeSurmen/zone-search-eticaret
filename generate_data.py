"""
Proje 1.2 veri seti üreticisi.

60 ürünlük e-ticaret kataloğunu ve 33 sorguluk değerlendirme kümesini (QREL)
data/ klasörüne yazar. Katalog hem JSON hem CSV olarak kaydedilir; indeksleyici
iki formatı da okuyabilir.

Ürünler 4 metin bölgesi (title, brand, description, review) ve 3 parametrik alan
(category, price, rating) içerir. Katalogda bilerek "tuzak" ürünler bulunur:
açıklamasında başka bir markanın cihaz adı geçen aksesuarlar (ör. iPhone kılıfı,
Sony kulaklık süngeri) ve yorumunda rakip marka geçen ürünler (ör. Karaca airfryer).
Bölge ağırlıklarının etkisi en çok bu ürünlerde görülür.

Alakalılık dereceleri:
    3 = aranan ürünün kendisi, 2 = çok yakın alternatif, 1 = kısmen ilgili,
    listede olmayan ürünler 0 (alakasız).

Sorgu türleri:
    navigasyonel : belirli marka/model aranıyor ("sony kablosuz kulaklık")
    kategori     : ürün türü aranıyor ("akıllı saat", "kahve makinesi")
    ozellik      : teknik özellik aranıyor ("su geçirmez mont", "sessiz mouse")
"""

import csv
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"

PRODUCTS = [
        {
            "product_id": "P001",
            "title": "Apple iPhone 15 Pro 256 GB Akıllı Telefon",
            "brand": "Apple",
            "category": "Telefon",
            "price": 74999.0,
            "rating": 4.9,
            "description": "Titanyum tasarım, A17 Pro çip, profesyonel üçlü kamera sistemi ve yüksek pil ömrü.",
            "review": "Hızı ve kamerası olağanüstü, Apple kalitesi kendini her detayda belli ediyor."
        },
        {
            "product_id": "P002",
            "title": "Silikon Şeffaf Koruyucu Telefon Kılıfı",
            "brand": "CaseGuard",
            "category": "Aksesuar",
            "price": 249.0,
            "rating": 4.2,
            "description": "Apple iPhone 15 Pro akıllı telefon ile tam uyumlu darbe emici şeffaf koruma kılıfı.",
            "review": "Telefonu güzel sarıyor, Apple uyumlu olması harika ama biraz sararma yapıyor."
        },
        {
            "product_id": "P003",
            "title": "Temperli Cam Ekran Koruyucu 2li Paket",
            "brand": "ShieldPro",
            "category": "Aksesuar",
            "price": 189.0,
            "rating": 4.4,
            "description": "Apple iPhone 15 Pro ekranı için çizilmeye dayanıklı 9H sertliğinde koruyucu cam.",
            "review": "Uygulaması çok kolay, iPhone ekran dokunmatiğini hiç etkilemiyor."
        },
        {
            "product_id": "P004",
            "title": "Apple iPhone 14 128 GB Akıllı Telefon",
            "brand": "Apple",
            "category": "Telefon",
            "price": 47999.0,
            "rating": 4.8,
            "description": "Super Retina XDR ekran, gelişmiş çift kamera sistemi ve A15 Bionic işlemci.",
            "review": "Bataryası günü rahat çıkarıyor, Apple ekosistemine geçiş için ideal telefon."
        },
        {
            "product_id": "P005",
            "title": "Samsung Galaxy S24 Ultra 512 GB Akıllı Telefon",
            "brand": "Samsung",
            "category": "Telefon",
            "price": 69999.0,
            "rating": 4.9,
            "description": "Yapay zeka destekli 200 MP kamera, dahili S-Pen kalem ve yansımasız AMOLED ekran.",
            "review": "Ekran parlaklığı ve kamera zoom yeteneği rakipsiz, Samsung zirveye oynamış."
        },
        {
            "product_id": "P006",
            "title": "Deri Cüzdanlı Telefon Kılıfı",
            "brand": "UrbanStyle",
            "category": "Aksesuar",
            "price": 399.0,
            "rating": 4.1,
            "description": "Samsung Galaxy S24 Ultra modeli için kart bölmeli manyetik kapaklı koruyucu kılıf.",
            "review": "Samsung telefonuma tam oturdu, dikiş kalitesi fiyatına göre iyi."
        },
        {
            "product_id": "P007",
            "title": "Samsung Galaxy A55 256 GB Akıllı Telefon",
            "brand": "Samsung",
            "category": "Telefon",
            "price": 19499.0,
            "rating": 4.6,
            "description": "Metal çerçeve, 120 Hz Super AMOLED ekran ve 5000 mAh uzun ömürlü batarya.",
            "review": "Orta segmentte alınabilecek en dengeli Samsung akıllı telefon."
        },
        {
            "product_id": "P008",
            "title": "Xiaomi 14 512 GB Leica Kameralı Akıllı Telefon",
            "brand": "Xiaomi",
            "category": "Telefon",
            "price": 44999.0,
            "rating": 4.7,
            "description": "Snapdragon 8 Gen 3 işlemci, Leica optik lensler ve 90W hızlı şarj desteği.",
            "review": "Gece çekimleri çok başarılı, şarjı 30 dakikada tamamen doluyor."
        },
        {
            "product_id": "P009",
            "title": "20W Hızlı Şarj Adaptörü ve USB-C Kablo Seti",
            "brand": "PowerMax",
            "category": "Aksesuar",
            "price": 450.0,
            "rating": 4.3,
            "description": "Apple iPhone ve Samsung Galaxy telefonlar ile uyumlu güvenli hızlı şarj cihazı.",
            "review": "Isınma yapmadan hızlı şarj ediyor, yedek adaptör olarak aldım."
        },
        {
            "product_id": "P010",
            "title": "Apple MacBook Air M3 13 inç 16 GB RAM 512 GB SSD",
            "brand": "Apple",
            "category": "Bilgisayar",
            "price": 54999.0,
            "rating": 4.9,
            "description": "İnce ve hafif alüminyum kasa, sessiz fansız çalışma ve 18 saate varan pil ömrü.",
            "review": "Yazılım geliştirme ve günlük işler için piyasadaki en iyi taşınabilir bilgisayar."
        },
        {
            "product_id": "P011",
            "title": "Keçe Laptop Koruma Çantası 13-14 inç",
            "brand": "SoftCase",
            "category": "Aksesuar",
            "price": 320.0,
            "rating": 4.4,
            "description": "Apple MacBook Air M3 ve ultrabook dizüstü bilgisayar modelleri için fermuarlı kılıf.",
            "review": "MacBook bilgisayarımı çizilmelere karşı çok iyi koruyor, rengi şık."
        },
        {
            "product_id": "P012",
            "title": "Lenovo ThinkPad X1 Carbon Gen 11 Dizüstü Bilgisayar",
            "brand": "Lenovo",
            "category": "Bilgisayar",
            "price": 62500.0,
            "rating": 4.8,
            "description": "Intel Core i7 işlemci, 32 GB RAM, 1 TB SSD ve karbon fiber ultra hafif iş bilgisayarı.",
            "review": "Klavye hissiyatı efsane, kurumsal işler için en sağlam dizüstü bilgisayar."
        },
        {
            "product_id": "P013",
            "title": "Asus ROG Strix G16 RTX 4070 Oyun Bilgisayarı",
            "brand": "Asus",
            "category": "Bilgisayar",
            "price": 58999.0,
            "rating": 4.7,
            "description": "Intel i9 işlemci, 165 Hz QHD ekran ve gelişmiş soğutma sistemli oyuncu laptopu.",
            "review": "En ağır oyunlarda bile ısınma yapmıyor, ekran akıcılığı muazzam."
        },
        {
            "product_id": "P014",
            "title": "Logitech MX Master 3S Kablosuz Ergonomik Mouse",
            "brand": "Logitech",
            "category": "Aksesuar",
            "price": 3499.0,
            "rating": 4.8,
            "description": "Sessiz tıklama, 8000 DPI sensör, MacBook ve Windows bilgisayarlar ile uyumlu fare.",
            "review": "Ele tam oturuyor, uzun saatler kod yazarken bileği hiç yormuyor."
        },
        {
            "product_id": "P015",
            "title": "Logitech K380 Çoklu Cihaz Kablosuz Bluetooth Klavye",
            "brand": "Logitech",
            "category": "Aksesuar",
            "price": 1299.0,
            "rating": 4.6,
            "description": "Kompakt tasarım, 3 cihaza aynı anda bağlanma özelliği, sessiz tuş takımı.",
            "review": "Hem tablet hem bilgisayarda tek tuşla geçiş yapmak çok pratik."
        },
        {
            "product_id": "P016",
            "title": "Sony WH-1000XM5 Gürültü Önleyici Kablosuz Kulaklık",
            "brand": "Sony",
            "category": "Ses Sistemleri",
            "price": 12499.0,
            "rating": 4.9,
            "description": "Sektör lideri aktif gürültü engelleme (ANC), 30 saat pil ömrü ve kristal netliğinde ses.",
            "review": "Uçakta ve ofiste dış sesi tamamen kesiyor, Sony ses kalitesi tartışılmaz."
        },
        {
            "product_id": "P017",
            "title": "Yedek Kulaklık Süngeri ve Yastık Seti",
            "brand": "AudioPad",
            "category": "Aksesuar",
            "price": 290.0,
            "rating": 4.1,
            "description": "Sony WH-1000XM5 kablosuz kulaklık modeli ile uyumlu hafızalı sünger kulak pedi.",
            "review": "Eski kulaklık pedlerim yıpranmıştı, Sony kulaklığıma birebir uydu."
        },
        {
            "product_id": "P018",
            "title": "Apple AirPods Pro 2. Nesil Kablosuz Kulaklık",
            "brand": "Apple",
            "category": "Ses Sistemleri",
            "price": 8999.0,
            "rating": 4.8,
            "description": "H2 çip, adaptif şeffaf mod, aktif gürültü engelleme ve MagSafe şarj kutusu.",
            "review": "iPhone ile saniyeler içinde eşleşiyor, gürültü engellemesi kulak içi için inanılmaz."
        },
        {
            "product_id": "P019",
            "title": "JBL Charge 5 Taşınabilir Su Geçirmez Bluetooth Hoparlör",
            "brand": "JBL",
            "category": "Ses Sistemleri",
            "price": 5499.0,
            "rating": 4.7,
            "description": "IP67 suya ve toza dayanıklılık, 20 saat çalma süresi ve güçlü bas performansı.",
            "review": "Dış mekanda bile ses yüksekliği ve bas kalitesi çok tatmin edici."
        },
        {
            "product_id": "P020",
            "title": "Sennheiser HD 450BT Kablosuz Kulak Üstü Kulaklık",
            "brand": "Sennheiser",
            "category": "Ses Sistemleri",
            "price": 4799.0,
            "rating": 4.5,
            "description": "Derin dinamik bas, aktif gürültü önleme ve katlanabilir ergonomik tasarım.",
            "review": "Uzun süreli müzik dinlemelerinde kulakları ağrıtmıyor, dengeli ses veriyor."
        },
        {
            "product_id": "P021",
            "title": "Nike Air Zoom Pegasus 40 Erkek Koşu Ayakkabısı",
            "brand": "Nike",
            "category": "Ayakkabı",
            "price": 4299.0,
            "rating": 4.8,
            "description": "Nefes alabilen file saya, hızlı tepki veren React köpük taban ve hafif yapı.",
            "review": "Günlük koşularda ve yürüyüşlerde ayağı çok iyi destekliyor, Nike konforu."
        },
        {
            "product_id": "P022",
            "title": "Ortopedik Spor Ayakkabı Tabanlığı",
            "brand": "FootCare",
            "category": "Aksesuar",
            "price": 199.0,
            "rating": 4.2,
            "description": "Nike ve Adidas koşu ayakkabısı modelleri ile uyumlu darbe emici jel tabanlık.",
            "review": "Koşu ayakkabımın içine koydum, taban ağrısını azalttı."
        },
        {
            "product_id": "P023",
            "title": "Adidas Ultraboost Light Koşu ve Yürüyüş Ayakkabısı",
            "brand": "Adidas",
            "category": "Ayakkabı",
            "price": 5199.0,
            "rating": 4.7,
            "description": "Hafifletilmiş Boost orta taban teknolojisi ile yüksek enerji geri dönüşü sağlar.",
            "review": "Bugüne kadar giydiğim en rahat yürüyüş ayakkabısı, bulut üstünde yürür gibi."
        },
        {
            "product_id": "P024",
            "title": "Nike Dri-FIT Nefes Alabilen Spor Tişört",
            "brand": "Nike",
            "category": "Giyim",
            "price": 949.0,
            "rating": 4.6,
            "description": "Teri hızla uzaklaştıran hafif kumaş, fitness ve koşu antrenmanları için ideal kesim.",
            "review": "Antrenmanda terletmiyor ve çok hızlı kuruyor, kalıbı tam."
        },
        {
            "product_id": "P025",
            "title": "Columbia Su Geçirmez Outdoor Trekking Mont",
            "brand": "Columbia",
            "category": "Giyim",
            "price": 7899.0,
            "rating": 4.9,
            "description": "Omni-Tech nefes alabilir su geçirmez membran ve ısı yansıtıcı astar teknolojisi.",
            "review": "Yağmurlu ve soğuk havalarda içeri hiç su ve rüzgar almıyor."
        },
        {
            "product_id": "P026",
            "title": "Philips Airfryer XXL Sıcak Hava Fritözü",
            "brand": "Philips",
            "category": "Ev Aletleri",
            "price": 6499.0,
            "rating": 4.8,
            "description": "Rapid Air teknolojisi ile az yağlı sağlıklı kızartma, geniş aile boyu hazne.",
            "review": "Patates ve tavukları çok kısa sürede çıtır çıtır pişiriyor, temizliği kolay."
        },
        {
            "product_id": "P027",
            "title": "Pişirme Kağıdı 100lü Delikli Hava Fritözü Kağıdı",
            "brand": "KitchenHelp",
            "category": "Aksesuar",
            "price": 149.0,
            "rating": 4.5,
            "description": "Philips Airfryer XXL haznesi ile tam uyumlu yanmaz yapışmaz pişirme kağıdı.",
            "review": "Airfryer temizleme derdinden kurtardı, tam ölçüsünde."
        },
        {
            "product_id": "P028",
            "title": "Dyson V15 Detect Kablosuz Dikey Süpürge",
            "brand": "Dyson",
            "category": "Ev Aletleri",
            "price": 24999.0,
            "rating": 4.9,
            "description": "Lazer toz algılama başlığı, yüksek emiş gücü ve 60 dakika kesintisiz çalışma süresi.",
            "review": "Halıdaki görünmeyen tozları bile çekiyor, kablosuz olması büyük rahatlık."
        },
        {
            "product_id": "P029",
            "title": "Roborock S8 Akıllı Robot Süpürge ve Paspas",
            "brand": "Roborock",
            "category": "Ev Aletleri",
            "price": 18999.0,
            "rating": 4.7,
            "description": "LiDAR haritalama, çift kauçuk fırça ve titreşimli paspaslama özellikli akıllı süpürge.",
            "review": "Haritalaması çok hassas, evi tek seferde tertemiz süpürüp siliyor."
        },
        {
            "product_id": "P030",
            "title": "DeLonghi Magnifica Otomatik Espresso Kahve Makinesi",
            "brand": "DeLonghi",
            "category": "Ev Aletleri",
            "price": 15499.0,
            "rating": 4.8,
            "description": "Dahili kahve çekirdeği öğütücü, süt köpürtme çubuğu ve kişiselleştirilebilir aroma ayarı.",
            "review": "Sabahları taze çekilmiş kahve kokusuyla uyanmak harika, köpüğü çok iyi."
        },
        {
            "product_id": "P031",
            "title": "Apple iPhone 15 128 GB Akıllı Telefon",
            "brand": "Apple",
            "category": "Telefon",
            "price": 54999.0,
            "rating": 4.8,
            "description": "Dynamic Island, 48 MP ana kamera, USB-C bağlantı ve A16 Bionic çip.",
            "review": "Pro modele göre daha hafif ve fiyatı makul, günlük kullanımda hiç takılmıyor."
        },
        {
            "product_id": "P032",
            "title": "Google Pixel 8 128 GB Akıllı Telefon",
            "brand": "Google",
            "category": "Telefon",
            "price": 34999.0,
            "rating": 4.6,
            "description": "Tensor G3 işlemci, yapay zeka destekli fotoğraf düzenleme ve 7 yıl yazılım güncellemesi.",
            "review": "Saf Android deneyimi çok akıcı, fotoğraflar doğal renkli çıkıyor."
        },
        {
            "product_id": "P033",
            "title": "Xiaomi Redmi Note 13 Pro 256 GB Akıllı Telefon",
            "brand": "Xiaomi",
            "category": "Telefon",
            "price": 15999.0,
            "rating": 4.5,
            "description": "200 MP kamera, 120 Hz AMOLED ekran ve 67W turbo şarj desteği.",
            "review": "Fiyat performans arayanlar için ideal, şarjı çok hızlı doluyor."
        },
        {
            "product_id": "P034",
            "title": "Apple Watch Series 9 45 mm Akıllı Saat",
            "brand": "Apple",
            "category": "Giyilebilir Teknoloji",
            "price": 17999.0,
            "rating": 4.8,
            "description": "Always-On Retina ekran, EKG ve kandaki oksijen ölçümü, iPhone ile tam entegrasyon.",
            "review": "Bildirimler ve spor takibi kusursuz, pil bir buçuk gün gidiyor."
        },
        {
            "product_id": "P035",
            "title": "Samsung Galaxy Watch 6 Classic Akıllı Saat",
            "brand": "Samsung",
            "category": "Giyilebilir Teknoloji",
            "price": 11999.0,
            "rating": 4.6,
            "description": "Döner çerçeve, uyku analizi, vücut kompozisyonu ölçümü ve Android uyumluluğu.",
            "review": "Döner çerçeve çok kullanışlı, Samsung telefonla anında eşleşti."
        },
        {
            "product_id": "P036",
            "title": "Samsung Galaxy Buds2 Pro Kablosuz Kulaklık",
            "brand": "Samsung",
            "category": "Ses Sistemleri",
            "price": 5499.0,
            "rating": 4.5,
            "description": "Aktif gürültü engelleme, 360 derece ses ve suya dayanıklı kulak içi tasarım.",
            "review": "Kulağa rahat oturuyor, Samsung telefonla cihazlar arasında otomatik geçiş yapıyor."
        },
        {
            "product_id": "P037",
            "title": "Bose QuietComfort Ultra Kablosuz Kulaklık",
            "brand": "Bose",
            "category": "Ses Sistemleri",
            "price": 14999.0,
            "rating": 4.8,
            "description": "Uzamsal ses, üst seviye gürültü engelleme ve 24 saat pil ömrü.",
            "review": "Gürültü engellemesi uçak motorunu bile bastırıyor, kafada çok hafif duruyor."
        },
        {
            "product_id": "P038",
            "title": "JBL Tune 310C USB-C Kablolu Kulak İçi Kulaklık",
            "brand": "JBL",
            "category": "Ses Sistemleri",
            "price": 699.0,
            "rating": 4.3,
            "description": "USB-C girişli kablolu kulaklık, dahili mikrofon ve yüksek çözünürlüklü ses desteği.",
            "review": "Kablolu olduğu için şarj derdi yok, toplantılarda mikrofonu net."
        },
        {
            "product_id": "P039",
            "title": "Marshall Emberton II Taşınabilir Bluetooth Hoparlör",
            "brand": "Marshall",
            "category": "Ses Sistemleri",
            "price": 6999.0,
            "rating": 4.7,
            "description": "IP67 su ve toz geçirmezlik, 30 saatten fazla çalma süresi ve 360 derece ses.",
            "review": "Retro tasarımı çok şık, havuz kenarında gönül rahatlığıyla kullanıyorum."
        },
        {
            "product_id": "P040",
            "title": "Anker PowerCore 20000 mAh Taşınabilir Şarj Cihazı",
            "brand": "Anker",
            "category": "Aksesuar",
            "price": 1499.0,
            "rating": 4.6,
            "description": "İki çıkışlı, 20W hızlı şarj destekli yüksek kapasiteli powerbank.",
            "review": "Telefonu dört kez tam dolduruyor, seyahatte yanımdan ayırmıyorum."
        },
        {
            "product_id": "P041",
            "title": "Samsung 25W USB-C Hızlı Şarj Adaptörü",
            "brand": "Samsung",
            "category": "Aksesuar",
            "price": 599.0,
            "rating": 4.5,
            "description": "Super Fast Charging destekli, Galaxy telefonlar için orijinal şarj adaptörü.",
            "review": "Orijinal ürün, telefonu yarım saatte yüzde altmışa çıkarıyor."
        },
        {
            "product_id": "P042",
            "title": "Apple MagSafe Kablosuz Şarj Cihazı",
            "brand": "Apple",
            "category": "Aksesuar",
            "price": 1999.0,
            "rating": 4.4,
            "description": "iPhone'un arkasına mıknatısla tutunan 15W kablosuz şarj ünitesi.",
            "review": "Mıknatıs sağlam tutuyor ama adaptörü ayrıca almak gerekiyor."
        },
        {
            "product_id": "P043",
            "title": "Apple iPhone 15 Pro MagSafe Silikon Kılıf",
            "brand": "Apple",
            "category": "Aksesuar",
            "price": 1799.0,
            "rating": 4.6,
            "description": "iPhone 15 Pro için MagSafe uyumlu, içi mikrofiber kaplı silikon koruma kılıfı.",
            "review": "Orijinal kılıfın kalitesi belli, ele kaymadan oturuyor."
        },
        {
            "product_id": "P044",
            "title": "HP Victus 15 RTX 4060 Oyun Bilgisayarı",
            "brand": "HP",
            "category": "Bilgisayar",
            "price": 42999.0,
            "rating": 4.5,
            "description": "AMD Ryzen 7 işlemci, 144 Hz ekran ve RTX 4060 ekran kartıyla oyuncu dizüstü bilgisayarı.",
            "review": "Bu fiyata yeni oyunları yüksek ayarda oynatıyor, fan sesi biraz yüksek."
        },
        {
            "product_id": "P045",
            "title": "Dell XPS 13 Plus Dizüstü Bilgisayar",
            "brand": "Dell",
            "category": "Bilgisayar",
            "price": 64999.0,
            "rating": 4.6,
            "description": "Intel Core Ultra 7 işlemci, 3K OLED ekran ve 1.2 kg ağırlığında hafif alüminyum gövde.",
            "review": "Ekranı göz alıcı, çantada yer kaplamıyor ama port sayısı az."
        },
        {
            "product_id": "P046",
            "title": "Apple iPad Air M2 11 inç 128 GB Tablet",
            "brand": "Apple",
            "category": "Tablet",
            "price": 27999.0,
            "rating": 4.8,
            "description": "M2 çip, Liquid Retina ekran, Apple Pencil Pro ve Magic Keyboard desteği.",
            "review": "Not almak ve çizim yapmak için harika, MacBook ihtiyacımı azalttı."
        },
        {
            "product_id": "P047",
            "title": "Samsung Galaxy Tab S9 FE 128 GB Tablet",
            "brand": "Samsung",
            "category": "Tablet",
            "price": 14999.0,
            "rating": 4.5,
            "description": "10.9 inç ekran, kutudan çıkan S Pen kalem ve IP68 suya dayanıklılık.",
            "review": "Çocukların ders çalışması için aldık, S Pen çok işe yarıyor."
        },
        {
            "product_id": "P048",
            "title": "Samsung 990 PRO 1 TB NVMe M.2 SSD",
            "brand": "Samsung",
            "category": "Bilgisayar Bileşenleri",
            "price": 4299.0,
            "rating": 4.9,
            "description": "7450 MB/s okuma hızı, PCIe 4.0 arayüzü ve oyun konsolu uyumluluğu.",
            "review": "Bilgisayarın açılışı saniyelere indi, PS5'e de sorunsuz taktım."
        },
        {
            "product_id": "P049",
            "title": "LG UltraGear 27 inç 165 Hz Oyuncu Monitörü",
            "brand": "LG",
            "category": "Bilgisayar Bileşenleri",
            "price": 8999.0,
            "rating": 4.6,
            "description": "QHD IPS panel, 1 ms tepki süresi ve G-Sync uyumluluğu.",
            "review": "Renkler canlı, oyunlarda akıcılık fark edilir şekilde arttı."
        },
        {
            "product_id": "P050",
            "title": "Adidas Runfalcon 3.0 Erkek Koşu Ayakkabısı",
            "brand": "Adidas",
            "category": "Ayakkabı",
            "price": 1899.0,
            "rating": 4.4,
            "description": "Cloudfoam ara taban, file üst yüzey ve günlük antrenmanlara uygun hafif yapı.",
            "review": "Fiyatına göre rahat, yeni başlayanlar için yeterli bir koşu ayakkabısı."
        },
        {
            "product_id": "P051",
            "title": "Nike Air Force 1 07 Erkek Sneaker",
            "brand": "Nike",
            "category": "Ayakkabı",
            "price": 4599.0,
            "rating": 4.7,
            "description": "Klasik deri üst yüzey, Air yastıklama ve gündelik kullanım için kauçuk taban.",
            "review": "Her kıyafete uyuyor, ilk günlerde biraz sert ama sonra açılıyor."
        },
        {
            "product_id": "P052",
            "title": "Puma Velocity Nitro 3 Kadın Koşu Ayakkabısı",
            "brand": "Puma",
            "category": "Ayakkabı",
            "price": 3999.0,
            "rating": 4.6,
            "description": "Nitro köpük ara taban, PumaGrip dış taban ve uzun mesafe koşularına uygun destek.",
            "review": "Uzun koşularda dizlerimi yormadı, kalıbı tam."
        },
        {
            "product_id": "P053",
            "title": "The North Face Resolve 2 Su Geçirmez Erkek Mont",
            "brand": "The North Face",
            "category": "Giyim",
            "price": 4999.0,
            "rating": 4.6,
            "description": "DryVent su geçirmez kumaş, ayarlanabilir kapüşon ve paketlenebilir hafif yapı.",
            "review": "Şiddetli yağmurda kuru kaldım, çantada az yer kaplıyor."
        },
        {
            "product_id": "P054",
            "title": "Columbia Peakfreak Su Geçirmez Trekking Botu",
            "brand": "Columbia",
            "category": "Ayakkabı",
            "price": 4599.0,
            "rating": 4.6,
            "description": "Omni-Tech su geçirmez membran, kaymaz taban ve bilek destekli outdoor bot.",
            "review": "Çamurlu patikada bile ayağım kuru kaldı, tutuşu çok iyi."
        },
        {
            "product_id": "P055",
            "title": "Under Armour Tech 2.0 Erkek Antrenman Tişörtü",
            "brand": "Under Armour",
            "category": "Giyim",
            "price": 799.0,
            "rating": 4.5,
            "description": "Hızlı kuruyan yumuşak kumaş, ter emici yapı ve koku önleyici teknoloji.",
            "review": "Spor salonunda ve koşuda rahat, yıkamada çekmedi."
        },
        {
            "product_id": "P056",
            "title": "Xiaomi Robot Vacuum S10+ Akıllı Robot Süpürge",
            "brand": "Xiaomi",
            "category": "Ev Aletleri",
            "price": 14999.0,
            "rating": 4.5,
            "description": "Lazer navigasyon, otomatik toz boşaltma istasyonu ve döner paspas sistemi.",
            "review": "Uygulaması kolay, evi kendi haritalıyor, neredeyse hiç bakım istemiyor."
        },
        {
            "product_id": "P057",
            "title": "Nespresso Vertuo Pop Kapsüllü Kahve Makinesi",
            "brand": "Nespresso",
            "category": "Ev Aletleri",
            "price": 3999.0,
            "rating": 4.4,
            "description": "Kapsül barkodunu okuyarak espresso ve büyük boy kahveyi tek tuşla hazırlar.",
            "review": "Pratik ve hızlı, ama kapsüller biraz pahalı."
        },
        {
            "product_id": "P058",
            "title": "Arzum Çaycı Klasik Çay Makinesi",
            "brand": "Arzum",
            "category": "Ev Aletleri",
            "price": 2299.0,
            "rating": 4.6,
            "description": "1.7 litre çelik demlik, demleme sonrası sıcak tutma ve kuru kaynama koruması.",
            "review": "Sabahları çayı kendisi demliyor, kalabalık aileler için vazgeçilmez."
        },
        {
            "product_id": "P059",
            "title": "Philips 3000 Serisi Buharlı Ütü",
            "brand": "Philips",
            "category": "Ev Aletleri",
            "price": 1799.0,
            "rating": 4.4,
            "description": "2400 W güç, seramik taban, dikey buhar ve kireç önleme sistemi.",
            "review": "Kırışıklıkları kolayca açıyor, su haznesi geniş."
        },
        {
            "product_id": "P060",
            "title": "Karaca Air Pro Cook XL Airfryer",
            "brand": "Karaca",
            "category": "Ev Aletleri",
            "price": 4299.0,
            "rating": 4.3,
            "description": "Yağsız pişirme, dijital dokunmatik panel ve 8 hazır pişirme programı.",
            "review": "Philips modeline göre daha uygun fiyatlı, tavukları güzel pişiriyor."
        }
    ]

TEST_QUERIES = [
        {
            "query_id": "Q01",
            "query": "apple iphone 15 pro",
            "type": "navigasyonel",
            "relevant_docs": {
                "P001": 3,
                "P031": 2,
                "P004": 1
            }
        },
        {
            "query_id": "Q02",
            "query": "samsung akıllı telefon",
            "type": "kategori",
            "relevant_docs": {
                "P005": 3,
                "P007": 3
            }
        },
        {
            "query_id": "Q03",
            "query": "apple macbook bilgisayar",
            "type": "navigasyonel",
            "relevant_docs": {
                "P010": 3
            }
        },
        {
            "query_id": "Q04",
            "query": "sony kablosuz kulaklık",
            "type": "navigasyonel",
            "relevant_docs": {
                "P016": 3,
                "P020": 1,
                "P018": 1,
                "P037": 1,
                "P036": 1
            }
        },
        {
            "query_id": "Q05",
            "query": "nike koşu ayakkabısı",
            "type": "navigasyonel",
            "relevant_docs": {
                "P021": 3,
                "P023": 1,
                "P050": 1,
                "P052": 1,
                "P051": 1
            }
        },
        {
            "query_id": "Q06",
            "query": "logitech kablosuz mouse",
            "type": "navigasyonel",
            "relevant_docs": {
                "P014": 3
            }
        },
        {
            "query_id": "Q07",
            "query": "philips airfryer",
            "type": "navigasyonel",
            "relevant_docs": {
                "P026": 3,
                "P060": 1
            }
        },
        {
            "query_id": "Q08",
            "query": "dyson kablosuz süpürge",
            "type": "navigasyonel",
            "relevant_docs": {
                "P028": 3,
                "P029": 1,
                "P056": 1
            }
        },
        {
            "query_id": "Q09",
            "query": "dizüstü bilgisayar",
            "type": "kategori",
            "relevant_docs": {
                "P012": 3,
                "P045": 3,
                "P010": 2,
                "P013": 2,
                "P044": 2
            }
        },
        {
            "query_id": "Q10",
            "query": "telefon kılıfı",
            "type": "kategori",
            "relevant_docs": {
                "P002": 3,
                "P006": 3,
                "P043": 3
            }
        },
        {
            "query_id": "Q11",
            "query": "gürültü engelleyici kulaklık",
            "type": "ozellik",
            "relevant_docs": {
                "P016": 3,
                "P037": 3,
                "P018": 2,
                "P036": 2,
                "P020": 2
            }
        },
        {
            "query_id": "Q12",
            "query": "su geçirmez bluetooth hoparlör",
            "type": "ozellik",
            "relevant_docs": {
                "P019": 3,
                "P039": 3
            }
        },
        {
            "query_id": "Q13",
            "query": "su geçirmez mont",
            "type": "ozellik",
            "relevant_docs": {
                "P025": 3,
                "P053": 3
            }
        },
        {
            "query_id": "Q14",
            "query": "hızlı şarj adaptörü",
            "type": "kategori",
            "relevant_docs": {
                "P009": 3,
                "P041": 3,
                "P040": 1,
                "P042": 1
            }
        },
        {
            "query_id": "Q15",
            "query": "akıllı saat",
            "type": "kategori",
            "relevant_docs": {
                "P034": 3,
                "P035": 3
            }
        },
        {
            "query_id": "Q16",
            "query": "robot süpürge",
            "type": "kategori",
            "relevant_docs": {
                "P029": 3,
                "P056": 3,
                "P028": 1
            }
        },
        {
            "query_id": "Q17",
            "query": "espresso makinesi",
            "type": "kategori",
            "relevant_docs": {
                "P030": 3,
                "P057": 2
            }
        },
        {
            "query_id": "Q18",
            "query": "oyun bilgisayarı",
            "type": "kategori",
            "relevant_docs": {
                "P013": 3,
                "P044": 3,
                "P049": 1
            }
        },
        {
            "query_id": "Q19",
            "query": "adidas koşu ayakkabısı",
            "type": "navigasyonel",
            "relevant_docs": {
                "P023": 3,
                "P050": 3,
                "P021": 1,
                "P052": 1
            }
        },
        {
            "query_id": "Q20",
            "query": "hafif dizüstü bilgisayar",
            "type": "ozellik",
            "relevant_docs": {
                "P010": 3,
                "P012": 3,
                "P045": 3
            }
        },
        {
            "query_id": "Q21",
            "query": "samsung kulaklık",
            "type": "navigasyonel",
            "relevant_docs": {
                "P036": 3
            }
        },
        {
            "query_id": "Q22",
            "query": "tablet",
            "type": "kategori",
            "relevant_docs": {
                "P046": 3,
                "P047": 3
            }
        },
        {
            "query_id": "Q23",
            "query": "kablolu kulaklık",
            "type": "ozellik",
            "relevant_docs": {
                "P038": 3
            }
        },
        {
            "query_id": "Q24",
            "query": "kahve makinesi",
            "type": "kategori",
            "relevant_docs": {
                "P030": 3,
                "P057": 3
            }
        },
        {
            "query_id": "Q25",
            "query": "iphone kılıf",
            "type": "kategori",
            "relevant_docs": {
                "P002": 3,
                "P043": 3,
                "P003": 1
            }
        },
        {
            "query_id": "Q26",
            "query": "laptop çantası",
            "type": "kategori",
            "relevant_docs": {
                "P011": 3
            }
        },
        {
            "query_id": "Q27",
            "query": "çay makinesi",
            "type": "kategori",
            "relevant_docs": {
                "P058": 3
            }
        },
        {
            "query_id": "Q28",
            "query": "kulaklık süngeri",
            "type": "navigasyonel",
            "relevant_docs": {
                "P017": 3
            }
        },
        {
            "query_id": "Q29",
            "query": "spor tişört",
            "type": "kategori",
            "relevant_docs": {
                "P024": 3,
                "P055": 3
            }
        },
        {
            "query_id": "Q30",
            "query": "su geçirmez ayakkabı",
            "type": "ozellik",
            "relevant_docs": {
                "P054": 3
            }
        },
        {
            "query_id": "Q31",
            "query": "sessiz mouse",
            "type": "ozellik",
            "relevant_docs": {
                "P014": 3
            }
        },
        {
            "query_id": "Q32",
            "query": "s pen kalem",
            "type": "ozellik",
            "relevant_docs": {
                "P005": 3,
                "P047": 3
            }
        },
        {
            "query_id": "Q33",
            "query": "120 hz amoled ekran",
            "type": "ozellik",
            "relevant_docs": {
                "P007": 3,
                "P033": 3,
                "P005": 2
            }
        }
    ]

CSV_FIELDS = ["product_id", "title", "brand", "category", "price", "rating", "description", "review"]


def create_dataset(data_dir: Path = DATA_DIR) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)

    with open(data_dir / "products.json", "w", encoding="utf-8") as f:
        json.dump(PRODUCTS, f, ensure_ascii=False, indent=2)

    with open(data_dir / "products.csv", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(PRODUCTS)

    with open(data_dir / "test_queries.json", "w", encoding="utf-8") as f:
        json.dump(TEST_QUERIES, f, ensure_ascii=False, indent=2)

    print(f"{len(PRODUCTS)} ürün (JSON + CSV) ve {len(TEST_QUERIES)} test sorgusu '{data_dir}' klasörüne yazıldı.")


if __name__ == "__main__":
    create_dataset()
