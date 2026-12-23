@echo off
REM Windows: cift tiklayarak calistirin.
REM Ilk calistirmada sanal ortam (.venv) kurulur ve bagimliliklar yuklenir (birkac dakika surebilir).
chcp 65001 >nul
cd /d "%~dp0"

set PY=py -3
%PY% --version >nul 2>&1 || set PY=python
%PY% --version >nul 2>&1 || (
  echo Python bulunamadi. https://www.python.org/downloads/ adresinden Python 3.9 veya uzerini kurun.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Sanal ortam kuruluyor...
  %PY% -m venv .venv || (echo Sanal ortam kurulamadi. & pause & exit /b 1)
)

if not exist ".venv\.kurulum_tamam" (
  echo Bagimliliklar yukleniyor...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || (echo Yukleme basarisiz. & pause & exit /b 1)
  type nul > ".venv\.kurulum_tamam"
)

echo Uygulama aciliyor: http://localhost:8501  (kapatmak icin bu pencerede Ctrl+C)
".venv\Scripts\python.exe" -m streamlit run app.py --server.headless false
pause
