"""
Web arayüzü (Streamlit).

    streamlit run app.py

Sekmeler:
    Arama          : bölge ağırlıkları ve parametrik filtrelerle canlı ürün araması
    Deney sonuçları: ağırlık senaryolarının karşılaştırması, anlamlılık testleri, grafikler
    Dizin          : bölgesel ters dizin, gönderim listeleri, katalog ve QREL'ler
    Yöntem         : skor formülü ve ölçütlerin kısa açıklaması
"""

import html
import inspect
import json
import re
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from src.evaluator import SearchEvaluator
from src.experiment import BASELINE, SCENARIOS, SCORING_LABELS_TR, QueryMatrixCache, load_queries
from src.search_engine import (
    DEFAULT_SCORING,
    DEFAULT_WEIGHTS,
    SCORING_MODES,
    EcommerceSearchEngine,
    normalize_weights,
)
from src.zone_indexer import ZoneIndexer

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "data" / "products.json"
QUERIES = ROOT / "data" / "test_queries.json"
OUT = ROOT / "outputs"

ZONES = list(ZoneIndexer.ZONES)
ZONE_TR = {"title": "Başlık", "brand": "Marka", "description": "Açıklama", "review": "Yorum"}
ZONE_COLOR = {"title": "#1f3a5f", "brand": "#3d7ea6", "description": "#5fa8a0", "review": "#c8553d"}
TYPE_TR = {"navigasyonel": "Marka / model", "kategori": "Kategori", "ozellik": "Özellik"}
PRESETS = {
    "Varsayılan": (0.40, 0.30, 0.20, 0.10),
    "Başlık ağırlıklı": (0.60, 0.20, 0.10, 0.10),
    "Marka ağırlıklı": (0.20, 0.60, 0.10, 0.10),
    "Eşit": (0.25, 0.25, 0.25, 0.25),
    "Açıklama + yorum": (0.10, 0.10, 0.40, 0.40),
}
SORT_OPTIONS = ["Alaka (bölge skoru)", "Fiyat: artan", "Fiyat: azalan", "Müşteri puanı"]
EXAMPLE_QUERIES = ["apple iphone 15 pro", "gürültü engelleyici kulaklık", "telefon kılıfı",
                   "su geçirmez mont", "kahve makinesi", "akilli saat"]

st.set_page_config(page_title="Bölgesel Ürün Arama", page_icon="🔎", layout="wide")

st.markdown(
    """
    <style>
    .block-container {padding-top: 3.2rem; max-width: 1240px;}
    .app-head {display:flex; align-items:baseline; gap:12px; margin-bottom:2px;}
    .app-head h1 {font-size:1.55rem; margin:0; padding:0;}
    .app-sub {color:#5b6675; font-size:0.9rem; margin-bottom:0.6rem;}
    .card {border:1px solid #e3e7ec; border-radius:10px; padding:14px 18px; margin-bottom:10px;
           background:#fff; display:flex; gap:18px;}
    .card:hover {border-color:#b9c4d0;}
    .card .main {flex:1; min-width:0;}
    .card .side {width:210px; text-align:right; flex-shrink:0;}
    .card .title {font-weight:600; font-size:1.02rem; color:#1b2430; line-height:1.35;}
    .card .meta {color:#5b6675; font-size:0.82rem; margin:3px 0 6px 0;}
    .card .desc {font-size:0.88rem; color:#2e3a48; margin-bottom:4px;}
    .card .review {font-size:0.82rem; color:#5b6675; font-style:italic;}
    .card .price {font-size:1.2rem; font-weight:700; color:#1b2430;}
    .card .score {font-size:0.8rem; color:#5b6675; margin-top:6px;}
    .badge {display:inline-block; font-size:0.72rem; padding:1px 8px; border-radius:20px;
            background:#eef2f6; color:#3b4a5a; margin-left:6px; vertical-align:middle;}
    .rank {color:#8a96a3; font-size:0.85rem; margin-right:6px;}
    mark {background:#fff1b8; padding:0 2px; border-radius:3px;}
    .zbar {display:flex; height:6px; border-radius:3px; overflow:hidden; background:#eef2f6; margin-top:6px;}
    .zlegend {font-size:0.72rem; color:#5b6675; margin-top:4px;}
    .zlegend i {display:inline-block; width:8px; height:8px; border-radius:2px; margin:0 3px 0 8px;}
    </style>
    """,
    unsafe_allow_html=True,
)


def altair_chart(chart, stretch: bool) -> None:
    """Streamlit sürümleri arasında uyumlu grafik çizimi (eski: use_container_width, yeni: width)."""
    if "width" in inspect.signature(st.altair_chart).parameters:
        st.altair_chart(chart, width="stretch" if stretch else "content")
    else:
        st.altair_chart(chart, use_container_width=stretch)


# ---------------------------------------------------------------------- #
# Veri ve motor
# ---------------------------------------------------------------------- #
@st.cache_resource
def load_engine():
    indexer = ZoneIndexer()
    indexer.load_and_index(CATALOG)
    engine = EcommerceSearchEngine(indexer)
    queries = load_queries(QUERIES)
    caches = {mode: QueryMatrixCache(engine, queries, scoring=mode) for mode in SCORING_MODES}
    return indexer, engine, queries, caches


@st.cache_data
def load_experiment_outputs():
    """experiments.py çıktıları yoksa None döner."""
    summary_path = OUT / "summary.json"
    if not summary_path.exists():
        return None
    with open(summary_path, encoding="utf-8") as f:
        summary = json.load(f)
    tables = {}
    for name in ("senaryo_ozet", "senaryo_sorgu_bazinda", "anlamlilik_testleri", "duyarlilik",
                 "izgara_arama", "capraz_dogrulama", "on_isleme_ablasyonu", "olceklenme",
                 "skor_modlari", "skor_modlari_anlamlilik", "skor_modlari_en_iyi_agirlik"):
        p = OUT / "results" / f"{name}.csv"
        if p.exists():
            tables[name] = pd.read_csv(p)
    return summary, tables


indexer, engine, test_queries, eval_caches = load_engine()
stats = indexer.get_stats()
price_min, price_max = indexer.parametric.price_bounds
price_cap = int(-(-price_max // 1000) * 1000)

# ---------------------------------------------------------------------- #
# Oturum durumu
# ---------------------------------------------------------------------- #
for key, val in zip(("w_title", "w_brand", "w_description", "w_review"), PRESETS["Varsayılan"]):
    st.session_state.setdefault(key, val)
st.session_state.setdefault("query", "apple iphone 15 pro")


def apply_preset(name):
    for z, v in zip(ZONES, PRESETS[name]):
        st.session_state[f"w_{z}"] = v


def reset_filters():
    st.session_state["f_category"] = "Tümü"
    st.session_state["f_price"] = (0, price_cap)
    st.session_state["f_rating"] = 0.0


def set_query(q):
    st.session_state["query"] = q


# ---------------------------------------------------------------------- #
# Kenar çubuğu
# ---------------------------------------------------------------------- #
with st.sidebar:
    st.subheader("Bölge ağırlıkları")
    preset = st.selectbox("Hazır ayar", ["—"] + list(PRESETS), index=0,
                          help="Seçilen ayar kaydırıcılara uygulanır.")
    if preset != "—":
        st.button(f"'{preset}' ayarını uygula", on_click=apply_preset, args=(preset,), width="stretch")

    raw = {}
    for z in ZONES:
        raw[z] = st.slider(ZONE_TR[z], 0.0, 1.0, step=0.05, key=f"w_{z}")

    total = sum(raw.values())
    if total == 0:
        st.error("En az bir bölgenin ağırlığı sıfırdan büyük olmalı.")
        weights = dict(DEFAULT_WEIGHTS)
    else:
        weights = normalize_weights(raw)
        if abs(total - 1) > 1e-9:
            st.caption(f"Toplam {total:.2f}; skor hesabında ağırlıklar toplamı 1 olacak şekilde ölçeklenir.")
    bar = "".join(
        f'<div style="width:{weights[z]*100:.1f}%;background:{ZONE_COLOR[z]}"></div>' for z in ZONES
    )
    st.markdown(
        f'<div class="zbar" style="height:8px">{bar}</div><div class="zlegend">'
        + "".join(f'<i style="background:{ZONE_COLOR[z]}"></i>{ZONE_TR[z]} {weights[z]:.2f}' for z in ZONES)
        + "</div>",
        unsafe_allow_html=True,
    )

    st.divider()
    st.subheader("Skor modeli")
    scoring = st.radio(
        "Bölge içi eşleşme derecesi (sᵢ)",
        list(SCORING_MODES),
        format_func=lambda m: SCORING_LABELS_TR[m],
        index=list(SCORING_MODES).index(DEFAULT_SCORING),
        help="Kapsama oranı: sorgu terimlerinin bölgede geçen oranı. Boolean: terimlerin tamamı aynı "
             "bölgede geçmeli. TF-IDF: sorgu ile bölge arasındaki kosinüs benzerliği (lnc.ltc).",
    )

    st.divider()
    st.subheader("Filtreler")
    category = st.selectbox("Kategori", ["Tümü"] + indexer.categories, key="f_category")
    price_range = st.slider("Fiyat aralığı (TL)", 0, price_cap, (0, price_cap), step=250, key="f_price")
    min_rating = st.slider("En düşük müşteri puanı", 0.0, 5.0, 0.0, step=0.1, key="f_rating")
    all_terms = st.toggle("Tüm sorgu terimleri geçsin (AND)", value=False)
    st.button("Filtreleri sıfırla", on_click=reset_filters, width="stretch")

    st.divider()
    st.caption(
        f"{stats['total_products']} ürün · {stats['total_vocab_size']} terim · "
        f"dizin {stats['build_time_ms']:.1f} ms'de kuruldu"
    )
    st.caption("Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği · Proje 1.2  \n"
               "Efe Baran Sürmen · 21YÖBİ1041")

# ---------------------------------------------------------------------- #
# Başlık
# ---------------------------------------------------------------------- #
st.markdown(
    '<div class="app-head"><h1>Bölgesel Ürün Arama</h1></div>'
    '<div class="app-sub">Başlık, marka, açıklama ve yorum bölgeleri üzerinde ağırlıklı skorlama; '
    "kategori, fiyat ve puana göre parametrik filtreleme.</div>",
    unsafe_allow_html=True,
)

tab_search, tab_exp, tab_index, tab_method = st.tabs(["Arama", "Deney sonuçları", "Dizin", "Yöntem"])


# ---------------------------------------------------------------------- #
# Yardımcılar
# ---------------------------------------------------------------------- #
def highlight(text: str, query_terms: set) -> str:
    """Kökü sorgu terimlerinden biriyle eşleşen kelimeleri <mark> ile işaretler."""
    safe = html.escape(text or "")
    if not query_terms:
        return safe

    def repl(m):
        word = m.group(0)
        stems = indexer.preprocessor.preprocess(html.unescape(word))
        return f"<mark>{word}</mark>" if any(s in query_terms for s in stems) else word

    return re.sub(r"[0-9A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîû]+", repl, safe)


def stars(r: float) -> str:
    return f"★ {r:.1f}"


def render_card(rank: int, r, terms: set) -> str:
    seg = "".join(
        f'<div title="{ZONE_TR[z]}: {v:.3f}" style="width:{v*100:.1f}%;background:{ZONE_COLOR[z]}"></div>'
        for z, v in r.zone_scores.items()
    )
    parts = " · ".join(f"{ZONE_TR[z]} {v:.2f}" for z, v in r.zone_scores.items() if v > 0) or "—"
    return f"""
    <div class="card">
      <div class="main">
        <div class="title"><span class="rank">{rank}.</span>{highlight(r.title, terms)}
             <span class="badge">{html.escape(r.category)}</span></div>
        <div class="meta">{highlight(r.brand, terms)} · {stars(r.rating)} · {r.product_id}</div>
        <div class="desc">{highlight(r.description, terms)}</div>
        <div class="review">“{highlight(r.review, terms)}”</div>
      </div>
      <div class="side">
        <div class="price">{r.price:,.0f} TL</div>
        <div class="score">Skor <b>{r.score:.3f}</b></div>
        <div class="zbar">{seg}</div>
        <div class="zlegend" style="margin-top:3px">{parts}</div>
      </div>
    </div>"""


# ---------------------------------------------------------------------- #
# 1) ARAMA
# ---------------------------------------------------------------------- #
with tab_search:
    c1, c2 = st.columns([4, 1.3], vertical_alignment="bottom")
    query = c1.text_input("Ne aramıştınız?", key="query", placeholder="ör. kablosuz kulaklık, su geçirmez mont")
    sort_by = c2.selectbox("Sıralama", SORT_OPTIONS)

    ex_cols = st.columns(len(EXAMPLE_QUERIES))
    for col, q in zip(ex_cols, EXAMPLE_QUERIES):
        col.button(q, on_click=set_query, args=(q,), width="stretch", key=f"ex_{q}")

    t0 = time.perf_counter()
    results = engine.search(
        query,
        weights=weights,
        category=category,
        min_price=price_range[0],
        max_price=price_range[1],
        min_rating=min_rating or None,
        top_k=None,
        require_all_terms=all_terms,
        scoring=scoring,
    )
    elapsed = (time.perf_counter() - t0) * 1000

    if sort_by == "Fiyat: artan":
        results.sort(key=lambda r: r.price)
    elif sort_by == "Fiyat: azalan":
        results.sort(key=lambda r: -r.price)
    elif sort_by == "Müşteri puanı":
        results.sort(key=lambda r: (-r.rating, -r.score))

    terms = engine.parse_query(query)
    st.caption(
        f"**{len(results)}** ürün bulundu · {elapsed:.2f} ms · dizindeki sorgu terimleri: "
        + (" ".join(f"`{t}`" for t in terms) if terms else "—")
    )

    if not results:
        st.info("Bu sorgu ve filtrelerle eşleşen ürün bulunamadı. Filtreleri genişletmeyi deneyin.")
    else:
        page_size = 10
        if st.session_state.get("shown_for") != (query, category, price_range, min_rating, sort_by):
            st.session_state["shown_for"] = (query, category, price_range, min_rating, sort_by)
            st.session_state["shown"] = page_size
        shown = st.session_state["shown"]
        term_set = set(terms)
        st.markdown("".join(render_card(i, r, term_set) for i, r in enumerate(results[:shown], 1)),
                    unsafe_allow_html=True)
        if len(results) > shown:
            if st.button(f"Daha fazla göster ({len(results) - shown} ürün daha)"):
                st.session_state["shown"] = shown + page_size
                st.rerun()

        with st.expander("Sonuçları tablo olarak gör"):
            st.dataframe(
                pd.DataFrame([
                    {"ID": r.product_id, "Ürün": r.title, "Marka": r.brand, "Fiyat": r.price,
                     "Puan": r.rating, "Skor": r.score, **{ZONE_TR[z]: r.zone_scores[z] for z in ZONES}}
                    for r in results
                ]),
                width="stretch", hide_index=True,
            )

    # Sorgu test kümesindeyse etiketlere göre anlık başarım
    match = next((q for q in test_queries if q["query"] == query.strip().lower()), None)
    if match and not (category != "Tümü" or min_rating or all_terms):
        ranked = engine.ranked_ids(query, weights, scoring)
        m = SearchEvaluator.evaluate_query(ranked, match["relevant_docs"])
        st.caption(
            f"Bu sorgu test kümesinde ({match['query_id']}). Seçili ağırlık ve skor moduyla: "
            f"P@3 {m['P@3']:.2f} · AP {m['MAP']:.2f} · NDCG@3 {m['NDCG@3']:.2f} · "
            f"tahmini CTR@3 %{m['CTR@3']:.1f}"
        )


# ---------------------------------------------------------------------- #
# 2) DENEY SONUÇLARI
# ---------------------------------------------------------------------- #
with tab_exp:
    st.markdown("#### Seçili ağırlıkların test kümesindeki başarımı")
    st.caption(f"{len(test_queries)} sorgu ve elle verilmiş alakalılık etiketleri (QREL) üzerinde, "
               "kenar çubuğundaki ağırlıklar ve skor moduyla anlık hesaplanır. Fark, varsayılan ağırlık "
               "ve kapsama oranı moduna göredir.")
    current = eval_caches[scoring].evaluate(weights)
    base = eval_caches[DEFAULT_SCORING].evaluate(DEFAULT_WEIGHTS)
    cols = st.columns(5)
    for col, m in zip(cols, ["P@3", "MAP", "MRR", "NDCG@3", "CTR@3"]):
        cur, b = current[m].mean(), base[m].mean()
        fmt = (lambda v: f"%{v:.2f}") if m == "CTR@3" else (lambda v: f"{v:.3f}")
        col.metric(m, fmt(cur), delta=None if abs(cur - b) < 1e-9 else f"{cur - b:+.3f} varsayılana göre")

    outputs = load_experiment_outputs()
    if outputs is None:
        st.warning("Kaydedilmiş deney sonuçları bulunamadı. Terminalde `python experiments.py` çalıştırın.")
    else:
        summary, tables = outputs
        sc = tables["senaryo_ozet"]

        st.markdown("#### Ağırlık senaryolarının karşılaştırması")
        show = sc[["scenario", "P@3", "R-Prec", "MAP", "MRR", "NDCG@3", "NDCG@5", "CTR@3", "latency_ms_mean"]].copy()
        show.columns = ["Senaryo (başlık/marka/açıklama/yorum)", "P@3", "R-Prec", "MAP", "MRR",
                        "NDCG@3", "NDCG@5", "Tahmini CTR@3 (%)", "Ort. süre (ms)"]
        st.dataframe(show.style.format(precision=4).highlight_max(
            subset=["MAP", "NDCG@3", "NDCG@5", "Tahmini CTR@3 (%)"], color="#dcefe4"),
            width="stretch", hide_index=True)

        long = sc.melt(id_vars="scenario", value_vars=["P@3", "MAP", "NDCG@3"], var_name="Ölçüt", value_name="Değer")
        chart = (
            alt.Chart(long).mark_bar()
            .encode(
                x=alt.X("Ölçüt:N", title=None, axis=alt.Axis(labels=False, ticks=False)),
                y=alt.Y("Değer:Q", scale=alt.Scale(domain=[0, 1])),
                color=alt.Color("Ölçüt:N", scale=alt.Scale(range=["#1f3a5f", "#3d7ea6", "#5fa8a0"])),
                column=alt.Column("scenario:N", title=None, sort=list(SCENARIOS), header=alt.Header(labelAngle=0, labelFontSize=10,
                                  labelExpr="split(datum.value, ' (')")),
                tooltip=["scenario", "Ölçüt", alt.Tooltip("Değer:Q", format=".4f")],
            )
            .properties(width=120, height=220)
        )
        ctr = (
            alt.Chart(sc).mark_bar(color="#3d7ea6")
            .encode(
                y=alt.Y("scenario:N", sort=list(SCENARIOS), title=None, axis=alt.Axis(labelLimit=320)),
                x=alt.X("CTR@3:Q", title="Tahmini CTR@3 (%)"),
                tooltip=["scenario", alt.Tooltip("CTR@3:Q", format=".2f")],
            )
            .properties(height=220)
        )
        altair_chart(chart, stretch=False)
        altair_chart(ctr, stretch=True)

        st.markdown("#### Sorgu türüne göre NDCG@3")
        pq = tables["senaryo_sorgu_bazinda"]
        piv = pq.pivot_table(index="scenario", columns="type", values="NDCG@3").loc[list(SCENARIOS)]
        piv = piv.rename(columns=TYPE_TR)[[TYPE_TR[t] for t in ("navigasyonel", "kategori", "ozellik")]]
        st.dataframe(piv.style.format("{:.3f}").background_gradient(cmap="Blues", vmin=0.4, vmax=1.0),
                     width="stretch")

        st.markdown("#### İstatistiksel anlamlılık (varsayılan ağırlıklara göre)")
        sig = tables["anlamlilik_testleri"]
        sig = sig[sig.metric == "NDCG@3"][["scenario", "diff", "queries_changed", "t_p", "wilcoxon_p", "permutation_p"]]
        sig.columns = ["Senaryo", "NDCG@3 farkı", "Değişen sorgu", "t-testi p", "Wilcoxon p", "Permütasyon p"]
        st.dataframe(sig.style.format(precision=4, na_rep="—"), width="stretch", hide_index=True)
        st.caption("p < 0.05 ise fark anlamlı kabul edilir. Değişen sorgu sayısı az olduğunda testlerin gücü düşüktür.")

        g = summary["grid_best"]
        loo = summary["loocv"]
        a, b = st.columns(2)
        a.markdown(
            f"**Izgara arama** ({summary['grid_size']} kombinasyon): en yüksek NDCG@3 "
            f"`{g['title']:.1f} / {g['brand']:.1f} / {g['description']:.1f} / {g['review']:.1f}` "
            f"ağırlıklarında **{g['NDCG@3']:.4f}**."
        )
        b.markdown(
            f"**Birini dışarıda bırak çapraz doğrulama:** ızgarada seçilen ağırlıklar görülmemiş sorguda "
            f"ortalama **{loo['cv_mean_ndcg3']:.4f}** NDCG@3 veriyor; varsayılan ağırlıklar "
            f"**{loo['default_mean_ndcg3']:.4f}**."
        )

        if "skor_modlari" in tables:
            st.markdown("#### Bölge içi skor modları")
            sm = tables["skor_modlari"]
            piv = sm.pivot_table(index="scenario", columns="scoring", values="NDCG@3").loc[list(SCENARIOS),
                                                                                         list(SCORING_MODES)]
            piv = piv.rename(columns=SCORING_LABELS_TR)
            st.dataframe(piv.style.format("{:.3f}").background_gradient(cmap="Blues", vmin=0.4, vmax=1.0),
                         width="stretch")
            ss = tables["skor_modlari_anlamlilik"]
            ss = ss[ss.metric == "NDCG@3"][["scoring", "coverage_mean", "mode_mean", "diff",
                                           "queries_changed", "t_p", "wilcoxon_p", "permutation_p"]].copy()
            ss["scoring"] = ss["scoring"].map(SCORING_LABELS_TR)
            ss.columns = ["Skor modu", "Kapsama NDCG@3", "Mod NDCG@3", "Fark", "Değişen sorgu",
                          "t-testi p", "Wilcoxon p", "Permütasyon p"]
            st.dataframe(ss.style.format(precision=4, na_rep="—"), width="stretch", hide_index=True)
            st.caption("NDCG@3, varsayılan ağırlıklarda (0.4/0.3/0.2/0.1). TF-IDF modu nadir terimlere daha "
                       "fazla ağırlık verir; Boolean mod, terimleri farklı bölgelere dağılmış ürünleri kaçırır.")

        with st.expander("Rapordaki grafikler"):
            for png in sorted((OUT / "figures").glob("*.png")):
                st.image(str(png), width="stretch")


# ---------------------------------------------------------------------- #
# 3) DİZİN
# ---------------------------------------------------------------------- #
with tab_index:
    cols = st.columns(4)
    for col, z in zip(cols, ZONES):
        col.metric(f"{ZONE_TR[z]} sözlüğü", f"{stats[f'{z}_vocab_size']} terim",
                   help=f"{stats[f'{z}_postings']} gönderim (terim-ürün çifti)")

    st.markdown("#### Terim sorgula")
    word = st.text_input("Bir kelime yazın; ön işlemeden sonraki kökü ve her bölgedeki gönderim listesi gösterilir.",
                         value="kulaklık")
    processed = indexer.preprocessor.preprocess(word)
    if processed:
        term = processed[0]
        st.caption(f"Dizindeki terim: `{term}`")
        rows = []
        for z in ZONES:
            ids = sorted(indexer.postings(z, term))
            rows.append({"Bölge": ZONE_TR[z], "Ağırlık": round(weights[z], 3), "df": len(ids),
                         "Gönderim listesi": ", ".join(ids) or "—"})
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    st.markdown("#### Sözlük")
    filt = st.text_input("Terim filtresi", placeholder="ör. kulak, iphon, su")
    vocab = [t for t in indexer.vocabulary() if filt.lower() in t] if filt else indexer.vocabulary()
    st.dataframe(
        pd.DataFrame([
            {"Terim": t, **{ZONE_TR[z]: ", ".join(sorted(indexer.postings(z, t))) for z in ZONES},
             "Toplam df": len(set().union(*(indexer.postings(z, t) for z in ZONES)))}
            for t in vocab
        ]),
        width="stretch", hide_index=True, height=320,
    )

    st.markdown("#### Ürün kataloğu")
    st.dataframe(pd.DataFrame(indexer.products.values()), width="stretch", hide_index=True, height=320)

    st.markdown("#### Test sorguları ve alakalılık etiketleri")
    st.dataframe(
        pd.DataFrame([
            {"ID": q["query_id"], "Sorgu": q["query"], "Tür": TYPE_TR.get(q["type"], q["type"]),
             "Alakalı ürünler (derece)": ", ".join(f"{p} ({g})" for p, g in q["relevant_docs"].items())}
            for q in test_queries
        ]),
        width="stretch", hide_index=True,
    )


# ---------------------------------------------------------------------- #
# 4) YÖNTEM
# ---------------------------------------------------------------------- #
with tab_method:
    st.markdown("#### Skor")
    st.markdown("Her ürün dört metin bölgesine ayrılır ve her bölge için ayrı bir ters dizin tutulur. "
                "Sorgu *q* için ürün *d*'nin skoru:")
    st.latex(r"\text{score}(d,q)=\sum_{i} g_i \cdot s_i(d,q), \qquad "
             r"s_i(d,q)=\frac{\lvert q \cap \text{zone}_i(d) \rvert}{\lvert q \rvert}, \qquad \sum_i g_i = 1")
    st.markdown(
        "Burada *i* başlık, marka, açıklama ve yorum bölgeleridir. Tek terimli sorgularda $s_i$ yalnızca 0 ya da 1 "
        "olur ve formül ders kitabındaki Boolean ağırlıklı bölge skoruna dönüşür."
    )
    st.markdown("Bölge içi eşleşme derecesi $s_i$ kenar çubuğundan seçilebilen üç şekilde hesaplanır:")
    st.latex(r"s_i^{\text{kapsama}}=\frac{\lvert q\cap \text{zone}_i(d)\rvert}{\lvert q\rvert}"
             r"\qquad s_i^{\text{Boolean}}=\mathbb{1}\left[q\subseteq \text{zone}_i(d)\right]"
             r"\qquad s_i^{\text{TF-IDF}}=\sum_{t\in q} \frac{(1+\log_{10}\text{tf}_{t,i})}{\lVert d_i\rVert}"
             r"\cdot\frac{\text{idf}_t}{\lVert q\rVert},\quad \text{idf}_t=\log_{10}\frac{N}{\text{df}_t}")
    st.markdown(
        "TF-IDF modu SMART **lnc.ltc** şemasıdır: bölge vektörü logaritmik tf ve kosinüs normalizasyonu, sorgu "
        "vektörü logaritmik tf · idf ve kosinüs normalizasyonu kullanır. Üç modda da $0 \\le s_i \\le 1$ ve skor "
        "ağırlıklara göre doğrusaldır."
    )
    st.markdown("#### Parametrik filtreler")
    st.markdown(
        "Kategori için sözlük, fiyat ve puan için sıralı dizi tutulur. Aralık sorguları ikili arama ile "
        "$O(\\log N)$ sürede bulunur ve sorgunun aday kümesiyle kesiştirilir. Filtreler skoru değiştirmez, "
        "yalnızca adayları daraltır."
    )
    st.markdown("#### Ön işleme")
    st.markdown(
        "Türkçe'ye uygun küçük harf → noktalama temizliği → durak kelimeler → hafif kök bulma "
        "(yalnızca çekim ekleri; *kablosuz* ile *kablolu* ayrı kalır) → aksan normalizasyonu "
        "(*akilli* ile *akıllı* aynı terime iner)."
    )
    st.markdown("#### Ölçütler")
    st.markdown(
        "- **P@3, R-Precision, Recall@5, MAP, MRR**: ikili alakalılık (derece > 0)\n"
        "- **NDCG@k**: kazanç $2^{rel}-1$, indirim $\\log_2(i+1)$\n"
        "- **Anlamlılık**: eşleştirilmiş t-testi, Wilcoxon işaretli sıra testi ve permütasyon testi\n"
        "- **Tahmini CTR@3**: pozisyon tabanlı tıklama modeli (aşağıdaki tablolar)"
    )
    st.latex(r"\text{CTR@}k=\frac{100}{k}\sum_{i=1}^{k} P(\text{inceleme}\mid i)\cdot P(\text{tıklama}\mid rel_i),"
             r"\qquad P(\text{tıklama}\mid g)=\max\left(0.02,\ \frac{2^{g}-1}{2^{3}}\right)")
    ex = pd.DataFrame({
        "Sıra": range(1, 11),
        "İnceleme olasılığı": SearchEvaluator.POSITION_EXAMINATION,
    })
    gr = pd.DataFrame({
        "Derece": [3, 2, 1, 0],
        "Tıklama olasılığı": [SearchEvaluator.click_probability(g) for g in (3, 2, 1, 0)],
    })
    a, b = st.columns(2)
    a.dataframe(ex, hide_index=True, width="stretch")
    b.dataframe(gr, hide_index=True, width="stretch")
    st.caption(f"Ön işleme yapılandırması: {indexer.preprocessor.describe()}")
