# Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru

**Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği — Proje 1.2** · Kategori: Arama Motoru Geliştirme
Efe Baran Sürmen · 21YÖBİ1041 · Nisa Nur Demirci · 22YÖBİ1020

### ▶ Uygulamayı aç: **https://efesurmen.github.io/zone-search-eticaret/**

Kurulum gerekmez; uygulama doğrudan tarayıcıda çalışır. İlk açılışta Python ortamı tarayıcıya yüklendiği için 20–60 saniye beklemek gerekebilir.

Bu projede, e-ticaret ürünlerini **başlık, marka, açıklama ve müşteri yorumları** bölgelerine ayırarak Bölgesel İndeksleme (Zone Indexing) ve ağırlıklı skorlama ile sıralayan; **kategori, fiyat ve puan** filtrelemesi yapabilen bir arama motoru geliştirilmiştir. Farklı bölge ağırlık kombinasyonlarının arama hassasiyeti ve tahmini tıklama oranı (CTR) üzerindeki etkileri 33 etiketli test sorgusu üzerinde karşılaştırmalı olarak analiz edilmiştir.

![Arama ekranı](docs/ekran_arama.png)

## Hızlı başlangıç

| Yöntem | Ne yapmalı |
|---|---|
| **Tarayıcıda (önerilen)** | https://efesurmen.github.io/zone-search-eticaret/ adresini açın |
| **macOS'ta yerel** | Depoyu indirin, `baslat_mac.command` dosyasına çift tıklayın (ilk açılışta *sağ tık → Aç*) |
| **Windows'ta yerel** | Depoyu indirin, `baslat_windows.bat` dosyasına çift tıklayın |
| **Elle** | Aşağıdaki *Kurulum* bölümü |

Başlatma betikleri ilk çalıştırmada bir sanal ortam (`.venv`) kurup bağımlılıkları yükler, ardından uygulamayı tarayıcıda `http://localhost:8501` adresinde açar. Python 3.9 veya üzeri gerekir.

Teknik proje raporu: [`rapor/Teknik_Proje_Raporu.docx`](rapor/Teknik_Proje_Raporu.docx)

## Proje gereksinimleri ve karşılıkları

| Gereksinim (proje kataloğu) | Bu depodaki karşılığı |
|---|---|
| JSON/CSV kataloğun bölgesel indeksleme mimarisine dönüştürülmesi | `src/zone_indexer.py` — JSON ve CSV okur, kayıtları doğrular, her bölge için ayrı ters dizin, terim frekansları ve belge frekansları tutar |
| Bölge ağırlıklarına göre Weighted Zone Score hesaplayan sıralayıcı | `src/search_engine.py` — `score = Σ gᵢ·sᵢ`, varsayılan ağırlıklar 0.4 / 0.3 / 0.2 / 0.1; üç bölge içi skor modu (kapsama oranı, Boolean, TF-IDF) |
| Fiyat aralığı ve kategori gibi parametrik filtrelerle sorgu birleştirme | `src/parametric_index.py` — kategori sözlüğü, fiyat/puan için ikili aramalı aralık sorgusu |
| Ağırlık kombinasyonlarının CTR tahmini ve arama hassasiyetine etkisi | `experiments.py` — 6 senaryo, anlamlılık testleri, duyarlılık, ızgara arama, çapraz doğrulama, skor modu karşılaştırması |
| Bölgesel arama motoru kütüphanesi | `src/` paketi, 44 birim testi |
| CLI veya Web demo arayüzü | ikisi de var: `cli.py` ve `app.py` (Streamlit); `app.py` ayrıca kurulumsuz olarak tarayıcıda çalışır |
| Deneysel karşılaştırma raporu | `rapor/` altındaki teknik rapor; tablolar `outputs/results/`, grafikler `outputs/figures/` |

## Kurulum

```bash
git clone https://github.com/EfeSurmen/zone-search-eticaret.git
cd zone-search-eticaret
python3 -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Çalıştırma

```bash
# Web arayüzü
streamlit run app.py

# Komut satırı
python cli.py "kablosuz kulaklık" --max-price 10000 --explain
python cli.py "kablosuz kulaklık" --scoring tfidf --explain
python cli.py "telefon kılıfı" --weights 0.6 0.2 0.1 0.1
python cli.py "nike koşu ayakkabısı" --catalog data/products.csv
python cli.py --interactive

# Tüm deneyleri yeniden üret (tablolar + grafikler)
python experiments.py

# Birim testleri (44 test)
python -m pytest

# Veri setini yeniden oluştur (data/products.json, products.csv, test_queries.json)
python generate_data.py
```

## Klasör yapısı

```
├── index.html              kurulumsuz tarayıcı sürümü (stlite: Streamlit + Pyodide)
├── baslat_mac.command      macOS için çift tıklayarak çalıştırma
├── baslat_windows.bat      Windows için çift tıklayarak çalıştırma
├── app.py                  Streamlit web arayüzü
├── cli.py                  komut satırı arayüzü
├── experiments.py          deneyleri çalıştırır, tablo ve grafikleri üretir
├── generate_data.py        ürün kataloğu ve test sorguları
├── src/
│   ├── preprocessor.py     Türkçe ön işleme, hafif kök bulucu, aksan normalizasyonu
│   ├── zone_indexer.py     JSON/CSV okuma, doğrulama, bölgesel ters dizin, tf/df istatistikleri
│   ├── parametric_index.py kategori / fiyat / puan indeksi
│   ├── search_engine.py    ağırlıklı bölge skoru, üç bölge içi skor modu, filtreli arama
│   ├── evaluator.py        P@k, R-Precision, Recall@k, MAP, MRR, NDCG@k, tahmini CTR
│   ├── significance.py     eşleştirilmiş t-testi, Wilcoxon, permütasyon testi
│   └── experiment.py       senaryo, duyarlılık, ızgara arama, LOOCV, ablasyon, ölçeklenme, skor modları
├── data/                   products.json, products.csv, test_queries.json
├── outputs/
│   ├── results/            deney tabloları (CSV)
│   ├── figures/            grafikler (PNG)
│   └── summary.json        özet değerler
├── rapor/                  teknik proje raporu
├── tests/test_core.py      birim testleri
└── docs/                   ekran görüntüleri
```

## Yöntem

**Ön işleme.** Türkçe'ye uygun küçük harf (`I → ı`, `İ → i`), noktalama temizliği, durak kelimeler, hafif kök bulma ve aksan normalizasyonu. Kök bulucu yalnızca çekim eklerini (çoğul, iyelik, hal) atar; *-lı/-sız* gibi yapım eklerine dokunmaz, böylece *kablosuz* ile *kablolu* aynı köke inmez. Aksan normalizasyonu sayesinde Türkçe klavye kullanmayan kullanıcının yazdığı *akilli saat* sorgusu *akıllı saat* ile eşleşir.

**Skor.** Sorgu *q* için ürün *d*'nin skoru

```
score(d, q) = Σᵢ gᵢ · sᵢ(d, q)          Σᵢ gᵢ = 1,   0 ≤ sᵢ ≤ 1
```

Bölge içi eşleşme derecesi `sᵢ` üç şekilde hesaplanabilir (arayüzde kenar çubuğundan, CLI'da `--scoring` ile seçilir):

| Mod | sᵢ(d, q) | Not |
|---|---|---|
| `coverage` (varsayılan) | `|q ∩ zoneᵢ(d)| / |q|` | Tek terimli sorguda Manning vd. (2008, Bölüm 6.1) Boolean skoruna eşittir |
| `boolean` | `1`, sorgu terimlerinin tamamı bölgede geçiyorsa; aksi hâlde `0` | Ders kitabı tanımının çok terimli sorgulara katı uygulanışı |
| `tfidf` | `cos(q, zoneᵢ(d))`, SMART **lnc.ltc** | Bölge: `(1 + log₁₀ tf)`, L2 normu; sorgu: `(1 + log₁₀ tf) · log₁₀(N/df)`, L2 normu |

Üç modda da skor ağırlıklara göre doğrusaldır. Ağırlıklar her zaman toplamı 1 olacak şekilde ölçeklenir. Eşit skorda önce müşteri puanı, sonra ürün kimliği belirleyicidir.

**Parametrik filtreler.** Kategori için sözlük, fiyat ve puan için sıralı diziler tutulur; aralığın sınırları ikili arama ile `O(log N)` sürede bulunur ve sorgunun aday kümesiyle kesiştirilir. Filtreler skoru değiştirmez.

**Değerlendirme.** 60 ürün, 33 sorgu (10 marka/model, 14 kategori, 9 özellik sorgusu), 0–3 dereceli alakalılık etiketleri. Ölçütler: P@3, R-Precision, Recall@5, MAP, MRR, NDCG@3, NDCG@5 ve pozisyon tabanlı tıklama modeline göre **tahmini CTR@3**:

```
CTR@k = (100 / k) · Σᵢ P(incelenme | i) · P(tıklama | dereceᵢ)
P(incelenme | i) = 0.68, 0.42, 0.28, ...      P(tıklama | g) = max(0.02, (2ᵍ − 1) / 2³)
```

## Sonuçlar

Varsayılan skor modu (kapsama oranı) ve 33 sorgu ortalaması (tamamı `outputs/results/senaryo_ozet.csv`):

| Senaryo (başlık/marka/açıklama/yorum) | P@3 | MAP | MRR | NDCG@3 | Tahmini CTR@3 |
|---|---|---|---|---|---|
| **Varsayılan (0.4/0.3/0.2/0.1)** | 0.606 | 0.904 | **0.965** | **0.937** | **%26.68** |
| Başlık ağırlıklı (0.6/0.2/0.1/0.1) | **0.636** | **0.910** | 0.944 | 0.927 | %26.12 |
| Marka ağırlıklı (0.2/0.6/0.1/0.1) | 0.606 | 0.907 | 0.965 | 0.937 | %26.68 |
| Eşit (0.25/0.25/0.25/0.25) | 0.596 | 0.874 | 0.934 | 0.902 | %25.50 |
| Açıklama+Yorum (0.1/0.1/0.4/0.4) | 0.485 | 0.699 | 0.743 | 0.659 | %19.05 |
| Yalnız başlık (1/0/0/0) | 0.576 | 0.832 | 0.917 | 0.869 | %24.39 |

![Senaryo karşılaştırması](outputs/figures/01_senaryo_metrikleri.png)

Bölge içi skor modları, varsayılan ağırlıklarda (`outputs/results/skor_modlari.csv`):

| Bölge içi skor modu | P@3 | MAP | MRR | NDCG@3 | Tahmini CTR@3 | Permütasyon p (NDCG@3, kapsamaya göre) |
|---|---|---|---|---|---|---|
| Kapsama oranı (varsayılan) | 0.606 | 0.904 | 0.965 | 0.937 | %26.68 | — |
| Boolean (bölge içinde AND) | 0.434 | 0.606 | 0.848 | 0.779 | %22.20 | 0.002 |
| **TF-IDF kosinüs (lnc.ltc)** | **0.626** | **0.916** | **0.970** | **0.952** | **%27.07** | 0.250 |

![Skor modları](outputs/figures/09_skor_modlari.png)

Öne çıkan bulgular:

- **Başlık ve marka bölgelerine yüksek ağırlık vermek gerekli ama tek başına yeterli değil.** Açıklama ve yoruma ağırlık kaydırmak başarımı belirgin biçimde düşürüyor (NDCG@3 0.937 → 0.659, permütasyon testi p < 0.001). Sebep, açıklamasında başka bir markanın cihaz adı geçen aksesuarların (kılıf, ekran koruyucu, kulaklık süngeri) üst sıralara çıkması.
- **Sorgu türü önemli.** "Yalnız başlık" ayarı marka/model sorgularında en iyisi (NDCG@3 0.975) ama özellik sorgularında 0.627'ye düşüyor; çünkü "su geçirmez", "120 Hz AMOLED" gibi özellikler çoğu zaman yalnızca açıklamada geçiyor.
- **Varsayılan ağırlıklar sağlam bir seçim.** 286 kombinasyonluk ızgara aramada en yüksek NDCG@3 0.945 (0.6/0.2/0.2/0). Ancak birini dışarıda bırak çapraz doğrulamada bu kazanç korunmuyor (0.922, varsayılan 0.937); yani küçük bir sorgu kümesinde öğrenilen ağırlıklar aşırı uyuma açık.
- **TF-IDF bölge skoru biraz daha iyi, ama fark anlamlı değil.** NDCG@3 0.937 → 0.952; kazanç en çok özellik sorgularında (0.858 → 0.898, ör. "su geçirmez bluetooth hoparlör" 0.613 → 0.920). Katı Boolean eşleşme ise terimleri farklı bölgelere dağılmış ürünleri kaçırdığı için anlamlı biçimde kötü (0.779; "sessiz mouse" 1.0 → 0).
- **Aksan normalizasyonu**, Türkçe karakter kullanılmadan yazılan sorgularda NDCG@3'ü 0.750'den 0.937'ye çıkarıyor.
- **Hız.** 60 ürünlük katalogda bir sorgu ortalama 0.07 ms sürüyor; katalog 6.000 ürüne çoğaltıldığında bile ortalama 10 ms'nin altında (Python 3.13; süreler makineye göre değişir).

| | |
|---|---|
| ![](outputs/figures/03_sorgu_turu_ndcg.png) | ![](outputs/figures/04_duyarlilik.png) |
| ![](outputs/figures/05_izgara_arama.png) | ![](outputs/figures/08_on_isleme_ablasyonu.png) |

## Sınırlılıklar

- Katalog ve etiketler elle hazırlandı; 33 sorgu istatistiksel güç açısından küçük bir küme. Senaryolar arasındaki küçük farkların (ör. varsayılan ile başlık ağırlıklı, kapsama oranı ile TF-IDF) anlamlı çıkmaması bununla ilgili.
- CTR gerçek tıklama kaydından değil, literatürdeki pozisyon tabanlı modelden tahmin ediliyor; mutlak değerler değil senaryolar arasındaki fark yorumlanmalı.
- Varsayılan kapsama oranı modu terimin bölgede kaç kez geçtiğine ve ne kadar nadir olduğuna bakmaz. Bu yüzden "apple iphone 15 pro" sorgusunda Apple'ın kendi iPhone kılıfı telefonun önüne geçebiliyor; kategori = Telefon filtresi bunu düzeltiyor.
- Hafif kök bulucu sözlük kullanmaz; yorumlardaki *telefonuma*, *kulaklığıma* gibi birinci şahıs + yönelme ekli biçimleri her zaman doğru köke indiremez.
- Tarayıcı sürümü Python'u WebAssembly (Pyodide) üzerinde çalıştırır; ilk yükleme yavaştır ve sorgu süreleri yerel sürüme göre daha yüksektir.

## Kaynaklar

- C. D. Manning, P. Raghavan, H. Schütze. *Introduction to Information Retrieval*. Cambridge University Press, 2008. Bölüm 6.1 (Parametric and zone indexes), Bölüm 6.4 (Variant tf-idf functions), Bölüm 8 (Evaluation).
- K. Järvelin, J. Kekäläinen. Cumulated gain-based evaluation of IR techniques. *ACM TOIS*, 2002.
- N. Craswell, O. Zoeter, M. Taylor, B. Ramsey. An experimental comparison of click position-bias models. *WSDM*, 2008.
- O. Chapelle, D. Metzler, Y. Zhang, P. Grinspan. Expected reciprocal rank for graded relevance. *CIKM*, 2009.
- T. Joachims, L. Granka, B. Pan, H. Hembrooke, G. Gay. Accurately interpreting clickthrough data as implicit feedback. *SIGIR*, 2005.
- M. D. Smucker, J. Allan, B. Carterette. A comparison of statistical significance tests for information retrieval evaluation. *CIKM*, 2007.
- S. Robertson, H. Zaragoza, M. Taylor. Simple BM25 extension to multiple weighted fields. *CIKM*, 2004.
