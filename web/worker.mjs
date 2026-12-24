// Sunucu olmadığında (GitHub Pages) arama motorunu tarayıcıda çalıştıran Web Worker.
// src/ altındaki Python modülleri ve data/ altındaki katalog Pyodide'in sanal dosya
// sistemine kopyalanır; ardından src/webapi.py içindeki WebAPI.dispatch çağrılır.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const FILES = [
  "src/__init__.py",
  "src/preprocessor.py",
  "src/parametric_index.py",
  "src/zone_indexer.py",
  "src/search_engine.py",
  "src/evaluator.py",
  "src/query_parser.py",
  "src/spelling.py",
  "src/webapi.py",
  "data/products.json",
  "data/test_queries.json",
];
const BASE = new URL("../", import.meta.url);
const progress = (value, text) => self.postMessage({ type: "progress", value, text });

let dispatch = null;

async function boot() {
  progress(0.05, "Python çalışma ortamı indiriliyor");
  const pyodide = await loadPyodide();
  progress(0.7, "Proje dosyaları yükleniyor");
  for (const dir of ["/app", "/app/src", "/app/data"]) pyodide.FS.mkdirTree(dir);
  const texts = await Promise.all(
    FILES.map(async (f) => {
      const r = await fetch(new URL(f, BASE));
      if (!r.ok) throw new Error(`${f} indirilemedi (${r.status})`);
      return [f, await r.text()];
    })
  );
  for (const [f, t] of texts) pyodide.FS.writeFile(`/app/${f}`, t, { encoding: "utf8" });
  progress(0.85, "Dizin kuruluyor");
  pyodide.runPython(`
import sys
from pathlib import Path
sys.path.insert(0, "/app")
from src.webapi import WebAPI
_api = WebAPI(Path("/app"))
`);
  dispatch = pyodide.globals.get("_api").dispatch;
  progress(1, "Hazır");
  self.postMessage({ type: "ready" });
}

const booting = boot().catch((err) => self.postMessage({ type: "fatal", error: String(err?.message || err) }));

self.onmessage = async (e) => {
  await booting;
  const { id, method, params } = e.data;
  let result;
  try {
    result = dispatch(method, params);
  } catch (err) {
    result = JSON.stringify({ ok: false, error: String(err?.message || err) });
  }
  self.postMessage({ id, result });
};
