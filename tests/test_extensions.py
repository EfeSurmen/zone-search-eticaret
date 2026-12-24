"""Yazım düzeltme, düz indeks karşılaştırması, bootstrap ve web API testleri."""

import pytest

from src.experiment import flatten_catalog, load_queries, make_typo
from src.search_engine import EcommerceSearchEngine
from src.significance import bootstrap_ci
from src.spelling import SpellingCorrector, bigrams, levenshtein
from src.zone_indexer import ZoneIndexer


@pytest.fixture(scope="module")
def indexer():
    idx = ZoneIndexer()
    idx.load_and_index("data/products.json")
    return idx


@pytest.fixture(scope="module")
def corrector(indexer):
    return SpellingCorrector(indexer)


class TestSpelling:
    @pytest.mark.parametrize("a,b,d", [("kitten", "sitting", 3), ("", "abc", 3), ("abc", "abc", 0),
                                       ("kılıf", "kılf", 1), ("samsng", "samsung", 1)])
    def test_levenshtein(self, a, b, d):
        assert levenshtein(a, b) == d

    def test_bigrams_have_boundaries(self):
        assert bigrams("su") == {"$s", "su", "u$"}

    @pytest.mark.parametrize("typo,fixed", [("samsng telefon", "samsung telefon"),
                                            ("kablsuz mouse", "kablosuz mouse"),
                                            ("ipone kılf", "iphone kılıf")])
    def test_common_typos_are_fixed(self, corrector, typo, fixed):
        assert corrector.correct(typo).corrected == fixed

    def test_known_and_ascii_words_untouched(self, corrector):
        for q in ("akilli saat", "kahve makinesi", "apple iphone 15 pro"):
            assert not corrector.correct(q).changed

    def test_unknown_word_without_close_match_kept(self, corrector):
        assert corrector.correct("zxqwv").corrected == "zxqwv"


class TestExperimentHelpers:
    def test_flatten_moves_all_text_into_one_zone(self):
        p = {"product_id": "X", "title": "a", "brand": "b", "description": "c", "review": "d",
             "category": "K", "price": 1, "rating": 4}
        flat = flatten_catalog([p])[0]
        assert flat["title"] == "a b c d"
        assert flat["description"] == flat["review"] == ""

    def test_flat_index_builds(self):
        idx = ZoneIndexer()
        idx.build(flatten_catalog(ZoneIndexer.read_catalog("data/products.json")))
        assert idx.get_stats()["brand_vocab_size"] == 0

    def test_make_typo_changes_query_deterministically(self):
        q = load_queries("data/test_queries.json")[0]["query"]
        assert make_typo(q, 0) != q
        assert make_typo(q, 0) == make_typo(q, 0)

    def test_typos_are_recovered(self, indexer, corrector):
        engine = EcommerceSearchEngine(indexer)
        queries = load_queries("data/test_queries.json")
        recovered = sum(
            engine.parse_query(corrector.correct(make_typo(q["query"], i)).corrected) == engine.parse_query(q["query"])
            for i, q in enumerate(queries)
        )
        assert recovered >= 30

    def test_bootstrap_ci_contains_mean(self):
        vals = [0.2, 0.4, 0.6, 0.8, 1.0] * 5
        lo, hi = bootstrap_ci(vals)
        assert lo <= 0.6 <= hi and lo < hi


# ------------------------------------------------------------------ web katmanı
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from src.webapi import WebAPI


@pytest.fixture(scope="module")
def api():
    return WebAPI(Path("."))


def call(api, method, **params):
    body = json.loads(api.dispatch(method, json.dumps(params)))
    return body


class TestWebAPI:
    def test_meta_has_team_and_categories(self, api):
        d = call(api, "meta")["data"]
        assert {m["student_no"] for m in d["team"]} == {"21YÖBİ1041", "22YÖBİ1020"}
        assert sum(d["categories"].values()) == 60

    def test_search_matches_engine_ranking(self, api):
        d = call(api, "search", q="telefon kılıfı", limit=60)["data"]
        assert [r["product_id"] for r in d["results"]] == api.engine.ranked_ids("telefon kılıfı")

    def test_facets_ignore_category_filter(self, api):
        all_ = call(api, "search", q="kulaklık", limit=60)["data"]
        one = call(api, "search", q="kulaklık", category="Aksesuar", limit=60)["data"]
        assert one["facets"] == all_["facets"]
        assert all(r["category"] == "Aksesuar" for r in one["results"])

    def test_product_explanation_adds_up(self, api):
        d = call(api, "product", pid="P001", q="apple iphone 15 pro", weights=[0.4, 0.3, 0.2, 0.1])["data"]
        assert d["score"] == pytest.approx(sum(z["contribution"] for z in d["zones"]), abs=1e-3)
        assert d["rank"] == 2

    def test_spans_point_at_matching_words(self, api):
        r = call(api, "search", q="kulaklığı", limit=1)["data"]["results"][0]
        for s, e in r["spans"]["title"]:
            assert r["title"][s:e].lower().startswith("kulak")

    def test_evaluate_default_matches_experiments(self, api):
        d = call(api, "evaluate")["data"]
        assert d["current"]["NDCG@3"] == pytest.approx(0.9372, abs=1e-4)

    def test_compare_marks_rank_changes(self, api):
        d = call(api, "compare", q="telefon kılıfı", weights_b=[0.1, 0.1, 0.4, 0.4], k=5)["data"]
        assert d["a"]["metrics"]["NDCG@3"] > d["b"]["metrics"]["NDCG@3"]

    @pytest.mark.parametrize("method,params", [("search", {"sort": "x"}), ("search", {"weights": [0, 0, 0, 0]}),
                                               ("product", {"pid": "YOK"}), ("bilinmeyen", {}),
                                               ("search", {"min_price": 10, "max_price": 1})])
    def test_errors_are_reported_not_raised(self, api, method, params):
        body = call(api, method, **params)
        assert body["ok"] is False and body["error"]


def test_server_serves_api_and_blocks_private_files(api):
    import server
    server.Handler.api = api
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(f"{base}/api/meta?p=%7B%7D") as r:
            assert json.loads(r.read())["ok"] is True
        with urllib.request.urlopen(f"{base}/") as r:
            assert b"web/app.js" in r.read()
        for private in ("/README.md", "/.git/config", "/tests/test_core.py"):
            with pytest.raises(urllib.error.HTTPError) as exc:
                urllib.request.urlopen(base + private)
            assert exc.value.code == 404
    finally:
        httpd.shutdown()
        httpd.server_close()
