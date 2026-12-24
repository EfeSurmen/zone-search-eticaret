"""
Ağırlıklı bölge skoru (Weighted Zone Scoring) ile sıralama yapan arama motoru.

Bir ürünün (d) sorguya (q) göre skoru:

    score(d, q) = Σ_i  g_i · s_i(d, q)          Σ g_i = 1,   0 ≤ s_i ≤ 1

    g_i      : i. bölgenin ağırlığı
    s_i(d,q) : sorgunun d'nin i. bölgesiyle eşleşme derecesi

Bölge içi eşleşme derecesi s_i dört şekilde hesaplanabilir (`scoring` parametresi):

    "coverage" (varsayılan)
        s_i = |q ∩ zone_i(d)| / |q|, yani sorgu terimlerinden kaçının bölgede geçtiğinin oranı.
        Tek terimli sorgularda Manning vd. (2008) Bölüm 6.1'deki Boolean skora eşittir.

    "boolean"
        s_i = 1, sorgu terimlerinin tamamı i. bölgede geçiyorsa; aksi hâlde 0.
        Ders kitabındaki tanımın çok terimli sorgulara katı uygulanışı (bölge içinde AND).

    "tfidf"
        s_i = cos(q, zone_i(d)), SMART lnc.ltc şeması: bölge vektörü (1 + log10 tf)
        ile ağırlıklandırılıp L2 normuyla bölünür; sorgu vektörü (1 + log10 tf) · idf
        ile ağırlıklandırılıp L2 normuyla bölünür (Manning vd. 2008, Bölüm 6.4).
        Nadir terimler (ör. "kılıf") yaygın terimlerden (ör. "pro") daha fazla katkı verir
        ve kısa, odaklı bölgeler uzun bölgelere göre öne çıkar.

    "bm25f"
        Robertson, Zaragoza ve Taylor'ın (2004) BM25F'i. Bölge ağırlıkları alan güçlendirme
        katsayısı olur (w_f = 4 · g_f; eşit ağırlıkta her bölge 1). Terim frekansları önce
        bölgeler üzerinden ağırlıklı olarak toplanır, doygunluk bu toplama uygulanır:

            tf~(t, d) = Σ_f  w_f · tf_f(t, d) / B_f,     B_f = (1 - b_f) + b_f · len_f(d) / avglen_f
            BM25F(d, q) = Σ_t  idf(t) · tf~ · (k1 + 1) / (k1 + tf~)

        Skor, sorgunun alabileceği en yüksek değere (Σ_t idf(t) · (k1 + 1)) bölünerek [0, 1)
        aralığına getirilir. Her bölgenin skordaki payı, tf~ toplamındaki payıyla orantılı
        dağıtılır; paylar toplamı skoru verir.

İlk üç modda skor ağırlıklara göre doğrusaldır (skor = S · g); deneylerdeki hızlı
değerlendirme bunu kullanır. BM25F'te doygunluk bölgeler toplandıktan sonra
uygulandığı için skor doğrusal değildir; deneylerde her ağırlık için yeniden hesaplanır.

Bölgede arama ("marka:apple", bkz. query_parser.py): kısıtlı terim yalnızca kendi
bölgesinde aranır ve ürünün o bölgesinde geçmesi zorunludur.

Parametrik filtreler (kategori, fiyat aralığı, en düşük puan) aday kümesiyle
kesiştirilir; yani filtre skoru değiştirmez, yalnızca adayları daraltır.
"""

import math
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Mapping, Optional, Set

from .query_parser import ParsedQuery, parse
from .zone_indexer import ZoneIndexer

DEFAULT_WEIGHTS: Dict[str, float] = {
    "title": 0.4,
    "brand": 0.3,
    "description": 0.2,
    "review": 0.1,
}


SCORING_MODES: Dict[str, str] = {
    "coverage": "Kapsama oranı  |q ∩ bölge| / |q|",
    "boolean": "Boolean  (tüm terimler aynı bölgede)",
    "tfidf": "TF-IDF kosinüs  (lnc.ltc)",
    "bm25f": "BM25F  (alan ağırlıklı, k1 = 1.2)",
}
DEFAULT_SCORING = "coverage"
# skoru ağırlıklara göre doğrusal olan modlar (skor = S · g)
LINEAR_MODES = ("coverage", "boolean", "tfidf")

BM25F_K1 = 1.2
# bölge uzunluğu normalizasyonu; marka tek kelimelik olduğu için normalize edilmez
BM25F_B: Dict[str, float] = {"title": 0.75, "brand": 0.0, "description": 0.75, "review": 0.75}


class WeightError(ValueError):
    """Bölge ağırlıkları geçersiz olduğunda fırlatılır."""


def normalize_weights(weights: Optional[Mapping[str, float]]) -> Dict[str, float]:
    """
    Ağırlıkları doğrular ve toplamları 1 olacak şekilde ölçekler.
    Eksik bölgelerin ağırlığı 0 kabul edilir.
    """
    if weights is None:
        return dict(DEFAULT_WEIGHTS)

    unknown = set(weights) - set(ZoneIndexer.ZONES)
    if unknown:
        raise WeightError(f"Bilinmeyen bölge(ler): {', '.join(sorted(unknown))}")

    clean = {}
    for zone in ZoneIndexer.ZONES:
        value = float(weights.get(zone, 0.0))
        if value < 0:
            raise WeightError(f"'{zone}' bölgesinin ağırlığı negatif olamaz.")
        clean[zone] = value

    total = sum(clean.values())
    if total <= 0:
        raise WeightError("En az bir bölgenin ağırlığı sıfırdan büyük olmalıdır.")
    return {zone: value / total for zone, value in clean.items()}


def check_scoring(scoring: str) -> None:
    if scoring not in SCORING_MODES:
        raise ValueError(f"Geçersiz skor modu: {scoring!r}. Seçenekler: {', '.join(SCORING_MODES)}")


@dataclass
class SearchResult:
    product_id: str
    title: str
    brand: str
    category: str
    price: float
    rating: float
    description: str
    review: str
    score: float
    zone_scores: Dict[str, float] = field(default_factory=dict)   # g_i · s_i
    matched_terms: Dict[str, List[str]] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


class EcommerceSearchEngine:
    def __init__(self, indexer: ZoneIndexer):
        self.indexer = indexer

    def parse(self, query: str) -> ParsedQuery:
        """Sorguyu ayrıştırır: bölge kısıtları ("marka:apple") ve ön işlemeden geçmiş terimler."""
        return parse(query or "", self.indexer.preprocessor.preprocess)

    def parse_query(self, query: str) -> List[str]:
        """Sorguyu ürünlerle aynı ön işleme hattından geçirir; tekrar eden terimleri atar."""
        return self.parse(query).terms

    def candidate_ids(self, query_terms: List[str], pq: Optional[ParsedQuery] = None) -> Set[str]:
        """
        Herhangi bir bölgede en az bir sorgu terimi geçen ürünler (gönderim listelerinin birleşimi).
        Bölgeye sınırlı terimler varsa ürünün hepsini kendi bölgelerinde içermesi gerekir.
        """
        candidates: Set[str] = set()
        for term in query_terms:
            for zone in ZoneIndexer.ZONES:
                if pq is None or pq.allowed(term, zone):
                    candidates |= self.indexer.postings(zone, term)
        if pq is not None:
            for term, zone in pq.restricted:
                candidates &= self.indexer.postings(zone, term)
        return candidates

    def query_vector(self, query_terms: List[str]) -> Dict[str, float]:
        """
        Sorgunun ltc vektörü: (1 + log10 tf) · idf, L2 normuyla bölünmüş.
        parse_query tekrarları attığı için tf = 1 olur; ağırlığı idf belirler.
        """
        tf = Counter(query_terms)
        raw = {t: (1 + math.log10(c)) * self.indexer.idf(t) for t, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in raw.values()))
        return {t: v / norm for t, v in raw.items()} if norm > 0 else {t: 0.0 for t in raw}

    def zone_match(self, pid: str, zone: str, query_terms: List[str], scoring: str,
                   qvec: Optional[Dict[str, float]] = None, pq: Optional[ParsedQuery] = None):
        """
        Tek bir bölge için s_i ∈ [0, 1] ve bölgede geçen sorgu terimleri (doğrusal modlar).
        BM25F bölge bölge hesaplanamaz; onun için score_product kullanılmalıdır.
        """
        if scoring == "bm25f":
            raise ValueError("BM25F bölge bölge hesaplanmaz; score_product kullanın.")
        hits = [t for t in query_terms
                if (pq is None or pq.allowed(t, zone)) and pid in self.indexer.postings(zone, t)]
        if not hits:
            return 0.0, hits
        if scoring == "coverage":
            return len(hits) / len(query_terms), hits
        if scoring == "boolean":
            return (1.0 if len(hits) == len(query_terms) else 0.0), hits
        # tfidf: cos(q, d_zone), belge tarafı lnc
        if qvec is None:
            qvec = self.query_vector(query_terms)
        norm = self.indexer.zone_norm[zone].get(pid, 0.0)
        if norm == 0:
            return 0.0, hits
        dot = sum(qvec[t] * (1 + math.log10(self.indexer.term_frequency(zone, pid, t))) for t in hits)
        return min(1.0, dot / norm), hits

    def bm25f(self, pid: str, query_terms: List[str], weights: Dict[str, float],
              pq: Optional[ParsedQuery] = None):
        """BM25F skoru ([0, 1) aralığına ölçekli), bölgelerin skordaki payları ve eşleşen terimler."""
        idx = self.indexer
        boost = {z: len(ZoneIndexer.ZONES) * weights[z] for z in ZoneIndexer.ZONES}
        norm_len = {}
        for z in ZoneIndexer.ZONES:
            avg = idx.avg_zone_length(z)
            ratio = idx.zone_length(z, pid) / avg if avg else 0.0
            norm_len[z] = (1 - BM25F_B[z]) + BM25F_B[z] * ratio
        shares = {z: 0.0 for z in ZoneIndexer.ZONES}
        matched = {z: [] for z in ZoneIndexer.ZONES}
        best = 0.0
        for t in query_terms:
            idf = idx.bm25_idf(t)
            best += idf * (BM25F_K1 + 1)
            parts = {}
            for z in ZoneIndexer.ZONES:
                if pq is not None and not pq.allowed(t, z):
                    continue
                tf = idx.term_frequency(z, pid, t)
                if tf:
                    matched[z].append(t)
                    if boost[z] > 0 and norm_len[z] > 0:
                        parts[z] = boost[z] * tf / norm_len[z]
            pseudo_tf = sum(parts.values())
            if pseudo_tf <= 0:
                continue
            gain = idf * (BM25F_K1 + 1) / (BM25F_K1 + pseudo_tf)
            for z, x in parts.items():
                shares[z] += gain * x
        if best <= 0:
            return 0.0, {z: 0.0 for z in ZoneIndexer.ZONES}, matched
        zone_scores = {z: v / best for z, v in shares.items()}
        return sum(zone_scores.values()), zone_scores, matched

    def score_product(self, pid: str, query_terms: List[str], weights: Dict[str, float],
                      scoring: str = DEFAULT_SCORING, qvec: Optional[Dict[str, float]] = None,
                      pq: Optional[ParsedQuery] = None):
        """
        Tek bir ürün için toplam skor, bölge bazında katkılar (g_i · s_i; BM25F'te bölgenin
        skordaki payı) ve her bölgede eşleşen terimler.
        """
        check_scoring(scoring)
        if scoring == "bm25f":
            return self.bm25f(pid, query_terms, weights, pq)
        if scoring == "tfidf" and qvec is None:
            qvec = self.query_vector(query_terms)
        zone_scores, matched = {}, {}
        for zone in ZoneIndexer.ZONES:
            s_i, hits = self.zone_match(pid, zone, query_terms, scoring, qvec, pq)
            matched[zone] = hits
            zone_scores[zone] = weights[zone] * s_i
        return sum(zone_scores.values()), zone_scores, matched

    def search(
        self,
        query: str,
        weights: Optional[Mapping[str, float]] = None,
        category: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_rating: Optional[float] = None,
        top_k: Optional[int] = 10,
        require_all_terms: bool = False,
        scoring: str = DEFAULT_SCORING,
    ) -> List[SearchResult]:
        """
        Sorguyu çalıştırır ve skora göre sıralı sonuç listesi döndürür.

        require_all_terms=True ise yalnızca sorgudaki terimlerin tamamını
        (herhangi bir bölgede) içeren ürünler döner (Boolean AND).
        Boş sorgu verilirse filtrelere uyan tüm ürünler puana göre listelenir.
        scoring: bölge içi eşleşme derecesi ("coverage", "boolean", "tfidf" veya "bm25f").
        Sorgu "marka:apple" gibi bölgeye sınırlı parçalar içerebilir (bkz. query_parser.py).
        Eşit skorlu ürünlerde önce müşteri puanı, sonra ürün kimliği belirleyicidir;
        böylece sıralama her çalıştırmada aynı çıkar.
        """
        if top_k is not None and top_k <= 0:
            raise ValueError("top_k pozitif olmalıdır.")
        if min_price is not None and max_price is not None and min_price > max_price:
            raise ValueError("min_price, max_price değerinden büyük olamaz.")

        check_scoring(scoring)
        active_weights = normalize_weights(weights)
        pq = self.parse(query)
        query_terms = pq.terms
        qvec = self.query_vector(query_terms) if scoring == "tfidf" and query_terms else None
        if category in ("", "Tümü"):
            category = None

        allowed = self.indexer.parametric.filter(category, min_price, max_price, min_rating)

        if query_terms:
            candidates = self.candidate_ids(query_terms, pq)
        else:
            candidates = set(self.indexer.products)
        if allowed is not None:
            candidates &= allowed

        results: List[SearchResult] = []
        for pid in candidates:
            product = self.indexer.products[pid]
            if query_terms:
                total, zone_scores, matched = self.score_product(pid, query_terms, active_weights, scoring, qvec, pq)
                if require_all_terms:
                    found = set().union(*matched.values())
                    if len(found) < len(query_terms):
                        continue
                if total <= 0:
                    continue
            else:
                total = 0.0
                zone_scores = {z: 0.0 for z in ZoneIndexer.ZONES}
                matched = {z: [] for z in ZoneIndexer.ZONES}

            results.append(
                SearchResult(
                    product_id=pid,
                    title=product["title"],
                    brand=product["brand"],
                    category=product["category"],
                    price=product["price"],
                    rating=product["rating"],
                    description=product.get("description", ""),
                    review=product.get("review", ""),
                    score=round(total, 6),
                    zone_scores={z: round(v, 6) for z, v in zone_scores.items()},
                    matched_terms=matched,
                )
            )

        results.sort(key=lambda r: (-r.score, -r.rating, r.product_id))
        return results if top_k is None else results[:top_k]

    def ranked_ids(self, query: str, weights: Optional[Mapping[str, float]] = None,
                   scoring: str = DEFAULT_SCORING) -> List[str]:
        """Deneylerde kullanılan kısa yol: yalnızca sıralı ürün kimliklerini döndürür."""
        return [r.product_id for r in self.search(query, weights=weights, top_k=None, scoring=scoring)]


if __name__ == "__main__":
    indexer = ZoneIndexer()
    indexer.load_and_index("data/products.json")
    engine = EcommerceSearchEngine(indexer)

    print("\n'apple iphone 15 pro' (varsayılan ağırlıklar 0.4 / 0.3 / 0.2 / 0.1)")
    for r in engine.search("apple iphone 15 pro", top_k=5):
        print(f"  [{r.product_id}] {r.title:55} skor={r.score:.3f}")

    print("\n'apple iphone', kategori=Aksesuar, en fazla 1000 TL")
    for r in engine.search("apple iphone", category="Aksesuar", max_price=1000):
        print(f"  [{r.product_id}] {r.title:55} {r.price:>8,.0f} TL  skor={r.score:.3f}")
