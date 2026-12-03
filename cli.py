"""
Komut satırı arayüzü.

Örnekler:
    python cli.py "apple iphone 15 pro"
    python cli.py "kablosuz kulaklık" --category "Ses Sistemleri" --max-price 10000
    python cli.py "telefon kılıfı" --weights 0.6 0.2 0.1 0.1 --explain
    python cli.py "kablosuz kulaklık" --scoring tfidf --explain
    python cli.py "nike koşu ayakkabısı" --catalog data/products.csv
    python cli.py --interactive
    python cli.py --stats
"""

import argparse
import sys

from src.search_engine import DEFAULT_SCORING, SCORING_MODES, EcommerceSearchEngine, WeightError
from src.zone_indexer import CatalogError, ZoneIndexer

ZONE_TR = {"title": "başlık", "brand": "marka", "description": "açıklama", "review": "yorum"}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Bölgesel ağırlıklı e-ticaret ürün arama motoru (CLI)")
    p.add_argument("query", nargs="?", help="arama sorgusu")
    p.add_argument("--catalog", default="data/products.json", help="ürün kataloğu (.json veya .csv)")
    p.add_argument("--weights", nargs=4, type=float, metavar=("BAŞLIK", "MARKA", "AÇIKLAMA", "YORUM"),
                   help="bölge ağırlıkları (toplamı 1 değilse otomatik ölçeklenir)")
    p.add_argument("--scoring", choices=list(SCORING_MODES), default=DEFAULT_SCORING,
                   help="bölge içi skor: coverage (kapsama oranı), boolean (tüm terimler aynı bölgede), "
                        "tfidf (lnc.ltc kosinüs)")
    p.add_argument("--category", help="kategori filtresi")
    p.add_argument("--min-price", type=float)
    p.add_argument("--max-price", type=float)
    p.add_argument("--min-rating", type=float)
    p.add_argument("-k", "--top-k", type=int, default=10)
    p.add_argument("--all-terms", action="store_true", help="yalnızca tüm sorgu terimlerini içeren ürünler")
    p.add_argument("--explain", action="store_true", help="her sonuç için bölge bazında skor dökümü")
    p.add_argument("--interactive", "-i", action="store_true", help="etkileşimli arama oturumu")
    p.add_argument("--stats", action="store_true", help="dizin istatistiklerini yazdır")
    return p


def print_results(engine, query, args, weights):
    results = engine.search(
        query,
        weights=weights,
        category=args.category,
        min_price=args.min_price,
        max_price=args.max_price,
        min_rating=args.min_rating,
        top_k=args.top_k,
        require_all_terms=args.all_terms,
        scoring=args.scoring,
    )
    terms = engine.parse_query(query)
    print(f"\nSorgu: {query!r}  ->  terimler: {terms}   ({len(results)} sonuç, skor modu: {args.scoring})")
    if not results:
        print("  Eşleşen ürün bulunamadı.")
        return
    print(f"  {'#':>2}  {'ID':5}  {'Ürün':52} {'Fiyat (TL)':>11}  {'Puan':>4}  {'Skor':>6}")
    print("  " + "-" * 90)
    for i, r in enumerate(results, start=1):
        title = r.title if len(r.title) <= 52 else r.title[:49] + "..."
        print(f"  {i:>2}  {r.product_id:5}  {title:52} {r.price:>11,.0f}  {r.rating:>4.1f}  {r.score:>6.3f}")
        if args.explain:
            parts = [f"{ZONE_TR[z]}={v:.3f} {r.matched_terms[z]}" for z, v in r.zone_scores.items() if v > 0]
            print(f"{'':10}└ {' | '.join(parts)}")


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    try:
        indexer = ZoneIndexer()
        indexer.load_and_index(args.catalog)
    except CatalogError as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 2

    engine = EcommerceSearchEngine(indexer)
    weights = dict(zip(ZoneIndexer.ZONES, args.weights)) if args.weights else None

    if args.stats:
        for key, value in indexer.get_stats().items():
            print(f"{key:24} {value}")
        print(f"{'categories':24} {', '.join(indexer.categories)}")
        if not args.query and not args.interactive:
            return 0

    try:
        if args.interactive:
            print("Çıkmak için boş satır girin veya Ctrl+C'ye basın.")
            while True:
                query = input("\nara> ").strip()
                if not query:
                    break
                print_results(engine, query, args, weights)
        elif args.query:
            print_results(engine, args.query, args, weights)
        else:
            build_parser().print_help()
    except (WeightError, ValueError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
