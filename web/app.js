// Bölgesel Ürün Arama: ön yüz
// Sayfalar: #/ (arama), #/deneyler, #/dizin, #/hakkinda
import { createEngine } from "./engine.js";
import { hbar, lines, heatmap, dumbbell, mountChart, fmt, ZONE_COLORS } from "./charts.js";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nf0 = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 0 });
const price = (n) => `${nf0.format(n)} TL`;
const num = (n, d = 3) => (n === null || n === undefined || Number.isNaN(n) ? "—" : Number(n).toFixed(d));
const pval = (p) => (p === null || p === undefined ? "—" : p < 0.001 ? "< 0.001" : Number(p).toFixed(3));
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

const ZONES = ["title", "brand", "description", "review"];
const ZONE_TR = { title: "Başlık", brand: "Marka", description: "Açıklama", review: "Yorum" };
const REL_TR = { 3: "Aranan ürün", 2: "Yakın alternatif", 1: "Kısmen ilgili", 0: "Alakasız" };
const SORT_TR = { relevance: "En alakalı", price_asc: "Fiyat: düşükten yükseğe", price_desc: "Fiyat: yüksekten düşüğe", rating: "Müşteri puanı" };
const RATINGS = [[0, "Tümü"], [4, "4.0+"], [4.5, "4.5+"], [4.8, "4.8+"]];

const ICONS = {
  "Telefon": '<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M11 18.5h2"/>',
  "Tablet": '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M11 17.5h2"/>',
  "Bilgisayar": '<rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 19h20"/>',
  "Ses Sistemleri": '<path d="M4 15v-3a8 8 0 0 1 16 0v3"/><rect x="3" y="14" width="4" height="6" rx="1.5"/><rect x="17" y="14" width="4" height="6" rx="1.5"/>',
  "Ayakkabı": '<path d="M3 15c0-3 .8-6 2.5-7l3 3c2 1.2 5 1.2 7.5 2.2 2.5.9 5 2 5 3.8v1H3z"/><path d="M3 18.5h18"/>',
  "Giyim": '<path d="M8 3 3 6l2 4 3-1v12h8V9l3 1 2-4-5-3c-.8 1.8-2.2 3-4 3S8.8 4.8 8 3z"/>',
  "Ev Aletleri": '<rect x="5" y="3" width="14" height="18" rx="2"/><circle cx="12" cy="13" r="4"/><path d="M8 6.5h3"/>',
  "Giyilebilir Teknoloji": '<rect x="7" y="6" width="10" height="12" rx="3"/><path d="M9 6l1-3.5h4L15 6M9 18l1 3.5h4L15 18M12 10v2.5l1.5 1"/>',
  "Bilgisayar Bileşenleri": '<rect x="6" y="6" width="12" height="12" rx="1.5"/><rect x="9.5" y="9.5" width="5" height="5"/><path d="M9 2.5V6M15 2.5V6M9 18v3.5M15 18v3.5M2.5 9H6M2.5 15H6M18 9h3.5M18 15h3.5"/>',
  "Aksesuar": '<path d="M9 2.5v5M15 2.5v5M7 7.5h10v4a5 5 0 0 1-10 0z"/><path d="M12 16.5v5"/>',
};
const icon = (cat) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[cat] || ICONS["Aksesuar"]}</svg>`;

let engine = null;
let meta = null;

// ---------------------------------------------------------------- durum
const DEFAULT_STATE = {
  q: "apple iphone 15 pro", weights: [0.4, 0.3, 0.2, 0.1], scoring: "coverage", category: "",
  pmin: "", pmax: "", rmin: 0, all: false, sort: "relevance", limit: 20,
};
const state = { ...DEFAULT_STATE, weights: [...DEFAULT_STATE.weights] };
const ui = { showRel: true, compare: false, cmpPreset: "Açıklama + yorum", cmpScoring: "coverage", suggestIdx: -1 };

function stateToQuery() {
  const p = new URLSearchParams();
  if (state.q) p.set("q", state.q);
  if (state.weights.join() !== DEFAULT_STATE.weights.join()) p.set("w", state.weights.join(","));
  if (state.scoring !== "coverage") p.set("m", state.scoring);
  if (state.category) p.set("c", state.category);
  if (state.pmin !== "") p.set("pmin", state.pmin);
  if (state.pmax !== "") p.set("pmax", state.pmax);
  if (state.rmin) p.set("r", state.rmin);
  if (state.all) p.set("all", "1");
  if (state.sort !== "relevance") p.set("s", state.sort);
  return p.toString();
}

function queryToState(qs) {
  const p = new URLSearchParams(qs);
  Object.assign(state, { ...DEFAULT_STATE, weights: [...DEFAULT_STATE.weights] });
  if (p.has("q")) state.q = p.get("q");
  if (p.has("w")) {
    const w = p.get("w").split(",").map(Number);
    if (w.length === 4 && w.every((x) => x >= 0 && x <= 1)) state.weights = w;
  }
  if (p.has("m")) state.scoring = p.get("m");
  if (p.has("c")) state.category = p.get("c");
  if (p.has("pmin")) state.pmin = p.get("pmin");
  if (p.has("pmax")) state.pmax = p.get("pmax");
  if (p.has("r")) state.rmin = Number(p.get("r")) || 0;
  state.all = p.get("all") === "1";
  if (p.has("s")) state.sort = p.get("s");
}

function syncUrl() {
  const qs = stateToQuery();
  const target = `#/${qs ? "?" + qs : ""}`;
  if (location.hash !== target) history.replaceState(null, "", target);
}

const searchParams = () => ({
  q: state.q, weights: state.weights, scoring: state.scoring, category: state.category || null,
  min_price: state.pmin === "" ? null : Number(state.pmin), max_price: state.pmax === "" ? null : Number(state.pmax),
  min_rating: state.rmin || null, all_terms: state.all, sort: state.sort, limit: state.limit,
});

const normalized = (w) => { const s = w.reduce((a, b) => a + b, 0) || 1; return w.map((x) => x / s); };

// ---------------------------------------------------------------- ortak parçalar
function markText(text, spans, zone = "") {
  if (!spans || !spans.length) return esc(text);
  const cls = zone ? ` class="m-${zone}"` : "";
  let out = "", last = 0;
  for (const [s, e] of spans) {
    out += esc(text.slice(last, s)) + `<mark${cls}>${esc(text.slice(s, e))}</mark>`;
    last = e;
  }
  return out + esc(text.slice(last));
}

// Bölge katkı çubuğu. Genişlikler önce 0 çizilir, growBars() ile hedefe uzar.
function zoneBar(values, max = 1, animate = true) {
  return `<div class="zbar" role="img" aria-label="${ZONES.map((z, i) => `${ZONE_TR[z]} ${num(values[i], 2)}`).join(", ")}">${ZONES.map(
    (z, i) => {
      const w = `${Math.max(0, (values[i] / max) * 100)}%`;
      return `<span class="z-${z}" ${animate ? `data-w="${w}"` : `style="width:${w}"`}></span>`;
    }).join("")}</div>`;
}

function growBars(root = document) {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    $$("[data-w]", root).forEach((el) => { el.style.width = el.dataset.w; el.removeAttribute("data-w"); });
  }));
}

function weightsLabel(w) { return w.map((x) => num(x, 2)).join(" / "); }

function setStatus(text, ok = true) {
  const el = $("#engine-status");
  el.textContent = text;
  el.dataset.state = ok ? "ok" : "error";
}

// ---------------------------------------------------------------- yönlendirme
let lastRoute = null;
function moveNavInk() {
  const nav = $(".nav"), cur = $('.nav a[aria-current="page"]');
  if (!nav || !cur) return;
  let ink = $(".nav-ink");
  if (!ink) { ink = document.createElement("span"); ink.className = "nav-ink"; ink.setAttribute("aria-hidden", "true"); nav.append(ink); }
  ink.style.transform = `translateX(${cur.offsetLeft + 14}px)`;
  ink.style.width = `${cur.offsetWidth - 28}px`;
}

function route() {
  const [path, qs] = (location.hash.slice(1) || "/").split("?");
  const name = { "/": "ara", "": "ara", "/deneyler": "deneyler", "/dizin": "dizin", "/hakkinda": "hakkinda" }[path] || "ara";
  $$(".nav a").forEach((a) => { if (a.dataset.route !== name) a.removeAttribute("aria-current"); else a.setAttribute("aria-current", "page"); });
  moveNavInk();
  closeDrawer();
  const changed = lastRoute !== null && lastRoute !== name;
  lastRoute = name;
  if (name === "ara") {
    queryToState(qs || "");
    renderSearchPage();
  } else {
    ({ deneyler: renderExperiments, dizin: renderIndex, hakkinda: renderAbout })[name]();
  }
  if (changed) {
    window.scrollTo(0, 0);
    if (motionOK() && Element.prototype.animate) {
      $("#main").animate([{ opacity: 0, transform: "translateY(10px)" }, { opacity: 1, transform: "none" }],
        { duration: 380, easing: "cubic-bezier(0.16, 1, 0.3, 1)" });
    }
  }
  document.title = { ara: "Ara", deneyler: "Deneyler", dizin: "Dizin", hakkinda: "Hakkında" }[name] + " - Bölgesel Ürün Arama";
}

// ================================================================ ARAMA
function renderSearchPage() {
  const cats = Object.keys(meta.categories);
  const narrow = window.matchMedia("(max-width: 980px)").matches;
  const phone = window.matchMedia("(max-width: 700px)").matches;
  $("#main").innerHTML = `
    <section class="band" aria-label="Arama ve sıralama ayarları">
      <div class="wrap band-inner">
        <form class="searchbox" role="search" id="search-form" autocomplete="off">
          <label for="q" class="sr-only">Ürün ara</label>
          <svg class="search-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
          <input id="q" name="q" type="search" placeholder="Ürün, marka ya da özellik arayın…" value="${esc(state.q)}"
            role="combobox" aria-expanded="false" aria-controls="suggest" aria-autocomplete="list" />
          <kbd aria-hidden="true" title="Arama kutusuna geçmek için / tuşuna basın">/</kbd>
          <ul id="suggest" class="suggest" role="listbox" aria-label="Öneriler" hidden></ul>
        </form>
        <div class="examples"><span>Deneyin:</span>${meta.examples.map((e) => `<button class="chip" type="button" data-example="${esc(e)}">${esc(e)}</button>`).join("")}</div>
        <details class="tuning" id="tuning" ${phone ? "" : "open"}>
          <summary><span>Bölge ağırlıkları ve eşleşme</span><span class="now" id="tuning-now"></span></summary>
          <div class="tuning-body">
            <div>
              <h2>Bölge ağırlıkları <span class="hint">Aranan kelime ürünün hangi bölümünde geçerse skora ne kadar katkı versin?</span></h2>
              <div class="sliders" id="mixer">
                ${ZONES.map((z, i) => `
                  <div class="slider" data-zone="${z}">
                    <div class="slider-top"><label for="w-${z}"><i class="swatch z-${z}"></i>${ZONE_TR[z]}</label><output id="o-${z}" for="w-${z}"></output></div>
                    <input id="w-${z}" type="range" min="0" max="1" step="0.05" value="${state.weights[i]}" />
                  </div>`).join("")}
              </div>
            </div>
            <div class="side-controls">
              <div class="row">
                <div class="segmented" id="scoring" role="group" aria-label="Bölge içi eşleşme yöntemi">${meta.scoring_modes.map((m) => `<button type="button" data-m="${m.key}" aria-pressed="${state.scoring === m.key}">${esc(m.label)}</button>`).join("")}</div>
              </div>
              <p class="hint-line" id="scoring-hint"></p>
              <div class="row">
                <select class="field" id="preset" aria-label="Hazır ağırlık ayarı">
                  <option value="">Hazır ağırlık ayarları</option>
                  ${Object.keys(meta.presets).map((p) => `<option>${esc(p)}</option>`).join("")}
                </select>
                <button class="link-btn" type="button" id="reset-weights">Varsayılana dön</button>
              </div>
            </div>
          </div>
        </details>
      </div>
      <div class="weight-strip" id="weight-strip" aria-hidden="true">${ZONES.map((z) => `<span class="z-${z}"></span>`).join("")}</div>
    </section>
    <div class="wrap search-layout">
      <details class="filters-wrap" id="filters-wrap" ${narrow ? "" : "open"}>
      <summary class="filters-summary btn"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M7 12h10M10 18h4"/></svg>Filtreler</summary>
      <aside class="filters" aria-label="Filtreler">
        <div class="filter-group">
          <h3>Kategori</h3>
          <ul class="cat-list" id="cat-list">
            <li><button type="button" data-cat="" aria-pressed="${!state.category}"><span>Tümü</span><span class="count" data-count=""></span></button></li>
            ${cats.map((c) => `<li><button type="button" data-cat="${esc(c)}" aria-pressed="${state.category === c}"><span>${esc(c)}</span><span class="count" data-count="${esc(c)}"></span></button></li>`).join("")}
          </ul>
        </div>
        <div class="filter-group">
          <h3>Fiyat (TL)</h3>
          <div class="price-row">
            <input class="field" id="pmin" inputmode="numeric" placeholder="${nf0.format(meta.price_bounds[0])}" value="${esc(state.pmin)}" aria-label="En düşük fiyat" />
            <span class="muted" aria-hidden="true">–</span>
            <input class="field" id="pmax" inputmode="numeric" placeholder="${nf0.format(meta.price_bounds[1])}" value="${esc(state.pmax)}" aria-label="En yüksek fiyat" />
          </div>
        </div>
        <div class="filter-group">
          <h3>Müşteri puanı</h3>
          <div class="segmented" id="rating" role="group" aria-label="En düşük müşteri puanı">${RATINGS.map(([v, l]) => `<button type="button" data-r="${v}" aria-pressed="${state.rmin === v}">${l}</button>`).join("")}</div>
        </div>
        <div class="filter-group">
          <label class="check"><input type="checkbox" id="all" ${state.all ? "checked" : ""} /> Aranan kelimelerin hepsi geçsin</label>
          <button class="link-btn" type="button" id="reset-all" style="justify-self:start">Bütün filtreleri temizle</button>
        </div>
      </aside>
      </details>
      <section aria-live="polite" aria-busy="false" id="results-area">
        <div class="results-head">
          <span class="count" id="count"></span>
          <span class="terms" id="timing"></span>
          <span class="spacer"></span>
          <label class="sort-label" for="sort">Sırala <select class="field" id="sort">${Object.entries(SORT_TR).map(([k, v]) => `<option value="${k}" ${state.sort === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>
          <button class="btn" type="button" id="toggle-compare" aria-pressed="${ui.compare}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4v16M15 4v16M4 9h5M15 15h5"/></svg>Ağırlıkları karşılaştır</button>
        </div>
        <div id="notices"></div>
        <div id="compare"></div>
        <ol class="results" id="results"></ol>
        <div class="more" id="more"></div>
        <div class="legend" id="legend"></div>
      </section>
    </div>`;
  bindSearch();
  if (!ui.stripShown && motionOK()) {
    ui.stripShown = true;
    $$("#weight-strip span").forEach((el) => { el.style.flexGrow = 0; });
    $("#weight-strip").classList.add("intro");
    requestAnimationFrame(() => requestAnimationFrame(() => updateMixer()));
  } else {
    updateMixer();
  }
  runSearch();
}

function updateMixer() {
  const n = normalized(state.weights);
  $$("#weight-strip span").forEach((el, i) => { el.style.flexGrow = n[i]; el.title = `${ZONE_TR[ZONES[i]]} %${Math.round(n[i] * 100)}`; });
  ZONES.forEach((z, i) => {
    $(`#o-${z}`).textContent = `%${Math.round(n[i] * 100)}`;
    const inp = $(`#w-${z}`);
    inp.value = state.weights[i];
    inp.style.setProperty("--fill", `${state.weights[i] * 100}%`);
    inp.setAttribute("aria-valuetext", `${ZONE_TR[z]}, yüzde ${Math.round(n[i] * 100)}`);
  });
  const mode = meta.scoring_modes.find((m) => m.key === state.scoring);
  $("#scoring-hint").textContent = mode ? mode.detail : "";
  $("#tuning-now").textContent = `${n.map((x) => Math.round(x * 100)).join(" / ")}, ${mode ? mode.label : ""}`;
}

function bindSearch() {
  const input = $("#q");
  const fire = debounce(() => { state.limit = 20; runSearch(); }, 160);
  const suggestFire = debounce(loadSuggestions, 90);
  input.addEventListener("input", () => { state.q = input.value; fire(); suggestFire(); });
  input.addEventListener("keydown", onSuggestKey);
  input.addEventListener("blur", () => setTimeout(hideSuggest, 120));
  $("#search-form").addEventListener("submit", (e) => { e.preventDefault(); hideSuggest(); state.q = input.value; runSearch(); });

  $$("[data-example]").forEach((b) => b.addEventListener("click", () => { setQuery(b.dataset.example); }));
  $("#cat-list").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-cat]");
    if (!b || b.disabled) return;
    state.category = b.dataset.cat;
    $$("#cat-list button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    state.limit = 20; runSearch();
  });
  const priceFire = debounce(() => {
    state.pmin = $("#pmin").value.replace(/\D/g, "");
    state.pmax = $("#pmax").value.replace(/\D/g, "");
    state.limit = 20; runSearch();
  }, 350);
  $("#pmin").addEventListener("input", priceFire);
  $("#pmax").addEventListener("input", priceFire);
  $("#rating").addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    state.rmin = Number(b.dataset.r);
    $$("#rating button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    runSearch();
  });
  $("#all").addEventListener("change", (e) => { state.all = e.target.checked; runSearch(); });
  const weightFire = debounce(runSearch, 120);
  ZONES.forEach((z, i) => $(`#w-${z}`).addEventListener("input", (e) => {
    state.weights[i] = Number(e.target.value);
    if (state.weights.every((x) => x === 0)) { state.weights[i] = 0.05; e.target.value = 0.05; }
    $("#preset").value = "";
    updateMixer(); weightFire();
  }));
  $("#preset").addEventListener("change", (e) => {
    if (!e.target.value) return;
    state.weights = [...meta.presets[e.target.value]];
    updateMixer(); runSearch();
  });
  $("#reset-weights").addEventListener("click", () => { state.weights = [...meta.default_weights]; $("#preset").value = ""; updateMixer(); runSearch(); });
  $("#scoring").addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    state.scoring = b.dataset.m;
    $$("#scoring button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    updateMixer(); runSearch();
  });
  $("#sort").addEventListener("change", (e) => { state.sort = e.target.value; runSearch(); });
  $("#toggle-compare").addEventListener("click", (e) => {
    ui.compare = !ui.compare; e.currentTarget.setAttribute("aria-pressed", ui.compare); renderCompare();
  });
  $("#reset-all").addEventListener("click", () => {
    const q = state.q;
    Object.assign(state, { ...DEFAULT_STATE, weights: [...DEFAULT_STATE.weights], q });
    renderSearchPage();
  });
  $("#results").addEventListener("click", (e) => {
    const row = e.target.closest("[data-pid]");
    if (row) openProduct(row.dataset.pid);
  });
  $("#results").addEventListener("keydown", (e) => {
    const row = e.target.closest("[data-pid]");
    if (row && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); openProduct(row.dataset.pid); }
  });
}

function setQuery(q) {
  state.q = q; state.limit = 20;
  const input = $("#q"); if (input) input.value = q;
  hideSuggest(); runSearch();
}

let searchSeq = 0;
async function runSearch() {
  const my = ++searchSeq;
  syncUrl();
  $("#results-area")?.setAttribute("aria-busy", "true");
  let data;
  try {
    data = await engine.call("search", searchParams());
  } catch (err) {
    $("#results").innerHTML = `<li class="empty"><div class="error-box">${esc(err.message)}</div></li>`;
    return;
  }
  if (my !== searchSeq) return;
  $("#results-area").setAttribute("aria-busy", "false");
  renderResults(data);
  if (ui.compare) renderCompare();
}

// ---------------------------------------------------------------- sonuç geçişleri
// Aynı sorguda ağırlık ya da yöntem değişince satırlar eski yerlerinden yeni yerlerine
// kayar (FLIP); sırası yükselen ürünlerde kısa süreli bir "▲ n" işareti görünür.
// Yeni bir sorguda ise satırlar sırayla belirir.
const motionOK = () => !matchMedia("(prefers-reduced-motion: reduce)").matches;
let lastRowsQuery = null;
function captureRows(query) {
  const rows = $$("#results .result");
  const sameQuery = query === lastRowsQuery;
  lastRowsQuery = query;
  return {
    sameQuery,
    tops: new Map(rows.map((el) => [el.dataset.pid, el.getBoundingClientRect().top])),
    ranks: new Map(rows.map((el, i) => [el.dataset.pid, i])),
  };
}
function playRows(flip) {
  if (!motionOK() || !Element.prototype.animate) return;
  const ease = "cubic-bezier(0.16, 1, 0.3, 1)";
  $$("#results .result").forEach((el, i) => {
    const pid = el.dataset.pid;
    if (flip.tops.has(pid)) {
      const dy = flip.tops.get(pid) - el.getBoundingClientRect().top;
      if (Math.abs(dy) > 1) el.animate([{ transform: `translateY(${dy}px)` }, { transform: "none" }], { duration: 520, easing: ease });
      const moved = flip.ranks.get(pid) - i;
      if (flip.sameQuery && moved > 0) {
        const tag = document.createElement("span");
        tag.className = "rank-move";
        tag.textContent = `▲ ${moved}`;
        tag.setAttribute("aria-hidden", "true");
        el.querySelector(".r-side").prepend(tag);
        tag.animate([{ opacity: 0, transform: "translateY(4px)" }, { opacity: 1, transform: "none", offset: 0.15 },
          { opacity: 1, offset: 0.8 }, { opacity: 0 }], { duration: 2200, easing: "ease-out", fill: "forwards" })
          .onfinish = () => tag.remove();
      }
    } else {
      el.animate([{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }],
        { duration: 340, delay: Math.min(i, 8) * 35, easing: ease, fill: "backwards" });
    }
  });
}

function renderResults(data) {
  // kategori sayıları
  const total = Object.values(data.facets).reduce((a, b) => a + b, 0);
  $$("#cat-list [data-count]").forEach((el) => {
    const c = el.dataset.count;
    const n = c === "" ? total : data.facets[c] || 0;
    el.textContent = n;
    const btn = el.closest("button");
    btn.disabled = c !== "" && n === 0 && state.category !== c;
  });

  $("#count").textContent = `${data.total} ürün`;
  $("#timing").innerHTML = data.terms.length
    ? `${data.terms.map((t) => `<code>${esc(t)}</code>`).join(" ")} terimleriyle, ${num(data.time_ms, 2)} ms`
    : "Sorgu boş, filtrelere uyan bütün ürünler puana göre listeleniyor";

  // uyarılar
  let notices = "";
  if (data.fields && data.fields.length) {
    notices += `<div class="field-chips"><span>Bölge kısıtı:</span>${data.fields.map((f, i) => `
      <span class="fchip fchip-${f.zone}"><i class="swatch z-${f.zone}"></i>${esc(f.label)} = <b>${esc(f.text)}</b>
        <button type="button" data-unfield="${i}" aria-label="${esc(f.label)} kısıtını kaldır, kelimeyi bütün bölgelerde ara">
          <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M3 3l6 6M9 3l-6 6"/></svg></button></span>`).join("")}
      <span class="hint">Bu kelimeler yalnızca seçilen bölgede aranır ve ürünlerde geçmek zorundadır.</span></div>`;
  }
  if (data.correction) {
    notices += `<div class="notice notice-correction">${data.total === 0 ? "Bu yazımla eşleşen ürün yok. " : ""}Bunu mu demek istediniz:
      <button class="link-btn" type="button" data-fix="${esc(data.correction.text)}">${esc(data.correction.text)}</button></div>`;
  }
  if (data.evaluation) {
    const ev = data.evaluation, m = ev.metrics;
    notices += `<div class="notice notice-eval">
      <div class="eval-top">
        <div>Bu sorgu test kümesinde var: <b>${ev.query_id}</b>, ${esc(ev.type.toLowerCase())} sorgusu, ${ev.n_relevant} alakalı ürün${ev.filtered ? ". Filtreler ölçüme katılmaz" : ""}.</div>
        <label class="check"><input type="checkbox" id="show-rel" ${ui.showRel ? "checked" : ""}/> Alakalılık etiketlerini göster</label>
      </div>
      <div class="eval-metrics">
        <div><span>NDCG@3</span><b>${num(m["NDCG@3"])}</b></div><div><span>P@3</span><b>${num(m["P@3"])}</b></div>
        <div><span>AP</span><b>${num(m.MAP)}</b></div><div><span>RR</span><b>${num(m.MRR)}</b></div><div><span>Tahmini CTR@3</span><b>%${num(m["CTR@3"], 1)}</b></div>
      </div>
    </div>`;
  }
  $("#notices").innerHTML = notices;
  $("[data-fix]")?.addEventListener("click", (e) => setQuery(e.target.dataset.fix));
  $$("[data-unfield]").forEach((b) => b.addEventListener("click", () => {
    const f = data.fields[Number(b.dataset.unfield)];
    setQuery(state.q.replace(f.raw, f.text).replace(/\s+/g, " ").trim());
  }));
  $("#show-rel")?.addEventListener("change", (e) => { ui.showRel = e.target.checked; runSearch(); });

  if (!data.results.length) {
    $("#results").innerHTML = `<li class="empty">
      <h3>Eşleşen ürün yok</h3>
      <p class="muted">${data.terms.length ? "Daha az kelimeyle arayın ya da filtreleri genişletin." : "Seçili filtrelere uyan ürün yok."}</p>
      ${state.category || state.pmin || state.pmax || state.rmin || state.all ? '<button class="btn" type="button" id="clear-filters">Filtreleri temizle</button>' : ""}
    </li>`;
    $("#clear-filters")?.addEventListener("click", () => { Object.assign(state, { category: "", pmin: "", pmax: "", rmin: 0, all: false }); renderSearchPage(); });
    $("#more").innerHTML = "";
    $("#legend").innerHTML = "";
    return;
  }
  const w = normalized(state.weights);
  const flip = captureRows(data.query);
  $("#results").innerHTML = data.results.map((r) => {
    const zs = ZONES.map((z) => r.zone_scores[z] || 0);
    const rel = data.evaluation && ui.showRel && r.relevance !== null
      ? `<span class="rel-badge rel-${r.relevance}">${REL_TR[r.relevance]}</span>` : "";
    const parts = ZONES.map((z, i) => [z, zs[i]]).filter(([, v]) => v > 1e-9)
      .map(([z, v]) => `<span><i class="swatch z-${z}"></i>${ZONE_TR[z]} ${num(v, 2)}</span>`).join("");
    return `<li class="result" data-pid="${r.product_id}" tabindex="0" aria-label="${r.rank}. ${esc(r.title)}, ${price(r.price)}${data.terms.length ? `, skor ${num(r.score)}` : ""}">
      <span class="r-rank" aria-hidden="true">${r.rank}</span>
      <span class="r-icon" title="${esc(r.category)}">${icon(r.category)}</span>
      <div class="r-main">
        <span class="r-title">${markText(r.title, r.spans.title, "title")}</span>
        <div class="r-meta"><span class="brand-name">${markText(r.brand, r.spans.brand, "brand")}</span><span><span class="stars" aria-hidden="true">★</span> ${num(r.rating, 1)}</span><span>${esc(r.category)}</span></div>
        <p class="r-desc">${markText(r.description, r.spans.description, "description")}</p>
        <p class="r-review">“${markText(r.review, r.spans.review, "review")}”</p>
      </div>
      <div class="r-side">
        <span class="r-price">${price(r.price)}</span>
        ${data.terms.length ? `<div class="r-score">
          <div class="r-score-top"><span>Skor</span><b>${num(r.score)}</b></div>
          ${zoneBar(zs, 1)}
          <div class="r-parts">${parts || '<span class="muted">Eşleşme yok</span>'}</div>
        </div>` : ""}
        ${rel}
      </div>
    </li>`;
  }).join("");
  growBars($("#results"));
  playRows(flip);
  $("#more").innerHTML = data.total > data.results.length
    ? `<button class="btn" type="button" id="more-btn">${data.total - data.results.length} ürün daha göster</button>` : "";
  $("#more-btn")?.addEventListener("click", () => { state.limit += 20; runSearch(); });
  $("#legend").innerHTML = data.terms.length
    ? `Vurgunun rengi kelimenin eşleştiği bölgeyi gösterir: ${ZONES.map((z) => `<span><mark class="m-${z}">${ZONE_TR[z].toLowerCase()}</mark></span>`).join("")} ${state.scoring === "bm25f" ? "BM25F skorunda çubuklar her bölgenin skordaki payını gösterir." : `Skor, her bölgenin ağırlık × eşleşme katkısının toplamıdır (${w.map((x) => num(x, 2)).join(" + ")} = 1).`}`
    : "";
}

// ---------------------------------------------------------------- otomatik tamamlama
async function loadSuggestions() {
  const input = $("#q");
  if (!input || document.activeElement !== input) return;
  const q = input.value;
  if (q.trim().length < 2) return hideSuggest();
  const data = await engine.call("suggest", { q });
  if (input.value !== q) return;
  const items = [
    ...(data.fields || []).map((f) => ({ kind: f.kind, text: f.text, value: f.value, stay: f.stay, hint: f.hint, field: true })),
    ...data.words.map((w) => ({ kind: "Arama", text: w, value: w })),
    ...data.products.map((p) => ({ kind: "Ürün", text: p.title, pid: p.product_id })),
  ];
  const box = $("#suggest");
  if (!items.length) return hideSuggest();
  ui.suggestIdx = -1;
  box.innerHTML = items.map((it, i) => `<li role="option" id="sg-${i}" data-i="${i}" aria-selected="false"><span class="kind">${it.kind}</span><span class="${it.field ? "sg-field" : ""}">${esc(it.text)}</span>${it.hint ? `<span class="sg-hint">${esc(it.hint)}</span>` : ""}</li>`).join("");
  box._items = items;
  box.hidden = false;
  input.setAttribute("aria-expanded", "true");
  box.onmousedown = (e) => {
    const li = e.target.closest("li"); if (!li) return;
    e.preventDefault(); pickSuggestion(items[Number(li.dataset.i)]);
  };
}

function pickSuggestion(it) {
  hideSuggest();
  if (it.pid) return openProduct(it.pid);
  if (it.stay) {
    // "marka:" gibi bir önek seçildi: aramadan önce değerin yazılmasını bekle
    const input = $("#q");
    input.value = it.value;
    state.q = it.value;
    input.focus();
    input.setSelectionRange(it.value.length, it.value.length);
    loadSuggestions();
    return;
  }
  setQuery(it.value);
}

function hideSuggest() {
  const box = $("#suggest");
  if (!box) return;
  box.hidden = true;
  $("#q")?.setAttribute("aria-expanded", "false");
  $("#q")?.removeAttribute("aria-activedescendant");
}

function onSuggestKey(e) {
  const box = $("#suggest");
  if (e.key === "Escape") return hideSuggest();
  if (!box || box.hidden || !box._items) return;
  const n = box._items.length;
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    ui.suggestIdx = (ui.suggestIdx + (e.key === "ArrowDown" ? 1 : -1) + n) % n;
    $$("li", box).forEach((li, i) => li.setAttribute("aria-selected", i === ui.suggestIdx));
    $("#q").setAttribute("aria-activedescendant", `sg-${ui.suggestIdx}`);
  } else if (e.key === "Enter" && ui.suggestIdx >= 0) {
    e.preventDefault(); pickSuggestion(box._items[ui.suggestIdx]);
  }
}

// ---------------------------------------------------------------- karşılaştırma
async function renderCompare() {
  const host = $("#compare");
  if (!host) return;
  if (!ui.compare) { host.innerHTML = ""; return; }
  if (!state.q.trim()) { host.innerHTML = `<div class="compare"><p class="muted">Karşılaştırma için bir arama yazın.</p></div>`; return; }
  const wb = meta.presets[ui.cmpPreset];
  const data = await engine.call("compare", {
    q: state.q, weights_a: state.weights, weights_b: wb, scoring_a: state.scoring, scoring_b: ui.cmpScoring, k: 8,
  });
  const modeLabel = (k) => meta.scoring_modes.find((m) => m.key === k).label;
  const col = (side, title, isB) => `
    <div class="compare-col">
      <h3>${title}</h3>
      ${zoneBar(normalized(side.weights), 1, false)}
      <p class="small muted">${weightsLabel(normalized(side.weights))}, ${esc(modeLabel(side.scoring))}</p>
      ${side.metrics ? `<p class="cmp-metrics">NDCG@3 <b>${num(side.metrics["NDCG@3"])}</b>, AP <b>${num(side.metrics.MAP)}</b>, tahmini CTR@3 <b>%${num(side.metrics["CTR@3"], 1)}</b></p>` : ""}
      <ol>${side.results.map((r, i) => {
        let d = "";
        if (isB) {
          if (!r.rank_a) d = '<span class="delta-new">yeni</span>';
          else if (r.rank_a > i + 1) d = `<span class="delta-up">▲ ${r.rank_a - i - 1}</span>`;
          else if (r.rank_a < i + 1) d = `<span class="delta-down">▼ ${i + 1 - r.rank_a}</span>`;
          else d = '<span class="muted">aynı</span>';
        }
        const rel = r.relevance !== null && r.relevance !== undefined ? `<span class="rel-badge rel-${r.relevance}" title="${REL_TR[r.relevance]}">${r.relevance}</span>` : "";
        return `<li><span class="muted">${i + 1}</span><span class="t" title="${esc(r.title)}">${esc(r.title)}</span><span>${rel}</span><span>${d}</span></li>`;
      }).join("") || '<li class="muted" style="display:block">Sonuç yok</li>'}</ol>
    </div>`;
  host.innerHTML = `<div class="compare">
    <div class="compare-head">
      <div><h3>Ağırlık karşılaştırması</h3><p class="small muted">Aynı sorgu iki ayrı ayarla sıralanır. Sağdaki oklar ürünün soldaki sırasına göre kaç basamak yer değiştirdiğini gösterir.</p></div>
      <div class="cmp-controls">
        <select class="field" id="cmp-preset" style="width:auto" aria-label="Karşılaştırılacak ağırlık ayarı">${Object.keys(meta.presets).map((p) => `<option ${p === ui.cmpPreset ? "selected" : ""}>${esc(p)}</option>`).join("")}</select>
        <select class="field" id="cmp-mode" style="width:auto" aria-label="Karşılaştırılacak eşleşme yöntemi">${meta.scoring_modes.map((m) => `<option value="${m.key}" ${m.key === ui.cmpScoring ? "selected" : ""}>${esc(m.label)}</option>`).join("")}</select>
      </div>
    </div>
    <div class="compare-grid">${col(data.a, "Şu anki ayar", false)}${col(data.b, esc(ui.cmpPreset), true)}</div>
  </div>`;
  $("#cmp-preset").addEventListener("change", (e) => { ui.cmpPreset = e.target.value; renderCompare(); });
  $("#cmp-mode").addEventListener("change", (e) => { ui.cmpScoring = e.target.value; renderCompare(); });
}

// ---------------------------------------------------------------- ürün detayı
async function openProduct(pid) {
  const d = await engine.call("product", { pid, q: state.q, weights: state.weights, scoring: state.scoring });
  const p = d.product;
  $("#drawer-title").textContent = p.title;
  const terms = d.terms;
  const modeLabel = meta.scoring_modes.find((m) => m.key === d.scoring).label;
  const parts = d.zones.map((z) => `${num(z.g, 2)} × ${num(z.s, 2)}`).join(" + ");
  const contrib = ZONES.map((z) => (d.zones.find((x) => x.key === z) || {}).contribution || 0);
  $("#drawer-body").innerHTML = `
    <div class="facts">
      <div class="fact"><span>Fiyat</span><b>${price(p.price)}</b></div>
      <div class="fact"><span>Müşteri puanı</span><b>${num(p.rating, 1)} / 5</b></div>
      <div class="fact"><span>Kategori</span><b>${esc(p.category)}</b></div>
    </div>
    ${terms.length ? `
    <section class="why">
      <h3>${d.rank ? `“${esc(state.q)}” aramasında ${d.rank}. sırada, skor ${num(d.score)}` : `“${esc(state.q)}” aramasında sonuçlarda yok`}</h3>
      <div class="why-bar" role="img" aria-label="Bölge katkıları">${ZONES.map((z, i) => `<span class="z-${z}" data-w="${contrib[i] * 100}%"></span>`).join("")}</div>
      ${d.scoring === "bm25f"
        ? `<p class="formula">BM25F: terim frekansları bölge ağırlıklarıyla toplanır, doygunluk bu toplama uygulanır. Bölgelerin skordaki payları ${d.zones.map((z) => num(z.contribution)).join(" + ")} = <b>${num(d.score)}</b><br/>
            Aranan terimler ${terms.map((t) => `<code>${esc(t)}</code> (idf ${num(d.idf[t], 2)})`).join(", ")}.</p>`
        : `<p class="formula">Skor = Σ ağırlık × eşleşme = ${parts} = <b>${num(d.score)}</b><br/>
            Eşleşme yöntemi ${esc(modeLabel.toLowerCase())}, aranan terimler ${terms.map((t) => `<code>${esc(t)}</code>${d.scoring === "tfidf" ? ` (idf ${num(d.idf[t], 2)})` : ""}`).join(", ")}.</p>`}
      ${Object.keys(d.fields || {}).length ? `<p class="small muted">Bölge kısıtı: ${Object.entries(d.fields).map(([t, z]) => `<code>${esc(t)}</code> yalnızca ${esc(z)} bölgesinde`).join(", ")}.</p>` : ""}
    </section>` : `<p class="muted small">Arama yaptığınızda burada her bölgenin skora katkısı gösterilir.</p>`}
    <div class="zone-list">
    ${d.zones.map((z) => `
      <section class="zone-block">
        <i class="swatch z-${z.key}"></i>
        <header><strong>${z.label}</strong>${terms.length ? `<span>${z.matched.length ? `${z.matched.map(esc).join(", ")} eşleşti, ` : ""}${d.scoring === "bm25f" ? `pay <b>${num(z.contribution)}</b>` : `${num(z.s, 2)} × ${num(z.g, 2)} = <b>${num(z.contribution)}</b>`}</span>` : ""}</header>
        <p>${markText(z.text, z.spans, z.key) || '<span class="muted">Boş</span>'}</p>
      </section>`).join("")}
    </div>
    <p class="small muted">Ürün kimliği ${esc(p.product_id)}</p>`;
  $("#drawer").setAttribute("aria-hidden", "false");
  growBars($("#drawer-body"));
  $("#scrim").hidden = false;
  $("#drawer .icon-btn").focus();
}

let lastFocus = null;
function closeDrawer() {
  const open = $("#drawer").getAttribute("aria-hidden") === "false";
  $("#drawer").setAttribute("aria-hidden", "true");
  $("#scrim").hidden = true;
  if (open && lastFocus && document.contains(lastFocus)) lastFocus.focus();
}

// ================================================================ DENEYLER
let summaryCache = null;
async function loadSummary() {
  if (!summaryCache) {
    const r = await fetch("outputs/summary.json");
    if (!r.ok) throw new Error("outputs/summary.json bulunamadı. Önce `python experiments.py` çalıştırın.");
    summaryCache = await r.json();
  }
  return summaryCache;
}

const csvCache = {};
async function loadCsv(name) {
  if (!csvCache[name]) {
    const r = await fetch(`outputs/results/${name}`);
    if (!r.ok) throw new Error(`outputs/results/${name} bulunamadı.`);
    const text = (await r.text()).replace(/^\uFEFF/, "").trim();
    const parse = (line) => { const out = []; let cur = "", q = false;
      for (let i = 0; i < line.length; i++) { const c = line[i];
        if (q) { if (c === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (c === '"') q = false; else cur += c; }
        else if (c === '"') q = true; else if (c === ",") { out.push(cur); cur = ""; } else cur += c; }
      out.push(cur); return out; };
    const [head, ...rows] = text.split(/\r?\n/).map(parse);
    csvCache[name] = rows.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i] !== "" && !Number.isNaN(Number(r[i])) ? Number(r[i]) : r[i]])));
  }
  return csvCache[name];
}

const EXP_SECTIONS = [
  ["canli", "Seçili ayarların başarımı"], ["senaryolar", "Ağırlık senaryoları"], ["anlamlilik", "Fark anlamlı mı?"],
  ["sorgu-turu", "Sorgu türüne göre"], ["duz-indeks", "Bölgesel ve düz indeks"], ["yontemler", "Eşleşme yöntemleri"],
  ["ogrenme", "Ağırlık öğrenme"], ["yazim", "Yazım hataları"], ["on-isleme", "Ön işleme"], ["hiz", "Hız"], ["grafikler", "Grafikler"],
];

// İçindekiler: hash yönlendirmeyi bozmadan bölüme kaydırır, görünen bölümü işaretler.
let tocObservers = [];
function bindToc() {
  tocObservers.forEach((o) => o.disconnect());
  const links = $$(".toc a");
  links.forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault();
    document.getElementById(a.dataset.jump)?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }));
  const seen = new Map();
  const io = new IntersectionObserver((entries) => {
    entries.forEach((en) => seen.set(en.target.id, en.isIntersecting));
    const first = EXP_SECTIONS.find(([id]) => seen.get(id));
    if (first) links.forEach((a) => a.classList.toggle("active", a.dataset.jump === first[0]));
  }, { rootMargin: "-80px 0px -55% 0px" });
  const watch = () => EXP_SECTIONS.forEach(([id]) => { const el = document.getElementById(id); if (el && !el.dataset.watched) { el.dataset.watched = "1"; io.observe(el); } });
  const mo = new MutationObserver(watch);
  mo.observe($("#main"), { childList: true, subtree: true });
  tocObservers = [io, mo];
  watch();
}

function table(head, rows, opts = {}) {
  return `<div class="table-wrap"><table>
    <thead><tr>${head.map((h, i) => `<th class="${opts.num !== undefined && i >= opts.num ? "num" : ""}">${h}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((r) => `<tr class="${r._class || ""}">${r.cells.map((c, i) => `<td class="${opts.num !== undefined && i >= opts.num ? "num" : ""}">${c}</td>`).join("")}</tr>`).join("")}</tbody>
  </table></div>`;
}

async function renderExperiments() {
  $("#main").innerHTML = `<div class="wrap page"><div class="page-title"><h1>Deneyler</h1>
    <p class="lede">Bölge ağırlıkları arama başarımını ve tahmini tıklama oranını nasıl değiştiriyor? 60 ürünlük katalog, elle etiketlenmiş 33 test sorgusu.</p></div>
    <div class="with-toc">
      <nav class="toc" aria-label="Bu sayfada"><p>Bu sayfada</p><ol>${EXP_SECTIONS.map(([id, t]) => `<li><a href="#/deneyler" data-jump="${id}">${t}</a></li>`).join("")}</ol></nav>
      <div><div id="exp-live"></div><div id="exp-static"><p class="muted" style="padding-top:40px">Sonuçlar yükleniyor…</p></div></div>
    </div></div>`;
  bindToc();
  renderLiveEval();
  let s;
  try { s = await loadSummary(); } catch (err) { $("#exp-static").innerHTML = `<div class="error-box">${esc(err.message)}</div>`; return; }

  const sc = s.scenarios;
  const best = (m) => Math.max(...sc.map((r) => r[m]));
  const scenarioRows = sc.map((r) => ({
    cells: [esc(r.scenario), ...["P@3", "MAP", "MRR", "NDCG@3", "NDCG@5"].map((m) => r[m] === best(m) ? `<b>${num(r[m])}</b>` : num(r[m])),
      `${num(r["NDCG@3_ci_low"], 2)}–${num(r["NDCG@3_ci_high"], 2)}`, r["CTR@3"] === best("CTR@3") ? `<b>%${num(r["CTR@3"], 2)}</b>` : `%${num(r["CTR@3"], 2)}`],
  }));
  const sigRows = s.significance.filter((r) => r.metric === "NDCG@3").map((r) => {
    const ctr = s.significance.find((x) => x.scenario === r.scenario && x.metric === "CTR@3");
    return { cells: [esc(r.scenario), num(r.diff), r.queries_changed, pval(r.t_p), pval(r.wilcoxon_p),
      r.permutation_p < 0.05 ? `<span class="sig">${pval(r.permutation_p)}</span>` : pval(r.permutation_p),
      num(ctr.diff, 2), ctr.permutation_p < 0.05 ? `<span class="sig">${pval(ctr.permutation_p)}</span>` : pval(ctr.permutation_p)] };
  });
  const types = s.by_query_type_ndcg3;
  const typeRows = sc.map((r) => r.scenario).filter((k) => types[k]).map((k) => ({ cells: [esc(k), num(types[k].navigasyonel), num(types[k].kategori), num(types[k].ozellik)] }));
  const sm = s.scoring_modes;
  const modeName = { coverage: "Kapsama oranı", boolean: "Boolean (bölge içinde AND)", tfidf: "TF-IDF kosinüs (lnc.ltc)", bm25f: "BM25F" };
  const modeRows = sm.at_default_weights.map((r) => {
    const sig = sm.significance_vs_coverage.find((x) => x.scoring === r.scoring && x.metric === "NDCG@3");
    return { cells: [modeName[r.scoring], num(r["P@3"]), num(r.MAP), num(r.MRR), num(r["NDCG@3"]), `%${num(r["CTR@3"], 2)}`,
      sig ? (sig.permutation_p < 0.05 ? `<span class="sig">${pval(sig.permutation_p)}</span>` : pval(sig.permutation_p)) : "referans"] };
  });
  const fz = s.flat_vs_zone;
  const flatRows = fz.summary.map((r) => {
    const sig = fz.significance.find((x) => x.scoring === r.scoring && x.metric === "NDCG@3");
    const isZone = r.index.startsWith("Bölgesel");
    return { _class: isZone ? "" : "", cells: [modeName[r.scoring], esc(r.index), num(r.MAP), num(r["NDCG@3"]),
      `${num(r["NDCG@3_ci_low"], 2)}–${num(r["NDCG@3_ci_high"], 2)}`, `%${num(r["CTR@3"], 2)}`,
      isZone ? (sig.permutation_p < 0.05 ? `<span class="sig">${pval(sig.permutation_p)}</span>` : pval(sig.permutation_p)) : ""] };
  });
  const typoRows = s.typo.summary.map((r) => ({ cells: [esc(r.durum), num(r["P@3"]), num(r.MAP), num(r["NDCG@3"]), `%${num(r["CTR@3"], 2)}`, `${r.kurtarilan_sorgu} / ${s.n_queries}`] }));
  const ablRows = s.ablation.map((r) => ({ cells: [esc(r.variant), r.vocab_size, num(r.MAP), num(r["NDCG@3"]), num(r["NDCG@3_ascii"])] }));
  const scalRows = s.scaling.map((r) => ({ cells: [nf0.format(r.n_products), num(r.build_ms, 0), num(r.query_ms_mean, 2), num(r.query_ms_p95, 2)] }));
  const g = s.grid_best, loo = s.loocv;

  const sec = (id, title, finding, body, extra = "") => `<section class="section" id="${id}">
      <div class="section-head"><h2>${title}</h2>${finding ? `<p class="finding">${finding}</p>` : ""}</div>
      ${extra}${body}</section>`;
  $("#exp-static").innerHTML =
    sec("senaryolar", "Ağırlık senaryoları",
      "Varsayılan dağılım (başlık 0.4, marka 0.3, açıklama 0.2, yorum 0.1) en iyi senaryolar arasında.",
      table(["Senaryo (başlık/marka/açıklama/yorum)", "P@3", "MAP", "MRR", "NDCG@3", "NDCG@5", "NDCG@3 %95 GA", "Tahmini CTR@3"], scenarioRows, { num: 1 }),
      `<p>Ağırlığı açıklama ve yoruma kaydırmak, açıklamasında başka ürünün adı geçen aksesuarları öne çıkarıp başarımı düşürüyor.</p>`)
    + sec("anlamlilik", "Fark anlamlı mı?", "NDCG@3'te varsayılandan anlamlı biçimde ayrılan tek senaryo, ağırlığın çoğunu açıklama ve yoruma veren senaryo.",
      table(["Senaryo", "Δ NDCG@3", "Değişen sorgu", "t-testi p", "Wilcoxon p", "Permütasyon p", "Δ CTR@3 (puan)", "CTR permütasyon p"], sigRows, { num: 1 }),
      `<p>Her senaryo varsayılan ağırlıklarla aynı 33 sorguda eşleştirilerek karşılaştırıldı. Yeşil p-değerleri 0.05'in altında.</p>`)
    + sec("sorgu-turu", "Sorgu türüne göre", "Yalnız başlık ağırlığı marka ve model sorgularında en iyisi, özellik sorgularında en kötüsü.",
      table(["Senaryo", "Marka / model", "Kategori", "Özellik"], typeRows, { num: 1 }),
      `<p>“Su geçirmez mont” gibi özellikler çoğu zaman yalnızca açıklamada geçtiği için açıklama bölgesine ağırlık vermek gerekiyor.</p>`)
    + sec("duz-indeks", "Bölgesel indeks mi, düz indeks mi?", "TF-IDF ve BM25F'te bölgelere ayırmak NDCG@3'ü anlamlı biçimde artırıyor; kapsama oranında fark yok.",
      table(["Eşleşme yöntemi", "Dizin", "MAP", "NDCG@3", "NDCG@3 %95 GA", "Tahmini CTR@3", "Permütasyon p"], flatRows, { num: 2 }),
      `<p>Karşılaştırılan motor ürün metninin tamamını tek alanda dizinliyor; bu dizinde BM25F, tek alanlı klasik BM25'e dönüşüyor.</p>`)
    + sec("yontemler", "Bölge içi eşleşme yöntemleri", "TF-IDF ve BM25F en yüksek NDCG@3'ü veriyor; ilk üç sonuçta en isabetli yöntem BM25F. Boolean eşleşme belirgin biçimde geride.",
      table(["Yöntem", "P@3", "MAP", "MRR", "NDCG@3", "Tahmini CTR@3", "Permütasyon p"], modeRows, { num: 1 }),
      `<p>Dört yöntem varsayılan ağırlıklarla ölçüldü. p-değerleri kapsama oranına göre NDCG@3 farkı içindir.</p>`)
    + sec("ogrenme", "Ağırlıkları veriden öğrenmek", "",
      `<div class="two">
        <div class="panel"><h3>Izgara arama</h3><p>${s.grid_size} ağırlık kombinasyonunun en iyisi ${num(g.title, 1)} / ${num(g.brand, 1)} / ${num(g.description, 1)} / ${num(g.review, 1)}: NDCG@3 ${num(g["NDCG@3"])}, MAP ${num(g.MAP)}.</p><p class="small muted">${(() => { const b = s.scoring_modes.grid_best.find((r) => r.scoring === "bm25f"); return b ? `BM25F ile ızgaranın en iyisi ${num(b.title, 1)} / ${num(b.brand, 1)} / ${num(b.description, 1)} / ${num(b.review, 1)}: NDCG@3 ${num(b["NDCG@3"])}, bütün yöntemler içinde en yüksek değer.` : ""; })()}</p></div>
        <div class="panel"><h3>Çapraz doğrulama</h3><p>Birini dışarıda bırak yönteminde ızgarada seçilen ağırlıklar görülmemiş sorguda ortalama ${num(loo.cv_mean_ndcg3)} NDCG@3 veriyor, varsayılan ağırlıklar ${num(loo.default_mean_ndcg3)}. Az sorguyla ağırlık öğrenmek aşırı uyuma açık.</p></div>
      </div>`)
    + sec("yazim", "Yazım hataları", `Hatalı yazılan sorguların ${s.typo.summary.at(-1).kurtarilan_sorgu} / ${s.n_queries} tanesi otomatik düzeltmeyle doğru sorguya dönüyor.`,
      table(["Durum", "P@3", "MAP", "NDCG@3", "Tahmini CTR@3", "Doğru sorguya dönen"], typoRows, { num: 1 }),
      `<p>Her test sorgusunun en uzun kelimesine bir harf silme, yer değiştirme ya da yanlış tuş hatası eklendi. Düzeltme, k-gram dizini ve düzenleme mesafesiyle katalogdaki en yakın kelimeyi öneriyor.</p>`)
    + sec("on-isleme", "Ön işleme", "Aksan normalizasyonu, Türkçe karakter kullanmadan yazılan sorgularda belirleyici.",
      table(["Yapılandırma", "Sözlük", "MAP", "NDCG@3", "NDCG@3 (ASCII sorgu)"], ablRows, { num: 1 }),
      `<p>Son sütun sorguların ASCII yazımıyla ölçüldü.</p>`)
    + sec("hiz", "Hız", "Sorgu süresi aday ürün sayısıyla yaklaşık doğrusal artıyor.",
      table(["Ürün sayısı", "Dizin kurma (ms)", "Sorgu, ortalama (ms)", "Sorgu, p95 (ms)"], scalRows, { num: 0 }),
      `<p>Katalog yapay olarak çoğaltılarak ölçüldü.</p>`)
    + sec("grafikler", "Grafikler", "",
      `<div class="chart-grid" id="chart-grid"><p class="muted">Grafikler hazırlanıyor…</p></div>`,
      `<p>Rapordaki grafiklerin canlı sürümleri. Üzerine gelince değerler görünür, sekmelerle ölçüt değişir; her kartta veriyi tablo olarak açabilir ya da rapordaki görseli büyütebilirsiniz.</p>`);
  try { await renderCharts(s); } catch (err) { $("#chart-grid").innerHTML = `<div class="error-box">${esc(err.message)}</div>`; }
}

const SHORT = (name) => name.replace(/\s*\(.*\)$/, "");
async function renderCharts(s) {
  const [sens, grid, perq] = await Promise.all([loadCsv("duyarlilik.csv"), loadCsv("izgara_arama.csv"), loadCsv("senaryo_sorgu_bazinda.csv")]);
  const sc = s.scenarios, DEF = sc[0].scenario;
  const fig = (f) => `outputs/figures/${f}`;
  const metricTabs = (keys) => keys.map((k) => ({ key: k, label: k === "CTR@3" ? "Tahmini CTR@3" : k }));
  const isMax = (arr, k) => (r) => r[k] === Math.max(...arr.map((x) => x[k]));
  const ctrHi = (rows) => Math.ceil(Math.max(...rows.map((r) => r["CTR@3_ci_high"] ?? r["CTR@3"])) / 5) * 5;
  const cards = [];

  // 1 ve 2: senaryolar
  cards.push(hbar({
    title: "Ağırlık senaryoları", png: fig("01_senaryo_metrikleri.png"), tabs: metricTabs(["NDCG@3", "MAP", "P@3", "NDCG@5"]),
    note: "Çivit çubuk varsayılan ağırlıklar. NDCG@3'te çizgiler %95 bootstrap güven aralığı.",
    rows: (t) => sc.map((r) => ({ label: SHORT(r.scenario), value: r[t], emph: r.scenario === DEF,
      ...(t === "NDCG@3" ? { low: r["NDCG@3_ci_low"], high: r["NDCG@3_ci_high"] } : {}) })),
    domain: () => [0, 1],
  }));
  cards.push(hbar({
    title: "Tahmini tıklama oranı (CTR@3)", png: fig("02_tahmini_ctr.png"), format: fmt.pct,
    note: "Konuma bağlı tıklama modeliyle ilk üç sonuçtan beklenen tıklama oranı ve %95 güven aralığı.",
    rows: () => sc.map((r) => ({ label: SHORT(r.scenario), value: r["CTR@3"], emph: r.scenario === DEF, low: r["CTR@3_ci_low"], high: r["CTR@3_ci_high"] })),
    domain: () => [0, ctrHi(sc)],
  }));
  // 3: sorgu türü
  const types = s.by_query_type_ndcg3, TT = { navigasyonel: "Marka / model", kategori: "Kategori", ozellik: "Özellik" };
  const typeRows = (t) => sc.filter((r) => types[r.scenario]).map((r) => ({ label: SHORT(r.scenario), value: types[r.scenario][t] }));
  cards.push(hbar({
    title: "Sorgu türüne göre NDCG@3", png: fig("03_sorgu_turu_ndcg.png"), tabs: Object.entries(TT).map(([key, label]) => ({ key, label })),
    note: "Çivit çubuk o sorgu türünde en iyi senaryo.",
    rows: (t) => { const rs = typeRows(t), m = Math.max(...rs.map((r) => r.value)); return rs.map((r) => ({ ...r, emph: r.value === m })); },
    domain: () => [0, 1],
  }));
  // 4: duyarlılık
  const DEFW = { title: 0.4, brand: 0.3, description: 0.2, review: 0.1 };
  const sensSeries = (t) => ZONES.map((z) => ({ key: z, label: ZONE_TR[z], color: ZONE_COLORS[z], mark: DEFW[z],
    points: sens.filter((r) => r.zone === z).map((r) => [r.weight, r[t]]) }));
  const yd = (t) => { const v = sens.map((r) => r[t]); const lo = Math.min(...v), hi = Math.max(...v), pad = (hi - lo) * 0.08; return t === "CTR@3" ? [Math.floor(lo - pad), Math.ceil(hi + pad)] : [Math.floor((lo - pad) * 10) / 10, Math.min(1, Math.ceil((hi + pad) * 10) / 10)]; };
  cards.push(lines({
    title: "Duyarlılık: tek bölgenin ağırlığı değişince", png: fig("04_duyarlilik.png"), tabs: metricTabs(["NDCG@3", "CTR@3"]),
    note: "Bir bölgenin ağırlığı 0'dan 1'e çıkarken diğerleri varsayılan oranlarında küçülür. Noktalar varsayılan ağırlık.",
    series: sensSeries, xDomain: [0, 1], yDomain: yd, xLabel: "Ağırlık", xFormat: (v) => Number(v).toFixed(1).replace(/\.0$/, ".0"),
    yFormat: (v) => (Number(v) > 2 ? fmt.pct(v) : fmt.n3(v)),
  }));
  // 5: ızgara arama ısı haritası
  const cellMap = new Map();
  grid.forEach((r) => { const k = `${Math.round(r.title * 10)}-${Math.round(r.brand * 10)}`; if (!cellMap.has(k) || cellMap.get(k) < r["NDCG@3"]) cellMap.set(k, r["NDCG@3"]); });
  const cells = [...cellMap].map(([k, v]) => { const [i, j] = k.split("-").map(Number); return { i, j, value: v, label: `Başlık ${(i / 10).toFixed(1)}, marka ${(j / 10).toFixed(1)}` }; });
  const gb = s.grid_best;
  cards.push(heatmap({
    title: `Izgara arama (${s.grid_size} kombinasyon)`, png: fig("05_izgara_arama.png"), n: 11, cells, xName: "Başlık", yName: "Marka",
    domain: [Math.min(...cells.map((c) => c.value)), Math.max(...cells.map((c) => c.value))],
    marks: [{ i: Math.round(gb.title * 10), j: Math.round(gb.brand * 10), text: "En iyi" }, { i: 4, j: 3, text: "Varsayılan" }],
    note: "Her hücre, o başlık ve marka ağırlığıyla açıklama ve yoruma kalan payın en iyi dağılımındaki NDCG@3. Koyu renk daha iyi.",
  }));
  // 6: sorgu bazında
  const others = sc.slice(1).map((r) => r.scenario);
  const byScen = (name) => perq.filter((r) => r.scenario === name);
  const baseQ = byScen(DEF);
  cards.push(dumbbell({
    title: "Sorgu bazında NDCG@3", png: fig("06_sorgu_bazinda_ndcg.png"), baseLabel: "Varsayılan",
    tabs: others.map((o) => ({ key: o, label: SHORT(o) })),
    data: (t) => { const m = new Map(byScen(t).map((r) => [r.query_id, r["NDCG@3"]])); return baseQ.map((r) => ({ id: r.query_id, query: r.query, base: r["NDCG@3"], value: m.get(r.query_id) })); },
    note: "33 sorgunun her biri bir sütun: boş nokta varsayılan ağırlıklar, dolu nokta seçili senaryo. Sorgular farka göre sıralı.",
  }));
  // 7: ölçeklenme
  const scal = s.scaling;
  cards.push(lines({
    title: "Katalog büyüklüğüne göre süre", png: fig("07_olceklenme.png"), tabs: [{ key: "q", label: "Sorgu" }, { key: "b", label: "Dizin kurma" }],
    series: (t) => t === "q"
      ? [{ key: "m", label: "Ortalama", color: "#3245a8", dots: true, points: scal.map((r) => [r.n_products, r.query_ms_mean]) },
         { key: "p", label: "p95", color: "#0a8f84", dots: true, points: scal.map((r) => [r.n_products, r.query_ms_p95]) }]
      : [{ key: "b", label: "Dizin kurma", color: "#3245a8", dots: true, points: scal.map((r) => [r.n_products, r.build_ms]) }],
    xDomain: [scal[0].n_products, scal.at(-1).n_products], xLog: true, xLabel: "Ürün",
    yDomain: (t) => [0, Math.ceil(Math.max(...scal.map((r) => (t === "q" ? r.query_ms_p95 : r.build_ms))) * 1.1)],
    xFormat: (v) => nf0.format(v), yFormat: fmt.ms,
    note: "Katalog yapay olarak çoğaltıldı; yatay eksen logaritmik.",
  }));
  // 8: ön işleme
  const ABL = { "Kök bulma yok, aksan normalizasyonu yok": "Kök yok, aksan yok", "Kök bulma yok, aksan normalizasyonu var": "Kök yok, aksan var",
    "Snowball (Türkçe) + aksan normalizasyonu": "Snowball + aksan", "Hafif kök bulucu, aksan normalizasyonu yok": "Hafif kök, aksan yok",
    "Hafif kök bulucu + aksan normalizasyonu (varsayılan)": "Hafif kök + aksan" };
  cards.push(hbar({
    title: "Ön işleme ablasyonu", png: fig("08_on_isleme_ablasyonu.png"),
    tabs: [{ key: "NDCG@3", label: "NDCG@3" }, { key: "NDCG@3_ascii", label: "ASCII sorgu" }, { key: "MAP", label: "MAP" }],
    rows: (t) => s.ablation.map((r) => ({ label: ABL[r.variant] || r.variant, value: r[t], emph: r[t] === Math.max(...s.ablation.map((x) => x[t])) })),
    domain: () => [0, 1], note: "ASCII sekmesi, sorgular Türkçe karakter kullanılmadan yazıldığında ölçülen NDCG@3.",
  }));
  // 9: eşleşme yöntemleri
  const MN = { coverage: "Kapsama oranı", boolean: "Boolean", tfidf: "TF-IDF kosinüs", bm25f: "BM25F" };
  const md = s.scoring_modes.at_default_weights;
  cards.push(hbar({
    title: "Bölge içi eşleşme yöntemleri", png: fig("09_skor_modlari.png"), tabs: metricTabs(["NDCG@3", "MAP", "P@3", "CTR@3"]),
    rows: (t) => md.map((r) => ({ label: MN[r.scoring], value: r[t], emph: isMax(md, t)(r) })),
    domain: (t) => (t === "CTR@3" ? [0, ctrHi(md)] : [0, 1]), formatBy: (t) => (t === "CTR@3" ? fmt.pct : fmt.n3),
    note: "Dört yöntem de varsayılan ağırlıklarla.",
  }));
  // 10: düz indeks
  const fz = s.flat_vs_zone.summary;
  cards.push(hbar({
    title: "Bölgesel indeks ile düz indeks", png: fig("10_duz_indeks_karsilastirma.png"), tabs: metricTabs(["NDCG@3", "MAP"]),
    rows: (t) => fz.map((r) => ({ label: `${MN[r.scoring]}, ${r.index.startsWith("Bölgesel") ? "bölgesel" : "düz"}`, value: r[t], emph: r.index.startsWith("Bölgesel"),
      ...(t === "NDCG@3" ? { low: r["NDCG@3_ci_low"], high: r["NDCG@3_ci_high"] } : {}) })),
    domain: () => [0, 1], note: "Çivit çubuklar bölgesel indeks. Düz indeks ürünün bütün metnini tek alanda tutar.",
  }));
  // 11: yazım hatası
  const ty = s.typo.summary;
  cards.push(hbar({
    title: "Yazım hatalı sorgular", png: fig("11_yazim_hatasi.png"), tabs: metricTabs(["NDCG@3", "MAP", "P@3"]),
    rows: (t) => ty.map((r, i) => ({ label: r.durum, value: r[t], emph: i === ty.length - 1 })),
    domain: () => [0, 1], note: `Otomatik düzeltme ${ty.at(-1).kurtarilan_sorgu} / ${s.n_queries} sorguyu doğru yazımına döndürüyor.`,
  }));

  $("#chart-grid").innerHTML = cards.map((c) => c.html).join("");
  cards.forEach(mountChart);
  $$("#chart-grid [data-act=png]").forEach((b) => b.addEventListener("click", () => {
    $("#lightbox-img").src = b.dataset.fig; $("#lightbox-img").alt = b.dataset.cap; $("#lightbox-caption").textContent = `${b.dataset.cap} (rapordaki görsel)`;
    $("#lightbox").showModal();
  }));
}

async function renderLiveEval() {
  const host = $("#exp-live");
  const e = await engine.call("evaluate", { weights: state.weights, scoring: state.scoring });
  const modeLabel = meta.scoring_modes.find((m) => m.key === e.scoring).label;
  const isDefault = state.weights.join() === meta.default_weights.join() && state.scoring === "coverage";
  const tile = (m, label, pct = false) => {
    const c = e.current[m], d = e.default[m], diff = c - d;
    const f = (v) => (pct ? `%${num(v, 1)}` : num(v));
    return `<div class="stat"><span class="label">${label}</span><span class="value">${f(c)}</span>
      <span class="delta ${diff > 1e-9 ? "delta-up" : diff < -1e-9 ? "delta-down" : "muted"}">${isDefault ? "varsayılan ayar" : `${diff >= 0 ? "+" : ""}${pct ? num(diff, 2) : num(diff)} varsayılana göre`}</span></div>`;
  };
  const changed = e.per_query.filter((q) => Math.abs(q.current - q.default) > 1e-9).sort((a, b) => (a.current - a.default) - (b.current - b.default));
  host.innerHTML = `<section class="section" id="canli">
    <div class="section-head"><h2>Seçili ayarların başarımı</h2>
    <p class="text">Arama sayfasındaki ağırlıklarla (${weightsLabel(normalized(e.weights))}) ve ${esc(modeLabel.toLowerCase())} yöntemiyle 33 sorgunun tamamı yeniden sıralanıp ölçüldü. <a href="#/?${stateToQuery()}">Ayarları arama sayfasında değiştirin.</a></p></div>
    <div class="stat-row">${tile("NDCG@3", "NDCG@3")}${tile("MAP", "MAP")}${tile("MRR", "MRR")}${tile("P@3", "P@3")}${tile("CTR@3", "Tahmini CTR@3", true)}</div>
    <div class="two">
      ${table(["Sorgu türü", "Sorgu", "NDCG@3", "Varsayılan"], e.by_type.map((t) => ({ cells: [t.type, t.n, num(t.current), num(t.default)] })), { num: 1 })}
      ${changed.length ? table(["Sıralaması değişen sorgu", "NDCG@3", "Varsayılan"], changed.map((q) => ({ cells: [`${q.query_id} ${esc(q.query)}`, `<span class="${q.current > q.default ? "delta-up" : "delta-down"}">${num(q.current)}</span>`, num(q.default)] })), { num: 1 })
        : `<div class="panel quiet">${isDefault ? "Şu an varsayılan ayar seçili. Arama sayfasında ağırlıkları değiştirirseniz hangi sorguların iyileşip kötüleştiği burada listelenir." : "Bu ayar hiçbir sorgunun ilk üç sonucunu değiştirmiyor."}</div>`}
    </div>
  </section>`;
}

// ================================================================ DİZİN
async function renderIndex() {
  const st = meta.stats;
  $("#main").innerHTML = `<div class="wrap page"><div class="page-title"><h1>Dizin</h1>
    <p class="lede">Her bölge için ayrı bir ters dizin tutulur. Bir kelimenin hangi ürünün hangi bölümünde geçtiğini buradan inceleyebilirsiniz.</p></div>
    <div class="zone-stats">
      ${ZONES.map((z) => `<div class="stat"><span class="label"><i class="swatch z-${z}"></i>${ZONE_TR[z]} sözlüğü</span><span class="value">${st[z + "_vocab_size"]} terim</span><span class="delta muted">${st[z + "_postings"]} gönderim</span></div>`).join("")}
    </div>
    <section class="section">
      <div class="section-head"><h2>Terim incele</h2><p class="text">Yazdığınız kelime ön işlemeden geçirilir ve her bölgenin gönderim listesi gösterilir.</p></div>
      <div class="term-head"><input class="field" id="term-input" value="kulaklık" aria-label="İncelenecek kelime" /><span class="muted small" id="term-info"></span></div>
      <div id="term-out"></div>
    </section>
    <section class="section">
      <h2>Sözlük</h2>
      <p>Ön işlemeden geçmiş ${st.total_vocab_size} terim. Sayılar, terimin her bölgede kaç üründe geçtiğini gösterir.</p>
      <input class="field" id="vocab-filter" placeholder="Terim süz, ör. kulak…" aria-label="Sözlükte süz" />
      <div id="vocab-out"></div>
    </section>
    <section class="section"><h2>Ürün kataloğu</h2><div id="catalog-out"></div></section>
    <section class="section"><h2>Test sorguları ve alakalılık etiketleri</h2><p>Derece 3 aranan ürün, 2 yakın alternatif, 1 kısmen ilgili. Listede olmayan ürünler alakasız sayılır.</p><div id="qrel-out"></div></section>
  </div>`;
  const showTerm = debounce(async () => {
    const d = await engine.call("term", { word: $("#term-input").value });
    if (!d.term) { $("#term-info").textContent = "Bu kelime ön işlemede atılıyor (durak kelime ya da çok kısa)."; $("#term-out").innerHTML = ""; return; }
    $("#term-info").innerHTML = `Dizindeki terim <code>${esc(d.term)}</code>, ${d.df} üründe geçiyor, idf ${num(d.idf, 3)}`;
    $("#term-out").innerHTML = table(["Bölge", "Ürün sayısı", "Gönderim listesi"], d.zones.map((z) => ({
      cells: [`<span style="display:inline-flex;gap:8px;align-items:center;font-weight:650"><i class="swatch z-${z.key}"></i>${z.label}</span>`, z.df,
        z.postings.length ? `<div class="postings">${z.postings.map((p) => `<span class="posting" title="${esc(p.title)}"><b>${p.product_id}</b>${esc(p.title.length > 30 ? p.title.slice(0, 29) + "…" : p.title)}</span>`).join("")}</div>` : '<span class="muted">—</span>'],
    })));
  }, 150);
  $("#term-input").addEventListener("input", showTerm);
  showTerm();

  let vOffset = 0;
  const showVocab = async () => {
    const d = await engine.call("vocab", { filter: $("#vocab-filter").value, limit: 25, offset: vOffset });
    $("#vocab-out").innerHTML = table(["Terim", ...ZONES.map((z) => ZONE_TR[z]), "df"], d.rows.map((r) => ({ cells: [`<code>${esc(r.term)}</code>`, ...ZONES.map((z) => r[z] || '<span class="muted">0</span>'), r.df] })), { num: 1 })
      + `<div class="pager"><span class="muted">${d.total ? `${vOffset + 1}–${Math.min(vOffset + 25, d.total)} / ${d.total}` : "Eşleşen terim yok"}</span>
        <button class="btn" id="v-prev" ${vOffset === 0 ? "disabled" : ""}>Önceki</button><button class="btn" id="v-next" ${vOffset + 25 >= d.total ? "disabled" : ""}>Sonraki</button></div>`;
    $("#v-prev").onclick = () => { vOffset = Math.max(0, vOffset - 25); showVocab(); };
    $("#v-next").onclick = () => { vOffset += 25; showVocab(); };
  };
  $("#vocab-filter").addEventListener("input", debounce(() => { vOffset = 0; showVocab(); }, 150));
  showVocab();

  const cat = await engine.call("catalog");
  $("#catalog-out").innerHTML = table(["Kimlik", "Ürün", "Marka", "Kategori", "Fiyat", "Puan"],
    cat.products.map((p) => ({ cells: [p.product_id, esc(p.title), esc(p.brand), esc(p.category), price(p.price), num(p.rating, 1)] })), { num: 4 });
  const qs = await engine.call("queries");
  $("#qrel-out").innerHTML = table(["Kimlik", "Sorgu", "Tür", "Alakalı ürünler (derece)"], qs.queries.map((q) => ({
    cells: [q.query_id, `<a href="#/?q=${encodeURIComponent(q.query)}">${esc(q.query)}</a>`, esc(q.type_label),
      Object.entries(q.relevant_docs).map(([p, g]) => `<span class="rel-badge rel-${g}">${p} (${g})</span>`).join(" ")],
  })));
}

// ================================================================ HAKKINDA
function renderAbout() {
  const ZONE_INFO = {
    title: "Ürünün adı. Marka ve model aramalarında en güçlü sinyal.",
    brand: "Üretici adı. Kısa ama kesin; tek kelimelik aramaları yakalar.",
    description: "Teknik özellikler. “Su geçirmez” gibi özellik aramaları buradan eşleşir.",
    review: "Müşteri yorumu. Gürültülü olduğu için en düşük ağırlığı alır.",
  };
  $("#main").innerHTML = `<div class="wrap page"><div class="about">
    <div class="page-title"><h1>Proje hakkında</h1>
      <p class="lede">E-ticaret ürünlerini başlık, marka, açıklama ve müşteri yorumu bölgelerine ayırarak dizinleyen, sonuçları ağırlıklı bölge skoruyla sıralayan ve kategori, fiyat, puan filtreleri uygulayan bir arama motoru.</p></div>
    <section class="section">
      <h2>Proje ekibi</h2>
      <div class="team-list">${meta.team.map((m) => `<div><b>${esc(m.name)}</b><span>${esc(m.student_no)}</span>${m.github ? `<a class="gh" href="${esc(m.github)}" rel="noopener"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>${esc(m.github.replace(/^https?:\/\//, ""))}</a>` : ""}</div>`).join("")}</div>
      <p class="small muted">Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği dersi, Proje 1.2: Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru. Kategori: Arama Motoru Geliştirme.</p>
      <p>Kaynak kod: ${(meta.repos || [meta.github]).map((u) => `<a href="${esc(u)}" rel="noopener">${esc(u.replace("https://", ""))}</a>`).join(" ve ")}</p>
    </section>
    <section class="section">
      <h2>Skor nasıl hesaplanıyor?</h2>
      <div class="big-formula"><span>skor(d, q) = Σ<sub>i</sub> g<sub>i</sub> · s<sub>i</sub>(d, q)</span><span class="note">g<sub>i</sub> i. bölgenin ağırlığı (toplamları 1), s<sub>i</sub> sorgunun o bölgeyle eşleşme derecesi (0 ile 1 arası)</span></div>
      <div class="zone-key">${ZONES.map((z, i) => `<div style="border-top-color:var(--z-${z})"><b>${ZONE_TR[z]}, varsayılan ${num(meta.default_weights[i], 1)}</b><span>${ZONE_INFO[z]}</span></div>`).join("")}</div>
      <p class="text">Eşleşme derecesi üç yolla hesaplanabilir: sorgu kelimelerinden kaçının bölgede geçtiğinin oranı (varsayılan), bütün kelimeler bölgede geçiyorsa 1 olan Boolean eşleşme ve TF-IDF kosinüs benzerliği. Dördüncü seçenek BM25F, bölgeli belgeler için geliştirilmiş bir sıralama yöntemidir: bölge ağırlıkları terim frekanslarını güçlendirir, frekanslar bölgeler üzerinden toplandıktan sonra doyurulur. Kategori, fiyat ve puan filtreleri skoru değiştirmez; yalnızca aday ürünleri daraltır.</p>
      <p class="text">Aramayı tek bir bölgeyle sınırlamak için kelimenin önüne bölge adı yazılır: <code>marka:apple kılıf</code> yalnızca markası Apple olan ürünlerde kılıf arar, <code>açıklama:"su geçirmez" mont</code> ise “su geçirmez” ifadesini yalnızca açıklamada arar. Bölge adları başlık, marka, açıklama ve yorumdur; arama kutusu yazarken bunları önerir.</p>
      <p class="text">Metin ve sorgular aynı ön işlemeden geçer: Türkçe'ye uygun küçük harf, durak kelimeler, yalnızca çekim eklerini atan hafif bir kök bulucu ve aksan normalizasyonu. Böylece “ayakkabısı” ile “ayakkabı” eşleşir, “kablosuz” ile “kablolu” karışmaz, “akilli saat” yazan kullanıcı da sonuç bulur. Dizinde olmayan kelimeler için k-gram dizini ve düzenleme mesafesiyle yazım önerisi yapılır.</p>
    </section>
    <section class="section">
      <h2>Bu sitede neler var?</h2>
      <ul class="page-list">
        <li><a href="#/">Ara</a><span>Yazdıkça sonuçlar, bölgede arama, kategori sayıları, fiyat ve puan filtreleri, bölge ağırlıkları ve dört eşleşme yöntemi, ürün detayında skorun bölge bölge dökümü ve iki ayarı yan yana karşılaştırma.</span></li>
        <li><a href="#/deneyler">Deneyler</a><span>Seçtiğiniz ağırlıkların 33 test sorgusundaki başarımı ve rapordaki bütün deney sonuçları.</span></li>
        <li><a href="#/dizin">Dizin</a><span>Bölgesel ters dizin, sözlük, ürün kataloğu ve alakalılık etiketleri.</span></li>
      </ul>
      <p class="small muted">Arama motoru şu anda ${engine.mode === "server" ? "bilgisayarınızdaki Python sunucusunda" : "tarayıcınızda, Pyodide ile"} çalışıyor; iki durumda da aynı Python kodu kullanılır.</p>
    </section>
    <section class="section">
      <h2>Bilgisayarda çalıştırma</h2>
      <pre><code>git clone ${esc(meta.github)}.git
cd zone-search-eticaret
pip install -r requirements.txt
python server.py              <span class="c"># siteyi http://localhost:8000 adresinde açar</span>
python cli.py "kablosuz kulaklık" --explain
python experiments.py         <span class="c"># bütün deneyler, tablolar ve grafikler</span>
python -m pytest              <span class="c"># birim testleri</span></code></pre>
    </section>
  </div></div>`;
}

// ================================================================ başlangıç
async function main() {
  const boot = $("#boot");
  const bootTimer = setTimeout(() => { boot.hidden = false; }, 400);
  try {
    engine = await createEngine((v, text) => {
      boot.hidden = false;
      $("#boot-progress").style.width = `${Math.round(v * 100)}%`;
      $("#boot-text").textContent = `${text}…`;
    });
    meta = await engine.call("meta");
  } catch (err) {
    clearTimeout(bootTimer);
    boot.hidden = false;
    $("#boot-text").innerHTML = `<span class="error-box" style="display:block">Arama motoru başlatılamadı: ${esc(err.message)}</span>`;
    setStatus("Motor başlatılamadı", false);
    return;
  }
  clearTimeout(bootTimer);
  boot.hidden = true;
  setStatus(engine.label);
  $("#footer-team").textContent = meta.team.map((m) => `${m.name} (${m.student_no})`).join(", ");
  document.addEventListener("focusin", (e) => { if (!e.target.closest("#drawer")) lastFocus = e.target; });

  window.addEventListener("resize", debounce(moveNavInk, 120));
window.addEventListener("hashchange", route);
  document.addEventListener("click", (e) => { if (e.target.closest("[data-close-drawer]")) closeDrawer(); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
    if (e.key === "Tab" && $("#drawer").getAttribute("aria-hidden") === "false") {
      const f = $$("#drawer button, #drawer a[href], #drawer [tabindex]:not([tabindex='-1'])");
      if (f.length && e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f.at(-1).focus(); }
      else if (f.length && !e.shiftKey && document.activeElement === f.at(-1)) { e.preventDefault(); f[0].focus(); }
    }
    if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      const q = $("#q"); if (q) { e.preventDefault(); q.focus(); q.select(); }
    }
  });
  route();
}

main();
