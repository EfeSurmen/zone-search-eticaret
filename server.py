"""
Web sitesini yerel olarak çalıştırır (yalnızca Python standart kütüphanesi).

    python server.py              # http://localhost:8000 adresini tarayıcıda açar
    python server.py --port 9000 --no-browser

Sunucu iki iş yapar:
  * /api/<işlev>?p=<JSON>  ->  src/webapi.py içindeki işlevi çalıştırır, JSON döner
  * diğer adresler         ->  index.html, web/, data/, outputs/, docs/ ve src/ altındaki dosyalar

Aynı index.html GitHub Pages'te açıldığında /api bulunamaz; site bu durumda
arama motorunu Pyodide ile doğrudan tarayıcıda çalıştırır.
"""

import sys

if sys.version_info < (3, 9):
    sys.exit("Bu proje Python 3.9 veya üzerini gerektirir (şu anki sürüm: %s)." % sys.version.split()[0])

import argparse
import logging
import mimetypes
import socket
import threading
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from src.webapi import WebAPI
from src.console import use_utf8

ROOT = Path(__file__).resolve().parent
PUBLIC = ("index.html", "web/", "data/", "outputs/", "docs/", "src/")
# Windows'ta dosya türleri kayıt defterinden okunur ve bazı bilgisayarlarda yanlıştır
# (ör. .js -> text/plain); tarayıcı bu durumda betiği çalıştırmaz. Türler burada sabitlenir.
for _ext, _type in ((".js", "text/javascript"), (".mjs", "text/javascript"), (".css", "text/css"),
                    (".json", "application/json"), (".html", "text/html"), (".svg", "image/svg+xml"),
                    (".png", "image/png"), (".woff2", "font/woff2"), (".csv", "text/csv"),
                    (".pdf", "application/pdf"), (".py", "text/plain")):
    mimetypes.add_type(_type, _ext)

log = logging.getLogger("server")


class Handler(SimpleHTTPRequestHandler):
    api: WebAPI = None  # main() içinde atanır

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, fmt, *args):  # sessiz; yalnızca hataları yaz
        if args and str(args[1]).startswith(("4", "5")):
            log.warning("%s %s", self.address_string(), fmt % args)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _allowed(self, path: str) -> bool:
        rel = unquote(path).lstrip("/") or "index.html"
        return rel.startswith(PUBLIC) and ".." not in rel

    def do_GET(self):
        url = urlparse(self.path)
        if url.path.startswith("/api/"):
            return self._api(url.path[len("/api/"):], parse_qs(url.query).get("p", ["{}"])[0])
        if not self._allowed(url.path):
            return self.send_error(HTTPStatus.NOT_FOUND, "Not found")
        return super().do_GET()

    def do_HEAD(self):
        if not self._allowed(urlparse(self.path).path):
            return self.send_error(HTTPStatus.NOT_FOUND, "Not found")
        return super().do_HEAD()

    def _api(self, method: str, params: str):
        body = self.api.dispatch(method, params).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def free_port(start: int) -> int:
    for port in range(start, start + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise OSError("Boş port bulunamadı.")


def main(argv=None) -> int:
    use_utf8()
    parser = argparse.ArgumentParser(description="Bölgesel ürün arama sitesini yerel olarak çalıştırır.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--no-browser", action="store_true", help="tarayıcıyı otomatik açma")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    Handler.api = WebAPI(ROOT)
    port = free_port(args.port)
    server = ThreadingHTTPServer((args.host, port), Handler)
    url = f"http://{'localhost' if args.host in ('127.0.0.1', '0.0.0.0') else args.host}:{port}/"
    print(f"Site hazır: {url}   (kapatmak için Ctrl+C)")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatıldı.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
