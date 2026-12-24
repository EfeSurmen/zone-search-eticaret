#!/bin/bash
# macOS ve Linux: çift tıklayarak (ya da ./baslat_mac.command ile) siteyi açar.
# Kurulum gerekmez: site yalnızca Python'un standart kütüphanesini kullanır.

cd "$(dirname "$0")" || exit 1

PY=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
    PY="$cand"
    break
  fi
done

if [ -z "$PY" ]; then
  echo "Python 3.9 veya üzeri bulunamadı. https://www.python.org/downloads/ adresinden kurup tekrar deneyin."
  read -r -p "Kapatmak için Enter'a basın..."
  exit 1
fi

"$PY" server.py
status=$?
if [ $status -ne 0 ]; then
  read -r -p "Site kapandı (çıkış kodu $status). Kapatmak için Enter'a basın..."
fi
