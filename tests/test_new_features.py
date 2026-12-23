"""Bölgede arama (marka:apple) ve BM25F testleri."""

import io
import json
from pathlib import Path

import pytest

from src.console import use_utf8
from src.evaluator import SearchEvaluator
from src.experiment import load_queries
from src.query_parser import join_fields, split_fields, zone_for
from src.search_engine import DEFAULT_WEIGHTS, EcommerceSearchEngine
from src.spelling import SpellingCorrector
from src.webapi import WebAPI
from src.zone_indexer import ZoneIndexer

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def engine():
    idx = ZoneIndexer()
    idx.load_and_index(ROOT / "data" / "products.json")
    return EcommerceSearchEngine(idx)


class TestQueryParser:
    @pytest.mark.parametrize("alias,zone", [("marka", "brand"), ("MARKA", "brand"), ("başlık", "title"),
                                            ("baslik", "title"), ("BAŞLIK", "title"), ("açıklama", "description"),
                                            ("aciklama", "description"), ("yorum", "review"), ("brand", "brand")])
    def test_aliases(self, alias, zone):
        assert zone_for(alias) == zone

    def test_free_and_field_parts_keep_order(self):
        parts = split_fields("kablosuz marka:sony kulaklık")
        assert [(p.text.strip(), p.zone) for p in parts] == [("kablosuz", None), ("sony", "brand"), ("kulaklık", None)]

    def test_quoted_value(self):
        parts = split_fields('açıklama:"su geçirmez" mont')
        assert parts[0].zone == "description" and parts[0].text == "su geçirmez"

    def test_unknown_field_is_plain_text(self):
        parts = split_fields("renk:mavi tişört")
        assert all(p.zone is None for p in parts)

    def test_join_is_inverse(self):
        for q in ('marka:apple kılıf', 'açıklama:"su geçirmez" mont', "kahve makinesi"):
            assert join_fields(split_fields(q)) == q

    def test_parsed_restrictions(self, engine):
        pq = engine.parse('marka:apple kılıf')
        assert pq.zone_of == {engine.parse_query("apple")[0]: "brand"}
        assert pq.allowed(pq.terms[0], "brand") and not pq.allowed(pq.terms[0], "title")
        assert pq.allowed(pq.terms[1], "title")


class TestZoneRestrictedSearch:
    def test_every_result_has_brand(self, engine):
        results = engine.search("marka:apple", top_k=None)
        assert results and all(r.brand.lower() == "apple" for r in results)

    def test_restricted_term_scores_only_in_its_zone(self, engine):
        for r in engine.search("marka:apple kılıf", top_k=None):
            appl = engine.parse_query("apple")[0]
            for zone, hits in r.matched_terms.items():
                if zone != "brand":
                    assert appl not in hits

    def test_restriction_narrows_free_query(self, engine):
        free = {r.product_id for r in engine.search("apple kılıf", top_k=None)}
        restricted = {r.product_id for r in engine.search("marka:apple kılıf", top_k=None)}
        assert restricted < free

    def test_unknown_brand_gives_no_results(self, engine):
        assert engine.search("marka:kılıf", top_k=None) == []

    def test_title_restriction(self, engine):
        results = engine.search("başlık:kulaklık", top_k=None)
        term = engine.parse_query("kulaklık")[0]
        assert results and all(term in r.matched_terms["title"] for r in results)

    def test_spelling_keeps_prefix(self, engine):
        corrector = SpellingCorrector(engine.indexer)
        assert corrector.correct("marka:aple kılıf").corrected == "marka:apple kılıf"
        assert corrector.correct('açıklama:"su geçirmz" mont').corrected == 'açıklama:"su geçirmez" mont'


class TestBM25F:
    QUERIES = ("kablosuz kulaklık", "apple iphone 15 pro", "su geçirmez mont", "kahve makinesi")

    @pytest.mark.parametrize("q", QUERIES)
    def test_scores_bounded_and_shares_sum(self, engine, q):
        for r in engine.search(q, scoring="bm25f", top_k=None):
            assert 0 < r.score < 1
            assert abs(sum(r.zone_scores.values()) - r.score) < 1e-5

    def test_zero_weight_zone_contributes_nothing(self, engine):
        w = {"title": 1.0, "brand": 0.0, "description": 0.0, "review": 0.0}
        for r in engine.search("apple iphone", weights=w, scoring="bm25f", top_k=None):
            assert r.zone_scores["brand"] == 0 and r.zone_scores["review"] == 0

    def test_saturation(self, engine):
        """Bir bölgede terimi iki kez geçirmek o bölgenin payını iki katına çıkarmaz (tf doygunluğu)."""
        idx = engine.indexer
        pid = "P043"
        term = engine.parse_query("kılıf")[0]
        w = dict(DEFAULT_WEIGHTS)
        saved = idx.zone_tf["title"][pid][term]
        try:
            idx.zone_tf["title"][pid][term] = 1
            one = engine.bm25f(pid, [term], w)[0]
            idx.zone_tf["title"][pid][term] = 2
            two = engine.bm25f(pid, [term], w)[0]
        finally:
            idx.zone_tf["title"][pid][term] = saved
        assert one < two < 2 * one

    def test_bm25f_beats_coverage_where_length_matters(self, engine):
        """Q12: kısa, odaklı ürünler uzun açıklamalı aksesuarların önüne geçer."""
        q = next(x for x in load_queries(ROOT / "data" / "test_queries.json") if x["query_id"] == "Q12")
        cov = SearchEvaluator.evaluate_query(engine.ranked_ids(q["query"], scoring="coverage"), q["relevant_docs"])
        bm = SearchEvaluator.evaluate_query(engine.ranked_ids(q["query"], scoring="bm25f"), q["relevant_docs"])
        assert bm["NDCG@3"] > cov["NDCG@3"]

    def test_bm25f_respects_zone_restriction(self, engine):
        results = engine.search("marka:apple kılıf", scoring="bm25f", top_k=None)
        assert results and all(r.brand.lower() == "apple" for r in results)


@pytest.fixture(scope="module")
def api():
    return WebAPI(ROOT)


class TestWebAPIFields:
    def call(self, api, method, **params):
        body = json.loads(api.dispatch(method, json.dumps(params)))
        assert body["ok"], body
        return body["data"]

    def test_search_reports_fields(self, api):
        d = self.call(api, "search", q="marka:apple kılıf")
        assert d["fields"] and d["fields"][0]["label"] == "marka" and d["fields"][0]["text"] == "apple"

    def test_restricted_term_not_highlighted_elsewhere(self, api):
        d = self.call(api, "search", q="marka:apple")
        for r in d["results"]:
            assert r["spans"]["title"] == [] and r["spans"]["brand"]

    def test_product_bm25f_contributions(self, api):
        d = self.call(api, "product", pid="P043", q="apple kılıf", scoring="bm25f")
        assert abs(sum(z["contribution"] for z in d["zones"]) - d["score"]) < 1e-3

    def test_meta_lists_bm25f(self, api):
        assert "bm25f" in [m["key"] for m in self.call(api, "meta")["scoring_modes"]]


def test_use_utf8_on_legacy_stream(monkeypatch):
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252")
    monkeypatch.setattr("sys.stdout", stream)
    use_utf8()
    print("ışık", file=stream)
    stream.flush()
    assert raw.getvalue().decode("utf-8").strip() == "ışık"
