"""
Bölge ağırlıklarıyla ilgili deneyler.

  1. Senaryo karşılaştırması  : önceden tanımlı ağırlık kombinasyonlarının ölçütleri
  2. Anlamlılık testleri      : her senaryonun varsayılan ağırlıklarla sorgu bazlı karşılaştırması
  3. Duyarlılık analizi       : tek bir bölgenin ağırlığı 0 → 1 arasında değişirken ölçütlerin seyri
  4. Izgara arama (grid)      : 0.1 adımlı tüm ağırlık kombinasyonları (simpleks üzerinde)
  5. Çapraz doğrulama (LOOCV) : ızgarada seçilen ağırlıkların görülmemiş sorgulara genellenmesi
  6. Ön işleme ablasyonu      : kök bulma / aksan normalizasyonu açık-kapalı
  7. Gecikme ve ölçeklenme    : katalog büyüdükçe dizin kurma ve sorgu süresi
  8. Bölge içi skor modları   : kapsama oranı / Boolean / TF-IDF (lnc.ltc) karşılaştırması

Izgara aramada her kombinasyon için motoru baştan çalıştırmak yerine, her sorgu
için aday ürünlerin bölge eşleşme oranları (s_i) bir kez hesaplanır; skor daha
sonra yalnızca bir matris-vektör çarpımıdır (S · g). Sıralama kuralı
EcommerceSearchEngine.search ile aynıdır (skor ↓, puan ↓, ürün kimliği ↑).
"""

import itertools
import json
import statistics
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from .evaluator import SearchEvaluator
from .preprocessor import TextPreprocessor
from .search_engine import (
    DEFAULT_SCORING,
    DEFAULT_WEIGHTS,
    SCORING_MODES,
    EcommerceSearchEngine,
    normalize_weights,
)
from .significance import compare_paired
from .zone_indexer import ZoneIndexer

ZONES = list(ZoneIndexer.ZONES)
ZONE_LABELS_TR = {"title": "Başlık", "brand": "Marka", "description": "Açıklama", "review": "Yorum"}

SCENARIOS: Dict[str, Dict[str, float]] = {
    "Varsayılan (0.4/0.3/0.2/0.1)": dict(DEFAULT_WEIGHTS),
    "Başlık ağırlıklı (0.6/0.2/0.1/0.1)": {"title": 0.6, "brand": 0.2, "description": 0.1, "review": 0.1},
    "Marka ağırlıklı (0.2/0.6/0.1/0.1)": {"title": 0.2, "brand": 0.6, "description": 0.1, "review": 0.1},
    "Eşit (0.25/0.25/0.25/0.25)": {"title": 0.25, "brand": 0.25, "description": 0.25, "review": 0.25},
    "Açıklama+Yorum (0.1/0.1/0.4/0.4)": {"title": 0.1, "brand": 0.1, "description": 0.4, "review": 0.4},
    "Yalnız başlık (1/0/0/0)": {"title": 1.0, "brand": 0.0, "description": 0.0, "review": 0.0},
}
BASELINE = "Varsayılan (0.4/0.3/0.2/0.1)"


def load_queries(path="data/test_queries.json") -> List[dict]:
    with open(path, "r", encoding="utf-8") as f:
        queries = json.load(f)
    for q in queries:
        if not q.get("query") or not isinstance(q.get("relevant_docs"), dict):
            raise ValueError(f"Geçersiz test sorgusu kaydı: {q}")
        q.setdefault("type", "belirtilmemiş")
    return queries


def weights_label(w: Dict[str, float]) -> str:
    return "/".join(f"{w[z]:.2f}".rstrip("0").rstrip(".") if w[z] else "0" for z in ZONES)


# ---------------------------------------------------------------------- #
# Hızlı değerlendirme için önbellek
# ---------------------------------------------------------------------- #
class QueryMatrixCache:
    """
    Her sorgu için aday ürünlerin bölge eşleşme derecesi matrisini (n × 4) tutar.
    `scoring` motorun bölge içi skor modudur; skor her modda S · g olduğu için
    ağırlık değiştiğinde motoru yeniden çalıştırmaya gerek kalmaz.
    """

    def __init__(self, engine: EcommerceSearchEngine, queries: List[dict], scoring: str = DEFAULT_SCORING):
        self.queries = queries
        self.scoring = scoring
        self.entries = []
        unit = {z: 1.0 for z in ZONES}
        for q in queries:
            terms = engine.parse_query(q["query"])
            pids = sorted(engine.candidate_ids(terms))
            qvec = engine.query_vector(terms) if scoring == "tfidf" and terms else None
            S = np.zeros((len(pids), len(ZONES)))
            for row, pid in enumerate(pids):
                _, zone_scores, _ = engine.score_product(pid, terms, unit, scoring, qvec)
                S[row] = [zone_scores[z] for z in ZONES]
            ratings = np.array([engine.indexer.products[p]["rating"] for p in pids])
            self.entries.append((pids, S, ratings))

    def ranked_ids(self, idx: int, weights: Dict[str, float]) -> List[str]:
        pids, S, ratings = self.entries[idx]
        if not pids:
            return []
        g = np.array([weights[z] for z in ZONES])
        scores = np.round(S @ g, 6)
        keep = scores > 0
        order = sorted(
            (i for i in range(len(pids)) if keep[i]),
            key=lambda i: (-scores[i], -ratings[i], pids[i]),
        )
        return [pids[i] for i in order]

    def evaluate(self, weights: Dict[str, float]) -> pd.DataFrame:
        weights = normalize_weights(weights)
        rows = []
        for i, q in enumerate(self.queries):
            m = SearchEvaluator.evaluate_query(self.ranked_ids(i, weights), q["relevant_docs"])
            rows.append({"query_id": q["query_id"], "query": q["query"], "type": q["type"], **m})
        return pd.DataFrame(rows)


# ---------------------------------------------------------------------- #
# 1-2. Senaryolar ve anlamlılık
# ---------------------------------------------------------------------- #
def time_queries(engine: EcommerceSearchEngine, queries: List[dict], weights, repeats: int = 30) -> List[float]:
    """Her sorguyu `repeats` kez çalıştırıp medyan süresini (ms) döndürür."""
    out = []
    for q in queries:
        samples = []
        for _ in range(repeats):
            t0 = time.perf_counter()
            engine.search(q["query"], weights=weights, top_k=10)
            samples.append((time.perf_counter() - t0) * 1000)
        out.append(statistics.median(samples))
    return out


def run_scenarios(engine, queries, cache: QueryMatrixCache, scenarios=SCENARIOS):
    summary, per_query = [], []
    for name, w in scenarios.items():
        pq = cache.evaluate(w)
        pq.insert(0, "scenario", name)
        per_query.append(pq)
        lat = time_queries(engine, queries, w)
        row = {"scenario": name, "weights": weights_label(normalize_weights(w))}
        row.update({m: pq[m].mean() for m in SearchEvaluator.METRICS})
        row["latency_ms_mean"] = float(np.mean(lat))
        row["latency_ms_p95"] = float(np.percentile(lat, 95))
        summary.append(row)
    return pd.DataFrame(summary), pd.concat(per_query, ignore_index=True)


def significance_table(per_query: pd.DataFrame, metrics=("NDCG@3", "MAP", "CTR@3"), baseline=BASELINE):
    rows = []
    base = per_query[per_query.scenario == baseline].set_index("query_id")
    for name in per_query.scenario.unique():
        if name == baseline:
            continue
        other = per_query[per_query.scenario == name].set_index("query_id").loc[base.index]
        for m in metrics:
            res = compare_paired(base[m].values, other[m].values)
            rows.append({
                "scenario": name,
                "metric": m,
                "baseline_mean": res.mean_a,
                "scenario_mean": res.mean_b,
                "diff": res.mean_diff,
                "queries_changed": res.n_changed,
                "t_p": res.t_p,
                "wilcoxon_p": res.wilcoxon_p,
                "permutation_p": res.permutation_p,
                "significant_0.05": res.significant(0.05),
            })
    return pd.DataFrame(rows)


def by_query_type(per_query: pd.DataFrame, metric="NDCG@3") -> pd.DataFrame:
    return per_query.pivot_table(index="scenario", columns="type", values=metric, aggfunc="mean")


# ---------------------------------------------------------------------- #
# 3. Duyarlılık
# ---------------------------------------------------------------------- #
def sensitivity(cache: QueryMatrixCache, metric="NDCG@3", steps: int = 21) -> pd.DataFrame:
    """
    Bir bölgenin ağırlığı a ∈ [0, 1] olurken diğer üç bölge kalan (1 - a)'yı
    varsayılan ağırlıklarındaki oranla paylaşır.
    """
    rows = []
    for zone in ZONES:
        others = {z: DEFAULT_WEIGHTS[z] for z in ZONES if z != zone}
        rest = sum(others.values())
        for a in np.linspace(0, 1, steps):
            w = {zone: a, **{z: (1 - a) * v / rest for z, v in others.items()}}
            df = cache.evaluate(w)
            rows.append({"zone": zone, "weight": round(float(a), 3), metric: df[metric].mean(), "CTR@3": df["CTR@3"].mean()})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------- #
# 4-5. Izgara arama ve çapraz doğrulama
# ---------------------------------------------------------------------- #
def simplex_grid(step: float = 0.1) -> List[Dict[str, float]]:
    """Toplamı 1 olan, `step` adımlı tüm 4'lü ağırlık kombinasyonları (0.1 için 286 adet)."""
    n = int(round(1 / step))
    grid = []
    for combo in itertools.product(range(n + 1), repeat=len(ZONES) - 1):
        if sum(combo) <= n:
            parts = list(combo) + [n - sum(combo)]
            grid.append({z: p / n for z, p in zip(ZONES, parts)})
    return grid


def grid_search(cache: QueryMatrixCache, step=0.1, metric="NDCG@3") -> pd.DataFrame:
    rows = []
    for w in simplex_grid(step):
        df = cache.evaluate(w)
        rows.append({**w, **{m: df[m].mean() for m in SearchEvaluator.METRICS}})
    out = pd.DataFrame(rows)
    # eşitlikte varsayılana en yakın kombinasyon tercih edilir (aşırı uca kaçmamak için)
    d = np.array([[DEFAULT_WEIGHTS[z] for z in ZONES]])
    out["dist_to_default"] = np.linalg.norm(out[ZONES].values - d, axis=1)
    return out.sort_values([metric, "MAP", "dist_to_default"], ascending=[False, False, True]).reset_index(drop=True)


def leave_one_out(cache: QueryMatrixCache, step=0.1, metric="NDCG@3") -> pd.DataFrame:
    """
    Her sorgu sırayla dışarıda bırakılır; ağırlıklar kalan sorgularda ızgara
    aramayla seçilir ve dışarıdaki sorguda ölçülür. Böylece "aynı sorgularda
    hem eğitip hem test etme" yanlılığı olmadan bir genelleme tahmini elde edilir.
    """
    grid = simplex_grid(step)
    # her ağırlık × sorgu için skor matrisini bir kez hesapla
    scores = np.array([cache.evaluate(w)[metric].values for w in grid])  # (G, Q)
    dist = np.array([np.linalg.norm([w[z] - DEFAULT_WEIGHTS[z] for z in ZONES]) for w in grid])
    base = cache.evaluate(DEFAULT_WEIGHTS)[metric].values

    rows = []
    n_q = scores.shape[1]
    for q in range(n_q):
        train = np.delete(scores, q, axis=1).mean(axis=1)
        best = max(range(len(grid)), key=lambda g: (round(train[g], 9), -dist[g]))
        rows.append({
            "query_id": cache.queries[q]["query_id"],
            "query": cache.queries[q]["query"],
            "chosen_weights": weights_label(grid[best]),
            f"cv_{metric}": scores[best, q],
            f"default_{metric}": base[q],
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------- #
# 6. Ön işleme ablasyonu
# ---------------------------------------------------------------------- #
PREPROCESSING_VARIANTS = {
    "Kök bulma yok, aksan normalizasyonu yok": dict(stemmer=None, fold_diacritics=False),
    "Kök bulma yok, aksan normalizasyonu var": dict(stemmer=None, fold_diacritics=True),
    "Snowball (Türkçe) + aksan normalizasyonu": dict(stemmer="snowball", fold_diacritics=True),
    "Hafif kök bulucu, aksan normalizasyonu yok": dict(stemmer="light", fold_diacritics=False),
    "Hafif kök bulucu + aksan normalizasyonu (varsayılan)": dict(stemmer="light", fold_diacritics=True),
}


def ascii_query(text: str) -> str:
    """Türkçe klavye kullanmayan kullanıcıyı taklit eder: 'akıllı saat' -> 'akilli saat'."""
    return text.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))


def preprocessing_ablation(catalog_path, queries) -> pd.DataFrame:
    """
    Her ön işleme yapılandırması iki sorgu kümesiyle ölçülür:
    sorguların doğru Türkçe yazımı ve aynı sorguların ASCII (Türkçe karaktersiz) yazımı.
    """
    ascii_queries = [{**q, "query": ascii_query(q["query"])} for q in queries]
    rows = []
    for name, cfg in PREPROCESSING_VARIANTS.items():
        idx = ZoneIndexer(TextPreprocessor(**cfg))
        idx.load_and_index(catalog_path)
        engine = EcommerceSearchEngine(idx)
        df = QueryMatrixCache(engine, queries).evaluate(DEFAULT_WEIGHTS)
        df_ascii = QueryMatrixCache(engine, ascii_queries).evaluate(DEFAULT_WEIGHTS)
        rows.append({
            "variant": name,
            "vocab_size": idx.get_stats()["total_vocab_size"],
            **{m: df[m].mean() for m in ("P@3", "MAP", "NDCG@3", "Recall@5", "CTR@3")},
            "MAP_ascii": df_ascii["MAP"].mean(),
            "NDCG@3_ascii": df_ascii["NDCG@3"].mean(),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------- #
# 7. Ölçeklenme
# ---------------------------------------------------------------------- #
def replicate_catalog(products: Sequence[dict], factor: int) -> List[dict]:
    """Kataloğu `factor` kez çoğaltır (yalnızca kimlikler değişir) — gecikme ölçümü için yapay büyütme."""
    out = []
    for k in range(factor):
        for p in products:
            q = dict(p)
            q["product_id"] = f"{p['product_id']}-{k}"
            out.append(q)
    return out


def scaling_benchmark(catalog_path, queries, factors=(1, 5, 10, 25, 50, 100), repeats=5) -> pd.DataFrame:
    base_products = ZoneIndexer.read_catalog(catalog_path)
    rows = []
    for f in factors:
        idx = ZoneIndexer()
        idx.build(replicate_catalog(base_products, f))
        engine = EcommerceSearchEngine(idx)
        lat = time_queries(engine, queries, DEFAULT_WEIGHTS, repeats=repeats)
        rows.append({
            "n_products": len(idx.products),
            "build_ms": idx.build_time_ms,
            "query_ms_mean": float(np.mean(lat)),
            "query_ms_p95": float(np.percentile(lat, 95)),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------- #
# 8. Bölge içi skor modları
# ---------------------------------------------------------------------- #
SCORING_LABELS_TR = {
    "coverage": "Kapsama oranı (varsayılan)",
    "boolean": "Boolean (bölge içinde AND)",
    "tfidf": "TF-IDF kosinüs (lnc.ltc)",
}


def scoring_comparison(engine: EcommerceSearchEngine, queries: List[dict], step: float = 0.1):
    """
    Her skor modu için:
      * altı ağırlık senaryosunun ortalama ölçütleri,
      * varsayılan ağırlıklarda kapsama oranı moduna göre anlamlılık testi,
      * ızgara aramada ulaşılabilen en yüksek NDCG@3.
    Dönüş: (özet tablo, sorgu bazında tablo, anlamlılık tablosu, en iyi ağırlıklar tablosu)
    """
    summary_rows, per_query, sig_rows, best_rows = [], [], [], []
    base_df = None
    for mode in SCORING_MODES:
        cache = QueryMatrixCache(engine, queries, scoring=mode)
        for name, w in SCENARIOS.items():
            df = cache.evaluate(w)
            summary_rows.append({"scoring": mode, "scenario": name,
                                 **{m: df[m].mean() for m in SearchEvaluator.METRICS}})
            if name == BASELINE:
                df = df.copy()
                df.insert(0, "scoring", mode)
                per_query.append(df)
                if mode == DEFAULT_SCORING:
                    base_df = df
        grid = grid_search(cache, step=step)
        b = grid.iloc[0]
        best_rows.append({"scoring": mode, **{z: float(b[z]) for z in ZONES},
                          **{m: float(b[m]) for m in ("NDCG@3", "MAP", "CTR@3")}})

    per_query_df = pd.concat(per_query, ignore_index=True)
    for mode in SCORING_MODES:
        if mode == DEFAULT_SCORING:
            continue
        other = per_query_df[per_query_df.scoring == mode]
        for m in ("NDCG@3", "MAP", "CTR@3"):
            res = compare_paired(base_df[m].values, other[m].values)
            sig_rows.append({
                "scoring": mode, "metric": m,
                "coverage_mean": res.mean_a, "mode_mean": res.mean_b, "diff": res.mean_diff,
                "queries_changed": res.n_changed, "t_p": res.t_p,
                "wilcoxon_p": res.wilcoxon_p, "permutation_p": res.permutation_p,
            })
    return (pd.DataFrame(summary_rows), per_query_df, pd.DataFrame(sig_rows), pd.DataFrame(best_rows))
