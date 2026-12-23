// Deney grafikleri: bağımlılıksız, SVG ile çizilen, animasyonlu ve etkileşimli grafikler.
// Her grafik kartın gerçek genişliğinde çizilir (yazılar keskin kalır), ekrana girince
// büyüyerek açılır, sekme değişince değerler yumuşak geçişle yeni yerine kayar.

const NS = "http://www.w3.org/2000/svg";
const INK = "#171a21", MUTED = "#5f6a7a", GRID = "#e9ecf1";
const EMPH = "#3245a8", SOFT = "#b4bde3";
export const ZONE_COLORS = { title: "#3245a8", brand: "#0a8f84", description: "#b7791f", review: "#b23a6b" };
const UP = "#3245a8", DOWN = "#b23a6b";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const ease = (t) => 1 - Math.pow(1 - t, 3);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const fmt = {
  n3: (v) => Number(v).toFixed(3),
  n2: (v) => Number(v).toFixed(2),
  pct: (v) => `%${Number(v).toFixed(1)}`,
  ms: (v) => (v < 10 ? `${Number(v).toFixed(2)} ms` : `${Math.round(v)} ms`),
};

// eksen etiketi: gereksiz sıfırlar atılır (0.200 → 0.2)
const tick = (format, t) => (format === fmt.pct ? `%${+t.toFixed(2)}` : format === fmt.ms ? `${+t.toFixed(2)} ms` : String(+Number(t).toFixed(3)));
// sığmayan satır adı kısaltılır; tam adı ipucunda görünür
const fit = (text, px, size = 12) => { const max = Math.floor(px / (size * 0.54)); return text.length > max ? text.slice(0, Math.max(1, max - 1)).trimEnd() + "…" : text; };

// "güzel" eksen adımları
function niceTicks(lo, hi, n = 5) {
  const span = hi - lo || 1;
  const step0 = span / n, mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n) || mag * 10;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-6; v += step) out.push(+v.toFixed(10));
  return out;
}

// sıralı tek renk ölçeği (açık → koyu çivit)
function seq(t) {
  const stops = [[238, 241, 251], [125, 142, 240], [50, 69, 168], [27, 36, 82]];
  const x = clamp(t, 0, 1) * (stops.length - 1), i = Math.min(Math.floor(x), stops.length - 2), f = x - i;
  const c = stops[i].map((a, k) => Math.round(a + (stops[i + 1][k] - a) * f));
  return `rgb(${c.join(",")})`;
}

// ---------------------------------------------------------------- kart iskeleti
// spec: { title, note, tabs:[{key,label}], png, table:{head, rows}, height(w, tab), draw(ctx), values(tab), init(tab) }
export function chartCard(spec) {
  const id = `ch-${Math.random().toString(36).slice(2, 8)}`;
  return {
    id,
    html: `<figure class="chart-card" id="${id}">
      <figcaption class="chart-head">
        <h3>${esc(spec.title)}</h3>
        ${spec.tabs && spec.tabs.length > 1 ? `<div class="chart-tabs" role="tablist" aria-label="${esc(spec.title)} için ölçüt">${spec.tabs.map((t, i) =>
          `<button type="button" role="tab" aria-selected="${i === 0}" data-tab="${esc(t.key)}">${esc(t.label)}</button>`).join("")}</div>` : ""}
      </figcaption>
      <div class="chart-plot" role="img" aria-label="${esc(spec.title)}"></div>
      <div class="chart-tip" role="status" aria-live="polite" hidden></div>
      <div class="chart-foot">
        ${spec.note ? `<p>${spec.note}</p>` : ""}
        <div class="chart-actions">
          ${spec.table ? `<button type="button" class="link-btn" data-act="table" aria-expanded="false">Tablo</button>` : ""}
          ${spec.png ? `<button type="button" class="link-btn" data-act="png" data-fig="${esc(spec.png)}" data-cap="${esc(spec.title)}">Rapordaki görsel</button>` : ""}
        </div>
      </div>
      <div class="chart-table" hidden></div>
    </figure>`,
    spec,
  };
}

// kartı canlandır: ekrana girince giriş animasyonu, sekme geçişleri, ipucu, yeniden boyutlanma
export function mountChart(card) {
  const root = document.getElementById(card.id);
  if (!root) return;
  const spec = card.spec, plot = root.querySelector(".chart-plot"), tip = root.querySelector(".chart-tip");
  let tab = spec.tabs ? spec.tabs[0].key : null;
  let cur = null, raf = 0, progress = 0, width = 0, started = false;

  const target = () => spec.values(tab);
  const render = (vals, p) => {
    width = plot.clientWidth || 600;
    const h = spec.height(width, tab);
    plot.innerHTML = `<svg viewBox="0 0 ${width} ${h}" width="${width}" height="${h}" xmlns="${NS}">${spec.draw({ w: width, h, vals, p, tab })}</svg>`;
  };
  const animate = (from, to, dur = 750, fromP = progress) => {
    cancelAnimationFrame(raf);
    if (reduced()) { cur = to; progress = 1; render(to, 1); return; }
    const t0 = performance.now();
    const step = (now) => {
      const k = clamp((now - t0) / dur, 0, 1), e = ease(k);
      cur = from.map((a, i) => a + ((to[i] ?? a) - a) * e);
      progress = fromP + (1 - fromP) * e;
      render(cur, progress);
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
  };

  // ilk çizim: başlangıç değerleriyle (çubuklar sıfırda), ekrana girince büyür
  cur = spec.init ? spec.init(tab) : target().map(() => 0);
  render(cur, 0);
  const io = new IntersectionObserver((en) => {
    if (en.some((e) => e.isIntersecting) && !started) { started = true; animate(cur, target(), 1000, 0); io.disconnect(); }
  }, { threshold: 0.35 });
  io.observe(root);

  root.querySelectorAll(".chart-tabs button").forEach((b) => b.addEventListener("click", () => {
    root.querySelectorAll(".chart-tabs button").forEach((x) => x.setAttribute("aria-selected", x === b));
    tab = b.dataset.tab;
    tip.hidden = true;
    if (!started) { started = true; io.disconnect(); }
    const next = target();
    animate(cur.length === next.length ? cur : next.map(() => 0), next, 650, 1);
    if (!root.querySelector(".chart-table").hidden) fillTable();
  }));

  // ipucu: veri noktaları data-tip taşır; çizgilerde en yakın x aranır
  const showTip = (html, x, y) => {
    tip.innerHTML = html; tip.hidden = false;
    const r = plot.getBoundingClientRect(), tw = tip.offsetWidth;
    tip.style.left = `${clamp(x - r.left - tw / 2, 0, r.width - tw)}px`;
    tip.style.top = `${Math.max(4, y - r.top + plot.offsetTop - tip.offsetHeight - 12)}px`;
  };
  plot.addEventListener("pointermove", (e) => {
    if (spec.hover) {
      const r = plot.getBoundingClientRect();
      const res = spec.hover({ x: e.clientX - r.left, y: e.clientY - r.top, w: width, vals: cur, tab });
      if (res) { if (progress >= 1) render(cur, progress); showTip(res.html, r.left + res.x, r.top + res.y); setHover(res.key); return; }
      if (progress >= 1) render(cur, progress);
    } else {
      const t = e.target.closest("[data-tip]");
      if (t) { const b = t.getBoundingClientRect(); showTip(t.dataset.tip, b.left + b.width / 2, b.top); setHover(t.dataset.key); return; }
    }
    tip.hidden = true; setHover(null);
  });
  plot.addEventListener("pointerleave", () => { tip.hidden = true; setHover(null); if (spec.leave) { spec.leave(); if (progress >= 1) render(cur, progress); } });
  let hoverKey = null;
  function setHover(k) {
    if (k === hoverKey) return;
    hoverKey = k;
    plot.querySelectorAll("[data-key]").forEach((el) => el.classList.toggle("dim", k !== null && el.dataset.key !== k));
  }

  // tablo görünümü
  function fillTable() {
    const t = spec.table(tab);
    root.querySelector(".chart-table").innerHTML = `<div class="table-wrap"><table><thead><tr>${t.head.map((h, i) => `<th class="${i ? "num" : ""}">${esc(h)}</th>`).join("")}</tr></thead>
      <tbody>${t.rows.map((r) => `<tr>${r.map((c, i) => `<td class="${i ? "num" : ""}">${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
  }
  root.querySelector('[data-act="table"]')?.addEventListener("click", (e) => {
    const box = root.querySelector(".chart-table"), open = box.hidden;
    if (open) fillTable();
    box.hidden = !open; e.target.setAttribute("aria-expanded", open);
    e.target.textContent = open ? "Tabloyu gizle" : "Tablo";
  });

  const ro = new ResizeObserver(() => { if (Math.abs(plot.clientWidth - width) > 2 && cur) render(cur, progress); });
  ro.observe(plot);
}

// ---------------------------------------------------------------- yatay çubuk
// rows(tab) → [{label, value, low?, high?, emph?}]; domain(tab) → [lo, hi]
export function hbar({ title, note, tabs, png, rows, domain, format = fmt.n3, formatBy = null, unit = "" }) {
  const F = (tab) => (formatBy ? formatBy(tab) : format);
  const ROW = 30, TOP = 8, AXIS = 24;
  const labelW = (w) => Math.min(250, Math.round(w * 0.42));
  return chartCard({
    title, note, tabs, png,
    height: (w, tab) => TOP + rows(tab).length * ROW + AXIS,
    values: (tab) => rows(tab).map((r) => r.value),
    init: (tab) => rows(tab).map(() => domain(tab)[0]),
    table: (tab) => ({
      head: ["", tabs ? tabs.find((t) => t.key === tab).label : title, ...(rows(tab).some((r) => r.low !== undefined) ? ["%95 GA"] : [])],
      rows: rows(tab).map((r) => [r.label, F(tab)(r.value), ...(r.low !== undefined ? [`${F(tab)(r.low)}–${F(tab)(r.high)}`] : [])]),
    }),
    draw: ({ w, h, vals, p, tab }) => {
      const format = F(tab);
      const rs = rows(tab), [lo, hi] = domain(tab), L = labelW(w), R = w - 62;
      const X = (v) => L + ((v - lo) / (hi - lo)) * (R - L);
      const ticks = niceTicks(lo, hi, w < 420 ? 3 : 5);
      let s = ticks.map((t) => `<line x1="${X(t)}" x2="${X(t)}" y1="${TOP - 4}" y2="${h - AXIS + 4}" stroke="${GRID}"/>
        <text x="${X(t)}" y="${h - 6}" text-anchor="middle" class="ax">${tick(format, t)}${unit}</text>`).join("");
      rs.forEach((r, i) => {
        const y = TOP + i * ROW + ROW / 2, v = vals[i] ?? lo, x = X(clamp(v, lo, hi));
        const bh = 14, col = r.emph ? EMPH : SOFT;
        const ci = r.low !== undefined && p > 0.6
          ? `<g opacity="${clamp((p - 0.6) / 0.4, 0, 1)}"><line x1="${X(r.low)}" x2="${X(r.high)}" y1="${y}" y2="${y}" stroke="${INK}" stroke-width="1.5"/>
             <line x1="${X(r.low)}" x2="${X(r.low)}" y1="${y - 5}" y2="${y + 5}" stroke="${INK}" stroke-width="1.5"/><line x1="${X(r.high)}" x2="${X(r.high)}" y1="${y - 5}" y2="${y + 5}" stroke="${INK}" stroke-width="1.5"/></g>` : "";
        const bw = Math.max(0, x - L), rad = Math.min(4, bw / 2);
        s += `<g data-key="${i}" data-tip="${esc(`<b>${esc(r.label)}</b><br>${format(r.value)}${unit}${r.low !== undefined ? `<br><span>%95 GA ${format(r.low)}–${format(r.high)}</span>` : ""}`)}">
          <rect x="0" y="${y - ROW / 2}" width="${w}" height="${ROW}" fill="transparent"/>
          <text x="${L - 10}" y="${y + 4}" text-anchor="end" class="lb${r.emph ? " em" : ""}">${esc(fit(r.label, L - 14))}</text>
          <path d="M${L},${y - bh / 2} h${bw - rad} a${rad},${rad} 0 0 1 ${rad},${rad} v${bh - 2 * rad} a${rad},${rad} 0 0 1 -${rad},${rad} h-${bw - rad} z" fill="${col}"/>
          ${ci}
          <text x="${Math.max(x, r.high !== undefined && p > 0.6 ? X(r.high) : x) + 8}" y="${y + 4}" class="val">${format(v)}${unit}</text>
        </g>`;
      });
      return s;
    },
  });
}

// ---------------------------------------------------------------- çizgi
// series(tab) → [{key, label, color, points:[[x,y]], mark?:[x,y]}]; xDomain, yDomain(tab)
export function lines({ title, note, tabs, png, series, xDomain, yDomain, xFormat = fmt.n2, yFormat = fmt.n3, xLabel = "", height = 250, xLog = false }) {
  let hoverX = null;
  const PAD = { l: 50, r: 16, t: 34, b: 38 };
  const flat = (tab) => series(tab).flatMap((s) => s.points.map((pt) => pt[1]));
  return chartCard({
    title, note, tabs, png,
    height: () => height,
    leave: () => { hoverX = null; },
    values: flat,
    init: (tab) => flat(tab).map(() => yDomain(tab)[0]),
    table: (tab) => {
      const ss = series(tab);
      return { head: [xLabel, ...ss.map((s) => s.label)], rows: ss[0].points.map((pt, i) => [xFormat(pt[0]), ...ss.map((s) => yFormat(s.points[i][1]))]) };
    },
    hover: ({ x, y, w, vals, tab }) => {
      const ss = series(tab), [x0, x1] = xDomain;
      const sx = xLog ? (v) => Math.log10(v) : (v) => v;
      const X = (v) => PAD.l + ((sx(v) - sx(x0)) / (sx(x1) - sx(x0))) * (w - PAD.l - PAD.r);
      if (x < PAD.l - 10 || x > w - PAD.r + 10) { hoverX = null; return null; }
      const xs = ss[0].points.map((pt) => pt[0]);
      let best = 0; xs.forEach((v, i) => { if (Math.abs(X(v) - x) < Math.abs(X(xs[best]) - x)) best = i; });
      let k = 0; const rows = ss.map((s) => { const off = ss.slice(0, ss.indexOf(s)).reduce((a, q) => a + q.points.length, 0); k = off; return `<i style="background:${s.color}"></i>${esc(s.label)} <b>${yFormat(vals[off + best])}</b>`; });
      hoverX = best;
      return { x: X(xs[best]), y: Math.max(PAD.t + 40, y - 14), html: `<b>${esc(xLabel)} ${xFormat(xs[best])}</b><br>${rows.join("<br>")}`, key: null, crossX: best };
    },
    draw: ({ w, h, vals, p, tab }) => {
      const ss = series(tab), [x0, x1] = xDomain, [y0, y1] = yDomain(tab);
      const sx = xLog ? (v) => Math.log10(v) : (v) => v;
      const X = (v) => PAD.l + ((sx(v) - sx(x0)) / (sx(x1) - sx(x0))) * (w - PAD.l - PAD.r);
      const Y = (v) => h - PAD.b - ((v - y0) / (y1 - y0)) * (h - PAD.t - PAD.b);
      const clip = `cl${Math.round(w)}${title.length}`;
      let s = `<defs><clipPath id="${clip}"><rect x="0" y="0" width="${PAD.l + (w - PAD.l) * p + 4}" height="${h}"/></clipPath></defs>`;
      s += niceTicks(y0, y1, 5).map((t) => `<line x1="${PAD.l}" x2="${w - PAD.r}" y1="${Y(t)}" y2="${Y(t)}" stroke="${GRID}"/><text x="${PAD.l - 8}" y="${Y(t) + 4}" text-anchor="end" class="ax">${tick(yFormat === fmt.ms ? fmt.ms : (Number(t) > 2 ? fmt.pct : null), t)}</text>`).join("");
      let lx = PAD.l;
      if (ss.length > 1) ss.forEach((se) => { s += `<rect x="${lx}" y="10" width="14" height="3" rx="1.5" fill="${se.color}"/><text x="${lx + 20}" y="16" class="lb">${esc(se.label)}</text>`; lx += 26 + se.label.length * 6.4; });
      if (hoverX !== null && ss[0].points[hoverX]) { const hx = X(ss[0].points[hoverX][0]); s += `<line x1="${hx}" x2="${hx}" y1="${PAD.t - 4}" y2="${h - PAD.b}" stroke="#c3c8d2" stroke-width="1"/>`; }
      const xt = xLog ? ss[0].points.map((pt) => pt[0]) : niceTicks(x0, x1, w < 420 ? 4 : 6);
      s += xt.map((t) => `<text x="${X(t)}" y="${h - PAD.b + 18}" text-anchor="middle" class="ax">${xFormat(t)}</text>`).join("");
      s += `<text x="${w - PAD.r}" y="${h - 4}" text-anchor="end" class="ax">${esc(xLabel)}</text>`;
      let off = 0;
      s += `<g clip-path="url(#${clip})">`;
      ss.forEach((se) => {
        const pts = se.points.map((pt, i) => [X(pt[0]), Y(vals[off + i] ?? y0)]);
        s += `<g data-key="${esc(se.key)}"><path d="M${pts.map((q) => q.join(",")).join("L")}" fill="none" stroke="${se.color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
        if (se.mark) {
          const mi = se.points.findIndex((pt) => Math.abs(pt[0] - se.mark) < 1e-9);
          if (mi >= 0) s += `<circle cx="${pts[mi][0]}" cy="${pts[mi][1]}" r="5" fill="${se.color}" stroke="#fff" stroke-width="2"/>`;
        }
        if (se.dots) s += pts.map((q) => `<circle cx="${q[0]}" cy="${q[1]}" r="4" fill="${se.color}" stroke="#fff" stroke-width="2"/>`).join("");
        s += `</g>`;
        off += se.points.length;
      });
      s += `</g>`;
      return s;
    },
  });
}

// ---------------------------------------------------------------- ısı haritası (ızgara arama)
// cells: [{i, j, value, label}], n: ızgara boyu, marks: [{i, j, text}]
export function heatmap({ title, note, png, cells, n, xName, yName, domain, marks = [], format = fmt.n3 }) {
  return chartCard({
    title, note, png,
    height: (w) => Math.min(w * 0.78, 330),
    values: () => cells.map((c) => c.value),
    init: () => cells.map((c) => c.value),
    table: () => ({ head: [`${yName} / ${xName}`, "En iyi NDCG@3"], rows: cells.map((c) => [c.label, format(c.value)]) }),
    draw: ({ w, h, p }) => {
      const PADL = 44, PADB = 36, size = Math.min((w - PADL - 110) / n, (h - PADB - 6) / n), gap = 2;
      const ox = PADL, oy = 6;
      const [lo, hi] = domain;
      let s = "";
      for (let k = 0; k < n; k++) {
        const t = (k / (n - 1)).toFixed(1);
        if (k % 2 === 0) {
          s += `<text x="${ox + k * size + size / 2}" y="${oy + n * size + 16}" text-anchor="middle" class="ax">${t}</text>`;
          s += `<text x="${ox - 8}" y="${oy + (n - 1 - k) * size + size / 2 + 4}" text-anchor="end" class="ax">${t}</text>`;
        }
      }
      s += `<text x="${ox + (n * size) / 2}" y="${h - 2}" text-anchor="middle" class="ax">${esc(xName)} ağırlığı</text>`;
      s += `<text transform="translate(12 ${oy + (n * size) / 2}) rotate(-90)" text-anchor="middle" class="ax">${esc(yName)} ağırlığı</text>`;
      cells.forEach((c) => {
        const delay = (c.i + c.j) / (2 * n);
        const o = clamp((p - delay * 0.6) / 0.4, 0, 1);
        const t = (c.value - lo) / (hi - lo);
        s += `<rect data-key="c${c.i}-${c.j}" data-tip="${esc(`<b>${esc(c.label)}</b><br>En iyi NDCG@3 ${format(c.value)}`)}" x="${ox + c.i * size + gap / 2}" y="${oy + (n - 1 - c.j) * size + gap / 2}" width="${size - gap}" height="${size - gap}" rx="3" fill="${seq(t)}" opacity="${o}" style="transform-origin:${ox + c.i * size + size / 2}px ${oy + (n - 1 - c.j) * size + size / 2}px;transform:scale(${0.6 + 0.4 * o})"/>`;
      });
      marks.forEach((m) => {
        const cx = ox + m.i * size + size / 2, cy = oy + (n - 1 - m.j) * size + size / 2;
        s += `<g opacity="${clamp((p - 0.7) / 0.3, 0, 1)}" pointer-events="none"><circle cx="${cx}" cy="${cy}" r="${Math.max(4, size * 0.18)}" fill="#fff" stroke="${INK}" stroke-width="2"/>
          <text x="${ox + n * size + 14}" y="${cy + 4}" class="lb">${esc(m.text)}</text>
          <line x1="${cx + size * 0.2}" x2="${ox + n * size + 10}" y1="${cy}" y2="${cy}" stroke="${MUTED}" stroke-width="1"/></g>`;
      });
      // renk açıklaması
      const lx = ox + n * size + 14, ly = oy + 4, lh = Math.min(120, n * size * 0.5);
      for (let k = 0; k < 20; k++) s += `<rect x="${lx}" y="${ly + (k * lh) / 20}" width="10" height="${lh / 20 + 0.5}" fill="${seq(1 - k / 19)}"/>`;
      s += `<text x="${lx + 16}" y="${ly + 9}" class="ax">${format(hi)}</text><text x="${lx + 16}" y="${ly + lh}" class="ax">${format(lo)}</text>`;
      return s;
    },
  });
}

// ---------------------------------------------------------------- sorgu bazında fark (halter)
// data(tab) → [{id, query, base, value}]; sıralama farka göre
export function dumbbell({ title, note, tabs, png, data, baseLabel, format = fmt.n3, height = 250 }) {
  const PAD = { l: 40, r: 10, t: 12, b: 30 };
  const order = (tab) => data(tab).map((d, k) => ({ ...d, k })).sort((a, b) => (a.value - a.base) - (b.value - b.base) || a.id.localeCompare(b.id));
  // değerler: her sorgu için [x sırası, değer]
  const vals = (tab) => { const o = order(tab), pos = new Map(o.map((d, r) => [d.k, r])); return data(tab).flatMap((d, k) => [pos.get(k), d.value]); };
  return chartCard({
    title, note, tabs, png,
    height: () => height,
    values: vals,
    init: (tab) => { const v = vals(tab); return v.map((x, i) => (i % 2 ? data(tab)[(i - 1) / 2].base : x)); },
    table: (tab) => ({ head: ["Sorgu", baseLabel, tabs.find((t) => t.key === tab).label, "Fark"], rows: order(tab).map((d) => [`${d.id} ${d.query}`, format(d.base), format(d.value), (d.value - d.base >= 0 ? "+" : "") + format(d.value - d.base)]) }),
    draw: ({ w, h, vals: v, tab }) => {
      const ds = data(tab), n = ds.length;
      const X = (r) => PAD.l + ((r + 0.5) / n) * (w - PAD.l - PAD.r);
      const Y = (y) => h - PAD.b - y * (h - PAD.t - PAD.b);
      let s = [0, 0.25, 0.5, 0.75, 1].map((t) => `<line x1="${PAD.l}" x2="${w - PAD.r}" y1="${Y(t)}" y2="${Y(t)}" stroke="${GRID}"/><text x="${PAD.l - 8}" y="${Y(t) + 4}" text-anchor="end" class="ax">${t}</text>`).join("");
      let up = 0, down = 0;
      ds.forEach((d, k) => {
        const x = X(v[2 * k]), y1 = Y(d.base), y2 = Y(v[2 * k + 1]), diff = d.value - d.base;
        if (diff > 1e-9) up++; else if (diff < -1e-9) down++;
        const col = diff > 1e-9 ? UP : diff < -1e-9 ? DOWN : "#c3c8d2";
        s += `<g data-key="q${k}" data-tip="${esc(`<b>${esc(d.id)}</b> ${esc(d.query)}<br>${esc(baseLabel)} ${format(d.base)} → ${format(d.value)}`)}">
          <rect x="${x - (w - PAD.l - PAD.r) / n / 2}" y="${PAD.t}" width="${(w - PAD.l - PAD.r) / n}" height="${h - PAD.t - PAD.b}" fill="transparent"/>
          <line x1="${x}" x2="${x}" y1="${y1}" y2="${y2}" stroke="${col}" stroke-width="2"/>
          <circle cx="${x}" cy="${y1}" r="3.5" fill="#fff" stroke="#9aa2b0" stroke-width="1.5"/>
          <circle cx="${x}" cy="${y2}" r="4" fill="${col}" stroke="#fff" stroke-width="1.5"/></g>`;
      });
      s += `<text x="${PAD.l}" y="${h - 8}" class="ax">${down} sorgu kötüleşti</text><text x="${w - PAD.r}" y="${h - 8}" text-anchor="end" class="ax">${up} sorgu iyileşti</text>`;
      return s;
    },
  });
}
