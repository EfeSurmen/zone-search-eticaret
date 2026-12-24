"""
Projenin bu bilgisayarda çalıştığını tek komutla doğrular. Kurulum gerektirmez.

    python kontrol.py

Sırasıyla Python sürümünü, veri dosyalarını, arama motorunu, komut satırı aracını
ve web sitesini (sunucuyu geçici olarak başlatıp sayfaları ve API'yi isteyerek)
dener. Her adımın sonucunu yazar; bir sorun varsa ne yapılacağını söyler.
Deney paketleri (numpy, pandas, ...) kuruluysa onları da ayrıca kontrol eder.
"""

import re
import sys

if sys.version_info < (3, 9):
    sys.exit("Bu proje Python 3.9 veya üzerini gerektirir (şu anki sürüm: %s)." % sys.version.split()[0])

import importlib.util
import json
import socket
import subprocess
import time
import urllib.request
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src.console import use_utf8  # noqa: E402

ok_count = 0
problems = []


def step(name, func):
    global ok_count
    try:
        detail = func()
        ok_count += 1
        print(f"  [tamam]  {name}" + (f": {detail}" if detail else ""))
    except Exception as exc:  # her adımın hatası ayrı raporlanır
        problems.append((name, exc))
        print(f"  [HATA]   {name}: {exc}")


def check_python():
    return sys.version.split()[0]


def check_files():
    needed = ["data/products.json", "data/products.csv", "data/test_queries.json", "index.html",
              "web/app.js", "web/app.css", "web/charts.js", "web/engine.js", "web/worker.mjs",
              "outputs/summary.json", "rapor/Teknik_Proje_Raporu.pdf"]
    missing = [f for f in needed if not (ROOT / f).exists()]
    if missing:
        raise FileNotFoundError("eksik dosya: " + ", ".join(missing))
    return f"{len(needed)} dosya yerinde"


def check_browser_files():
    # GitHub Pages sürümü src/ modüllerini web/worker.mjs içindeki listeden yükler.
    text = (ROOT / "web" / "worker.mjs").read_text(encoding="utf-8")
    listed = set(re.findall(r'"([^"]+)"', text[text.index("const FILES"):text.index("];")]))
    needed, todo = set(), ["webapi", "__init__"]
    while todo:
        m = todo.pop()
        if m not in needed:
            needed.add(m)
            src = (ROOT / "src" / f"{m}.py").read_text(encoding="utf-8")
            todo.extend(re.findall(r"^from \.(\w+) import", src, flags=re.M))
    missing = sorted(f"src/{m}.py" for m in needed if f"src/{m}.py" not in listed)
    missing += sorted(f for f in listed if not (ROOT / f).is_file())
    if missing:
        raise RuntimeError("tarayıcı sürümünde eksik dosya: " + ", ".join(missing))
    return f"{len(listed)} dosya, bütün modüller listede"


def check_engine():
    from src.search_engine import SCORING_MODES, EcommerceSearchEngine
    from src.zone_indexer import ZoneIndexer
    idx = ZoneIndexer()
    idx.load_and_index(ROOT / "data" / "products.json")
    engine = EcommerceSearchEngine(idx)
    for mode in SCORING_MODES:
        if not engine.search("apple iphone 15 pro", scoring=mode, top_k=3):
            raise RuntimeError(f"{mode} modunda sonuç yok")
    if not all(r.brand.lower() == "apple" for r in engine.search("marka:apple", top_k=None)):
        raise RuntimeError("bölgede arama yanlış sonuç verdi")
    return f"{len(idx.products)} ürün, {len(SCORING_MODES)} eşleşme yöntemi, bölgede arama"


def check_cli():
    out = subprocess.run([sys.executable, str(ROOT / "cli.py"), "marka:apple kılıf", "-k", "2"],
                         capture_output=True, timeout=60, env={**_env(), "PYTHONIOENCODING": "utf-8"})
    text = out.stdout.decode("utf-8", "replace")
    if out.returncode != 0 or "P043" not in text:
        raise RuntimeError(out.stderr.decode("utf-8", "replace")[-300:] or text[-300:])
    return "python cli.py çalışıyor"


def _env():
    import os
    return dict(os.environ)


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def check_site():
    port = _free_port()
    proc = subprocess.Popen([sys.executable, str(ROOT / "server.py"), "--port", str(port), "--no-browser"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(base + "/", timeout=1).read()
                break
            except OSError:
                if proc.poll() is not None:
                    raise RuntimeError("sunucu açılamadı: " + proc.stdout.read().decode("utf-8", "replace")[-300:])
                time.sleep(0.1)
        pages = {"/": "text/html", "/web/app.js": "javascript", "/web/app.css": "text/css",
                 "/web/fonts/schibsted-grotesk-latin-wght-normal.woff2": "font/woff2",
                 "/outputs/summary.json": "json"}
        for path, ctype in pages.items():
            with urllib.request.urlopen(base + path, timeout=5) as r:
                got = r.headers.get("Content-Type", "")
                if r.status != 200 or ctype not in got:
                    raise RuntimeError(f"{path}: {r.status} {got}")
        params = quote(json.dumps({"q": "kablosuz kulaklık", "scoring": "bm25f"}))
        with urllib.request.urlopen(f"{base}/api/search?p={params}", timeout=10) as r:
            body = json.loads(r.read().decode("utf-8"))
        if not body.get("ok") or not body["data"]["results"]:
            raise RuntimeError("arama API'si sonuç döndürmedi")
        return f"sunucu, sayfalar ve arama API'si çalışıyor (port {port})"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def check_extras():
    missing = [m for m in ("numpy", "pandas", "scipy", "matplotlib", "pytest")
               if importlib.util.find_spec(m) is None]
    if missing:
        return ("kurulu değil (" + ", ".join(missing) + "). Site ve komut satırı bunlarsız çalışır; "
                "deneyler ve testler için: python -m pip install -r requirements.txt")
    out = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, capture_output=True, timeout=300)
    last = out.stdout.decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
    if out.returncode != 0:
        raise RuntimeError("testler başarısız: " + last[0])
    return "birim testleri: " + last[0]


def main() -> int:
    use_utf8()
    print(f"Proje klasörü: {ROOT}\n")
    step("Python sürümü", check_python)
    step("Dosyalar", check_files)
    step("Tarayıcı sürümü (GitHub Pages)", check_browser_files)
    step("Arama motoru", check_engine)
    step("Komut satırı", check_cli)
    step("Web sitesi", check_site)
    step("Deney paketleri ve testler", check_extras)
    print()
    if problems:
        print(f"{len(problems)} adımda sorun var. Ayrıntı yukarıda.")
        return 1
    print("Her şey çalışıyor. Siteyi açmak için:  python server.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
