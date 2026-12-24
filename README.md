# Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru

[![Testler](https://github.com/EfeSurmen/zone-search-eticaret/actions/workflows/tests.yml/badge.svg)](https://github.com/EfeSurmen/zone-search-eticaret/actions/workflows/tests.yml)

**Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği, Proje 1.2**, kategori: Arama Motoru Geliştirme

| Öğrenci numarası | Ad soyad | GitHub |
|---|---|---|
| 21YÖBİ1041 | Efe Baran Sürmen | [EfeSurmen](https://github.com/EfeSurmen) |
| 22YÖBİ1020 | Nisa Nur Demirci | [nisanurdemirci](https://github.com/nisanurdemirci) |

- **Web sitesi (kurulum gerekmez):** https://efesurmen.github.io/zone-search-eticaret/
- **Teknik proje raporu:** [`rapor/Teknik_Proje_Raporu.pdf`](rapor/Teknik_Proje_Raporu.pdf) ([Word sürümü](rapor/Teknik_Proje_Raporu.docx))
- **Proje posteri:** [`rapor/Proje_Posteri.pdf`](rapor/Proje_Posteri.pdf)
- **Kaynak kod:** https://github.com/EfeSurmen/zone-search-eticaret ve https://github.com/nisanurdemirci/zone-search-eticaret (aynı proje, iki ekip üyesinin hesabında)

Bu projede e-ticaret ürünleri **başlık, marka, açıklama ve müşteri yorumu** bölgelerine ayrılarak bölgesel ters dizinde (zone index) tutulur. Sonuçlar **ağırlıklı bölge skoru** (dört eşleşme yöntemiyle, BM25F dahil) ile sıralanır, arama istenirse tek bir bölgeyle sınırlanabilir (`marka:apple kılıf`) ve **kategori, fiyat aralığı ve puan** filtreleri parametrik bir indeksle sorguya eklenir. Farklı bölge ağırlıklarının arama hassasiyetine ve tahmini tıklama oranına (CTR) etkisi, elle etiketlenmiş 33 test sorgusu üzerinde istatistiksel testlerle karşılaştırılmıştır.

![Arama sayfası](docs/ekran_arama.png)

## Değerlendirme kriterleri ve karşılıkları

| Kriter | Ağırlık | Projede nerede |
|---|---|---|
| Teorik doğruluk ve algoritma mimarisi | %30 | Bölgesel ters dizin, ağırlıklı bölge skoru (Σ gᵢ·sᵢ), dört eşleşme yöntemi (kapsama, Boolean, TF-IDF lnc.ltc, BM25F), bölgede arama (`marka:apple`), ikili aramalı parametrik indeks, k-gram + düzenleme mesafesiyle yazım düzeltme. Rapor Bölüm 2–3, `src/` |
| Kod kalitesi ve modülerlik | %25 | Her sorumluluk ayrı modülde (`src/`), tip ipuçları, açıklayıcı hata sınıfları (`CatalogError`, `WeightError`, `APIError`), 109 birim testi, GitHub Actions ile Windows, macOS ve Linux'ta, Python 3.9 (Windows ve Linux'ta) ve en yeni sürümde otomatik test |
| Deneysel başarım ve analiz | %25 | P@3, R-Precision, Recall@5, MAP, MRR, NDCG@3/5, tahmini CTR@3, gecikme; %95 güven aralıkları; t-testi, Wilcoxon ve permütasyon testleri; duyarlılık, ızgara arama, çapraz doğrulama, eşleşme yöntemleri, düz indeks (BM25) karşılaştırması, ön işleme ablasyonu, yazım hatası deneyi. `experiments.py`, `outputs/` |
| Teknik proje raporu | %12 | `rapor/Teknik_Proje_Raporu.pdf` |
| Demo ve sunum / arayüz | %8 | Web sitesi (`python server.py` ya da GitHub Pages) ve komut satırı (`cli.py`) |

## Proje kataloğundaki maddeler

| Madde | Karşılığı |
|---|---|
| JSON/CSV ürün kataloğunun bölgesel indeksleme mimarisine dönüştürülmesi | `src/zone_indexer.py`: JSON ve CSV okur, kayıtları doğrular, her bölge için ayrı ters dizin, terim ve belge frekansları tutar |
| Bölge ağırlıklarına göre Weighted Zone Score hesaplayan sıralayıcı | `src/search_engine.py`: `skor = Σ gᵢ·sᵢ`, varsayılan ağırlıklar 0.4 / 0.3 / 0.2 / 0.1 |
| Fiyat aralığı ve kategori gibi parametrik filtrelerle sorgu birleştirme | `src/parametric_index.py`: kategori sözlüğü, fiyat ve puan için ikili aramalı aralık sorgusu |
| Ağırlık kombinasyonlarının CTR tahmini ve arama hassasiyetine etkisi | `experiments.py`: 6 senaryo, anlamlılık testleri, duyarlılık, ızgara arama, çapraz doğrulama |
| Teslim: bölgesel arama motoru kütüphanesi | `src/` paketi |
| Teslim: CLI veya web demo arayüzü | İkisi de var: `cli.py` ve web sitesi (`server.py` + `index.html`) |
| Teslim: deneysel karşılaştırma raporu | `rapor/`; tablolar `outputs/results/`, grafikler `outputs/figures/` |

## Kurulum ve çalıştırma

### Gereksinimler

- **Python 3.9 veya üzeri** (Python 3.9, 3.10 ve 3.13 ile denendi; GitHub Actions her gönderimde Windows, macOS ve Linux'ta test eder) ve **Git**.
- Harici sistem bağımlılığı, veritabanı, API anahtarı ya da ortam değişkeni yoktur; bu yüzden `.env` dosyası gerekmez.
- Veri hazırdır: ürün kataloğu ve test sorguları depodaki `data/` klasöründe gelir, indirme ya da hazırlama adımı yoktur.

### Adım adım

**1. Depoyu indirin**

```bash
git clone https://github.com/EfeSurmen/zone-search-eticaret.git
cd zone-search-eticaret
```

Aynı proje https://github.com/nisanurdemirci/zone-search-eticaret adresinde de vardır; ikisinden biri yeterlidir.

**2. Sanal ortamı oluşturun ve etkinleştirin**

```bash
python -m venv .venv
```

| Sistem | Etkinleştirme komutu |
|---|---|
| macOS / Linux | `source .venv/bin/activate` |
| Windows (Komut İstemi) | `.venv\Scripts\activate.bat` |
| Windows (PowerShell) | `.venv\Scripts\Activate.ps1` |

macOS ve Linux'ta `python` yerine `python3`, Windows'ta `py` yazmak gerekebilir.

**3. Bağımlılıkları kurun**

```bash
python -m pip install -r requirements.txt
```

**4. Uygulamayı çalıştırın (ana komut)**

```bash
python server.py
```

Tarayıcıda **http://localhost:8000** adresini açın. Kapatmak için terminalde `Ctrl + C`.

**5. Kontrol edin (isteğe bağlı)**

```bash
python kontrol.py         # Python sürümü, dosyalar, arama motoru, komut satırı, site ve testler
python -m pytest          # 109 birim testi
python experiments.py     # bütün deneyler, tablolar ve grafikler (~15 s)
```

Not: Web sitesi (`server.py`) ve komut satırı (`cli.py`) yalnızca Python'un standart kütüphanesini kullanır, 3. adım atlansa da çalışır. `requirements.txt` içindeki paketler deneyler, grafikler ve testler içindir. Çift tıklayarak açmak için `baslat_windows.bat` (Windows) ya da `baslat_mac.command` (macOS, ilk açılışta *sağ tık → Aç*) da kullanılabilir. Site kurulum olmadan tarayıcıda da açılır: https://efesurmen.github.io/zone-search-eticaret/ (ilk açılış 10–30 saniye sürebilir).

### Komut satırı

```bash
python cli.py "kablosuz kulaklık" --max-price 10000 --explain
python cli.py "kablosuz kulaklık" --scoring bm25f --explain
python cli.py "marka:apple kılıf"                  # yalnızca markası Apple olan ürünlerde kılıf
python cli.py 'açıklama:"su geçirmez" mont'        # ifadeyi yalnızca açıklamada arar
python cli.py "samsng kulaklk"                     # yazım önerisi gösterir
python cli.py --interactive
python generate_data.py                            # katalog ve test sorgularını yeniden üretir
```

## Web sitesi

| Sayfa | İçerik |
|---|---|
| Ara | Yazdıkça sonuçlar ve otomatik tamamlama, "Bunu mu demek istediniz?", bölgede arama (`marka:` yazınca markalar önerilir, etkin kısıt bölge renginde bir etiketle gösterilir), sonuç sayılarıyla kategori filtresi, fiyat ve puan filtreleri, arama bandında dört bölge ağırlığı için kaydırıcılar ve dört eşleşme yöntemi, sıralama. Ağırlık ya da yöntem değişince sonuçlar yeni sıralarına kayarak geçer, yükselen ürünler işaretlenir. Vurgulanan kelimenin rengi eşleştiği bölgeyi, her sonucun çubuğu bölgelerin skora katkısını gösterir. Ürüne tıklanınca skorun bölge bölge dökümü açılır. Sorgu test kümesindeyse NDCG@3, P@3, AP ve tahmini CTR anında gösterilir; sonuçlarda alakalılık etiketleri görünür. |
| Ağırlık karşılaştırma | Aynı sorgu için iki ağırlık ayarını yan yana gösterir; her ürünün kaç sıra yer değiştirdiği oklarla işaretlenir. |
| Deneyler | Seçili ağırlıkların 33 test sorgusundaki başarımı (varsayılana göre farklarla), rapordaki bütün tablolar ve rapordaki grafiklerin veriden çizilen animasyonlu sürümleri (sekmeyle ölçüt değiştirme, üzerine gelince değer, tablo görünümü). |
| Dizin | Bölge sözlükleri, bir terimin her bölgedeki gönderim listesi, ürün kataloğu ve alakalılık etiketleri. |
| Hakkında | Yöntemin özeti, proje ekibi ve GitHub adresleri, çalıştırma komutları. |

Site tek bir `index.html` ve `web/` klasöründen oluşur. `python server.py` ile açıldığında arama motoru bilgisayardaki Python'da çalışır. GitHub Pages'te sunucu olmadığı için aynı `src/` kodu Pyodide (WebAssembly) ile tarayıcıda çalıştırılır. İki durumda da bütün sayılar `src/webapi.py` içindeki aynı işlevlerden gelir.

| | |
|---|---|
| ![Ürün detayı](docs/ekran_urun_detayi.png) | ![Deneyler](docs/ekran_deneyler.png) |
| ![Ağırlık karşılaştırma](docs/ekran_karsilastirma.png) | ![Dizin](docs/ekran_dizin.png) |

## Klasör yapısı

```
├── index.html              web sitesinin giriş sayfası (yerel sunucu ve GitHub Pages)
├── web/                    sitenin stil, betik ve yazı tipi dosyaları (app.js, charts.js, app.css, engine.js, worker.mjs, fonts/)
├── server.py               siteyi yerelde çalıştıran sunucu (standart kütüphane)
├── cli.py                  komut satırı arayüzü
├── experiments.py          deneyleri çalıştırır, tablo ve grafikleri üretir
├── kontrol.py              projenin bu bilgisayarda çalıştığını tek komutla doğrular
├── generate_data.py        ürün kataloğu ve test sorguları
├── baslat_mac.command      macOS için çift tıklayarak çalıştırma
├── baslat_windows.bat      Windows için çift tıklayarak çalıştırma
├── src/
│   ├── preprocessor.py     Türkçe ön işleme, hafif kök bulucu, aksan normalizasyonu
│   ├── zone_indexer.py     JSON/CSV okuma, doğrulama, bölgesel ters dizin, tf/df istatistikleri
│   ├── parametric_index.py kategori / fiyat / puan indeksi
│   ├── search_engine.py    ağırlıklı bölge skoru, dört eşleşme yöntemi (BM25F dahil), filtreli arama
│   ├── query_parser.py     bölgede arama sözdizimi (marka:apple, açıklama:"su geçirmez")
│   ├── spelling.py         k-gram dizini ve düzenleme mesafesiyle yazım düzeltme
│   ├── evaluator.py        P@k, R-Precision, Recall@k, MAP, MRR, NDCG@k, tahmini CTR
│   ├── significance.py     eşleştirilmiş t-testi, Wilcoxon, permütasyon testi, bootstrap güven aralığı
│   ├── experiment.py       bütün deneyler
│   ├── console.py          Windows'ta Türkçe karakterli çıktı için UTF-8 ayarı
│   └── webapi.py           web sitesinin kullandığı JSON işlevleri
├── data/                   products.json, products.csv, test_queries.json
├── outputs/                results/ (CSV tablolar), figures/ (PNG grafikler), summary.json
├── rapor/                  teknik proje raporu (PDF ve Word) ve proje posteri
├── tests/                  birim testleri
├── docs/                   ekran görüntüleri
└── .github/workflows/      GitHub'da otomatik test
```

## Yöntem

**Ön işleme.** Türkçe'ye uygun küçük harf (`I → ı`, `İ → i`), noktalama temizliği, durak kelimeler, hafif kök bulma ve aksan normalizasyonu. Kök bulucu yalnızca çekim eklerini (çoğul, iyelik, hal) atar; *-lı/-sız* gibi yapım eklerine dokunmaz, böylece *kablosuz* ile *kablolu* aynı köke inmez. Aksan normalizasyonu sayesinde Türkçe klavye kullanmayan kullanıcının yazdığı *akilli saat* sorgusu *akıllı saat* ile eşleşir.

**Skor.** Sorgu *q* için ürün *d*'nin skoru

```
skor(d, q) = Σᵢ gᵢ · sᵢ(d, q)          Σᵢ gᵢ = 1,   0 ≤ sᵢ ≤ 1
```

| Yöntem | sᵢ(d, q) | Not |
|---|---|---|
| `coverage` (varsayılan) | `|q ∩ bölgeᵢ(d)| / |q|` | Tek terimli sorguda Manning vd. (2008, Bölüm 6.1) Boolean skoruna eşittir |
| `boolean` | Sorgu terimlerinin tamamı bölgede geçiyorsa `1`, değilse `0` | Ders kitabı tanımının çok terimli sorgulara katı uygulanışı |
| `tfidf` | `cos(q, bölgeᵢ(d))`, SMART **lnc.ltc** | Bölge: `(1 + log₁₀ tf)`, L2 normu; sorgu: `(1 + log₁₀ tf) · log₁₀(N/df)`, L2 normu |
| `bm25f` | Bölgenin BM25F skorundaki payı | Robertson vd. (2004); aşağıda |

Ağırlıklar her zaman toplamı 1 olacak şekilde ölçeklenir. Eşit skorda önce müşteri puanı, sonra ürün kimliği belirleyicidir.

**BM25F.** Bölge ağırlıkları alan güçlendirme katsayısı olur (`w_f = 4 · g_f`). Terim frekansları önce bölgeler üzerinden ağırlıklı toplanır, doygunluk bu toplama uygulanır; böylece bir terimin birden çok bölgede geçmesi skoru doğrusal büyütmez. Skor, sorgunun alabileceği en yüksek değere bölünerek [0, 1) aralığına getirilir; her bölgenin payı toplamdaki payıyla orantılıdır.

```
tf~(t, d) = Σ_f w_f · tf_f(t, d) / B_f        B_f = (1 − b_f) + b_f · len_f(d) / avglen_f
BM25F(d, q) = Σ_t idf(t) · tf~ · (k1 + 1) / (k1 + tf~)        k1 = 1.2,  b = 0.75 (markada 0)
```

İlk üç yöntemde skor ağırlıklara göre doğrusal olduğu için deneylerde aday matrisi bir kez hesaplanıp her ağırlık için `S · g` ile sıralanır; BM25F doğrusal olmadığından her ağırlıkta yeniden hesaplanır.

**Bölgede arama.** Kelimenin önüne bölge adı yazılarak arama tek bölgeyle sınırlanır: `marka:apple kılıf`, `başlık:kulaklık`, `açıklama:"su geçirmez" mont`. Kısıtlı kelime ürünün o bölgesinde geçmek zorundadır (Boolean koşul) ve skora yalnızca o bölgeden katkı verir; Manning vd. (2008, Bölüm 6.1) bunu bölge sorgusu olarak anlatır. Bölge adları aksansız ya da İngilizce de yazılabilir; tanınmayan bir alan adı (`renk:mavi`) sıradan metin sayılır. Yazım düzeltmesi öneki korur (`marka:aple` → `marka:apple`).

**Parametrik filtreler.** Kategori için sözlük, fiyat ve puan için sıralı diziler tutulur. Aralığın sınırları ikili arama ile `O(log N)` sürede bulunur ve sorgunun aday kümesiyle kesiştirilir. Filtreler skoru değiştirmez.

**Yazım düzeltme.** Dizinde karşılığı olmayan kelimeler için katalogdaki kelimelerin bigram dizininden Jaccard benzerliği 0.3'ün üzerinde olan adaylar bulunur. Bunlar arasından Levenshtein düzenleme mesafesi en küçük olan seçilir (Manning vd. 2008, Bölüm 3.3).

**Değerlendirme.** 60 ürün, 33 sorgu (10 marka/model, 14 kategori, 9 özellik sorgusu), 0–3 dereceli alakalılık etiketleri. Tahmini CTR, pozisyon tabanlı tıklama modeliyle hesaplanır:

```
CTR@k = (100 / k) · Σᵢ P(inceleme | i) · P(tıklama | dereceᵢ)
P(inceleme | i) = 0.68, 0.42, 0.28, ...      P(tıklama | g) = max(0.02, (2ᵍ − 1) / 2³)
```

## Sonuçlar

Varsayılan eşleşme yöntemi (kapsama oranı), 33 sorgu ortalaması; köşeli parantezde %95 bootstrap güven aralığı:

| Senaryo (başlık/marka/açıklama/yorum) | P@3 | MAP | MRR | NDCG@3 | Tahmini CTR@3 |
|---|---|---|---|---|---|
| **Varsayılan (0.4/0.3/0.2/0.1)** | 0.606 | 0.904 | **0.965** | **0.937** [0.89–0.97] | **%26.68** |
| Başlık ağırlıklı (0.6/0.2/0.1/0.1) | **0.636** | **0.910** | 0.944 | 0.927 [0.86–0.98] | %26.12 |
| Marka ağırlıklı (0.2/0.6/0.1/0.1) | 0.606 | 0.907 | 0.965 | 0.937 [0.89–0.97] | %26.68 |
| Eşit (0.25/0.25/0.25/0.25) | 0.596 | 0.874 | 0.934 | 0.902 [0.84–0.95] | %25.50 |
| Açıklama+Yorum (0.1/0.1/0.4/0.4) | 0.485 | 0.699 | 0.743 | 0.659 [0.54–0.77] | %19.05 |
| Yalnız başlık (1/0/0/0) | 0.576 | 0.832 | 0.917 | 0.868 [0.76–0.96] | %24.39 |

Bölgesel indeks ile metnin tamamını tek alanda tutan düz indeks (varsayılan ağırlıklar):

| Eşleşme yöntemi | Düz indeks NDCG@3 | Bölgesel indeks NDCG@3 | Fark | Permütasyon p |
|---|---|---|---|---|
| Kapsama oranı | 0.934 | 0.937 | +0.003 | 0.910 |
| TF-IDF kosinüs (lnc.ltc) | 0.875 | **0.952** | **+0.077** | **0.004** |
| BM25F (düz indekste BM25) | 0.885 | **0.950** | **+0.066** | **0.002** |

Eşleşme yöntemleri (varsayılan ağırlıklar; p-değerleri kapsama oranına göre NDCG@3 farkı için):

| Yöntem | P@3 | MAP | NDCG@3 | Tahmini CTR@3 | Permütasyon p |
|---|---|---|---|---|---|
| Kapsama oranı | 0.606 | 0.904 | 0.937 | %26.68 | referans |
| Boolean | 0.434 | 0.606 | 0.779 | %22.20 | **0.002** |
| TF-IDF kosinüs | 0.626 | **0.916** | **0.952** | %27.07 | 0.250 |
| BM25F | **0.646** | 0.914 | 0.950 | **%27.17** | 0.485 |

Öne çıkan bulgular:

- **Başlık ve marka bölgelerine yüksek ağırlık vermek gerekli ama tek başına yeterli değil.** Açıklama ve yoruma ağırlık kaydırmak başarımı belirgin biçimde düşürüyor (NDCG@3 0.937 → 0.659, p < 0.001). Sebep, açıklamasında başka bir markanın cihaz adı geçen aksesuarların üst sıralara çıkması.
- **Sorgu türü önemli.** Yalnız başlık ağırlığı marka/model sorgularında en iyisi (NDCG@3 0.975), özellik sorgularında 0.627'ye düşüyor.
- **Bölgelere ayırmak, TF-IDF eşleşmesiyle anlamlı kazanç sağlıyor.** Düz indekste açıklamasında ve yorumunda hedef ürünün adı geçen aksesuarlar öne çıkıyor; örneğin "apple macbook bilgisayar" aramasında ilk sırada MacBook çantası var. Bölgesel indeks 10 sorguda kazandırıyor (NDCG@3 +0.13 ile +0.37). Özelliklerin zaten açıklamada geçtiği 3 özellik sorgusunda ise biraz kaybettiriyor (−0.08 ile −0.12).
- **Varsayılan ağırlıklar sağlam bir seçim.** Izgara aramanın en iyisi (0.6/0.2/0.2/0, NDCG@3 0.945) birini dışarıda bırak çapraz doğrulamada varsayılanın altında kalıyor (0.922 ve 0.937).
- **TF-IDF ve BM25F biraz daha iyi, fark anlamlı değil** (NDCG@3 0.952 ve 0.950; p = 0.25 ve 0.49). BM25F ilk üç sonuçta en isabetli yöntem (P@3 0.646) ve en büyük kazancı özellik sorgularında sağlıyor (0.858 → 0.933). Izgara aramada bütün yöntemlerin en yüksek NDCG@3'ü BM25F'te çıkıyor (0.964, ağırlıklar 0.8/0.1/0.1/0). Katı Boolean eşleşme anlamlı biçimde kötü (0.779, p = 0.002).
- **Bölgesel BM25F, düz BM25'ten anlamlı biçimde iyi** (0.950 ve 0.885, p = 0.002): 10 sorguda kazandırıyor, hiçbir sorguda kaybettirmiyor. Robertson vd. (2004) de alanları ayrı tutmanın tek alanlı BM25'ten iyi sonuç verdiğini gösterir.
- **Yazım düzeltme**, bir harfi bozulmuş sorgularda NDCG@3'ü 0.829'dan 0.937'ye geri getiriyor; 33 hatalı sorgunun 32'si doğru sorguya dönüyor.
- **Aksan normalizasyonu**, Türkçe karakter kullanılmadan yazılan sorgularda NDCG@3'ü 0.750'den 0.937'ye çıkarıyor.
- **Hız.** 60 ürünlük katalogda bir sorgu ortalama 0.07 ms sürüyor; katalog 6.000 ürüne çoğaltıldığında ortalama 7 ms (Python 3.13; süreler makineye göre değişir).

| | |
|---|---|
| ![](outputs/figures/01_senaryo_metrikleri.png) | ![](outputs/figures/10_duz_indeks_karsilastirma.png) |
| ![](outputs/figures/03_sorgu_turu_ndcg.png) | ![](outputs/figures/09_skor_modlari.png) |
| ![](outputs/figures/05_izgara_arama.png) | ![](outputs/figures/11_yazim_hatasi.png) |

## Sınırlılıklar

- Katalog ve etiketler elle hazırlandı; 33 sorgu küçük farkları ayırt edecek istatistiksel güce sahip değil.
- CTR gerçek tıklama kaydından değil, pozisyon tabanlı modelden tahmin ediliyor; senaryolar arasındaki fark yorumlanmalı.
- Kapsama oranı yöntemi terimin kaç kez geçtiğine ve ne kadar nadir olduğuna bakmaz. Bu yüzden "apple iphone 15 pro" sorgusunda Apple'ın kendi iPhone kılıfı telefonun önüne geçebiliyor; kategori = Telefon filtresi bunu düzeltiyor. BM25F'in k1 ve b değerleri bu küçük katalogda ayarlanmadı, literatürdeki yaygın değerler kullanıldı.
- Hafif kök bulucu sözlük kullanmaz; *telefonuma*, *kulaklığıma* gibi biçimleri her zaman doğru köke indiremez.
- Tarayıcı sürümünde ilk yükleme Pyodide nedeniyle yavaştır.

## Kaynaklar

- C. D. Manning, P. Raghavan, H. Schütze. *Introduction to Information Retrieval*. Cambridge University Press, 2008. Bölüm 3.3 (Spelling correction), 6.1 (Parametric and zone indexes), 6.4 (Variant tf-idf functions), 8 (Evaluation).
- K. Järvelin, J. Kekäläinen. Cumulated gain-based evaluation of IR techniques. *ACM TOIS*, 2002.
- N. Craswell, O. Zoeter, M. Taylor, B. Ramsey. An experimental comparison of click position-bias models. *WSDM*, 2008.
- O. Chapelle, D. Metzler, Y. Zhang, P. Grinspan. Expected reciprocal rank for graded relevance. *CIKM*, 2009.
- T. Joachims, L. Granka, B. Pan, H. Hembrooke, G. Gay. Accurately interpreting clickthrough data as implicit feedback. *SIGIR*, 2005.
- M. D. Smucker, J. Allan, B. Carterette. A comparison of statistical significance tests for information retrieval evaluation. *CIKM*, 2007.
- B. Efron, R. Tibshirani. *An Introduction to the Bootstrap*. Chapman & Hall, 1993.
- S. Robertson, H. Zaragoza, M. Taylor. Simple BM25 extension to multiple weighted fields. *CIKM*, 2004.
