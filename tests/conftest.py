"""Testler hangi klasörden çalıştırılırsa çalıştırılsın veri dosyalarını bulsun."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
