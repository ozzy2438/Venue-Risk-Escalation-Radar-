"""
Anomali detection modülünün unit testleri.
Çalıştır: pytest tests/ -v
"""

import pandas as pd
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.anomaly_detection import detect_self_anomalies, detect_peer_anomalies
from src.feature_engineering import add_spend_per_egm
from src.scoring import compute_urgency_score, assign_tiers


def _make_sample_df(n_venues=5, n_periods=12):
    """Test için sentetik venue verisi üret."""
    rows = []
    np.random.seed(42)

    for i in range(n_venues):
        base = np.random.uniform(800, 2000)
        for p in range(n_periods):
            spend = base + np.random.normal(0, base * 0.05)
            rows.append({
                "Venue": f"Venue_{i}",
                "LGA": f"LGA_{i % 2}",
                "EGMs": np.random.randint(10, 80),
                "Period": f"2025-{p+1:02d}-01",
                "Expenditure": max(spend * np.random.randint(10, 80), 0),
            })

    df = pd.DataFrame(rows)
    df = add_spend_per_egm(df)

    # Manuel baseline ekle (test için basitleştirilmiş)
    df["rolling_median"] = df.groupby("Venue")["spend_per_egm"].transform("median")
    df["rolling_mad"] = df.groupby("Venue")["spend_per_egm"].transform("std") * 0.6745

    lga_stats = df.groupby(["LGA", "Period"])["spend_per_egm"].agg(
        lga_median="median", lga_mad="std"
    ).reset_index()
    df = df.merge(lga_stats, on=["LGA", "Period"], how="left")

    return df


class TestSelfAnomalyDetection:

    def test_normal_data_no_anomalies(self):
        """Normal veri → anomali sayısı düşük olmalı."""
        df = _make_sample_df()
        result = detect_self_anomalies(df)
        anomaly_pct = result["is_self_anomaly"].mean()
        # Normal veride anomali oranı %10'un altında olmalı
        assert anomaly_pct < 0.10, f"Çok fazla anomali: {anomaly_pct:.1%}"

    def test_injected_spike_detected(self):
        """Enjekte edilen spike yakalanmalı."""
        df = _make_sample_df()
        # Venue_0'ın son dönemine dev spike ekle
        mask = (df["Venue"] == "Venue_0") & (df["Period"] == "2025-12-01")
        df.loc[mask, "spend_per_egm"] = df.loc[mask, "rolling_median"].values[0] * 5

        result = detect_self_anomalies(df)
        spiked = result[mask]
        assert spiked["is_self_anomaly"].values[0], "Enjekte edilen spike yakalanmadı!"

    def test_anomaly_direction_labels(self):
        """Yön etiketleri doğru olmalı: SPIKE_UP, SPIKE_DOWN, NORMAL."""
        df = _make_sample_df()
        result = detect_self_anomalies(df)
        valid_labels = {"SPIKE_UP", "SPIKE_DOWN", "NORMAL"}
        actual_labels = set(result["anomaly_direction"].unique())
        assert actual_labels.issubset(valid_labels), f"Geçersiz etiket: {actual_labels - valid_labels}"

    def test_output_columns_exist(self):
        """Çıktıda gerekli kolonlar olmalı."""
        df = _make_sample_df()
        result = detect_self_anomalies(df)
        required = ["robust_z", "is_self_anomaly", "anomaly_direction"]
        for col in required:
            assert col in result.columns, f"Eksik kolon: {col}"


class TestPeerAnomalyDetection:

    def test_peer_z_calculated(self):
        """Peer Z-score hesaplanmış olmalı."""
        df = _make_sample_df()
        result = detect_peer_anomalies(df)
        assert "peer_z" in result.columns
        assert result["peer_z"].notna().any()

    def test_peer_outlier_detected(self):
        """LGA'daki diğerlerinden çok farklı venue yakalanmalı."""
        df = _make_sample_df()
        mask = (df["Venue"] == "Venue_0") & (df["Period"] == "2025-12-01")
        df.loc[mask, "spend_per_egm"] = df.loc[mask, "lga_median"].values[0] * 6

        result = detect_peer_anomalies(df)
        assert result.loc[mask, "is_peer_anomaly"].values[0]


class TestScoring:

    def test_urgency_score_range(self):
        """Urgency score 0–1 arasında olmalı."""
        df = _make_sample_df()
        df = detect_self_anomalies(df)
        df = detect_peer_anomalies(df)
        df["forecast_deviation"] = np.random.uniform(0, 0.5, len(df))

        latest = df[df["Period"] == "2025-12-01"].copy()
        result = compute_urgency_score(latest)

        assert result["urgency_score"].min() >= 0
        assert result["urgency_score"].max() <= 1.0001  # floating point tolerance

    def test_tier_assignment(self):
        """Her venue'ya geçerli tier atanmalı."""
        df = _make_sample_df()
        df = detect_self_anomalies(df)
        df = detect_peer_anomalies(df)
        df["forecast_deviation"] = 0.0

        latest = df[df["Period"] == "2025-12-01"].copy()
        latest = compute_urgency_score(latest)
        latest = assign_tiers(latest)

        assert "tier" in latest.columns
        assert latest["tier"].notna().all()
        # En az bir tier türü olmalı
        assert len(latest["tier"].unique()) >= 1
