"""
Adım 4: Robust Z-Score ile anomali tespiti.
İki katmanlı: kendi geçmişi (self) + LGA peer grubu.
"""

import pandas as pd
import numpy as np
from src.config import Z_THRESHOLD, EPSILON


def detect_self_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """
    Venue'nun kendi rolling baseline'ına göre anomali tespiti.
    Robust Z-Score = (değer - medyan) / MAD
    """
    df = df.copy()

    df["robust_z"] = (
        (df["spend_per_egm"] - df["rolling_median"])
        / (df["rolling_mad"] + EPSILON)
    )

    df["is_self_anomaly"] = df["robust_z"].abs() > Z_THRESHOLD

    df["anomaly_direction"] = np.select(
        [df["robust_z"] > Z_THRESHOLD, df["robust_z"] < -Z_THRESHOLD],
        ["SPIKE_UP", "SPIKE_DOWN"],
        default="NORMAL",
    )

    return df


def detect_peer_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """
    LGA peer grubuna göre anomali tespiti.
    Aynı bölgedeki venue'lardan belirgin şekilde sapan yerleri yakalar.
    """
    df = df.copy()

    df["peer_z"] = (
        (df["spend_per_egm"] - df["lga_median"])
        / (df["lga_mad"] + EPSILON)
    )

    df["is_peer_anomaly"] = df["peer_z"].abs() > Z_THRESHOLD
    return df


def detect_all_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """İki katmanlı anomali tespitini sırayla çalıştır."""
    df = detect_self_anomalies(df)
    df = detect_peer_anomalies(df)

    # Kombine flag: herhangi biri tetiklendiyse
    df["any_anomaly"] = df["is_self_anomaly"] | df["is_peer_anomaly"]

    anomaly_count = df["any_anomaly"].sum()
    anomaly_pct = anomaly_count / len(df) * 100
    print(f"✅ Anomali tespiti tamamlandı: {anomaly_count} anomali ({anomaly_pct:.1f}%)")

    return df
