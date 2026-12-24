"""
İki sıralama yapılandırmasının sorgu bazlı skorlarını karşılaştıran
istatistiksel anlamlılık testleri.

Aynı sorgu kümesi her iki yapılandırmada da çalıştırıldığı için gözlemler
eşleştirilmiştir (paired). Bu yüzden:
  * Eşleştirilmiş t-testi  : farkların ortalaması sıfırdan farklı mı?
  * Wilcoxon işaretli sıra : normallik varsaymayan parametrik olmayan karşılığı
Ayrıca rastgele permütasyon (randomization) testi de verilir; IR değerlendirmesinde
(Smucker vd. 2007) küçük sorgu kümeleri için önerilen yöntemdir.
"""

from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np


@dataclass
class PairedTestResult:
    mean_a: float
    mean_b: float
    mean_diff: float          # b - a
    t_stat: Optional[float]
    t_p: Optional[float]
    wilcoxon_p: Optional[float]
    permutation_p: float
    n_queries: int
    n_changed: int            # farkın sıfır olmadığı sorgu sayısı

    def significant(self, alpha: float = 0.05) -> bool:
        return self.permutation_p < alpha


def paired_permutation_test(a: Sequence[float], b: Sequence[float], n_iter: int = 20000, seed: int = 42) -> float:
    """
    İki yönlü eşleştirilmiş permütasyon testi: her sorgudaki farkın işareti
    rastgele çevrilerek ortalama farkın sıfır hipotezi altındaki dağılımı çıkarılır.
    """
    diff = np.asarray(b, dtype=float) - np.asarray(a, dtype=float)
    observed = abs(diff.mean())
    if np.allclose(diff, 0):
        return 1.0
    rng = np.random.default_rng(seed)
    signs = rng.choice((-1.0, 1.0), size=(n_iter, diff.size))
    null = np.abs((signs * diff).mean(axis=1))
    # +1 düzeltmesi: p-değeri hiçbir zaman tam 0 çıkmasın
    return float((np.sum(null >= observed - 1e-12) + 1) / (n_iter + 1))


def compare_paired(a: Sequence[float], b: Sequence[float]) -> PairedTestResult:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if a.shape != b.shape:
        raise ValueError("Karşılaştırılan iki dizi aynı uzunlukta olmalıdır.")

    diff = b - a
    n_changed = int(np.sum(~np.isclose(diff, 0)))

    t_stat = t_p = w_p = None
    if n_changed >= 2:
        from scipy import stats  # yalnızca gerektiğinde yüklenir

        t_res = stats.ttest_rel(b, a)
        t_stat, t_p = float(t_res.statistic), float(t_res.pvalue)
        try:
            w_p = float(stats.wilcoxon(b, a, zero_method="wilcox").pvalue)
        except ValueError:
            w_p = None

    return PairedTestResult(
        mean_a=float(a.mean()),
        mean_b=float(b.mean()),
        mean_diff=float(diff.mean()),
        t_stat=t_stat,
        t_p=t_p,
        wilcoxon_p=w_p,
        permutation_p=paired_permutation_test(a, b),
        n_queries=int(a.size),
        n_changed=n_changed,
    )


def bootstrap_ci(values: Sequence[float], n_iter: int = 10000, alpha: float = 0.05, seed: int = 42):
    """
    Sorgu bazındaki skorların ortalaması için yüzdelik bootstrap güven aralığı.
    Sorgular yerine konarak yeniden örneklenir; (alt, üst) döner.
    """
    x = np.asarray(values, dtype=float)
    if x.size == 0:
        return (0.0, 0.0)
    rng = np.random.default_rng(seed)
    means = x[rng.integers(0, x.size, size=(n_iter, x.size))].mean(axis=1)
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return float(lo), float(hi)
