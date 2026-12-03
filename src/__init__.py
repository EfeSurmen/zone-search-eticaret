"""
Çok alanlı (zone / parametric) e-ticaret ürün arama motoru kütüphanesi.

    from src import ZoneIndexer, EcommerceSearchEngine
    indexer = ZoneIndexer(); indexer.load_and_index("data/products.json")
    engine = EcommerceSearchEngine(indexer)
    engine.search("kablosuz kulaklık", max_price=10000)
"""

from .evaluator import SearchEvaluator
from .preprocessor import TextPreprocessor
from .search_engine import DEFAULT_WEIGHTS, EcommerceSearchEngine, SearchResult, normalize_weights
from .zone_indexer import CatalogError, ZoneIndexer

__all__ = [
    "TextPreprocessor", "ZoneIndexer", "CatalogError", "EcommerceSearchEngine",
    "SearchResult", "SearchEvaluator", "DEFAULT_WEIGHTS", "normalize_weights",
]
