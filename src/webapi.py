"""
Web arayüzünün kullandığı uygulama katmanı.

Bütün işlevler yalnızca JSON'a çevrilebilir sözlükler döndürür ve yalnızca saf
Python modüllerini (numpy, pandas olmadan) kullanır. Böylece aynı kod iki yerde
çalışır:

  * Yerel sunucu (server.py)  : /api/<işlev>?p=<JSON parametreler>
  * Tarayıcı (GitHub Pages)   : Pyodide içinde dispatch("<işlev>", "<JSON>")

Web sitesindeki her sayının kaynağı bu dosyadaki işlevlerdir.
"""

import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional

from .evaluator import SearchEvaluator
from .query_parser import ZONE_LABELS, split_fields, zone_for
from .search_engine import (
    DEFAULT_SCORING,
    DEFAULT_WEIGHTS,
    SCORING_MODES,
    EcommerceSearchEngine,
    normalize_weights,
)
from .spelling import SpellingCorrector
from .zone_indexer import ZoneIndexer

ZONES = list(ZoneIndexer.ZONES)
ZONE_TR = {"title": "Başlık", "brand": "Marka", "description": "Açıklama", "review": "Yorum"}
TYPE_TR = {"navigasyonel": "Marka / model", "kategori": "Kategori", "ozellik": "Özellik"}
SCORING_TR = {"coverage": "Kapsama oranı", "boolean": "Boolean", "tfidf": "TF-IDF kosinüs", "bm25f": "BM25F"}
PRESETS = {
    "Varsayılan": [0.4, 0.3, 0.2, 0.1],
    "Başlık ağırlıklı": [0.6, 0.2, 0.1, 0.1],
    "Marka ağırlıklı": [0.2, 0.6, 0.1, 0.1],
    "Eşit": [0.25, 0.25, 0.25, 0.25],
    "Açıklama + yorum": [0.1, 0.1, 0.4, 0.4],
    "Yalnız başlık": [1.0, 0.0, 0.0, 0.0],
}
# github: üyenin GitHub profil adresi; boş bırakılırsa sitede gösterilmez.
TEAM = [
    {"student_no": "21YÖBİ1041", "name": "Efe Baran Sürmen", "github": "https://github.com/EfeSurmen"},
    {"student_no": "22YÖBİ1020", "name": "Nisa Nur Demirci", "github": "https://github.com/nisanurdemirci"},
]
GITHUB_URL = "https://github.com/EfeSurmen/zone-search-eticaret"
# Proje iki ekip üyesinin hesabında da yayımlanır.
REPOS = [GITHUB_URL, "https://github.com/nisanurdemirci/zone-search-eticaret"]
PAGES_URL = "https://efesurmen.github.io/zone-search-eticaret/"
SORTS = ("relevance", "price_asc", "price_desc", "rating")
WORD = re.compile(r"[0-9A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîû]+")


class APIError(ValueError):
    """İstemciye anlaşılır bir mesajla dönülecek hata."""


def _weights(raw) -> Dict[str, float]:
    if raw is None:
        return dict(DEFAULT_WEIGHTS)
    if isinstance(raw, dict):
        return normalize_weights(raw)
    if len(raw) != 4:
        raise APIError("Ağırlıklar dört sayı olmalı: başlık, marka, açıklama, yorum.")
    return normalize_weights(dict(zip(ZONES, (float(x) for x in raw))))


def _scoring(raw: Optional[str]) -> str:
    mode = raw or DEFAULT_SCORING
    if mode not in SCORING_MODES:
        raise APIError(f"Geçersiz skor modu: {mode}")
    return mode


def _num(raw) -> Optional[float]:
    if raw is None or raw == "":
        return None
    return float(raw)


class WebAPI:
    def __init__(self, root: Path):
        self.root = Path(root)
        t0 = time.perf_counter()
        self.indexer = ZoneIndexer()
        self.indexer.load_and_index(self.root / "data" / "products.json")
        self.engine = EcommerceSearchEngine(self.indexer)
        self.corrector = SpellingCorrector(self.indexer)
        with open(self.root / "data" / "test_queries.json", encoding="utf-8") as f:
            self.queries: List[dict] = json.load(f)
        self.qrel_by_text = {q["query"].strip().lower(): q for q in self.queries}
        self._titles = [(p["product_id"], p["title"], self.indexer.preprocessor.turkish_lower(p["title"]))
                        for p in self.indexer.products.values()]
        # bölgede arama önerileri için her bölgenin kelimeleri (markada tam marka adları)
        lower = self.indexer.preprocessor.turkish_lower
        self._zone_words: Dict[str, Dict[str, int]] = {z: {} for z in ZONES}
        for p in self.indexer.products.values():
            brand = p["brand"]
            self._zone_words["brand"][brand] = self._zone_words["brand"].get(brand, 0) + 1
            for z in ("title", "description", "review"):
                for m in WORD.finditer(p.get(z, "")):
                    w = lower(m.group(0))
                    if len(w) >= 2 and not w.isdigit() and w not in self.indexer.preprocessor.stop_words:
                        self._zone_words[z][w] = self._zone_words[z].get(w, 0) + 1
        self.ready_ms = (time.perf_counter() - t0) * 1000

    # ------------------------------------------------------------------ #
    def dispatch(self, method: str, params_json: str = "{}") -> str:
        """Tek giriş noktası: işlev adını ve JSON parametreleri alır, JSON yanıt döner."""
        handlers = {
            "meta": self.meta, "search": self.search, "product": self.product,
            "compare": self.compare, "evaluate": self.evaluate, "suggest": self.suggest,
            "term": self.term, "vocab": self.vocab, "catalog": self.catalog, "queries": self.test_queries,
        }
        try:
            params = json.loads(params_json or "{}")
            if method not in handlers:
                raise APIError(f"Bilinmeyen işlev: {method}")
            body = {"ok": True, "data": handlers[method](**params)}
        except (APIError, ValueError, TypeError, KeyError) as exc:
            body = {"ok": False, "error": str(exc)}
        return json.dumps(body, ensure_ascii=False)

    # ------------------------------------------------------------------ #
    def meta(self) -> dict:
        stats = self.indexer.get_stats()
        lo, hi = self.indexer.parametric.price_bounds
        cats = {c: len(self.indexer.parametric.in_category(c)) for c in self.indexer.categories}
        return {
            "stats": stats,
            "ready_ms": round(self.ready_ms, 1),
            "categories": cats,
            "price_bounds": [lo, hi],
            "zones": [{"key": z, "label": ZONE_TR[z]} for z in ZONES],
            "default_weights": [DEFAULT_WEIGHTS[z] for z in ZONES],
            "presets": PRESETS,
            "scoring_modes": [{"key": k, "label": SCORING_TR[k], "detail": v} for k, v in SCORING_MODES.items()],
            "team": TEAM,
            "github": GITHUB_URL,
            "repos": REPOS,
            "pages": PAGES_URL,
            "examples": ["apple iphone 15 pro", "gürültü engelleyici kulaklık", "marka:apple kılıf",
                         "su geçirmez mont", "kahve makinesi", "samsng kulaklk"],
            "preprocessing": self.indexer.preprocessor.describe(),
        }

    def spans(self, text: str, terms) -> List[List[int]]:
        """Metinde kökü sorgu terimlerinden biri olan kelimelerin [başlangıç, bitiş] aralıkları."""
        if not terms or not text:
            return []
        wanted = set(terms)
        out = []
        for m in WORD.finditer(text):
            if any(t in wanted for t in self.indexer.preprocessor.preprocess(m.group(0))):
                out.append([m.start(), m.end()])
        return out

    def _row(self, r, rank: int, qrel: Optional[dict], pq=None) -> dict:
        d = r.to_dict()
        d["spans"] = {z: self.spans(d[z], pq.terms_in(z) if pq else ()) for z in ZONES}
        d["rank"] = rank
        d["relevance"] = qrel["relevant_docs"].get(r.product_id, 0) if qrel else None
        return d

    def search(self, q: str = "", weights=None, scoring: Optional[str] = None, category: Optional[str] = None,
               min_price=None, max_price=None, min_rating=None, all_terms: bool = False,
               sort: str = "relevance", limit: int = 20, offset: int = 0) -> dict:
        w, mode = _weights(weights), _scoring(scoring)
        if sort not in SORTS:
            raise APIError(f"Geçersiz sıralama: {sort}")
        lo, hi, rmin = _num(min_price), _num(max_price), _num(min_rating)
        if lo is not None and hi is not None and lo > hi:
            raise APIError("En düşük fiyat, en yüksek fiyattan büyük olamaz.")
        common = dict(weights=w, min_price=lo, max_price=hi, min_rating=rmin, top_k=None,
                      require_all_terms=bool(all_terms), scoring=mode)

        t0 = time.perf_counter()
        results = self.engine.search(q, category=category or None, **common)
        elapsed = (time.perf_counter() - t0) * 1000

        # Kategori sayıları: kategori filtresi hariç diğer filtrelerle (çok yönlü arama)
        facet_pool = results if not category else self.engine.search(q, **common)
        facets: Dict[str, int] = {}
        for r in facet_pool:
            facets[r.category] = facets.get(r.category, 0) + 1

        if sort == "price_asc":
            results.sort(key=lambda r: (r.price, -r.score))
        elif sort == "price_desc":
            results.sort(key=lambda r: (-r.price, -r.score))
        elif sort == "rating":
            results.sort(key=lambda r: (-r.rating, -r.score))

        correction = self.corrector.correct(q)
        qrel = self.qrel_by_text.get((q or "").strip().lower())
        evaluation = None
        if qrel:
            ranked = self.engine.ranked_ids(qrel["query"], w, mode)
            m = SearchEvaluator.evaluate_query(ranked, qrel["relevant_docs"])
            evaluation = {"query_id": qrel["query_id"], "type": TYPE_TR.get(qrel["type"], qrel["type"]),
                          "metrics": {k: round(v, 4) for k, v in m.items()},
                          "n_relevant": SearchEvaluator.num_relevant(qrel["relevant_docs"]),
                          "filtered": bool(category or lo is not None or hi is not None or rmin or all_terms)}

        page = results[offset: offset + limit]
        pq = self.engine.parse(q)
        return {
            "query": q,
            "terms": pq.terms,
            "fields": [{"zone": p.zone, "label": ZONE_LABELS[p.zone], "text": p.text, "raw": p.raw,
                        "terms": [t for t in pq.terms if pq.zone_of.get(t) == p.zone]}
                       for p in split_fields(q) if p.zone],
            "total": len(results),
            "time_ms": round(elapsed, 3),
            "weights": [w[z] for z in ZONES],
            "scoring": mode,
            "results": [self._row(r, offset + i + 1, qrel, pq) for i, r in enumerate(page)],
            "facets": dict(sorted(facets.items(), key=lambda kv: (-kv[1], kv[0]))),
            "correction": {"text": correction.corrected, "changes": correction.changes} if correction.changed else None,
            "evaluation": evaluation,
        }

    def product(self, pid: str, q: str = "", weights=None, scoring: Optional[str] = None) -> dict:
        if pid not in self.indexer.products:
            raise APIError(f"Ürün bulunamadı: {pid}")
        w, mode = _weights(weights), _scoring(scoring)
        p = self.indexer.products[pid]
        pq = self.engine.parse(q)
        terms = pq.terms
        zones = []
        total = 0.0
        if terms:
            total, contrib, matched = self.engine.score_product(pid, terms, w, mode, pq=pq)
            for z in ZONES:
                s_i = contrib[z] / w[z] if w[z] > 0 else 0.0
                zones.append({"key": z, "label": ZONE_TR[z], "text": p.get(z, ""), "matched": matched[z],
                              "spans": self.spans(p.get(z, ""), pq.terms_in(z)),
                              "s": round(s_i, 4), "g": round(w[z], 4), "contribution": round(contrib[z], 4)})
        else:
            zones = [{"key": z, "label": ZONE_TR[z], "text": p.get(z, ""), "matched": [], "spans": [], "s": 0, "g": round(w[z], 4),
                      "contribution": 0} for z in ZONES]
        rank = None
        if terms:
            ranked = self.engine.ranked_ids(q, w, mode)
            rank = ranked.index(pid) + 1 if pid in ranked else None
        return {
            "product": p, "terms": terms, "scoring": mode, "zones": zones, "score": round(total, 4), "rank": rank,
            "idf": {t: round(self.indexer.bm25_idf(t) if mode == "bm25f" else self.indexer.idf(t), 4) for t in terms},
            "fields": {t: ZONE_LABELS[z] for t, z in pq.zone_of.items()},
        }

    def compare(self, q: str, weights_a=None, weights_b=None, scoring_a: Optional[str] = None,
                scoring_b: Optional[str] = None, k: int = 10) -> dict:
        wa, wb = _weights(weights_a), _weights(weights_b)
        ma, mb = _scoring(scoring_a), _scoring(scoring_b)
        ra = self.engine.search(q, weights=wa, scoring=ma, top_k=None)
        rb = self.engine.search(q, weights=wb, scoring=mb, top_k=None)
        pos_a = {r.product_id: i + 1 for i, r in enumerate(ra)}
        qrel = self.qrel_by_text.get((q or "").strip().lower())

        def side(rs, w, mode):
            m = None
            if qrel:
                m = {k2: round(v, 4) for k2, v in
                     SearchEvaluator.evaluate_query([r.product_id for r in rs], qrel["relevant_docs"]).items()}
            return {"weights": [w[z] for z in ZONES], "scoring": mode, "metrics": m,
                    "results": [{"product_id": r.product_id, "title": r.title, "score": r.score,
                                 "zone_scores": r.zone_scores,
                                 "relevance": qrel["relevant_docs"].get(r.product_id, 0) if qrel else None,
                                 "rank_a": pos_a.get(r.product_id)} for r in rs[:k]]}

        return {"query": q, "a": side(ra, wa, ma), "b": side(rb, wb, mb),
                "query_id": qrel["query_id"] if qrel else None}

    def evaluate(self, weights=None, scoring: Optional[str] = None) -> dict:
        """Seçili ağırlık ve skor modunun 33 test sorgusundaki başarımı, varsayılanla birlikte."""
        w, mode = _weights(weights), _scoring(scoring)

        def run(wt, md):
            rows = []
            for q in self.queries:
                m = SearchEvaluator.evaluate_query(self.engine.ranked_ids(q["query"], wt, md), q["relevant_docs"])
                rows.append({"query_id": q["query_id"], "query": q["query"], "type": q["type"], **m})
            return rows

        cur, base = run(w, mode), run(dict(DEFAULT_WEIGHTS), DEFAULT_SCORING)

        def mean(rows, metric, typ=None):
            sel = [r[metric] for r in rows if typ is None or r["type"] == typ]
            return round(sum(sel) / len(sel), 4) if sel else 0.0

        return {
            "weights": [w[z] for z in ZONES], "scoring": mode,
            "current": {m: mean(cur, m) for m in SearchEvaluator.METRICS},
            "default": {m: mean(base, m) for m in SearchEvaluator.METRICS},
            "by_type": [{"type": TYPE_TR[t], "n": sum(1 for r in cur if r["type"] == t),
                         "current": mean(cur, "NDCG@3", t), "default": mean(base, "NDCG@3", t)}
                        for t in ("navigasyonel", "kategori", "ozellik")],
            "per_query": [{"query_id": c["query_id"], "query": c["query"], "type": TYPE_TR[c["type"]],
                           "current": round(c["NDCG@3"], 4), "default": round(b["NDCG@3"], 4)}
                          for c, b in zip(cur, base)],
        }

    def field_suggestions(self, q: str, limit: int) -> List[dict]:
        """
        Bölgede arama önerileri. Son kelime "mar" ise "marka:" önerilir;
        "marka:a" ise marka bölgesinde "a" ile başlayan değerler önerilir.
        """
        raw = q or ""
        if not raw.strip() or raw.endswith(" "):
            return []
        start = raw.rstrip().rfind(" ") + 1
        head, last = raw[:start], raw[start:]
        fold = self.corrector.fold
        lower = self.indexer.preprocessor.turkish_lower
        if ":" in last:
            alias, partial = last.split(":", 1)
            zone = zone_for(alias)
            if zone is None:
                return []
            partial = partial.strip('"')
            words = self._zone_words[zone]
            hits = [w for w in words if fold(lower(w)).startswith(fold(lower(partial))) and lower(w) != lower(partial)]
            hits.sort(key=lambda w: (-words[w], lower(w)))
            out = []
            for w in hits[:limit]:
                value = lower(w)
                token = f'{alias}:"{value}"' if " " in value else f"{alias}:{value}"
                out.append({"kind": ZONE_LABELS[zone].capitalize(), "text": token, "value": head + token, "stay": False})
            return out
        if len(last) < 2:
            return []
        out = []
        for label in ("marka", "başlık", "açıklama", "yorum"):
            if fold(label).startswith(fold(lower(last))) and fold(label) != fold(lower(last)) or lower(last) == label:
                zone = zone_for(label)
                out.append({"kind": "Bölge", "text": f"{label}:", "value": f"{head}{label}:", "stay": True,
                            "hint": f"yalnızca {ZONE_LABELS[zone]} bölgesinde ara"})
        return out

    def suggest(self, q: str = "", limit: int = 8) -> dict:
        """Otomatik tamamlama: bölge önekleri, son kelimeyle başlayan katalog kelimeleri ve sorguyu içeren ürün adları."""
        pre = self.indexer.preprocessor
        text = pre.turkish_lower(q or "").strip()
        if not text:
            return {"words": [], "products": [], "fields": []}
        fields = self.field_suggestions(q, limit)
        if fields and ":" in (q or "").rstrip().split(" ")[-1]:
            return {"words": [], "products": [], "fields": fields}
        tokens = pre.tokenize(text)
        last = tokens[-1] if tokens else ""
        head = " ".join(tokens[:-1])
        fold = self.corrector.fold
        words = []
        if len(last) >= 2:
            cands = [w for w in self.corrector.word_freq if fold(w).startswith(fold(last)) and w != last]
            cands.sort(key=lambda w: (-self.corrector.word_freq[w], w))
            words = [(head + " " + w).strip() for w in cands[: limit // 2]]
        ftext = fold(text)
        products = [{"product_id": pid, "title": title} for pid, title, low in self._titles
                    if all(fold(t) in fold(low) for t in tokens)][: limit - len(words)]
        return {"words": words, "products": products[: max(0, limit - len(words) - len(fields))], "fields": fields}

    def term(self, word: str) -> dict:
        terms = self.indexer.preprocessor.preprocess(word or "")
        if not terms:
            return {"word": word, "term": None, "zones": []}
        t = terms[0]
        zones = []
        for z in ZONES:
            ids = sorted(self.indexer.postings(z, t))
            zones.append({"key": z, "label": ZONE_TR[z], "df": len(ids),
                          "postings": [{"product_id": i, "title": self.indexer.products[i]["title"]} for i in ids]})
        all_ids = set().union(*(self.indexer.postings(z, t) for z in ZONES))
        return {"word": word, "term": t, "df": len(all_ids), "idf": round(self.indexer.idf(t), 4), "zones": zones}

    def vocab(self, filter: str = "", limit: int = 50, offset: int = 0) -> dict:
        fold = self.corrector.fold
        f = fold(self.indexer.preprocessor.turkish_lower(filter or ""))
        terms = [t for t in self.indexer.vocabulary() if f in t]
        rows = [{"term": t, **{z: len(self.indexer.postings(z, t)) for z in ZONES},
                 "df": self.indexer.doc_freq.get(t, 0)} for t in terms[offset: offset + limit]]
        return {"total": len(terms), "rows": rows}

    def catalog(self) -> dict:
        return {"products": list(self.indexer.products.values())}

    def test_queries(self) -> dict:
        return {"queries": [{**q, "type_label": TYPE_TR.get(q["type"], q["type"])} for q in self.queries]}
