// Arama motoruna erişim katmanı.
// 1) Yerel sunucu (python server.py) varsa: /api/<işlev>?p=<JSON>
// 2) Yoksa (GitHub Pages): aynı Python kodu Pyodide ile bir Web Worker içinde çalışır.
// Her iki durumda da call(method, params) aynı JSON yanıtı döndürür.

async function tryServer() {
  try {
    const r = await fetch(`api/meta?p=${encodeURIComponent("{}")}`, { cache: "no-store" });
    if (!r.ok || !(r.headers.get("content-type") || "").includes("json")) return null;
    const body = await r.json();
    if (!body.ok) return null;
    return {
      mode: "server",
      label: "Yerel sunucu",
      async call(method, params = {}) {
        const res = await fetch(`api/${method}?p=${encodeURIComponent(JSON.stringify(params))}`);
        const json = await res.json();
        if (!json.ok) throw new Error(json.error);
        return json.data;
      },
    };
  } catch {
    return null;
  }
}

function workerEngine(onProgress) {
  const worker = new Worker(new URL("./worker.mjs", import.meta.url), { type: "module" });
  const pending = new Map();
  let seq = 0;
  let resolveReady, rejectReady;
  const ready = new Promise((res, rej) => { resolveReady = res; rejectReady = rej; });

  worker.onmessage = (e) => {
    const msg = e.data;
    if (msg.type === "progress") return onProgress?.(msg.value, msg.text);
    if (msg.type === "ready") return resolveReady();
    if (msg.type === "fatal") return rejectReady(new Error(msg.error));
    const p = pending.get(msg.id);
    if (!p) return;
    pending.delete(msg.id);
    const json = JSON.parse(msg.result);
    json.ok ? p.resolve(json.data) : p.reject(new Error(json.error));
  };
  worker.onerror = (e) => rejectReady(new Error(e.message || "Tarayıcı motoru başlatılamadı."));

  return {
    mode: "browser",
    label: "Tarayıcıda (Pyodide)",
    ready,
    async call(method, params = {}) {
      await ready;
      const id = ++seq;
      return new Promise((resolve, reject) => {
        pending.set(id, { resolve, reject });
        worker.postMessage({ id, method, params: JSON.stringify(params) });
      });
    },
  };
}

export async function createEngine(onProgress) {
  const server = await tryServer();
  if (server) return server;
  const engine = workerEngine(onProgress);
  await engine.ready;
  return engine;
}
