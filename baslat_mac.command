#!/bin/bash
# macOS: çift tıklayarak çalıştırın.
# İlk çalıştırmada sanal ortam (.venv) kurulur ve bağımlılıklar yüklenir (birkaç dakika sürebilir).
# Sonraki çalıştırmalarda uygulama doğrudan açılır.

cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 bulunamadı. https://www.python.org/downloads/ adresinden Python 3.9 veya üzerini kurun."
  read -r -p "Kapatmak için Enter'a basın..."
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "Sanal ortam kuruluyor..."
  python3 -m venv .venv || { read -r -p "Sanal ortam kurulamadı. Enter..."; exit 1; }
fi

if [ ! -f ".venv/.kurulum_tamam" ]; then
  echo "Bağımlılıklar yükleniyor..."
  .venv/bin/python -m pip install --upgrade pip >/dev/null
  .venv/bin/python -m pip install -r requirements.txt || { read -r -p "Yükleme başarısız. Enter..."; exit 1; }
  touch .venv/.kurulum_tamam
fi

echo "Uygulama açılıyor: http://localhost:8501  (kapatmak için bu pencerede Ctrl+C)"
.venv/bin/python -m streamlit run app.py --server.headless false
