"""
Web arayüzü (Streamlit).

    streamlit run app.py

Sekmeler:
    Arama          : bölge ağırlıkları ve parametrik filtrelerle canlı ürün araması
    Deney sonuçları: ağırlık senaryolarının ve skor modlarının karşılaştırması, anlamlılık testleri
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
ZONE_COLOR = {"title": "#4f46e5", "brand": "#06b6d4", "description": "#10b981", "review": "#f59e0b"}
PALETTE = ["#4f46e5", "#06b6d4", "#10b981", "#f59e0b", "#f43f5e", "#8b5cf6"]
TYPE_TR = {"navigasyonel": "Marka / model", "kategori": "Kategori", "ozellik": "Özellik"}
MODE_SHORT = {"coverage": "Kapsama oranı", "boolean": "Boolean (AND)", "tfidf": "TF-IDF (lnc.ltc)"}
PRESETS = {
    "Varsayılan": (0.40, 0.30, 0.20, 0.10),
    "Başlık ağırlıklı": (0.60, 0.20, 0.10, 0.10),
    "Marka ağırlıklı": (0.20, 0.60, 0.10, 0.10),
    "Eşit": (0.25, 0.25, 0.25, 0.25),
    "Açıklama + yorum": (0.10, 0.10, 0.40, 0.40),
}
SORT_OPTIONS = ["Alaka (bölge skoru)", "Fiyat: artan", "Fiyat: azalan", "Müşteri puanı"]
EXAMPLE_QUERIES = ["apple iphone 15 pro", "kablosuz kulaklık", "telefon kılıfı",
                   "su geçirmez mont", "kahve makinesi", "akilli saat"]
# Kategori rozetleri için yumuşak arka plan / yazı rengi çiftleri
BADGE_COLORS = [("#eef2ff", "#4338ca"), ("#ecfeff", "#0e7490"), ("#ecfdf5", "#047857"),
                ("#fffbeb", "#b45309"), ("#fff1f2", "#be123c"), ("#f5f3ff", "#6d28d9"),
                ("#f0f9ff", "#0369a1"), ("#fdf4ff", "#a21caf"), ("#f7fee7", "#4d7c0f"),
                ("#fef2f2", "#b91c1c")]

st.set_page_config(page_title="Bölgesel Ürün Arama Motoru", page_icon="🔎", layout="wide")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&family=JetBrains+Mono:wght@500&display=swap');
    :root {
      --ink: #0f172a; --muted: #64748b; --line: #e2e8f0; --soft: #f8fafc;
      --brand: #4f46e5; --brand2: #7c3aed; --accent: #06b6d4;
      --head: "Plus Jakarta Sans", "Inter", system-ui, sans-serif;
      --body: "Inter", system-ui, -apple-system, "Segoe UI", sans-serif;
      --mono: "JetBrains Mono", ui-monospace, Menlo, monospace;
    }
    .stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button,
    .stApp td, .stApp th, .stApp [data-testid="stMarkdownContainer"] {font-family: var(--body);}
    .stApp h1, .stApp h2, .stApp h3, .stApp h4, .hero h1, .sec h4, .card .title, .card .price,
    .zcard b, .hero .stat b, [data-testid="stMetricValue"], .rank {font-family: var(--head) !important;}
    .stApp {background: radial-gradient(1200px 500px at 85% -10%, #eef2ff 0%, rgba(238,242,255,0) 60%), #fcfcfe;}
    .block-container {padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1280px;}
    header[data-testid="stHeader"] {background: transparent;}

    /* ---------- hero ---------- */
    .hero {position: relative; overflow: hidden; border-radius: 22px; padding: 30px 34px 26px;
           color: #fff; margin-bottom: 18px;
           background: linear-gradient(120deg, #4f46e5 0%, #7c3aed 52%, #06b6d4 100%);
           box-shadow: 0 18px 40px -18px rgba(79,70,229,.55); animation: fadeUp .5s ease both;}
    .hero::after {content: ""; position: absolute; right: -80px; top: -80px; width: 280px; height: 280px;
                  border-radius: 50%; background: rgba(255,255,255,.10);}
    .hero::before {content: ""; position: absolute; right: 120px; bottom: -110px; width: 220px; height: 220px;
                   border-radius: 50%; background: rgba(255,255,255,.07);}
    .hero .eyebrow {font-size: .78rem; letter-spacing: .08em; text-transform: uppercase; opacity: .85;
                    font-weight: 600;}
    .hero h1 {color: #fff; font-size: 2.05rem; line-height: 1.15; margin: 6px 0 6px; padding: 0;
              font-weight: 800; letter-spacing: -.01em;}
    .hero p {margin: 0; max-width: 760px; opacity: .92; font-size: .98rem; line-height: 1.5;}
    .hero .stats {display: flex; flex-wrap: wrap; gap: 10px; margin-top: 18px; position: relative; z-index: 1;}
    .hero .stat {background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.25);
                 backdrop-filter: blur(4px); border-radius: 12px; padding: 8px 14px; min-width: 110px;}
    .hero .stat b {display: block; font-size: 1.25rem; line-height: 1.2;}
    .hero .stat span {font-size: .74rem; opacity: .85;}

    /* ---------- sekmeler ---------- */
    .stTabs [role="tablist"] {gap: 8px; border-bottom: none !important; padding-bottom: 4px; flex-wrap: wrap;}
    .stTabs [role="tab"] {border-radius: 999px !important; padding: 8px 18px !important; background: #f1f5f9;
                          border: 1px solid var(--line) !important; transition: all .2s ease; height: auto;}
    .stTabs [role="tab"]:hover {background: #e0e7ff; transform: translateY(-1px);}
    .stTabs [role="tab"][aria-selected="true"] {background: linear-gradient(120deg, #4f46e5, #7c3aed);
                                                 color: #fff !important; border-color: transparent !important;
                                                 box-shadow: 0 8px 18px -8px rgba(79,70,229,.7);}
    .stTabs [role="tab"][aria-selected="true"] p {color: #fff !important;}
    .stTabs [role="tab"] p {font-weight: 600; font-size: .92rem;}
    .stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display: none;}
    .stTabs [role="tablist"]::after, .stTabs [role="tablist"]::before {display: none !important;}
    .stTabs [role="tabpanel"] {animation: fadeUp .35s ease both; padding-top: 10px;}

    /* ---------- girişler ve düğmeler ---------- */
    .stTextInput input {font-size: 1.02rem;}
    .stTextInput [data-baseweb="input"], .stSelectbox [data-baseweb="select"] > div {border-radius: 12px !important;}
    .stButton button {border-radius: 12px; font-weight: 600; transition: all .18s ease;}
    .stButton button:hover {transform: translateY(-1px); box-shadow: 0 6px 14px -8px rgba(15,23,42,.35);}
    [data-testid="stMetric"] {background: #fff; border: 1px solid var(--line); border-radius: 16px;
                              padding: 14px 18px; box-shadow: 0 4px 14px -10px rgba(15,23,42,.3);}
    [data-testid="stMetricValue"] {font-weight: 800; color: var(--ink);}
    [data-testid="stSidebar"] {background: linear-gradient(180deg, #f8fafc 0%, #eef2ff 100%);}
    [data-testid="stSidebar"] h3 {font-size: .8rem; text-transform: uppercase; letter-spacing: .08em;
                                  color: var(--muted); margin-bottom: 0;}
    [data-testid="stExpander"] details {border-radius: 14px; border: 1px solid var(--line); background: #fff;
                                        box-shadow: 0 4px 14px -12px rgba(15,23,42,.35);}
    [data-testid="stExpander"] summary:hover {color: var(--brand);}
    [data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {border-radius: 18px;}
    div[data-testid="stVerticalBlockBorderWrapper"][style*="border"], [data-testid="stContainer"] {
        background: #fff; box-shadow: 0 8px 24px -18px rgba(15,23,42,.35);}
    [data-testid="stDataFrame"] {border-radius: 14px; overflow: hidden; border: 1px solid var(--line);
                                 box-shadow: 0 4px 14px -12px rgba(15,23,42,.3);}
    [data-testid="stTable"] table {border-radius: 14px; overflow: hidden;}
    .stTextInput [data-baseweb="input"]:focus-within {box-shadow: 0 0 0 4px rgba(79,70,229,.15);
                                                      border-color: var(--brand) !important;}
    [data-testid="stMetric"] {transition: transform .2s ease, box-shadow .2s ease; position: relative; overflow: hidden;}
    [data-testid="stMetric"]::before {content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px;
                                      background: linear-gradient(180deg, #4f46e5, #06b6d4);}
    [data-testid="stMetric"]:hover {transform: translateY(-2px); box-shadow: 0 14px 26px -16px rgba(79,70,229,.45);}
    [data-testid="stMetricLabel"] p {font-weight: 600; color: var(--muted);}
    .stButton button[kind="primary"], .stButton button[data-testid="stBaseButton-primary"] {
        background: linear-gradient(120deg, #4f46e5, #7c3aed); border: none;}

    /* ---------- bölüm başlıkları ---------- */
    .sec {display: flex; align-items: center; gap: 10px; margin: 26px 0 10px;}
    .sec .dot {width: 10px; height: 26px; border-radius: 6px;
               background: linear-gradient(180deg, #4f46e5, #06b6d4);}
    .sec h4 {margin: 0; padding: 0; font-size: 1.15rem; color: var(--ink); font-weight: 700;}
    .sec small {color: var(--muted); font-size: .85rem; margin-left: 4px;}

    /* ---------- sonuç özeti ---------- */
    .summary {display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; padding: 10px 14px;
              background: #fff; border: 1px solid var(--line); border-radius: 14px; margin: 6px 0 14px;
              color: var(--muted); font-size: .88rem;}
    .summary b {color: var(--ink);}
    .chip {display: inline-block; padding: 2px 10px; border-radius: 999px; background: #eef2ff;
           color: #4338ca; font-size: .78rem; font-family: var(--mono);}
    .pill-ok {background: #ecfdf5; color: #047857; border-radius: 999px; padding: 2px 10px; font-size: .8rem;}

    /* ---------- ürün kartları ---------- */
    .card {display: grid; grid-template-columns: 44px minmax(0, 1fr) 230px; gap: 18px; align-items: start;
           background: #fff; border: 1px solid var(--line); border-radius: 18px; padding: 18px 20px;
           margin-bottom: 12px; transition: transform .2s ease, box-shadow .2s ease, border-color .2s ease;
           animation: fadeUp .4s ease both;}
    .card:hover {transform: translateY(-3px); border-color: #c7d2fe;
                 box-shadow: 0 16px 30px -18px rgba(79,70,229,.45);}
    .rank {width: 40px; height: 40px; border-radius: 12px; display: flex; align-items: center;
           justify-content: center; font-weight: 800; color: #fff; font-size: 1rem;
           background: linear-gradient(135deg, #4f46e5, #7c3aed);}
    .rank.r1 {background: linear-gradient(135deg, #f59e0b, #f97316);}
    .rank.rn {background: #e2e8f0; color: #475569;}
    .card .title {font-weight: 700; font-size: 1.06rem; color: var(--ink); line-height: 1.35;
                  overflow-wrap: anywhere;}
    .card .meta {display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; color: var(--muted);
                 font-size: .84rem; margin: 6px 0 8px;}
    .card .brand {font-weight: 600; color: #334155;}
    .card .stars {color: #f59e0b; letter-spacing: 1px;}
    .card .pid {font-family: var(--mono); font-size: .75rem; color: #94a3b8;}
    .card .desc {font-size: .92rem; color: #334155; line-height: 1.5; overflow-wrap: anywhere;}
    .card .review {font-size: .86rem; color: var(--muted); font-style: italic; margin-top: 6px;
                   padding-left: 10px; border-left: 3px solid #e0e7ff; overflow-wrap: anywhere;}
    .card .side {text-align: right;}
    .card .price {font-size: 1.35rem; font-weight: 800; color: var(--ink); white-space: nowrap;}
    .card .price small {font-size: .8rem; font-weight: 600; color: var(--muted); margin-left: 2px;}
    .scorepill {display: inline-block; margin-top: 8px; padding: 3px 12px; border-radius: 999px;
                background: #eef2ff; color: #4338ca; font-weight: 700; font-size: .82rem;}
    .badge {display: inline-block; font-size: .72rem; font-weight: 600; padding: 2px 10px;
            border-radius: 999px; white-space: nowrap;}
    mark {background: linear-gradient(180deg, transparent 45%, #fde68a 45%); color: inherit;
          padding: 0 1px; border-radius: 2px;}
    .zbar {display: flex; height: 8px; border-radius: 999px; overflow: hidden; background: #f1f5f9;
           margin-top: 10px;}
    .zbar div {transition: width .4s ease;}
    .zlegend {display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 4px 10px; margin-top: 6px;
              font-size: .74rem; color: var(--muted);}
    .zlegend span {white-space: nowrap;}
    .zlegend i {display: inline-block; width: 8px; height: 8px; border-radius: 3px; margin-right: 4px;}
    .wgrid {display: grid; grid-template-columns: 1fr 1fr; gap: 4px 10px; margin-top: 8px;
            font-size: .8rem; color: #334155;}
    .wgrid i {display: inline-block; width: 9px; height: 9px; border-radius: 3px; margin-right: 6px;}
    .wgrid b {float: right; font-weight: 700;}
    .empty {text-align: center; padding: 46px 20px; border: 2px dashed var(--line); border-radius: 18px;
            color: var(--muted); background: #fff;}
    .empty b {display: block; font-size: 1.1rem; color: var(--ink); margin-bottom: 4px;}
    .foot {margin-top: 34px; padding: 16px 4px 0; border-top: 1px solid var(--line); color: var(--muted);
           font-size: .82rem; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 6px;}
    .side-card {background: #fff; border: 1px solid var(--line); border-radius: 14px; padding: 12px 14px;
                font-size: .8rem; color: var(--muted); line-height: 1.5;}
    .side-card b {color: var(--ink);}
    .side-card {box-shadow: inset 0 4px 0 #6366f1, 0 6px 18px -14px rgba(15,23,42,.4); padding-top: 16px;}
    .team {display: flex; flex-direction: column; gap: 8px; margin: 10px 0;}
    .member {display: flex; align-items: center; gap: 10px;}
    .avatar {width: 32px; height: 32px; border-radius: 10px; display: flex; align-items: center;
             justify-content: center; color: #fff; font-weight: 700; font-size: .78rem; flex: none;
             font-family: var(--head);}
    .member b {display: block; font-size: .84rem; line-height: 1.2;}
    .member span {font-family: var(--mono); font-size: .7rem; color: var(--muted);}
    .zcards {display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px;}
    .zcard {background: #fff; border: 1px solid var(--line); border-radius: 16px; padding: 14px 18px;
            box-shadow: 0 4px 14px -10px rgba(15,23,42,.3); animation: fadeUp .4s ease both;}
    .zcard span {font-size: .85rem; color: var(--muted); font-weight: 600;}
    .zcard b {display: block; font-size: 1.9rem; font-weight: 800; color: var(--ink); line-height: 1.2;}
    .zcard em {font-style: normal; font-size: .78rem; color: var(--muted);}
    @media (max-width: 900px) {.zcards {grid-template-columns: repeat(2, minmax(0, 1fr));}}
    .formula {background: #fff; border: 1px solid var(--line); border-radius: 16px; padding: 8px 18px;}

    @keyframes fadeUp {from {opacity: 0; transform: translateY(8px);} to {opacity: 1; transform: none;}}
    @media (max-width: 900px) {
      .card {grid-template-columns: 36px minmax(0, 1fr);}
      .card .side {grid-column: 2; text-align: left;}
      .zlegend {justify-content: flex-start;}
      .hero h1 {font-size: 1.6rem;}
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def altair_chart(chart, stretch: bool = True) -> None:
    """Streamlit sürümleri arasında uyumlu grafik çizimi (eski: use_container_width, yeni: width)."""
    if "width" in inspect.signature(st.altair_chart).parameters:
        st.altair_chart(chart, width="stretch" if stretch else "content")
    else:
        st.altair_chart(chart, use_container_width=stretch)


def section(title: str, note: str = "") -> None:
    st.markdown(f'<div class="sec"><div class="dot"></div><h4>{title}</h4>'
                f'{f"<small>{note}</small>" if note else ""}</div>', unsafe_allow_html=True)


def styled(chart):
    """Bütün grafiklerde ortak, sade görünüm."""
    return (chart.configure_view(strokeWidth=0)
            .configure_axis(labelColor="#475569", titleColor="#334155", gridColor="#eef2f7",
                            domainColor="#cbd5e1", labelFontSize=11, titleFontSize=12)
            .configure_legend(labelColor="#334155", titleColor="#334155", orient="top")
            .configure_title(fontSize=14, color="#0f172a", anchor="start", font="Plus Jakarta Sans")
            .configure(font="Inter"))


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
CATEGORY_BADGE = {c: BADGE_COLORS[i % len(BADGE_COLORS)] for i, c in enumerate(indexer.categories)}

# ---------------------------------------------------------------------- #
# Oturum durumu
# ---------------------------------------------------------------------- #
for key, val in zip(("w_title", "w_brand", "w_description", "w_review"), PRESETS["Varsayılan"]):
    st.session_state.setdefault(key, val)
st.session_state.setdefault("query", "apple iphone 15 pro")
st.session_state.setdefault("f_category", "Tümü")
st.session_state.setdefault("f_price", (0, price_cap))
st.session_state.setdefault("f_rating", 0.0)


def apply_preset(name):
    for z, v in zip(ZONES, PRESETS[name]):
        st.session_state[f"w_{z}"] = v


def reset_filters():
    st.session_state["f_category"] = "Tümü"
    st.session_state["f_price"] = (0, price_cap)
    st.session_state["f_rating"] = 0.0


def pick_example():
    value = st.session_state.get("ex_pick")
    if value:
        st.session_state["query"] = value
    st.session_state["ex_pick"] = None


# ---------------------------------------------------------------------- #
# Kenar çubuğu
# ---------------------------------------------------------------------- #
with st.sidebar:
    st.subheader("Bölge ağırlıkları")
    preset = st.selectbox("Hazır ayar", ["—"] + list(PRESETS), index=0,
                          help="Seçilen ayar kaydırıcılara uygulanır.")
    if preset != "—":
        st.button(f"“{preset}” ayarını uygula", on_click=apply_preset, args=(preset,), width="stretch",
                  type="primary")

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
    bar = "".join(f'<div style="width:{weights[z]*100:.1f}%;background:{ZONE_COLOR[z]}"></div>' for z in ZONES)
    st.markdown(
        f'<div class="zbar">{bar}</div><div class="wgrid">'
        + "".join(f'<span><i style="background:{ZONE_COLOR[z]}"></i>{ZONE_TR[z]}<b>{weights[z]:.2f}</b></span>'
                  for z in ZONES)
        + "</div>",
        unsafe_allow_html=True,
    )

    st.divider()
    st.subheader("Skor modeli")
    scoring = st.radio(
        "Bölge içi eşleşme derecesi (sᵢ)",
        list(SCORING_MODES),
        format_func=lambda m: MODE_SHORT[m],
        index=list(SCORING_MODES).index(DEFAULT_SCORING),
        help="Kapsama oranı (varsayılan): sorgu terimlerinin bölgede geçen oranı. Boolean: terimlerin "
             "tamamı aynı bölgede geçmeli. TF-IDF: sorgu ile bölge arasındaki kosinüs benzerliği (lnc.ltc).",
    )

    st.divider()
    st.subheader("Filtreler")
    category = st.selectbox("Kategori", ["Tümü"] + indexer.categories, key="f_category")
    price_range = st.slider("Fiyat aralığı (TL)", 0, price_cap, step=250, key="f_price")
    min_rating = st.slider("En düşük müşteri puanı", 0.0, 5.0, step=0.1, key="f_rating")
    all_terms = st.toggle("Tüm sorgu terimleri geçsin (AND)", value=False)
    st.button("Filtreleri sıfırla", on_click=reset_filters, width="stretch")

    st.divider()
    st.markdown(
        f'<div class="side-card"><b>Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği</b><br>'
        f'Proje 1.2 · Çok Alanlı E-Ticaret Ürün Arama Motoru<br><br>'
        f'<div class="team">'
        f'<div class="member"><div class="avatar" style="background:linear-gradient(135deg,#4f46e5,#7c3aed)">EB</div>'
        f'<div><b>Efe Baran Sürmen</b><span>21YÖBİ1041</span></div></div>'
        f'<div class="member"><div class="avatar" style="background:linear-gradient(135deg,#06b6d4,#10b981)">ND</div>'
        f'<div><b>Nisa Nur Demirci</b><span>22YÖBİ1020</span></div></div></div>'
        f'{stats["total_products"]} ürün · {stats["total_vocab_size"]} terim · '
        f'dizin {stats["build_time_ms"]:.1f} ms</div>',
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------- #
# Başlık
# ---------------------------------------------------------------------- #
st.markdown(
    f"""
    <div class="hero">
      <div class="eyebrow">Proje 1.2 · Arama Motoru Geliştirme</div>
      <h1>Bölgesel Ürün Arama Motoru</h1>
      <p>Ürünler başlık, marka, açıklama ve müşteri yorumu bölgelerinde ayrı ayrı dizinlenir; sonuçlar
         ağırlıklı bölge skoruyla sıralanır ve kategori, fiyat ve puana göre filtrelenir.</p>
      <div class="stats">
        <div class="stat"><b>{stats['total_products']}</b><span>ürün</span></div>
        <div class="stat"><b>{len(indexer.categories)}</b><span>kategori</span></div>
        <div class="stat"><b>{stats['total_vocab_size']}</b><span>dizin terimi</span></div>
        <div class="stat"><b>4</b><span>metin bölgesi</span></div>
        <div class="stat"><b>{len(test_queries)}</b><span>etiketli test sorgusu</span></div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_search, tab_exp, tab_index, tab_method = st.tabs(
    [":material/search: Arama", ":material/insights: Deney sonuçları",
     ":material/account_tree: Dizin", ":material/menu_book: Yöntem"])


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
    full = int(round(r))
    return f'<span class="stars">{"★" * full}{"☆" * (5 - full)}</span> {r:.1f}'


def price_tl(p: float) -> str:
    return f"{p:,.0f}".replace(",", ".")


def render_card(rank: int, r, terms: set) -> str:
    bg, fg = CATEGORY_BADGE.get(r.category, BADGE_COLORS[0])
    seg = "".join(
        f'<div title="{ZONE_TR[z]}: {v:.3f}" style="width:{v*100:.1f}%;background:{ZONE_COLOR[z]}"></div>'
        for z, v in r.zone_scores.items()
    )
    parts = "".join(f'<span><i style="background:{ZONE_COLOR[z]}"></i>{ZONE_TR[z]} {v:.2f}</span>'
                    for z, v in r.zone_scores.items() if v > 0)
    rank_cls = "r1" if rank == 1 else ("" if rank <= 3 else "rn")
    delay = min(rank, 10) * 0.04
    review = f'<div class="review">“{highlight(r.review, terms)}”</div>' if r.review else ""
    return f"""
    <div class="card" style="animation-delay:{delay:.2f}s">
      <div class="rank {rank_cls}">{rank}</div>
      <div class="main">
        <div class="title">{highlight(r.title, terms)}</div>
        <div class="meta"><span class="brand">{highlight(r.brand, terms)}</span>
          <span class="badge" style="background:{bg};color:{fg}">{html.escape(r.category)}</span>
          {stars(r.rating)} <span class="pid">{r.product_id}</span></div>
        <div class="desc">{highlight(r.description, terms)}</div>
        {review}
      </div>
      <div class="side">
        <div class="price">{price_tl(r.price)}<small>TL</small></div>
        <div class="scorepill">Skor {r.score:.3f}</div>
        <div class="zbar">{seg}</div>
        <div class="zlegend">{parts or "<span>—</span>"}</div>
      </div>
    </div>"""


# ---------------------------------------------------------------------- #
# 1) ARAMA
# ---------------------------------------------------------------------- #
with tab_search:
    c1, c2 = st.columns([4, 1.3], vertical_alignment="bottom")
    query = c1.text_input("Ne aramıştınız?", key="query",
                          placeholder="ör. kablosuz kulaklık, su geçirmez mont, akilli saat")
    sort_by = c2.selectbox("Sıralama", SORT_OPTIONS)

    st.pills("Örnek sorgular", EXAMPLE_QUERIES, selection_mode="single", key="ex_pick",
             on_change=pick_example, label_visibility="collapsed")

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
    chips = " ".join(f'<span class="chip">{html.escape(t)}</span>' for t in terms) or "—"

    # Sorgu test kümesindeyse etiketlere göre anlık başarım
    match = next((q for q in test_queries if q["query"] == query.strip().lower()), None)
    eval_html = ""
    if match and not (category != "Tümü" or min_rating or all_terms):
        m = SearchEvaluator.evaluate_query(engine.ranked_ids(query, weights, scoring), match["relevant_docs"])
        eval_html = (f'<span class="pill-ok">Test sorgusu {match["query_id"]} · NDCG@3 {m["NDCG@3"]:.2f} · '
                     f'AP {m["MAP"]:.2f} · tahmini CTR@3 %{m["CTR@3"]:.1f}</span>')

    st.markdown(
        f'<div class="summary"><span><b>{len(results)}</b> ürün bulundu</span><span>·</span>'
        f'<span>{elapsed:.2f} ms</span><span>·</span><span>{MODE_SHORT[scoring]}</span><span>·</span>'
        f'<span>dizin terimleri: {chips}</span>{eval_html}</div>',
        unsafe_allow_html=True,
    )

    if not results:
        st.markdown('<div class="empty"><b>Eşleşen ürün bulunamadı</b>Bu sorgu ve filtrelerle eşleşen ürün yok. '
                    'Filtreleri genişletmeyi ya da farklı bir sorgu denemeyi deneyin.</div>',
                    unsafe_allow_html=True)
    else:
        page_size = 10
        state_key = (query, category, price_range, min_rating, sort_by, scoring)
        if st.session_state.get("shown_for") != state_key:
            st.session_state["shown_for"] = state_key
            st.session_state["shown"] = page_size
        shown = st.session_state["shown"]
        term_set = set(terms)
        st.markdown("".join(render_card(i, r, term_set) for i, r in enumerate(results[:shown], 1)),
                    unsafe_allow_html=True)
        if len(results) > shown:
            _, mid, _ = st.columns([1, 1.2, 1])
            if mid.button(f"Daha fazla göster ({len(results) - shown} ürün daha)", width="stretch"):
                st.session_state["shown"] = shown + page_size
                st.rerun()

        with st.expander("Sonuçları tablo olarak gör"):
            st.dataframe(
                pd.DataFrame([
                    {"ID": r.product_id, "Ürün": r.title, "Marka": r.brand, "Fiyat (TL)": r.price,
                     "Puan": r.rating, "Skor": r.score, **{ZONE_TR[z]: r.zone_scores[z] for z in ZONES}}
                    for r in results
                ]),
                width="stretch", hide_index=True,
                column_config={"Skor": st.column_config.ProgressColumn("Skor", min_value=0, max_value=1,
                                                                        format="%.3f")},
            )


# ---------------------------------------------------------------------- #
# 2) DENEY SONUÇLARI
# ---------------------------------------------------------------------- #
with tab_exp:
    section("Seçili ayarların test kümesindeki başarımı",
            f"{len(test_queries)} sorgu · fark: varsayılan ağırlık ve kapsama oranına göre")
    current = eval_caches[scoring].evaluate(weights)
    base = eval_caches[DEFAULT_SCORING].evaluate(DEFAULT_WEIGHTS)
    cols = st.columns(5)
    for col, m in zip(cols, ["P@3", "MAP", "MRR", "NDCG@3", "CTR@3"]):
        cur, b = current[m].mean(), base[m].mean()
        val = f"%{cur:.2f}" if m == "CTR@3" else f"{cur:.3f}"
        col.metric(m, val, delta=None if abs(cur - b) < 1e-9 else f"{cur - b:+.3f}")

    outputs = load_experiment_outputs()
    if outputs is None:
        st.warning("Kaydedilmiş deney sonuçları bulunamadı. Terminalde `python experiments.py` çalıştırın.")
    else:
        summary, tables = outputs
        sc = tables["senaryo_ozet"].copy()
        sc["Senaryo"] = sc["scenario"].str.split(" \\(").str[0]
        order = [s.split(" (")[0] for s in SCENARIOS]

        section("Ağırlık senaryolarının karşılaştırması", "başlık / marka / açıklama / yorum")
        long = sc.melt(id_vars=["Senaryo", "weights"], value_vars=["P@3", "MAP", "NDCG@3", "NDCG@5"],
                       var_name="Ölçüt", value_name="Değer")
        bars = (
            alt.Chart(long).mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
            .encode(
                x=alt.X("Senaryo:N", sort=order, title=None, axis=alt.Axis(labelAngle=0, labelLimit=140)),
                xOffset=alt.XOffset("Ölçüt:N", sort=["P@3", "MAP", "NDCG@3", "NDCG@5"]),
                y=alt.Y("Değer:Q", scale=alt.Scale(domain=[0, 1]), title="Ortalama skor"),
                color=alt.Color("Ölçüt:N", title=None, sort=["P@3", "MAP", "NDCG@3", "NDCG@5"],
                                scale=alt.Scale(domain=["P@3", "MAP", "NDCG@3", "NDCG@5"], range=PALETTE[:4])),
                tooltip=["Senaryo", "weights", "Ölçüt", alt.Tooltip("Değer:Q", format=".4f")],
            )
            .properties(height=320)
        )
        altair_chart(styled(bars))

        c1, c2 = st.columns([1.1, 1])
        with c1:
            ctr = (
                alt.Chart(sc).mark_bar(cornerRadiusEnd=6, height=22)
                .encode(
                    y=alt.Y("Senaryo:N", sort="-x", title=None, axis=alt.Axis(labelLimit=200)),
                    x=alt.X("CTR@3:Q", title="Tahmini CTR@3 (%)",
                            scale=alt.Scale(domain=[0, float(sc["CTR@3"].max()) * 1.15])),
                    color=alt.Color("CTR@3:Q", scale=alt.Scale(range=["#c7d2fe", "#4f46e5"]), legend=None),
                    tooltip=["Senaryo", "weights", alt.Tooltip("CTR@3:Q", format=".2f")],
                )
            )
            text = ctr.mark_text(align="left", dx=6, color="#334155", fontWeight="bold").encode(
                text=alt.Text("CTR@3:Q", format=".1f"), color=alt.value("#334155"))
            altair_chart(styled((ctr + text).properties(height=260,
                                                         title="Tahmini tıklama oranı (pozisyon modeli)")))
        with c2:
            pq = tables["senaryo_sorgu_bazinda"].copy()
            pq["Senaryo"] = pq["scenario"].str.split(" \\(").str[0]
            pq["Sorgu türü"] = pq["type"].map(TYPE_TR)
            heat_df = pq.groupby(["Senaryo", "Sorgu türü"], as_index=False)["NDCG@3"].mean()
            heat = alt.Chart(heat_df).encode(
                x=alt.X("Sorgu türü:N", title=None, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Senaryo:N", sort=order, title=None, axis=alt.Axis(labelLimit=200)),
            )
            rect = heat.mark_rect(cornerRadius=6).encode(
                color=alt.Color("NDCG@3:Q", scale=alt.Scale(scheme="purpleblue", domain=[0.4, 1]), legend=None),
                tooltip=["Senaryo", "Sorgu türü", alt.Tooltip("NDCG@3:Q", format=".3f")])
            txt = heat.mark_text(fontWeight="bold").encode(
                text=alt.Text("NDCG@3:Q", format=".2f"),
                color=alt.condition("datum['NDCG@3'] > 0.8", alt.value("white"), alt.value("#0f172a")))
            altair_chart(styled((rect + txt).properties(height=260, title="Sorgu türüne göre NDCG@3")))

        with st.expander("Senaryo tablosu"):
            show = sc[["Senaryo", "weights", "P@3", "R-Prec", "MAP", "MRR", "NDCG@3", "NDCG@5", "CTR@3"]].copy()
            show.columns = ["Senaryo", "Ağırlıklar", "P@3", "R-Prec", "MAP", "MRR", "NDCG@3", "NDCG@5",
                            "Tahmini CTR@3 (%)"]
            st.dataframe(show.style.format(precision=4).highlight_max(
                subset=["MAP", "NDCG@3", "NDCG@5", "Tahmini CTR@3 (%)"], color="#e0e7ff"),
                width="stretch", hide_index=True)

        if "skor_modlari" in tables:
            section("Bölge içi skor modları", "varsayılan ağırlıklarda (0.4 / 0.3 / 0.2 / 0.1)")
            sm = tables["skor_modlari"]
            smb = sm[sm.scenario == BASELINE].copy()
            smb["Mod"] = smb["scoring"].map(MODE_SHORT)
            sml = smb.melt(id_vars="Mod", value_vars=["P@3", "MAP", "MRR", "NDCG@3"],
                           var_name="Ölçüt", value_name="Değer")
            mode_order = [MODE_SHORT[m] for m in SCORING_MODES]
            c1, c2 = st.columns([1.2, 1])
            with c1:
                mbars = (
                    alt.Chart(sml).mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                    .encode(
                        x=alt.X("Ölçüt:N", title=None, axis=alt.Axis(labelAngle=0),
                                sort=["P@3", "MAP", "MRR", "NDCG@3"]),
                        xOffset=alt.XOffset("Mod:N", sort=mode_order),
                        y=alt.Y("Değer:Q", scale=alt.Scale(domain=[0, 1]), title=None),
                        color=alt.Color("Mod:N", sort=mode_order, title=None,
                                        scale=alt.Scale(domain=mode_order,
                                                        range=["#4f46e5", "#f43f5e", "#10b981"])),
                        tooltip=["Mod", "Ölçüt", alt.Tooltip("Değer:Q", format=".4f")],
                    )
                    .properties(height=280)
                )
                altair_chart(styled(mbars))
            with c2:
                ss = tables["skor_modlari_anlamlilik"]
                ss = ss[ss.metric == "NDCG@3"]
                for _, row in ss.iterrows():
                    ok = row.permutation_p < 0.05
                    st.metric(
                        f"{MODE_SHORT[row.scoring]} — NDCG@3",
                        f"{row.mode_mean:.3f}",
                        delta=f"{row['diff']:+.3f} · p = {row.permutation_p:.3f}"
                              f" ({'anlamlı' if ok else 'anlamlı değil'})",
                    )
                st.caption("Fark ve permütasyon testi p-değeri, kapsama oranı moduna (0.937) göredir.")

        if "duyarlilik" in tables:
            section("Duyarlılık analizi", "tek bir bölgenin ağırlığı 0 → 1 değişirken")
            sens = tables["duyarlilik"].copy()
            sens["Bölge"] = sens["zone"].map(ZONE_TR)
            line = (
                alt.Chart(sens).mark_line(point=alt.OverlayMarkDef(size=36), strokeWidth=3)
                .encode(
                    x=alt.X("weight:Q", title="İlgili bölgenin ağırlığı"),
                    y=alt.Y("NDCG@3:Q", title="NDCG@3", scale=alt.Scale(domain=[0, 1])),
                    color=alt.Color("Bölge:N", sort=[ZONE_TR[z] for z in ZONES], title=None,
                                    scale=alt.Scale(domain=[ZONE_TR[z] for z in ZONES],
                                                    range=[ZONE_COLOR[z] for z in ZONES])),
                    tooltip=["Bölge", alt.Tooltip("weight:Q", title="ağırlık"),
                             alt.Tooltip("NDCG@3:Q", format=".3f"), alt.Tooltip("CTR@3:Q", format=".2f")],
                )
                .properties(height=300)
            )
            altair_chart(styled(line))

        section("İstatistiksel anlamlılık", "senaryolar, varsayılan ağırlıklara göre (NDCG@3)")
        sig = tables["anlamlilik_testleri"]
        sig = sig[sig.metric == "NDCG@3"][["scenario", "diff", "queries_changed", "t_p", "wilcoxon_p",
                                           "permutation_p"]]
        sig.columns = ["Senaryo", "NDCG@3 farkı", "Değişen sorgu", "t-testi p", "Wilcoxon p", "Permütasyon p"]
        for col in ["NDCG@3 farkı", "t-testi p", "Wilcoxon p", "Permütasyon p"]:
            sig[col] = sig[col].map(lambda v: "—" if pd.isna(v) else f"{v:.4f}")
        st.dataframe(sig, width="stretch", hide_index=True)
        st.caption("p < 0.05 ise fark anlamlı kabul edilir. Değişen sorgu sayısı az olduğunda testlerin gücü düşüktür.")

        g = summary["grid_best"]
        loo = summary["loocv"]
        a, b = st.columns(2)
        with a.container(border=True):
            st.markdown(
                f"**Izgara arama** · {summary['grid_size']} kombinasyon  \n"
                f"En yüksek NDCG@3: **{g['NDCG@3']:.4f}**, ağırlıklar "
                f"`{g['title']:.1f} / {g['brand']:.1f} / {g['description']:.1f} / {g['review']:.1f}`")
        with b.container(border=True):
            st.markdown(
                f"**Birini dışarıda bırak çapraz doğrulama**  \n"
                f"Görülmemiş sorguda NDCG@3 **{loo['cv_mean_ndcg3']:.4f}**; varsayılan ağırlıklar "
                f"**{loo['default_mean_ndcg3']:.4f}**.")

        with st.expander("Rapordaki grafikler (PNG)"):
            for png in sorted((OUT / "figures").glob("*.png")):
                st.image(str(png), width="stretch")


# ---------------------------------------------------------------------- #
# 3) DİZİN
# ---------------------------------------------------------------------- #
with tab_index:
    section("Bölge sözlükleri", "terim ve gönderim (terim–ürün çifti) sayıları")
    st.markdown(
        '<div class="zcards">' + "".join(
            f'<div class="zcard" style="border-top:4px solid {ZONE_COLOR[z]}"><span>{ZONE_TR[z]}</span>'
            f'<b>{stats[f"{z}_vocab_size"]}</b><em>terim · {stats[f"{z}_postings"]} gönderim · '
            f'ağırlık {weights[z]:.2f}</em></div>' for z in ZONES) + "</div>",
        unsafe_allow_html=True)

    section("Terim sorgula", "ön işlemeden sonraki kök ve her bölgedeki gönderim listesi")
    word = st.text_input("Bir kelime yazın", value="kulaklık")
    processed = indexer.preprocessor.preprocess(word)
    if processed:
        term = processed[0]
        st.markdown(f'Dizindeki terim: <span class="chip">{html.escape(term)}</span> · '
                    f'idf = {indexer.idf(term):.3f}', unsafe_allow_html=True)
        rows = []
        for z in ZONES:
            ids = sorted(indexer.postings(z, term))
            rows.append({"Bölge": ZONE_TR[z], "Ağırlık": round(weights[z], 3), "df": len(ids),
                         "Gönderim listesi": ", ".join(ids) or "—"})
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.caption("Bu kelime ön işlemede atıldı (durak kelime ya da çok kısa).")

    section("Sözlük")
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

    section("Ürün kataloğu", f"{stats['total_products']} ürün")
    catalog = pd.DataFrame(indexer.products.values()).rename(columns={
        "product_id": "ID", "title": "Başlık", "brand": "Marka", "category": "Kategori", "price": "Fiyat",
        "rating": "Puan", "description": "Açıklama", "review": "Yorum"})
    st.dataframe(catalog, width="stretch", hide_index=True, height=320,
                 column_config={"Puan": st.column_config.NumberColumn("Puan", format="%.1f ★"),
                                "Fiyat": st.column_config.NumberColumn("Fiyat", format="%.0f TL")})

    section("Test sorguları ve alakalılık etiketleri", "0–3 dereceli QREL")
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
    c1, c2 = st.columns(2, gap="large")
    with c1:
        section("Ağırlıklı bölge skoru")
        st.markdown("Her ürün dört metin bölgesine ayrılır ve her bölge için ayrı bir ters dizin tutulur. "
                    "Sorgu *q* için ürün *d*'nin skoru:")
        st.latex(r"\text{score}(d,q)=\sum_{i} g_i \cdot s_i(d,q), \qquad \sum_i g_i = 1,\quad 0\le s_i\le 1")
        st.markdown("Bölge içi eşleşme derecesi $s_i$ kenar çubuğundan seçilebilen üç şekilde hesaplanır:")
        st.latex(r"s_i^{\text{kapsama}}=\frac{\lvert q\cap \text{zone}_i(d)\rvert}{\lvert q\rvert}"
                 r"\qquad s_i^{\text{Boolean}}=\mathbb{1}\left[q\subseteq \text{zone}_i(d)\right]")
        st.latex(r"s_i^{\text{TF-IDF}}=\sum_{t\in q} \frac{1+\log_{10}\text{tf}_{t,i}}{\lVert d_i\rVert}"
                 r"\cdot\frac{\text{idf}_t}{\lVert q\rVert},\qquad \text{idf}_t=\log_{10}\frac{N}{\text{df}_t}")
        st.markdown(
            "TF-IDF modu SMART **lnc.ltc** şemasıdır. Tek terimli sorgularda kapsama oranı ders kitabındaki "
            "Boolean ağırlıklı bölge skoruna dönüşür. Üç modda da skor ağırlıklara göre doğrusaldır."
        )
        section("Parametrik filtreler")
        st.markdown(
            "Kategori için sözlük, fiyat ve puan için sıralı dizi tutulur. Aralık sorguları ikili arama ile "
            "$O(\\log N)$ sürede bulunur ve sorgunun aday kümesiyle kesiştirilir. Filtreler skoru değiştirmez, "
            "yalnızca adayları daraltır."
        )
    with c2:
        section("Ön işleme")
        st.markdown(
            "Türkçe'ye uygun küçük harf → noktalama temizliği → durak kelimeler → hafif kök bulma "
            "(yalnızca çekim ekleri; *kablosuz* ile *kablolu* ayrı kalır) → aksan normalizasyonu "
            "(*akilli* ile *akıllı* aynı terime iner)."
        )
        st.caption(f"Yapılandırma: {indexer.preprocessor.describe()}")
        section("Ölçütler")
        st.markdown(
            "- **P@3, R-Precision, Recall@5, MAP, MRR**: ikili alakalılık (derece > 0)\n"
            "- **NDCG@k**: kazanç $2^{rel}-1$, indirim $\\log_2(i+1)$\n"
            "- **Anlamlılık**: eşleştirilmiş t-testi, Wilcoxon işaretli sıra testi ve permütasyon testi\n"
            "- **Tahmini CTR@3**: pozisyon tabanlı tıklama modeli"
        )
        st.latex(r"\text{CTR@}k=\frac{100}{k}\sum_{i=1}^{k} P(\text{inceleme}\mid i)\cdot P(\text{tıklama}\mid rel_i)")
        ex = pd.DataFrame({"Sıra": [str(i) for i in range(1, 11)],
                           "P(inceleme)": SearchEvaluator.POSITION_EXAMINATION})
        exam = (alt.Chart(ex).mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                .encode(x=alt.X("Sıra:N", sort=None, axis=alt.Axis(labelAngle=0)),
                        y=alt.Y("P(inceleme):Q", title="P(inceleme)"),
                        color=alt.Color("P(inceleme):Q", scale=alt.Scale(range=["#c7d2fe", "#4f46e5"]),
                                        legend=None),
                        tooltip=["Sıra", "P(inceleme)"])
                .properties(height=200, title="Sıraya göre inceleme olasılığı"))
        altair_chart(styled(exam))
        gr = pd.DataFrame({"Alakalılık derecesi": [3, 2, 1, 0],
                           "P(tıklama)": [SearchEvaluator.click_probability(g) for g in (3, 2, 1, 0)]})
        st.dataframe(gr, hide_index=True, width="stretch")

st.markdown(
    '<div class="foot"><span>Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği · Proje 1.2 — '
    'Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru</span>'
    '<span>Efe Baran Sürmen · 21YÖBİ1041 &nbsp;|&nbsp; Nisa Nur Demirci · 22YÖBİ1020</span></div>',
    unsafe_allow_html=True,
)
