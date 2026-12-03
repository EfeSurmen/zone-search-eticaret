"""
Metin ön işleme modülü.

Ürün metinleri ve sorgular aynı hattan geçer; böylece dizindeki terimlerle
sorgu terimleri birebir karşılaştırılabilir:

    Türkçe'ye uygun küçük harf -> noktalama temizliği -> tokenization
    -> durak kelime temizliği -> kök bulma (stemming) -> aksan normalizasyonu
"""

import re
from typing import Iterable, List, Optional, Set

# Ürün metinlerinde anlam taşımayan sık kelimeler
TURKISH_STOP_WORDS = {
    "ve", "veya", "ile", "için", "bir", "bu", "şu", "o", "de", "da",
    "ki", "mi", "mı", "mu", "mü", "ama", "fakat", "ancak", "gibi", "daha",
    "en", "çok", "az", "her", "tüm", "olan", "olarak", "ise", "tam", "hem",
    "ya", "kadar", "sonra", "önce", "bile", "hiç", "göre",
}
ENGLISH_STOP_WORDS = {
    "the", "and", "or", "for", "with", "a", "an", "in", "on", "of", "to", "is",
}

# Yalnızca çekim ekleri (çoğul, iyelik, hal ekleri). Yapım ekleri (-lı, -sız gibi)
# bilinçli olarak dışarıda bırakıldı: "kablosuz" ile "kablolu" aynı köke inerse
# arama motoru tam ters anlamdaki ürünü getirir.
# Tek ünlüden oluşan ekler (-ı, -e ...) bu listede yok; onlar en sonda ayrıca ele alınır.
INFLECTIONAL_SUFFIXES = sorted(
    {
        "lar", "ler", "ları", "leri",                       # çoğul
        "dan", "den", "tan", "ten", "da", "de",             # bulunma / ayrılma
        "daki", "deki",
        "nın", "nin", "nun", "nün", "ın", "in", "un", "ün",  # tamlayan
        "yla", "yle", "yı", "yi", "yu", "yü", "ya", "ye",   # vasıta, belirtme, yönelme
        "ım", "im", "um", "üm", "ımız", "imiz", "umuz", "ümüz",  # iyelik
        "sı", "si", "su", "sü",
    },
    key=len,
    reverse=True,
)
VOWELS = set("aeıioöuü")

DIACRITIC_MAP = str.maketrans("çğıöşüâîû", "cgiosuaiu")
TOKEN_PATTERN = re.compile(r"[a-z0-9çğıöşüâîû]+")


class TextPreprocessor:
    """
    Ürün metinlerini ve sorguları terim listesine dönüştürür.

    Parametreler
    ------------
    stemmer : "light" | "snowball" | None
        "light"    : bu proje için yazılan, yalnızca çekim eklerini atan hafif kök bulucu
        "snowball" : snowballstemmer paketindeki Türkçe Snowball algoritması
        None       : kök bulma yapılmaz
    fold_diacritics : bool
        True ise ç/ğ/ı/ö/ş/ü harfleri ASCII karşılıklarına indirgenir.
        Böylece Türkçe klavye kullanmayan kullanıcının "kulaklik" sorgusu da eşleşir.
    min_root_length : int
        Ek atıldıktan sonra kökte kalması gereken en az harf sayısı.
    """

    VALID_STEMMERS = ("light", "snowball", None)

    def __init__(
        self,
        stemmer: Optional[str] = "light",
        fold_diacritics: bool = True,
        min_root_length: int = 3,
        extra_stop_words: Optional[Iterable[str]] = None,
    ):
        if stemmer not in self.VALID_STEMMERS:
            raise ValueError(f"Geçersiz stemmer: {stemmer!r}. Seçenekler: {self.VALID_STEMMERS}")
        if min_root_length < 1:
            raise ValueError("min_root_length en az 1 olmalıdır.")

        self.stemmer = stemmer
        self.fold_diacritics = fold_diacritics
        self.min_root_length = min_root_length
        self.stop_words: Set[str] = set(TURKISH_STOP_WORDS) | set(ENGLISH_STOP_WORDS)
        if extra_stop_words:
            self.stop_words |= {self.turkish_lower(w) for w in extra_stop_words}

        self._snowball = None
        if stemmer == "snowball":
            try:
                import snowballstemmer
            except ImportError as exc:  # pragma: no cover - ortam bağımlı
                raise ImportError(
                    "Snowball kök bulucu için 'pip install snowballstemmer' gerekli."
                ) from exc
            self._snowball = snowballstemmer.stemmer("turkish")

    # ------------------------------------------------------------------ #
    # Adımlar
    # ------------------------------------------------------------------ #
    @staticmethod
    def turkish_lower(text: str) -> str:
        """Python'un lower() fonksiyonu 'I' harfini 'i' yapar; Türkçede 'ı' olmalıdır."""
        if not text:
            return ""
        return text.replace("İ", "i").replace("I", "ı").lower()

    def tokenize(self, text: str) -> List[str]:
        """Küçük harfe çevrilmiş metni harf/rakam dizilerine böler (noktalama atılır)."""
        return TOKEN_PATTERN.findall(text)

    def light_stem(self, token: str) -> str:
        """
        Sözlük kullanmayan hafif kök bulucu.

        1) Listedeki çekim eklerini sondan başlayarak en fazla iki kez atar
           (en uzun eşleşen ek önce denenir).
        2) Sonda tek bir ünlü kalmışsa onu da atar. Bu adım "makine / makinesi",
           "telefon / telefonu", "ayakkabı / ayakkabısı" gibi biçimleri aynı köke indirir.
        3) Sondaki 'ğ' harfini 'k' yapar (kulaklığ -> kulaklık).

        Her adımda kökte en az `min_root_length` harf kalması şartı aranır.
        """
        if token.isdigit():
            return token

        stem = token
        for _ in range(2):
            for suffix in INFLECTIONAL_SUFFIXES:
                if stem.endswith(suffix) and len(stem) - len(suffix) >= self.min_root_length:
                    stem = stem[: -len(suffix)]
                    break
            else:
                break

        if stem[-1] in VOWELS and len(stem) - 1 >= self.min_root_length:
            stem = stem[:-1]

        if stem.endswith("ğ"):
            stem = stem[:-1] + "k"
        return stem

    def stem(self, token: str) -> str:
        if self.stemmer == "light":
            return self.light_stem(token)
        if self.stemmer == "snowball":
            return self._snowball.stemWord(token)
        return token

    def preprocess(self, text: str) -> List[str]:
        """Ham metni dizinlemeye hazır terim listesine dönüştürür (tekrarlar korunur)."""
        if not isinstance(text, str) or not text.strip():
            return []

        tokens = self.tokenize(self.turkish_lower(text))
        terms = []
        for tok in tokens:
            if tok in self.stop_words or len(tok) < 2:
                continue
            term = self.stem(tok)
            if self.fold_diacritics:
                term = term.translate(DIACRITIC_MAP)
            terms.append(term)
        return terms

    def describe(self) -> str:
        """Arayüzde ve raporlarda gösterilen kısa yapılandırma özeti."""
        stem_name = {"light": "hafif Türkçe kök bulucu", "snowball": "Snowball (Türkçe)", None: "yok"}
        return (
            f"Kök bulma: {stem_name[self.stemmer]}, "
            f"aksan normalizasyonu: {'açık' if self.fold_diacritics else 'kapalı'}, "
            f"{len(self.stop_words)} durak kelime"
        )


if __name__ == "__main__":
    tp = TextPreprocessor()
    sample = "Apple iPhone 15 Pro akıllı telefon ile uyumlu koruma kılıfları!"
    print("Girdi :", sample)
    print("Çıktı :", tp.preprocess(sample))
