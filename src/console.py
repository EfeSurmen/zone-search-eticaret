"""Konsol çıktısı yardımcıları."""

import sys


def use_utf8() -> None:
    """
    Çıktı UTF-8 değilse UTF-8'e geçirir.

    Windows'ta çıktı bir dosyaya ya da başka bir programa yönlendirildiğinde Python
    sistemin eski kod sayfasını (ör. cp1252) kullanır; bu kod sayfasında olmayan
    "ı", "ş" gibi harfler yazdırılırken program hata verir. Konsola doğrudan yazarken
    Python zaten UTF-8 kullandığı için orada bir şey değişmez.
    """
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if encoding != "utf8" and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):  # pragma: no cover - akış yeniden yapılandırılamıyorsa
                pass
