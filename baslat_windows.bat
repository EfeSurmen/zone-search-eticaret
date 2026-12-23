@echo off
REM Windows: cift tiklayarak siteyi acar.
REM Kurulum gerekmez: site yalnizca Python'un standart kutuphanesini kullanir.
chcp 65001 >nul
cd /d "%~dp0"

set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1 && set "PY=python"
if not defined PY python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1 && set "PY=python3"

if not defined PY (
  echo Python 3.9 veya uzeri bulunamadi. https://www.python.org/downloads/ adresinden kurun.
  echo Kurulumda "Add python.exe to PATH" kutusunu isaretlemeyi unutmayin.
  pause
  exit /b 1
)

%PY% server.py
pause
