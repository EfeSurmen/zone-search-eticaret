"""GitHub Pages sürümü src/ modüllerini web/worker.mjs içindeki listeden yükler.

webapi.py'nin (dolaylı olarak) içe aktardığı her modül bu listede olmalıdır; yoksa
site tarayıcıda "No module named ..." hatasıyla açılmaz.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _worker_files():
    text = (ROOT / "web" / "worker.mjs").read_text(encoding="utf-8")
    block = text[text.index("const FILES"):text.index("];")]
    return set(re.findall(r'"([^"]+)"', block))


def _local_imports(module):
    src = (ROOT / "src" / f"{module}.py").read_text(encoding="utf-8")
    return set(re.findall(r"^from \.(\w+) import", src, flags=re.M))


def test_worker_bütün_bağımlılıkları_yükler():
    needed, todo = set(), ["webapi", "__init__"]
    while todo:
        m = todo.pop()
        if m in needed:
            continue
        needed.add(m)
        todo.extend(_local_imports(m))
    files = _worker_files()
    missing = sorted(m for m in needed if f"src/{m}.py" not in files)
    assert not missing, f"web/worker.mjs listesinde eksik modüller: {missing}"


def test_worker_listesindeki_dosyalar_var():
    for f in _worker_files():
        assert (ROOT / f).is_file(), f
