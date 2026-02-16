"""
Adım 5-6: Urgency score hesapla + tier ata.

Scoring: 4 bileşen → ağırlıklı toplam → 0-1 arası urgency score.
Tiering: Percentile-based adaptive — veri dağılımına göre otomatik kalibrasyon.
"""

import pandas as pd
import numpy as np
from src.config import (
    W_SELF, W_PEER, W_SIZE, W_FORECAST,
    TIER1_PCT, TIER2_PCT, TIER_MIN_Z,
)


def _robust_normalize(series: pd.Series) -> pd.Series:
    """
    Outlier-resistant 0–1 normalization.

    Percentile clipping (1st–99th) ile uç değerlerin tüm dağılımı
    ezmesi engellenir. VICTORIAN TAVERN peer_z=270 gibi anomaliler
    normalize edilmiş skoru artık bozmaz.
    """
    p01, p99 = series.quantile(0.01), series.quantile(0.99)
    clipped = series.clip(lower=p01, upper=p99)
    mn, mx = clipped.min(), clipped.max()
    if mx == mn:
        return pd.Series(0.5, index=series.index)
    return (clipped - mn) / (mx - mn)


def compute_urgency_score(latest: pd.DataFrame) -> pd.DataFrame:
    """
    4 bileşenli ağırlıklı urgency score.

    Neden bu ağırlıklar?
    - self (0.30): venue'nun kendi geçmişine göre sapma en temel sinyal
    - peer (0.25): LGA peer karşılaştırması context verir
    - size (0.20): büyük venue = büyük ticari etki
    - forecast (0.25): gelecekte beklenen sapma → proaktif müdahale

    Robust normalization ile outlier'lar skoru bozmaz.
    """
    latest = latest.copy()

    latest["norm_z_self"] = _robust_normalize(latest["robust_z"].fillna(0).abs())
    latest["norm_z_peer"] = _robust_normalize(latest["peer_z"].fillna(0).abs())
    latest["norm_revenue"] = _robust_normalize(latest["Expenditure"])
    latest["norm_fc_dev"] = _robust_normalize(
        latest["forecast_deviation"].fillna(0)
    )

    latest["urgency_score"] = (
        W_SELF     * latest["norm_z_self"]
        + W_PEER   * latest["norm_z_peer"]
        + W_SIZE   * latest["norm_revenue"]
        + W_FORECAST * latest["norm_fc_dev"]
    )

    return latest.sort_values("urgency_score", ascending=False)


def assign_tiers(latest: pd.DataFrame) -> pd.DataFrame:
    """
    Percentile-based adaptive tier sınıflandırması.

    Neden percentile?
    - Absolute eşikler (0.75, 0.45) veri dağılımına bağımlı → kırılgan
    - Percentile her zaman predictable tier boyutları üretir
    - "En riskli %5" ifadesi regülatöre/müşteriye açıklanabilir
    - Yeni veri seti, yeni ülke, yeni sektörde de çalışır

    Güvenlik katmanı: TIER_MIN_Z
    - Percentile yüksek ama Z-score düşük olan venue'lar Tier 1 olamaz
    - Bu sayede düşük riskli dönemlerde "false alarm" üretilmez
    """
    latest = latest.copy()

    # Percentile eşiklerini hesapla
    p_tier1 = np.percentile(latest["urgency_score"], 100 - TIER1_PCT)
    p_tier2 = np.percentile(latest["urgency_score"], 100 - TIER2_PCT)

    # Z-score güvenlik filtresi: max(|self_z|, |peer_z|) >= TIER_MIN_Z
    max_z = latest[["robust_z", "peer_z"]].abs().max(axis=1)

    conditions = [
        (latest["urgency_score"] >= p_tier1) & (max_z >= TIER_MIN_Z),
        latest["urgency_score"] >= p_tier2,
    ]
    choices = [
        "TIER 1 — Acil Arama + Saha Ziyareti",
        "TIER 2 — Uzaktan Kontrol + İzleme",
    ]
    latest["tier"] = np.select(conditions, choices, default="TIER 3 — Aksiyon Gerekmez")

    # Özet yazdır
    tier_counts = latest["tier"].value_counts()
    n = len(latest)
    print("✅ Tier dağılımı:")
    for tier, count in sorted(tier_counts.items()):
        pct = count / n * 100
        print(f"   {tier}: {count} venue ({pct:.1f}%)")
    print(f"   Adaptive eşikler: Tier1 ≥ {p_tier1:.3f} (p{100-TIER1_PCT:.0f}), "
          f"Tier2 ≥ {p_tier2:.3f} (p{100-TIER2_PCT:.0f})")

    return latest


def score_and_tier(latest: pd.DataFrame) -> pd.DataFrame:
    """Scoring + tier atamasını sırayla çalıştır."""
    latest = compute_urgency_score(latest)
    latest = assign_tiers(latest)
    return latest
