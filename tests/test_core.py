"""Çekirdek modüllerin birim testleri:  python -m pytest -q"""

import json
import math

import pytest

from src.evaluator import SearchEvaluator as E
from src.experiment import QueryMatrixCache, SCENARIOS, load_queries, simplex_grid
from src.parametric_index import ParametricIndex
from src.preprocessor import TextPreprocessor
from src.search_engine import SCORING_MODES, EcommerceSearchEngine, WeightError, normalize_weights
from src.significance import compare_paired, paired_permutation_test
from src.zone_indexer import CatalogError, ZoneIndexer

SAMPLE = [
    {"product_id": "A1", "title": "Apple iPhone 15 Akıllı Telefon", "brand": "Apple", "category": "Telefon",
     "price": 50000, "rating": 4.8, "description": "A16 çip", "review": "çok hızlı"},
    {"product_id": "A2", "title": "Şeffaf Telefon Kılıfı", "brand": "CaseCo", "category": "Aksesuar",
     "price": 250, "rating": 4.1, "description": "Apple iPhone 15 ile uyumlu kılıf", "review": "iyi"},
    {"product_id": "A3", "title": "Kablosuz Kulaklık", "brand": "Sony", "category": "Ses",
     "price": 9000, "rating": 4.6, "description": "gürültü engelleme", "review": "Sony kalitesi"},
    {"product_id": "A4", "title": "Kablolu Kulaklık", "brand": "JBL", "category": "Ses",
     "price": 600, "rating": 4.2, "description": "mikrofonlu", "review": ""},
]


@pytest.fixture
def engine():
    idx = ZoneIndexer()
    idx.build(SAMPLE)
    return EcommerceSearchEngine(idx)


# ------------------------------------------------------------------ ön işleme
class TestPreprocessor:
    def test_turkish_lowercase(self):
        assert TextPreprocessor.turkish_lower("IŞIK İPEK") == "ışık ipek"

    def test_inflected_forms_share_stem(self):
        tp = TextPreprocessor()
        pairs = [("ayakkabı", "ayakkabısı"), ("telefon", "telefonu"), ("kılıf", "kılıfları"),
                 ("makine", "makinesi"), ("kulaklık", "kulaklıkları"), ("bilgisayar", "bilgisayarlar")]
        for a, b in pairs:
            assert tp.preprocess(a) == tp.preprocess(b), (a, b)

    def test_opposite_meanings_not_merged(self):
        tp = TextPreprocessor()
        assert tp.preprocess("kablosuz") != tp.preprocess("kablolu")

    def test_ascii_query_matches_turkish_text(self):
        tp = TextPreprocessor()
        assert tp.preprocess("akilli saat") == tp.preprocess("akıllı saat")
        assert tp.preprocess("Intel") == tp.preprocess("intel")

    def test_stop_words_and_punctuation_removed(self):
        assert TextPreprocessor().preprocess("ve, ile! için?") == []

    def test_digits_kept(self):
        assert "15" in TextPreprocessor().preprocess("iPhone 15")

    def test_invalid_stemmer(self):
        with pytest.raises(ValueError):
            TextPreprocessor(stemmer="porter")

    def test_empty_input(self):
        assert TextPreprocessor().preprocess(None) == []
        assert TextPreprocessor().preprocess("   ") == []


# ------------------------------------------------------------------ dizin
class TestIndexer:
    def test_zone_postings(self, engine):
        idx = engine.indexer
        apple = idx.preprocessor.preprocess("apple")[0]
        assert idx.postings("brand", apple) == {"A1"}
        assert idx.postings("description", apple) == {"A2"}
        assert idx.postings("title", apple) == {"A1"}

    def test_duplicate_id_rejected(self):
        with pytest.raises(CatalogError):
            ZoneIndexer().build([SAMPLE[0], SAMPLE[0]])

    def test_missing_field_rejected(self):
        bad = dict(SAMPLE[0]); del bad["price"]
        with pytest.raises(CatalogError):
            ZoneIndexer().build([bad])

    def test_invalid_rating_rejected(self):
        bad = dict(SAMPLE[0], rating=7)
        with pytest.raises(CatalogError):
            ZoneIndexer().build([bad])

    def test_json_and_csv_give_same_index(self, tmp_path):
        import csv
        j = tmp_path / "c.json"; c = tmp_path / "c.csv"
        j.write_text(json.dumps(SAMPLE, ensure_ascii=False), encoding="utf-8")
        with c.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(SAMPLE[0])); w.writeheader(); w.writerows(SAMPLE)
        a, b = ZoneIndexer(), ZoneIndexer()
        a.load_and_index(j); b.load_and_index(c)
        assert a.get_stats()["total_vocab_size"] == b.get_stats()["total_vocab_size"]
        assert {z: dict(a.zone_index[z]) for z in a.ZONES} == {z: dict(b.zone_index[z]) for z in b.ZONES}

    def test_unsupported_format(self, tmp_path):
        p = tmp_path / "c.xml"; p.write_text("<x/>")
        with pytest.raises(CatalogError):
            ZoneIndexer().load_and_index(p)


class TestParametricIndex:
    def test_ranges(self):
        p = ParametricIndex()
        for pid, price, rating in [("a", 100, 4.0), ("b", 200, 4.5), ("c", 300, 5.0)]:
            p.add(pid, "X", price, rating)
        assert p.price_range(150, 300) == {"b", "c"}
        assert p.price_range(None, 100) == {"a"}
        assert p.rating_at_least(4.5) == {"b", "c"}
        assert p.filter() is None
        assert p.filter(category="X", max_price=200, min_rating=4.2) == {"b"}


# ------------------------------------------------------------------ skorlama
class TestSearchEngine:
    def test_weights_normalized(self):
        w = normalize_weights({"title": 2, "brand": 1, "description": 1})
        assert math.isclose(sum(w.values()), 1.0) and w["review"] == 0

    @pytest.mark.parametrize("bad", [{"title": -1}, {"title": 0}, {"color": 1}])
    def test_invalid_weights(self, bad):
        with pytest.raises(WeightError):
            normalize_weights(bad)

    def test_weighted_zone_score_formula(self, engine):
        # sorgu: apple iphone (2 terim). A1: başlıkta 2/2, markada 1/2 -> 0.4*1 + 0.3*0.5 = 0.55
        r = {x.product_id: x for x in engine.search("apple iphone")}
        assert math.isclose(r["A1"].score, 0.55)
        # A2: açıklamada 2/2 -> 0.2
        assert math.isclose(r["A2"].score, 0.2)

    def test_weights_change_ranking(self, engine):
        default = engine.ranked_ids("apple iphone")
        desc_heavy = engine.ranked_ids("apple iphone", {"title": 0, "brand": 0, "description": 1, "review": 0})
        assert default[0] == "A1" and desc_heavy[0] == "A2"

    def test_filters(self, engine):
        assert [r.product_id for r in engine.search("kulaklık", max_price=1000)] == ["A4"]
        assert [r.product_id for r in engine.search("kulaklık", category="Ses", min_rating=4.5)] == ["A3"]
        assert engine.search("kulaklık", category="Telefon") == []

    def test_require_all_terms(self, engine):
        ids = [r.product_id for r in engine.search("kablosuz kulaklık", require_all_terms=True)]
        assert ids == ["A3"]

    def test_empty_query_lists_filtered_products(self, engine):
        ids = [r.product_id for r in engine.search("", category="Ses")]
        assert set(ids) == {"A3", "A4"}

    def test_invalid_price_range(self, engine):
        with pytest.raises(ValueError):
            engine.search("x", min_price=10, max_price=5)

    def test_deterministic_ties(self, engine):
        assert engine.ranked_ids("kulaklık") == engine.ranked_ids("kulaklık")


# ------------------------------------------------------------------ skor modları
class TestScoringModes:
    def test_boolean_requires_all_terms_in_same_zone(self, engine):
        # A1: başlıkta iki terim de var -> başlık s=1; markada yalnız "apple" -> 0
        r = {x.product_id: x for x in engine.search("apple iphone", scoring="boolean")}
        assert math.isclose(r["A1"].score, 0.4)
        assert math.isclose(r["A2"].score, 0.2)   # açıklamada ikisi de var

    def test_boolean_drops_partial_matches(self, engine):
        # "kablosuz kulaklık": A4 (kablolu) yalnız "kulaklık" içerir -> hiçbir bölgede s=1 olmaz
        ids = [x.product_id for x in engine.search("kablosuz kulaklık", scoring="boolean")]
        assert ids == ["A3"]

    def test_tfidf_matches_hand_calculation(self, engine):
        idx = engine.indexer
        # "sony": df = 1 (yalnız A3), N = 4 -> tek terimli sorguda q vektörü [1.0]
        # A3 marka bölgesi yalnızca "sony" -> cos = 1; yorum bölgesi "sony kalitesi" -> 1/sqrt(2)
        r = engine.search("sony", scoring="tfidf")
        assert [x.product_id for x in r] == ["A3"]
        expected = 0.3 * 1.0 + 0.1 * (1 / math.sqrt(2))
        assert r[0].score == pytest.approx(expected, abs=1e-6)
        assert idx.idf(idx.preprocessor.preprocess("sony")[0]) == pytest.approx(math.log10(4))

    def test_tfidf_zone_scores_bounded(self, engine):
        for x in engine.search("apple iphone 15 kılıf", scoring="tfidf", top_k=None):
            assert 0 <= x.score <= 1 + 1e-9

    def test_unknown_term_ignored_by_tfidf(self, engine):
        assert engine.search("qqqq", scoring="tfidf") == []

    def test_invalid_mode(self, engine):
        with pytest.raises(ValueError):
            engine.search("apple", scoring="bm25")


# ------------------------------------------------------------------ ölçütler
class TestEvaluator:
    qrel = {"a": 3, "b": 1}

    def test_precision_recall(self):
        assert E.precision_at_k(["a", "x", "b"], self.qrel, 3) == pytest.approx(2 / 3)
        assert E.recall_at_k(["a", "x"], self.qrel, 5) == 0.5

    def test_average_precision(self):
        # alakalılar 1. ve 3. sırada: (1/1 + 2/3) / 2
        assert E.average_precision(["a", "x", "b"], self.qrel) == pytest.approx((1 + 2 / 3) / 2)

    def test_mrr(self):
        assert E.reciprocal_rank(["x", "y", "b"], self.qrel) == pytest.approx(1 / 3)

    def test_ndcg_perfect_and_reversed(self):
        assert E.ndcg_at_k(["a", "b"], self.qrel, 3) == pytest.approx(1.0)
        rev = E.ndcg_at_k(["b", "a"], self.qrel, 3)
        expected = (1 + 7 / math.log2(3)) / (7 + 1 / math.log2(3))
        assert rev == pytest.approx(expected)

    def test_ctr_prefers_relevant_on_top(self):
        assert E.estimated_ctr(["a", "x", "y"], self.qrel) > E.estimated_ctr(["x", "y", "a"], self.qrel)

    def test_ctr_formula(self):
        exp = (0.68 * 7 / 8 + 0.42 * 0.02 + 0.28 * 1 / 8) / 3 * 100
        assert E.estimated_ctr(["a", "x", "b"], self.qrel) == pytest.approx(exp)


class TestSignificance:
    def test_identical_runs(self):
        assert paired_permutation_test([0.5, 0.7], [0.5, 0.7]) == 1.0

    def test_clear_difference_is_significant(self):
        a = [0.2] * 15
        b = [0.85 + 0.01 * i for i in range(15)]
        assert compare_paired(a, b).permutation_p < 0.01


# ------------------------------------------------------------------ deney altyapısı
def test_simplex_grid_size():
    grid = simplex_grid(0.1)
    assert len(grid) == 286
    assert all(math.isclose(sum(w.values()), 1.0) for w in grid)


@pytest.mark.parametrize("scoring", list(SCORING_MODES))
def test_fast_evaluation_matches_engine(scoring):
    idx = ZoneIndexer(); idx.load_and_index("data/products.json")
    engine = EcommerceSearchEngine(idx)
    queries = load_queries("data/test_queries.json")
    cache = QueryMatrixCache(engine, queries, scoring=scoring)
    for w in SCENARIOS.values():
        for i, q in enumerate(queries):
            assert cache.ranked_ids(i, normalize_weights(w)) == engine.ranked_ids(q["query"], w, scoring)
