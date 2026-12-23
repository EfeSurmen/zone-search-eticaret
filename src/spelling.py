"""
Sorgu yazım düzeltme ("Bunu mu demek istediniz?").

Manning vd. (2008) Bölüm 3.3'teki iki aşamalı yöntem kullanılır:

  1. Aday bulma  : katalogdaki her kelime için bigram (k = 2) dizini tutulur.
                   Yanlış yazılmış kelimeyle bigram kümelerinin Jaccard
                   benzerliği eşiği geçen kelimeler aday olur.
  2. Seçim       : adaylar arasından Levenshtein düzenleme mesafesi en küçük olan,
                   eşitlikte katalogda en sık geçen kelime seçilir.

Karşılaştırma aksanları kaldırılmış biçimler üzerinden yapılır; böylece
"kulaklik" gibi Türkçe karaktersiz yazımlar hata sayılmaz (onları zaten
ön işlemedeki aksan normalizasyonu eşler). Düzeltme yalnızca ön işlemeden
sonra dizinde karşılığı olmayan kelimelere uygulanır.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from .preprocessor import DIACRITIC_MAP
from .query_parser import join_fields, split_fields
from .zone_indexer import ZoneIndexer


def levenshtein(a: str, b: str) -> int:
    """Ekleme, silme ve değiştirme maliyeti 1 olan düzenleme mesafesi (dinamik programlama)."""
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def bigrams(word: str) -> Set[str]:
    """Kelime başı ve sonu '$' ile işaretlenmiş bigram kümesi: 'kılıf' -> {$k, kı, ıl, lı, ıf, f$}."""
    padded = f"${word}$"
    return {padded[i:i + 2] for i in range(len(padded) - 1)}


@dataclass
class Correction:
    original: str
    corrected: str
    changes: List[Tuple[str, str]] = field(default_factory=list)  # (yazılan, önerilen)

    @property
    def changed(self) -> bool:
        return bool(self.changes)


class SpellingCorrector:
    def __init__(self, indexer: ZoneIndexer, min_jaccard: float = 0.3):
        self.indexer = indexer
        self.pre = indexer.preprocessor
        self.min_jaccard = min_jaccard
        self.vocab: Set[str] = set(indexer.vocabulary())

        # Katalogdaki yüzey kelimeler (küçük harf) ve sıklıkları
        self.word_freq: Counter = Counter()
        for product in indexer.products.values():
            for zone in ZoneIndexer.ZONES:
                for tok in self.pre.tokenize(self.pre.turkish_lower(product.get(zone, ""))):
                    if len(tok) >= 3 and not tok.isdigit() and tok not in self.pre.stop_words:
                        self.word_freq[tok] += 1

        # bigram -> o bigramı içeren (aksansız) kelimeler
        self.folded: Dict[str, str] = {}
        self.kgram_index: Dict[str, Set[str]] = defaultdict(set)
        for word in self.word_freq:
            f = self.fold(word)
            # aynı aksansız biçime inen kelimelerden en sık olanı temsilci olur
            if f not in self.folded or self.word_freq[word] > self.word_freq[self.folded[f]]:
                self.folded[f] = word
        for f in self.folded:
            for g in bigrams(f):
                self.kgram_index[g].add(f)

    @staticmethod
    def fold(word: str) -> str:
        return word.translate(DIACRITIC_MAP)

    @staticmethod
    def max_distance(word: str) -> int:
        return 1 if len(word) <= 4 else 2

    def known(self, token: str) -> bool:
        terms = self.pre.preprocess(token)
        return not terms or all(t in self.vocab for t in terms)

    def candidates(self, token: str) -> List[Tuple[int, int, str]]:
        """(mesafe, -sıklık, kelime) üçlüleri, en iyisi başta."""
        f = self.fold(token)
        grams = bigrams(f)
        overlap: Counter = Counter()
        for g in grams:
            for w in self.kgram_index.get(g, ()):
                overlap[w] += 1
        limit = self.max_distance(f)
        out = []
        for w, common in overlap.items():
            jaccard = common / (len(grams) + len(bigrams(w)) - common)
            if jaccard < self.min_jaccard:
                continue
            d = levenshtein(f, w)
            if 0 < d <= limit:
                surface = self.folded[w]
                out.append((d, -self.word_freq[surface], surface))
        return sorted(out)

    def suggest_word(self, token: str) -> Optional[str]:
        if len(token) < 3 or token.isdigit() or token in self.pre.stop_words or self.known(token):
            return None
        best = self.candidates(token)
        return best[0][2] if best else None

    def correct(self, query: str) -> Correction:
        """
        Sorgudaki dizinde bulunmayan kelimeleri en yakın katalog kelimesiyle değiştirir.
        "marka:aple" gibi bölge önekleri korunur, yalnızca değer düzeltilir.
        """
        parts = split_fields(query or "")
        changes = []
        for part in parts:
            out = []
            for tok in self.pre.tokenize(self.pre.turkish_lower(part.text)):
                fix = self.suggest_word(tok)
                if fix and fix != tok:
                    changes.append((tok, fix))
                    out.append(fix)
                else:
                    out.append(tok)
            part.text = " ".join(out)
        return Correction(original=query, corrected=join_fields(parts), changes=changes)
