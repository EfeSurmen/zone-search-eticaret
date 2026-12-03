"""
Arama kalitesi ölçütleri ve tıklama oranı (CTR) tahmini.

QREL formatı: {ürün_id: alakalılık_derecesi}
    3 = aranan ürünün kendisi, 2 = çok yakın alternatif, 1 = kısmen ilgili,
    listede olmayan ürünler 0 (alakasız) kabul edilir.

Precision, Recall, AP ve RR ikili (binary) alakalılık kullanır: derece > 0 ise alakalı.
NDCG ve CTR ise dereceli alakalılığı kullanır.
"""

import math
from typing import Dict, List, Mapping, Sequence

Qrel = Mapping[str, int]


class SearchEvaluator:
    # Pozisyon tabanlı tıklama modeli (Position-Based Model, Craswell vd. 2008):
    #   P(tıklama, i. sıra) = P(i. sıranın incelenmesi) · P(çekicilik | alakalılık)
    # İnceleme olasılıkları, sonuç listelerindeki pozisyon yanlılığını ölçen göz
    # izleme çalışmalarında (Joachims vd. 2005) gözlenen hızlı düşüşü yansıtan
    # yaklaşık değerlerdir; 10. sıradan sonrası için son değer kullanılır.
    POSITION_EXAMINATION = (0.68, 0.42, 0.28, 0.20, 0.15, 0.12, 0.10, 0.08, 0.07, 0.06)

    # Çekicilik olasılığı ERR modelindeki (Chapelle vd. 2009) (2^g - 1) / 2^g_max
    # dönüşümüyle hesaplanır; alakasız sonuçlara da küçük bir "yanlışlıkla tıklama"
    # olasılığı verilir.
    MAX_GRADE = 3
    NOISE_CLICK = 0.02

    # ------------------------------------------------------------------ #
    # İkili alakalılık ölçütleri
    # ------------------------------------------------------------------ #
    @staticmethod
    def _is_rel(pid: str, qrel: Qrel) -> bool:
        return qrel.get(pid, 0) > 0

    @staticmethod
    def num_relevant(qrel: Qrel) -> int:
        return sum(1 for g in qrel.values() if g > 0)

    @classmethod
    def precision_at_k(cls, ranked: Sequence[str], qrel: Qrel, k: int = 3) -> float:
        """İlk k sonuçtaki alakalı ürün oranı. Liste k'dan kısaysa eksik sıralar alakasız sayılır."""
        if k <= 0:
            raise ValueError("k pozitif olmalıdır.")
        return sum(1 for pid in ranked[:k] if cls._is_rel(pid, qrel)) / k

    @classmethod
    def recall_at_k(cls, ranked: Sequence[str], qrel: Qrel, k: int = 5) -> float:
        total = cls.num_relevant(qrel)
        if total == 0:
            return 0.0
        return sum(1 for pid in ranked[:k] if cls._is_rel(pid, qrel)) / total

    @classmethod
    def r_precision(cls, ranked: Sequence[str], qrel: Qrel) -> float:
        """R = alakalı ürün sayısı olmak üzere Precision@R. Alakalı sayısı az olan sorgularda P@3'ten adildir."""
        r = cls.num_relevant(qrel)
        return cls.precision_at_k(ranked, qrel, r) if r else 0.0

    @classmethod
    def average_precision(cls, ranked: Sequence[str], qrel: Qrel) -> float:
        """AP: alakalı ürünlerin bulunduğu her sıradaki precision değerlerinin ortalaması."""
        total = cls.num_relevant(qrel)
        if total == 0:
            return 0.0
        hits, acc = 0, 0.0
        for i, pid in enumerate(ranked, start=1):
            if cls._is_rel(pid, qrel):
                hits += 1
                acc += hits / i
        return acc / total

    @classmethod
    def reciprocal_rank(cls, ranked: Sequence[str], qrel: Qrel) -> float:
        for i, pid in enumerate(ranked, start=1):
            if cls._is_rel(pid, qrel):
                return 1.0 / i
        return 0.0

    # ------------------------------------------------------------------ #
    # Dereceli alakalılık ölçütleri
    # ------------------------------------------------------------------ #
    @staticmethod
    def dcg(grades: Sequence[int]) -> float:
        return sum((2 ** g - 1) / math.log2(i + 1) for i, g in enumerate(grades, start=1))

    @classmethod
    def ndcg_at_k(cls, ranked: Sequence[str], qrel: Qrel, k: int = 3) -> float:
        actual = [qrel.get(pid, 0) for pid in ranked[:k]]
        ideal = sorted(qrel.values(), reverse=True)[:k]
        idcg = cls.dcg(ideal)
        return cls.dcg(actual) / idcg if idcg > 0 else 0.0

    @classmethod
    def click_probability(cls, grade: int) -> float:
        attract = (2 ** grade - 1) / (2 ** cls.MAX_GRADE)
        return max(cls.NOISE_CLICK, attract)

    @classmethod
    def examination_probability(cls, rank: int) -> float:
        idx = min(rank, len(cls.POSITION_EXAMINATION)) - 1
        return cls.POSITION_EXAMINATION[idx]

    @classmethod
    def estimated_ctr(cls, ranked: Sequence[str], qrel: Qrel, k: int = 3) -> float:
        """
        İlk k gösterim için tahmini tıklama oranı (%):
            CTR@k = (1/k) · Σ_{i=1..k} P(inceleme_i) · P(çekicilik | derece_i) · 100
        Yani "ilk k sonuçta gösterilen her ürün için beklenen tıklama / gösterim".
        """
        if k <= 0:
            raise ValueError("k pozitif olmalıdır.")
        expected_clicks = sum(
            cls.examination_probability(i) * cls.click_probability(qrel.get(pid, 0))
            for i, pid in enumerate(ranked[:k], start=1)
        )
        return expected_clicks / k * 100

    # ------------------------------------------------------------------ #
    # Toplu değerlendirme
    # ------------------------------------------------------------------ #
    METRICS = ("P@3", "R-Prec", "Recall@5", "MAP", "MRR", "NDCG@3", "NDCG@5", "CTR@3")

    @classmethod
    def evaluate_query(cls, ranked: Sequence[str], qrel: Qrel) -> Dict[str, float]:
        """Tek bir sorgu için tüm ölçütler (MAP ve MRR burada AP ve RR'dir; ortalaması alınınca MAP/MRR olur)."""
        return {
            "P@3": cls.precision_at_k(ranked, qrel, 3),
            "R-Prec": cls.r_precision(ranked, qrel),
            "Recall@5": cls.recall_at_k(ranked, qrel, 5),
            "MAP": cls.average_precision(ranked, qrel),
            "MRR": cls.reciprocal_rank(ranked, qrel),
            "NDCG@3": cls.ndcg_at_k(ranked, qrel, 3),
            "NDCG@5": cls.ndcg_at_k(ranked, qrel, 5),
            "CTR@3": cls.estimated_ctr(ranked, qrel, 3),
        }

    @classmethod
    def mean_metrics(cls, per_query: List[Dict[str, float]]) -> Dict[str, float]:
        if not per_query:
            return {m: 0.0 for m in cls.METRICS}
        return {m: sum(q[m] for q in per_query) / len(per_query) for m in cls.METRICS}
