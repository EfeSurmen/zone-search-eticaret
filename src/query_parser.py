"""
Bölgede arama sözdizimi: sorgunun bir kısmını tek bir bölgeyle sınırlamak.

    marka:apple kılıf            "apple" yalnızca marka bölgesinde aranır ve zorunludur,
                                 "kılıf" her bölgede aranır.
    açıklama:"su geçirmez" mont  tırnak içindeki kelimelerin hepsi açıklama bölgesinde aranır.
    başlık:kulaklık              bölge adları Türkçe ya da İngilizce, aksanlı ya da aksansız yazılabilir.

Manning vd. (2008, Bölüm 6.1) bu tür sorguları "bölge sorgusu" olarak anlatır
(ör. "william" yazar alanında). Burada bölge kısıtı Boolean bir koşuldur: kısıtlı
terim ürünün o bölgesinde geçmiyorsa ürün sonuçlara girmez. Kısıtlı terim skora da
yalnızca kendi bölgesinden katkı verir.

Tanınmayan bir alan adı ("renk:mavi") sıradan metin sayılır.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# kullanıcının yazabileceği bölge adları -> iç bölge adı
ZONE_ALIASES: Dict[str, str] = {
    "başlık": "title", "baslik": "title", "title": "title", "ad": "title", "isim": "title",
    "marka": "brand", "brand": "brand",
    "açıklama": "description", "aciklama": "description", "description": "description", "desc": "description",
    "yorum": "review", "review": "review",
}
# ekranda gösterilecek bölge adları
ZONE_LABELS: Dict[str, str] = {"title": "başlık", "brand": "marka", "description": "açıklama", "review": "yorum"}

# alan:değer ya da alan:"birden fazla kelime"
FIELD_PATTERN = re.compile(r'([^\s:"]+):(?:"([^"]*)"?|([^\s"]+))')


def _lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def zone_for(alias: str) -> Optional[str]:
    """Yazılan alan adının karşılık geldiği bölge (tanınmıyorsa None)."""
    return ZONE_ALIASES.get(_lower(alias))


@dataclass
class QueryPart:
    text: str
    zone: Optional[str] = None     # None: bütün bölgeler
    alias: Optional[str] = None    # kullanıcının yazdığı alan adı
    raw: Optional[str] = None      # sorgudaki hali, ör. 'marka:apple'


def split_fields(query: str) -> List[QueryPart]:
    """Sorguyu serbest metin ve bölgeye sınırlı parçalara ayırır (sıra korunur)."""
    query = query or ""
    parts: List[QueryPart] = []
    pos = 0
    for m in FIELD_PATTERN.finditer(query):
        zone = zone_for(m.group(1))
        if zone is None:
            continue  # tanınmayan alan: bu eşleşme sıradan metnin parçası kalır
        if m.start() > pos:
            parts.append(QueryPart(query[pos:m.start()]))
        value = m.group(2) if m.group(2) is not None else m.group(3)
        parts.append(QueryPart(value, zone, m.group(1), m.group(0)))
        pos = m.end()
    if pos < len(query):
        parts.append(QueryPart(query[pos:]))
    return [p for p in parts if p.text.strip()]


def join_fields(parts: List[QueryPart]) -> str:
    """split_fields'in tersi: parçaları yeniden tek bir sorgu metnine dönüştürür."""
    out = []
    for p in parts:
        text = " ".join(p.text.split())
        if p.zone is None:
            out.append(text)
        else:
            alias = p.alias or ZONE_LABELS[p.zone]
            out.append(f'{alias}:"{text}"' if " " in text else f"{alias}:{text}")
    return " ".join(x for x in out if x)


@dataclass
class ParsedQuery:
    """Ön işlemeden geçmiş sorgu: terimler (sıralı, tekrarsız) ve bölgeye sınırlı olanlar."""
    terms: List[str] = field(default_factory=list)
    zone_of: Dict[str, str] = field(default_factory=dict)   # terim -> bölge (yalnızca kısıtlı terimler)

    def allowed(self, term: str, zone: str) -> bool:
        """Terim bu bölgede aranabilir mi?"""
        restricted = self.zone_of.get(term)
        return restricted is None or restricted == zone

    def terms_in(self, zone: str) -> List[str]:
        return [t for t in self.terms if self.allowed(t, zone)]

    @property
    def restricted(self) -> List[Tuple[str, str]]:
        return [(t, z) for t, z in self.zone_of.items()]


def parse(query: str, preprocess) -> ParsedQuery:
    """
    Sorguyu ayrıştırır. `preprocess` metni terim listesine çeviren işlevdir
    (ürünlerle aynı ön işleme hattı kullanılmalıdır).
    Aynı terim hem serbest hem kısıtlı yazılırsa kısıt geçerli olur.
    """
    pq = ParsedQuery()
    for part in split_fields(query):
        for term in preprocess(part.text):
            if term not in pq.terms:
                pq.terms.append(term)
            if part.zone is not None:
                pq.zone_of[term] = part.zone
    return pq
