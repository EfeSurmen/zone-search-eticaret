"""
Bölgesel (zone) ters dizin ve parametrik indeks.

Her ürün dört metin bölgesine ayrılır: title, brand, description, review.
Her bölge için ayrı bir ters dizin tutulur:

    zone_index["title"]["iphon"] = {"P001", "P004", ...}

TF-IDF tabanlı bölge skoru için ayrıca her bölgedeki terim frekansları (tf),
bölge vektörlerinin uzunlukları (lnc normu) ve terimlerin belge frekansları (df)
tutulur.

Kategori, fiyat ve puan alanları ise metin değil, yapılandırılmış (parametrik)
alanlardır; bunlar ParametricIndex içinde tutulur.
"""

import csv
import json
import logging
import math
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Union

from .parametric_index import ParametricIndex
from .preprocessor import TextPreprocessor

logger = logging.getLogger(__name__)

REQUIRED_FIELDS = ("product_id", "title", "brand", "category", "price", "rating")


class CatalogError(ValueError):
    """Ürün kataloğu okunamadığında veya geçersiz kayıt içerdiğinde fırlatılır."""


class ZoneIndexer:
    """E-ticaret kataloğu için bölgesel ters dizin ve parametrik indeks oluşturur."""

    ZONES = ("title", "brand", "description", "review")

    def __init__(self, preprocessor: Optional[TextPreprocessor] = None):
        self.preprocessor = preprocessor if preprocessor is not None else TextPreprocessor()
        self.products: Dict[str, dict] = {}
        self.zone_index: Dict[str, Dict[str, Set[str]]] = {z: defaultdict(set) for z in self.ZONES}
        # TF-IDF skoru için: bölge -> ürün -> {terim: tf}, bölge -> ürün -> lnc vektör normu
        self.zone_tf: Dict[str, Dict[str, Dict[str, int]]] = {z: {} for z in self.ZONES}
        self.zone_norm: Dict[str, Dict[str, float]] = {z: {} for z in self.ZONES}
        # BM25F için: bölge -> ürün -> bölgedeki terim sayısı (uzunluk)
        self.zone_len: Dict[str, Dict[str, int]] = {z: {} for z in self.ZONES}
        self._avg_len: Dict[str, float] = {}
        # belge frekansı: terimin herhangi bir bölgesinde geçtiği ürün sayısı
        self.doc_freq: Dict[str, int] = defaultdict(int)
        self.parametric = ParametricIndex()
        self.build_time_ms: float = 0.0

    # ------------------------------------------------------------------ #
    # Katalog okuma
    # ------------------------------------------------------------------ #
    @staticmethod
    def read_catalog(path: Union[str, Path]) -> List[dict]:
        """JSON veya CSV formatındaki ürün kataloğunu okur. Format dosya uzantısından anlaşılır."""
        path = Path(path)
        if not path.exists():
            raise CatalogError(f"Katalog dosyası bulunamadı: {path}")

        suffix = path.suffix.lower()
        try:
            if suffix == ".json":
                with path.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, list):
                    raise CatalogError("JSON kataloğu bir ürün listesi (array) olmalıdır.")
                return data
            if suffix == ".csv":
                with path.open("r", encoding="utf-8-sig", newline="") as f:
                    return list(csv.DictReader(f))
        except json.JSONDecodeError as exc:
            raise CatalogError(f"JSON dosyası çözümlenemedi ({path}): {exc}") from exc

        raise CatalogError(f"Desteklenmeyen katalog formatı: '{suffix}'. JSON veya CSV kullanın.")

    @staticmethod
    def validate_product(raw: dict, row_no: int) -> dict:
        """Zorunlu alanları kontrol eder, fiyat ve puanı sayıya çevirir."""
        missing = [f for f in REQUIRED_FIELDS if not str(raw.get(f, "")).strip()]
        if missing:
            raise CatalogError(f"{row_no}. kayıtta eksik alan(lar): {', '.join(missing)}")

        product = {k: (v.strip() if isinstance(v, str) else v) for k, v in raw.items()}
        try:
            product["price"] = float(product["price"])
            product["rating"] = float(product["rating"])
        except (TypeError, ValueError) as exc:
            raise CatalogError(
                f"{row_no}. kayıtta ({product['product_id']}) fiyat/puan sayısal değil."
            ) from exc

        if product["price"] < 0:
            raise CatalogError(f"{product['product_id']}: fiyat negatif olamaz.")
        if not 0 <= product["rating"] <= 5:
            raise CatalogError(f"{product['product_id']}: puan 0 ile 5 arasında olmalıdır.")

        product.setdefault("description", "")
        product.setdefault("review", "")
        return product

    # ------------------------------------------------------------------ #
    # Dizin oluşturma
    # ------------------------------------------------------------------ #
    def load_and_index(self, path: Union[str, Path] = "data/products.json") -> None:
        """Kataloğu okur, doğrular ve tüm bölgeler için dizini baştan kurar."""
        self.build(self.read_catalog(path))
        logger.info("%s okundu: %d ürün, %.1f ms", path, len(self.products), self.build_time_ms)

    def build(self, product_list: Iterable[dict]) -> None:
        start = time.perf_counter()
        self.clear()

        for row_no, raw in enumerate(product_list, start=1):
            product = self.validate_product(raw, row_no)
            pid = product["product_id"]
            if pid in self.products:
                raise CatalogError(f"Aynı ürün kimliği iki kez kullanılmış: {pid}")
            self.add_product(product)

        self.parametric.finalize()
        self.build_time_ms = (time.perf_counter() - start) * 1000

    def add_product(self, product: dict) -> None:
        """Tek bir ürünü bölge dizinlerine ve parametrik indekse ekler."""
        pid = product["product_id"]
        self.products[pid] = product
        self._avg_len.clear()
        seen: Set[str] = set()
        for zone in self.ZONES:
            tf = Counter(self.preprocessor.preprocess(product.get(zone, "")))
            for term in tf:
                self.zone_index[zone][term].add(pid)
            if tf:
                self.zone_tf[zone][pid] = dict(tf)
                self.zone_norm[zone][pid] = math.sqrt(sum((1 + math.log10(c)) ** 2 for c in tf.values()))
                self.zone_len[zone][pid] = sum(tf.values())
            seen.update(tf)
        for term in seen:
            self.doc_freq[term] += 1
        self.parametric.add(pid, product["category"], product["price"], product["rating"])

    def clear(self) -> None:
        self.products.clear()
        for zone in self.ZONES:
            self.zone_index[zone].clear()
            self.zone_tf[zone].clear()
            self.zone_norm[zone].clear()
            self.zone_len[zone].clear()
        self._avg_len.clear()
        self.doc_freq.clear()
        self.parametric.clear()

    # ------------------------------------------------------------------ #
    # Sorgulama yardımcıları
    # ------------------------------------------------------------------ #
    def postings(self, zone: str, term: str) -> Set[str]:
        """Bir terimin verilen bölgedeki gönderim listesi (yoksa boş küme)."""
        if zone not in self.zone_index:
            raise KeyError(f"Bilinmeyen bölge: {zone}")
        return self.zone_index[zone].get(term, set())

    def term_frequency(self, zone: str, pid: str, term: str) -> int:
        """Terimin ürünün verilen bölgesinde kaç kez geçtiği."""
        return self.zone_tf[zone].get(pid, {}).get(term, 0)

    def idf(self, term: str) -> float:
        """idf(t) = log10(N / df_t); dizinde olmayan terim için 0."""
        df = self.doc_freq.get(term, 0)
        return math.log10(len(self.products) / df) if df else 0.0

    def bm25_idf(self, term: str) -> float:
        """BM25 idf'i: log(1 + (N - df + 0.5) / (df + 0.5)); her zaman pozitif."""
        n, df = len(self.products), self.doc_freq.get(term, 0)
        return math.log(1 + (n - df + 0.5) / (df + 0.5)) if df else 0.0

    def zone_length(self, zone: str, pid: str) -> int:
        """Ürünün verilen bölgesindeki terim sayısı."""
        return self.zone_len[zone].get(pid, 0)

    def avg_zone_length(self, zone: str) -> float:
        """Bölgenin ortalama uzunluğu (bölgesi boş ürünler 0 sayılır)."""
        if zone not in self._avg_len:
            n = len(self.products)
            self._avg_len[zone] = sum(self.zone_len[zone].values()) / n if n else 0.0
        return self._avg_len[zone]

    def vocabulary(self) -> List[str]:
        """Tüm bölgelerdeki terimlerin birleşimi (alfabetik)."""
        terms: Set[str] = set()
        for zone in self.ZONES:
            terms.update(self.zone_index[zone].keys())
        return sorted(terms)

    @property
    def categories(self) -> List[str]:
        return self.parametric.categories

    def get_stats(self) -> Dict[str, float]:
        stats: Dict[str, float] = {
            "total_products": len(self.products),
            "total_vocab_size": len(self.vocabulary()),
            "build_time_ms": round(self.build_time_ms, 3),
        }
        for zone in self.ZONES:
            stats[f"{zone}_vocab_size"] = len(self.zone_index[zone])
            stats[f"{zone}_postings"] = sum(len(p) for p in self.zone_index[zone].values())
        return stats


if __name__ == "__main__":
    indexer = ZoneIndexer()
    indexer.load_and_index("data/products.json")
    print("Bölgesel ters dizin istatistikleri:")
    for key, value in indexer.get_stats().items():
        print(f"  {key:24} {value}")
