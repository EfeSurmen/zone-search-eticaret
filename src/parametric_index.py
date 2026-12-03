"""
Parametrik indeks: kategori, fiyat ve puan gibi yapılandırılmış alanlar.

Kategori için basit bir sözlük (kategori -> ürün kümesi) yeterlidir.
Fiyat ve puan aralık sorguları için değerler sıralı tutulur; aralığın başı ve
sonu ikili arama (bisect) ile O(log N) sürede bulunur. Bu, ders kitaplarında
parametrik alanlar için anlatılan B-ağacı tabanlı aralık sorgusunun basit bir
karşılığıdır.
"""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from typing import Dict, List, Optional, Set, Tuple


class ParametricIndex:
    def __init__(self):
        self.category_index: Dict[str, Set[str]] = defaultdict(set)
        self._price_rows: List[Tuple[float, str]] = []
        self._rating_rows: List[Tuple[float, str]] = []
        self._price_keys: List[float] = []
        self._rating_keys: List[float] = []
        self._finalized = False

    def clear(self) -> None:
        self.category_index.clear()
        self._price_rows.clear()
        self._rating_rows.clear()
        self._price_keys = []
        self._rating_keys = []
        self._finalized = False

    def add(self, pid: str, category: str, price: float, rating: float) -> None:
        self.category_index[category].add(pid)
        self._price_rows.append((price, pid))
        self._rating_rows.append((rating, pid))
        self._finalized = False

    def finalize(self) -> None:
        """Ekleme bittikten sonra fiyat ve puan listelerini sıralar."""
        self._price_rows.sort()
        self._rating_rows.sort()
        self._price_keys = [p for p, _ in self._price_rows]
        self._rating_keys = [r for r, _ in self._rating_rows]
        self._finalized = True

    @staticmethod
    def _range(rows, keys, low: Optional[float], high: Optional[float]) -> Set[str]:
        lo = 0 if low is None else bisect_left(keys, low)
        hi = len(keys) if high is None else bisect_right(keys, high)
        return {pid for _, pid in rows[lo:hi]}

    def price_range(self, low: Optional[float] = None, high: Optional[float] = None) -> Set[str]:
        self._ensure_ready()
        return self._range(self._price_rows, self._price_keys, low, high)

    def rating_at_least(self, min_rating: Optional[float]) -> Set[str]:
        self._ensure_ready()
        return self._range(self._rating_rows, self._rating_keys, min_rating, None)

    def in_category(self, category: str) -> Set[str]:
        return self.category_index.get(category, set())

    def filter(
        self,
        category: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_rating: Optional[float] = None,
    ) -> Optional[Set[str]]:
        """
        Verilen tüm koşulları sağlayan ürün kümesini döndürür.
        Hiç filtre verilmemişse None döner (yani "kısıt yok").
        """
        result: Optional[Set[str]] = None

        def intersect(current: Optional[Set[str]], other: Set[str]) -> Set[str]:
            return set(other) if current is None else current & other

        if category:
            result = intersect(result, self.in_category(category))
        if min_price is not None or max_price is not None:
            result = intersect(result, self.price_range(min_price, max_price))
        if min_rating is not None:
            result = intersect(result, self.rating_at_least(min_rating))
        return result

    @property
    def categories(self) -> List[str]:
        return sorted(self.category_index.keys())

    @property
    def price_bounds(self) -> Tuple[float, float]:
        self._ensure_ready()
        if not self._price_keys:
            return 0.0, 0.0
        return self._price_keys[0], self._price_keys[-1]

    def _ensure_ready(self) -> None:
        if not self._finalized:
            self.finalize()
