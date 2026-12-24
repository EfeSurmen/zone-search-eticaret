"""
Deneysel karşılaştırma betiği.

Çalıştırma:
    python experiments.py              # tüm deneyler
    python experiments.py --quick      # ölçeklenme deneyini küçük tutar

Çıktılar:
    outputs/results/*.csv   ayrıntılı tablolar
    outputs/figures/*.png   rapordaki grafikler
    outputs/summary.json    arayüzün ve raporun kullandığı özet değerler
"""

import sys

if sys.version_info < (3, 9):
    sys.exit("Bu proje Python 3.9 veya üzerini gerektirir (şu anki sürüm: %s)." % sys.version.split()[0])

import argparse
import json
import logging
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.experiment import (
    BASELINE,
    SCENARIOS,
    ZONE_LABELS_TR,
    ZONES,
    QueryMatrixCache,
    by_query_type,
    flat_baseline,
    typo_robustness,
    grid_search,
    leave_one_out,
    load_queries,
    preprocessing_ablation,
    run_scenarios,
    SCORING_LABELS_TR,
    scaling_benchmark,
    scoring_comparison,
    sensitivity,
    significance_table,
)
from src.console import use_utf8
from src.search_engine import EcommerceSearchEngine
from src.zone_indexer import ZoneIndexer

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "data" / "products.json"
QUERIES = ROOT / "data" / "test_queries.json"
OUT = ROOT / "outputs"
RES = OUT / "results"
FIG = OUT / "figures"

COLORS = ["#1f3a5f", "#3d7ea6", "#5fa8a0", "#d9a441", "#c8553d", "#7a6c8f"]
ZONE_COLORS = {"title": "#1f3a5f", "brand": "#3d7ea6", "description": "#5fa8a0", "review": "#c8553d"}
TYPE_LABELS = {"navigasyonel": "Marka / model", "kategori": "Kategori", "ozellik": "Özellik"}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "-",
    "axes.axisbelow": True,
    "figure.dpi": 110,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
})


def json_safe(obj):
    """NaN ve sonsuz değerleri null yapar: tarayıcılar NaN içeren JSON'u okuyamaz."""
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        return float(obj) if np.isfinite(obj) else None
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj


def short(name: str) -> str:
    """'Başlık ağırlıklı (0.6/0.2/0.1/0.1)' -> 'Başlık ağırlıklı\n(0.6/0.2/0.1/0.1)'"""
    return name.replace(" (", "\n(")


# ---------------------------------------------------------------------- #
# Grafikler
# ---------------------------------------------------------------------- #
def plot_scenario_metrics(summary: pd.DataFrame):
    metrics = ["P@3", "MAP", "NDCG@3", "NDCG@5"]
    x = np.arange(len(summary))
    w = 0.2
    fig, ax = plt.subplots(figsize=(11, 4.8))
    for i, m in enumerate(metrics):
        bars = ax.bar(x + (i - 1.5) * w, summary[m], w, label=m, color=COLORS[i])
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.01, f"{b.get_height():.2f}",
                    ha="center", va="bottom", fontsize=7)
    ax.set_xticks(x, [short(s) for s in summary["scenario"]], fontsize=8.5)
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("Ortalama skor (33 sorgu)")
    ax.set_title("Ağırlık senaryolarına göre arama hassasiyeti", loc="left", fontweight="bold")
    ax.legend(ncol=4, frameon=False, loc="upper right")
    fig.savefig(FIG / "01_senaryo_metrikleri.png")
    plt.close(fig)


def plot_ctr(summary: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(10, 4.2))
    base = summary.loc[summary.scenario == BASELINE, "CTR@3"].iloc[0]
    colors = [COLORS[0] if s == BASELINE else "#9aa9b8" for s in summary["scenario"]]
    bars = ax.bar([short(s) for s in summary["scenario"]], summary["CTR@3"], color=colors, width=0.55)
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.3, f"%{b.get_height():.1f}",
                ha="center", fontsize=9, fontweight="bold")
    ax.axhline(base, color=COLORS[0], lw=1, ls="--", alpha=0.6)
    ax.tick_params(axis="x", labelsize=8.5)
    ax.set_ylabel("Tahmini CTR@3 (%)")
    ax.set_ylim(0, summary["CTR@3"].max() * 1.2)
    ax.set_title("Pozisyon tabanlı tıklama modeline göre tahmini tıklama oranı", loc="left", fontweight="bold")
    fig.savefig(FIG / "02_tahmini_ctr.png")
    plt.close(fig)


def plot_query_type(pivot: pd.DataFrame, order):
    pivot = pivot.loc[order, ["navigasyonel", "kategori", "ozellik"]]
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    im = ax.imshow(pivot.values, cmap="Blues", vmin=0.4, vmax=1.0, aspect="auto")
    ax.set_xticks(range(pivot.shape[1]), [TYPE_LABELS[c] for c in pivot.columns])
    ax.set_yticks(range(pivot.shape[0]), pivot.index, fontsize=8.5)
    ax.grid(False)
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            v = pivot.values[i, j]
            ax.text(j, i, f"{v:.3f}", ha="center", va="center", fontsize=9,
                    color="white" if v > 0.8 else "#1b1b1b")
    fig.colorbar(im, ax=ax, fraction=0.04, label="NDCG@3")
    ax.set_title("Sorgu türüne göre NDCG@3", loc="left", fontweight="bold")
    fig.savefig(FIG / "03_sorgu_turu_ndcg.png")
    plt.close(fig)


def plot_sensitivity(sens: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharex=True)
    for zone in ZONES:
        d = sens[sens.zone == zone]
        axes[0].plot(d.weight, d["NDCG@3"], marker="o", ms=3, color=ZONE_COLORS[zone], label=ZONE_LABELS_TR[zone])
        axes[1].plot(d.weight, d["CTR@3"], marker="o", ms=3, color=ZONE_COLORS[zone], label=ZONE_LABELS_TR[zone])
    axes[0].set_ylabel("NDCG@3")
    axes[1].set_ylabel("Tahmini CTR@3 (%)")
    for ax in axes:
        ax.set_xlabel("İlgili bölgenin ağırlığı")
    axes[0].legend(frameon=False)
    fig.suptitle("Duyarlılık analizi: tek bir bölgenin ağırlığı değişirken (diğerleri oranını korur)",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "04_duyarlilik.png")
    plt.close(fig)


def plot_grid(grid: pd.DataFrame):
    pivot = grid.groupby(["title", "brand"])["NDCG@3"].max().unstack()
    fig, ax = plt.subplots(figsize=(6.8, 5.2))
    im = ax.imshow(pivot.values, origin="lower", cmap="viridis", aspect="auto")
    ax.set_xticks(range(len(pivot.columns)), [f"{c:.1f}" for c in pivot.columns])
    ax.set_yticks(range(len(pivot.index)), [f"{i:.1f}" for i in pivot.index])
    ax.set_xlabel("Marka ağırlığı")
    ax.set_ylabel("Başlık ağırlığı")
    ax.grid(False)
    best = grid.iloc[0]
    ax.scatter(list(pivot.columns).index(best.brand), list(pivot.index).index(best.title),
               marker="*", s=220, color="#ff6b4a", edgecolor="white", label="En iyi kombinasyon")
    ax.scatter(list(pivot.columns).index(0.3), list(pivot.index).index(0.4),
               marker="o", s=90, facecolor="none", edgecolor="#e8eef4", lw=2.2, label="Varsayılan (0.4/0.3/0.2/0.1)")
    leg = ax.legend(loc="upper right", fontsize=8, facecolor="#3b4a5a", labelcolor="white", framealpha=0.9)
    leg.get_frame().set_edgecolor("none")
    fig.colorbar(im, ax=ax, label="NDCG@3 (açıklama/yorum ağırlıkları üzerinden en iyi)")
    ax.set_title("Izgara arama (286 kombinasyon, 0.1 adım)", loc="left", fontweight="bold")
    fig.savefig(FIG / "05_izgara_arama.png")
    plt.close(fig)


def plot_per_query(per_query: pd.DataFrame, order):
    pivot = per_query.pivot_table(index="query", columns="scenario", values="NDCG@3")[order]
    qorder = per_query.drop_duplicates("query").set_index("query").loc[pivot.index]
    pivot = pivot.loc[qorder.sort_values(["type", "query_id"]).index]
    fig, ax = plt.subplots(figsize=(9, 10))
    im = ax.imshow(pivot.values, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(order)), [short(s) for s in order], fontsize=7.5)
    ax.set_yticks(range(len(pivot)), [f"{q}  ({TYPE_LABELS[qorder.loc[q, 'type']]})" for q in pivot.index], fontsize=8)
    ax.grid(False)
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            ax.text(j, i, f"{pivot.values[i, j]:.2f}", ha="center", va="center", fontsize=6.5)
    fig.colorbar(im, ax=ax, fraction=0.03, label="NDCG@3")
    ax.set_title("Sorgu bazında NDCG@3", loc="left", fontweight="bold")
    fig.savefig(FIG / "06_sorgu_bazinda_ndcg.png")
    plt.close(fig)


def plot_scaling(scal: pd.DataFrame):
    fig, ax1 = plt.subplots(figsize=(8, 4))
    ax1.plot(scal.n_products, scal.query_ms_mean, marker="o", color=COLORS[0], label="Sorgu süresi (ortalama)")
    ax1.plot(scal.n_products, scal.query_ms_p95, marker="o", ls="--", color=COLORS[1], label="Sorgu süresi (p95)")
    ax1.set_xlabel("Katalogdaki ürün sayısı")
    ax1.set_ylabel("Sorgu süresi (ms)")
    ax2 = ax1.twinx()
    ax2.plot(scal.n_products, scal.build_ms / 1000, marker="s", color=COLORS[4], label="Dizin kurma süresi")
    ax2.set_ylabel("Dizin kurma süresi (s)")
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, frameon=False, loc="upper left")
    ax1.set_title("Katalog büyüklüğüne göre gecikme", loc="left", fontweight="bold")
    fig.savefig(FIG / "07_olceklenme.png")
    plt.close(fig)


def plot_ablation(abl: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(10, 4))
    y = np.arange(len(abl))
    ax.barh(y - 0.2, abl["NDCG@3"], 0.4, label="Türkçe karakterli sorgular", color=COLORS[1])
    ax.barh(y + 0.2, abl["NDCG@3_ascii"], 0.4, label="ASCII yazılmış sorgular (ör. 'akilli saat')", color=COLORS[3])
    for i, (a, b) in enumerate(zip(abl["NDCG@3"], abl["NDCG@3_ascii"])):
        ax.text(a + 0.005, i - 0.2, f"{a:.3f}", va="center", fontsize=8)
        ax.text(b + 0.005, i + 0.2, f"{b:.3f}", va="center", fontsize=8)
    ax.set_yticks(y, abl["variant"], fontsize=8.5)
    ax.set_xlim(0.4, 1.05)
    ax.set_xlabel("NDCG@3")
    ax.invert_yaxis()
    ax.legend(frameon=False, loc="lower right", fontsize=8)
    ax.set_title("Ön işleme ablasyonu (varsayılan ağırlıklar)", loc="left", fontweight="bold")
    fig.savefig(FIG / "08_on_isleme_ablasyonu.png")
    plt.close(fig)


def plot_scoring_modes(sc_sum: pd.DataFrame, best: pd.DataFrame):
    modes = list(SCORING_LABELS_TR)
    order = list(SCENARIOS.keys())
    pivot = sc_sum.pivot_table(index="scenario", columns="scoring", values="NDCG@3").loc[order, modes]
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.8), gridspec_kw={"width_ratios": [1.25, 1]})
    ax = axes[0]
    im = ax.imshow(pivot.values, cmap="Blues", vmin=0.4, vmax=1.0, aspect="auto")
    ax.set_xticks(range(len(modes)), [SCORING_LABELS_TR[m].replace(" (", "\n(") for m in modes], fontsize=8.5)
    ax.set_yticks(range(len(order)), order, fontsize=8.5)
    ax.grid(False)
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            v = pivot.values[i, j]
            ax.text(j, i, f"{v:.3f}", ha="center", va="center", fontsize=9,
                    color="white" if v > 0.8 else "#1b1b1b")
    fig.colorbar(im, ax=ax, fraction=0.04, label="NDCG@3")
    ax.set_title("Senaryo × skor modu (NDCG@3)", loc="left", fontweight="bold")

    ax = axes[1]
    base = sc_sum[sc_sum.scenario == BASELINE].set_index("scoring").loc[modes]
    x = np.arange(len(modes))
    metrics = [("NDCG@3", COLORS[0]), ("MAP", COLORS[1]), ("P@3", COLORS[2])]
    for k, (m, c) in enumerate(metrics):
        bars = ax.bar(x + (k - 1) * 0.25, base[m], 0.25, label=m, color=c)
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.01, f"{b.get_height():.2f}",
                    ha="center", va="bottom", fontsize=7.5)
    for j, m in enumerate(modes):
        ax.text(j, 1.13, f"CTR@3 %{base.loc[m, 'CTR@3']:.1f}", ha="center", fontsize=8.5, color="#3b4a5a")
    ax.set_xticks(x, [SCORING_LABELS_TR[m].replace(" (", "\n(") for m in modes], fontsize=8.5)
    ax.set_ylim(0, 1.22)
    ax.legend(ncol=3, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), fontsize=8)
    ax.set_title("Varsayılan ağırlıklarda (0.4/0.3/0.2/0.1)", loc="left", fontweight="bold", pad=22)
    fig.tight_layout()
    fig.savefig(FIG / "09_skor_modlari.png")
    plt.close(fig)


def plot_flat_vs_zone(flat_sum: pd.DataFrame):
    modes = [("coverage", "Kapsama oranı"), ("tfidf", "TF-IDF kosinüs (lnc.ltc)"), ("bm25f", "BM25F (düz indekste BM25)")]
    labels = ["Düz indeks (tek alan)", "Bölgesel indeks (0.4/0.3/0.2/0.1)"]
    colors = ["#9aa9b8", COLORS[0]]
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    x = np.arange(len(modes))
    for k, (lab, c) in enumerate(zip(labels, colors)):
        rows = [flat_sum[(flat_sum.scoring == m) & (flat_sum["index"] == lab)].iloc[0] for m, _ in modes]
        vals = [r["NDCG@3"] for r in rows]
        err = [[v - r["NDCG@3_ci_low"] for v, r in zip(vals, rows)], [r["NDCG@3_ci_high"] - v for v, r in zip(vals, rows)]]
        bars = ax.bar(x + (k - 0.5) * 0.36, vals, 0.36, yerr=err, capsize=4, color=c, label=lab,
                      error_kw={"elinewidth": 1, "ecolor": "#3b4a5a"})
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, 0.52, f"{v:.3f}", ha="center", fontsize=9,
                    color="white" if c == COLORS[0] else "#1b2430", fontweight="bold")
    ax.set_xticks(x, [m[1] for m in modes])
    ax.set_ylim(0.5, 1.0)
    ax.set_ylabel("NDCG@3 (33 sorgu, %95 güven aralığı)")
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=8.5)
    ax.set_title("Bölgelere ayırmanın düz indekse göre kazancı", loc="left", fontweight="bold", pad=26)
    fig.savefig(FIG / "10_duz_indeks_karsilastirma.png")
    plt.close(fig)


def plot_typo(typo_sum: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    y = np.arange(len(typo_sum))
    colors = [COLORS[0], COLORS[4], COLORS[2]]
    bars = ax.barh(y, typo_sum["NDCG@3"], color=colors, height=0.55)
    for b, (_, r) in zip(bars, typo_sum.iterrows()):
        ax.text(b.get_width() + 0.005, b.get_y() + b.get_height() / 2,
                f"{r['NDCG@3']:.3f}   ·   CTR@3 %{r['CTR@3']:.1f}", va="center", fontsize=9)
    ax.set_yticks(y, typo_sum["durum"])
    ax.invert_yaxis()
    ax.set_xlim(0.6, 1.08)
    ax.set_xlabel("NDCG@3")
    ax.set_title("Yazım hatalı sorgular ve otomatik düzeltme (k-gram + düzenleme mesafesi)", loc="left", fontweight="bold")
    fig.savefig(FIG / "11_yazim_hatasi.png")
    plt.close(fig)


# ---------------------------------------------------------------------- #
def main(quick: bool = False):
    use_utf8()
    logging.basicConfig(level=logging.WARNING)
    for d in (RES, FIG):
        d.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    indexer = ZoneIndexer()
    indexer.load_and_index(CATALOG)
    engine = EcommerceSearchEngine(indexer)
    queries = load_queries(QUERIES)
    cache = QueryMatrixCache(engine, queries)
    print(f"{len(indexer.products)} ürün, {len(queries)} sorgu yüklendi.")

    # 1-2. Senaryolar + anlamlılık
    summary, per_query = run_scenarios(engine, queries, cache)
    sig = significance_table(per_query)
    types = by_query_type(per_query)
    order = list(SCENARIOS.keys())
    summary.to_csv(RES / "senaryo_ozet.csv", index=False, encoding="utf-8-sig")
    per_query.to_csv(RES / "senaryo_sorgu_bazinda.csv", index=False, encoding="utf-8-sig")
    sig.to_csv(RES / "anlamlilik_testleri.csv", index=False, encoding="utf-8-sig")
    types.to_csv(RES / "sorgu_turu_ndcg3.csv", encoding="utf-8-sig")

    # 3-5. Duyarlılık, ızgara, çapraz doğrulama
    sens = sensitivity(cache)
    grid = grid_search(cache)
    loo = leave_one_out(cache)
    sens.to_csv(RES / "duyarlilik.csv", index=False, encoding="utf-8-sig")
    grid.to_csv(RES / "izgara_arama.csv", index=False, encoding="utf-8-sig")
    loo.to_csv(RES / "capraz_dogrulama.csv", index=False, encoding="utf-8-sig")

    # 6-7. Ablasyon ve ölçeklenme
    abl = preprocessing_ablation(CATALOG, queries)
    abl.to_csv(RES / "on_isleme_ablasyonu.csv", index=False, encoding="utf-8-sig")
    factors = (1, 10, 50) if quick else (1, 5, 10, 25, 50, 100)
    scal = scaling_benchmark(CATALOG, queries, factors=factors)
    scal.to_csv(RES / "olceklenme.csv", index=False, encoding="utf-8-sig")

    # 8. Bölge içi skor modları
    sc_sum, sc_pq, sc_sig, sc_best = scoring_comparison(engine, queries)
    sc_sum.to_csv(RES / "skor_modlari.csv", index=False, encoding="utf-8-sig")
    sc_pq.to_csv(RES / "skor_modlari_sorgu_bazinda.csv", index=False, encoding="utf-8-sig")
    sc_sig.to_csv(RES / "skor_modlari_anlamlilik.csv", index=False, encoding="utf-8-sig")
    sc_best.to_csv(RES / "skor_modlari_en_iyi_agirlik.csv", index=False, encoding="utf-8-sig")

    # 9. Düz indeks karşılaştırması
    flat_sum, flat_sig, flat_pq = flat_baseline(CATALOG, queries)
    flat_sum.to_csv(RES / "duz_indeks_karsilastirma.csv", index=False, encoding="utf-8-sig")
    flat_sig.to_csv(RES / "duz_indeks_anlamlilik.csv", index=False, encoding="utf-8-sig")
    flat_pq.to_csv(RES / "duz_indeks_sorgu_bazinda.csv", index=False, encoding="utf-8-sig")

    # 10. Yazım hatası dayanıklılığı
    typo_sum, typo_pq = typo_robustness(engine, queries)
    typo_sum.to_csv(RES / "yazim_hatasi.csv", index=False, encoding="utf-8-sig")
    typo_pq.to_csv(RES / "yazim_hatasi_sorgu_bazinda.csv", index=False, encoding="utf-8-sig")

    # Grafikler
    plot_flat_vs_zone(flat_sum)
    plot_typo(typo_sum)
    plot_scoring_modes(sc_sum, sc_best)
    plot_scenario_metrics(summary)
    plot_ctr(summary)
    plot_query_type(types, order)
    plot_sensitivity(sens)
    plot_grid(grid)
    plot_per_query(per_query, order)
    plot_scaling(scal)
    plot_ablation(abl)

    best = grid.iloc[0]
    summary_json = {
        "n_products": len(indexer.products),
        "n_queries": len(queries),
        "query_types": pd.Series([q["type"] for q in queries]).value_counts().to_dict(),
        "index_stats": indexer.get_stats(),
        "scenarios": summary.to_dict(orient="records"),
        "by_query_type_ndcg3": types.round(4).to_dict(orient="index"),
        "significance": sig.to_dict(orient="records"),
        "grid_best": {**{z: float(best[z]) for z in ZONES},
                      **{m: float(best[m]) for m in ("NDCG@3", "MAP", "CTR@3", "P@3")}},
        "grid_size": int(len(grid)),
        "loocv": {
            "cv_mean_ndcg3": float(loo["cv_NDCG@3"].mean()),
            "default_mean_ndcg3": float(loo["default_NDCG@3"].mean()),
            "most_chosen_weights": loo["chosen_weights"].value_counts().head(3).to_dict(),
        },
        "ablation": abl.to_dict(orient="records"),
        "scaling": scal.to_dict(orient="records"),
        "scoring_modes": {
            "at_default_weights": sc_sum[sc_sum.scenario == BASELINE].drop(columns="scenario")
                                  .to_dict(orient="records"),
            "significance_vs_coverage": sc_sig.to_dict(orient="records"),
            "grid_best": sc_best.to_dict(orient="records"),
        },
        "flat_vs_zone": {
            "summary": flat_sum.to_dict(orient="records"),
            "significance": flat_sig.to_dict(orient="records"),
        },
        "typo": {
            "summary": typo_sum.to_dict(orient="records"),
            "recovered": int(typo_pq["recovered"].sum()),
        },
    }
    with open(OUT / "summary.json", "w", encoding="utf-8") as f:
        json.dump(json_safe(summary_json), f, ensure_ascii=False, indent=2, allow_nan=False)

    pd.set_option("display.width", 200)
    cols = ["scenario", "P@3", "MAP", "MRR", "NDCG@3", "NDCG@5", "CTR@3", "latency_ms_mean"]
    print("\n=== Ağırlık senaryoları (33 sorgu ortalaması) ===")
    print(summary[cols].round(4).to_string(index=False))
    print("\n=== Varsayılana göre anlamlılık (NDCG@3, permütasyon testi) ===")
    s = sig[sig.metric == "NDCG@3"][["scenario", "diff", "queries_changed", "t_p", "wilcoxon_p", "permutation_p"]]
    print(s.round(4).to_string(index=False))
    print("\n=== Sorgu türüne göre NDCG@3 ===")
    print(types.loc[order].round(3).to_string())
    print(f"\nIzgara aramada en iyi: başlık={best.title:.1f} marka={best.brand:.1f} "
          f"açıklama={best.description:.1f} yorum={best.review:.1f} -> NDCG@3={best['NDCG@3']:.4f}")
    print(f"Çapraz doğrulama NDCG@3: {loo['cv_NDCG@3'].mean():.4f} (varsayılan: {loo['default_NDCG@3'].mean():.4f})")
    print("\n=== Ön işleme ablasyonu ===")
    print(abl.round(4).to_string(index=False))
    print("\n=== Bölge içi skor modları (varsayılan ağırlıklar) ===")
    print(sc_sum[sc_sum.scenario == BASELINE][["scoring", "P@3", "MAP", "MRR", "NDCG@3", "CTR@3"]]
          .round(4).to_string(index=False))
    print(sc_sig[["scoring", "metric", "diff", "queries_changed", "t_p", "wilcoxon_p", "permutation_p"]]
          .round(4).to_string(index=False))
    print(sc_best.round(4).to_string(index=False))
    print("\n=== Düz indeks / bölgesel indeks ===")
    print(flat_sum[["scoring", "index", "P@3", "MAP", "NDCG@3", "NDCG@3_ci_low", "NDCG@3_ci_high", "CTR@3"]]
          .round(4).to_string(index=False))
    print(flat_sig.round(4).to_string(index=False))
    print("\n=== Yazım hatası dayanıklılığı ===")
    print(typo_sum.round(4).to_string(index=False))
    print("\n=== Ölçeklenme ===")
    print(scal.round(3).to_string(index=False))
    print(f"\nTüm çıktılar '{OUT}' altına yazıldı ({time.perf_counter() - t0:.1f} s).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bölge ağırlığı deneylerini çalıştırır.")
    parser.add_argument("--quick", action="store_true", help="ölçeklenme deneyini küçük tut")
    main(parser.parse_args().quick)
