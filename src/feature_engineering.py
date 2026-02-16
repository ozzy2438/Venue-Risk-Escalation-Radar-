"""
Adım 2-3: Temel KPI hesapla + rolling baseline oluştur.
"""

import pandas as pd
import numpy as np
from scipy.stats import median_abs_deviation
from src.config import ROLLING_WINDOW, MIN_PERIODS, EPSILON


def add_spend_per_egm(df: pd.DataFrame) -> pd.DataFrame:
    """Adım 2: Makine başına harcama (temel KPI)."""
    df = df.copy()
    df["spend_per_egm"] = df["Expenditure"] / df["EGMs"]
    return df


def add_rolling_baseline(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adım 3: Her venue için rolling medyan + MAD baseline.
    
    Medyan ve MAD kullanılıyor çünkü:
    - Medyan: tek bir uç ay tüm baseline'ı bozmaz
    - MAD: standart sapmaya göre outlier'lara çok daha dayanıklı
    """
    df = df.sort_values(["Venue", "Period"]).copy()

    df["rolling_median"] = (
        df.groupby("Venue")["spend_per_egm"]
        .transform(
            lambda x: x.rolling(ROLLING_WINDOW, min_periods=MIN_PERIODS).median()
        )
    )

    df["rolling_mad"] = (
        df.groupby("Venue")["spend_per_egm"]
        .transform(
            lambda x: x.rolling(ROLLING_WINDOW, min_periods=MIN_PERIODS).apply(
                lambda w: median_abs_deviation(w, scale="normal"),
                raw=True,
            )
        )
    )

    return df


def add_lga_peer_baseline(df: pd.DataFrame, lga_data: pd.DataFrame = None) -> pd.DataFrame:
    """
    Adım 3b: LGA bazında peer-group medyan + MAD.
    Bir venue kendi geçmişinde stabil olsa bile,
    aynı bölgedeki komşularına göre tuhafsa bunu yakalar.
    
    Args:
        df: Venue bazlı veri
        lga_data: Opsiyonel LGA bazlı veri (enrichment için)
    """
    # Venue verisinden LGA istatistikleri hesapla
    lga_stats = (
        df.groupby(["LGA", "Period"])["spend_per_egm"]
        .agg(
            lga_median="median",
            lga_mad=lambda x: median_abs_deviation(x, scale="normal"),
        )
        .reset_index()
    )
    
    df = df.merge(lga_stats, on=["LGA", "Period"], how="left")
    
    # Eğer LGA bazlı veri varsa, ek validasyon metrikleri ekle
    if lga_data is not None and not lga_data.empty:
        print("  📊 LGA bazlı veri ile enrichment yapılıyor...")
        
        # LGA toplam harcamasını ekle (bölgesel context için)
        lga_enrichment = lga_data[["LGA", "Period", "LGA_Expenditure"]].copy()
        
        # Period formatlarını eşitle (tarih parsing)
        df["Period"] = pd.to_datetime(df["Period"], errors="coerce")
        lga_enrichment["Period"] = pd.to_datetime(lga_enrichment["Period"], errors="coerce")
        
        df = df.merge(
            lga_enrichment,
            on=["LGA", "Period"],
            how="left",
            suffixes=("", "_lga_total")
        )
        
        # Venue'nun LGA içindeki payını hesapla
        df["venue_share_of_lga"] = (
            df["Expenditure"] / (df["LGA_Expenditure"] + 1e-6)
        )
        
        print(f"    ✓ LGA toplam harcama verildi")
        print(f"    ✓ Venue LGA payı hesaplandı")
    
    return df


def engineer_features(df: pd.DataFrame, lga_data: pd.DataFrame = None) -> pd.DataFrame:
    """
    Tüm feature engineering adımlarını sırayla çalıştır.
    
    Args:
        df: Venue bazlı veri
        lga_data: Opsiyonel LGA bazlı veri (enrichment için)
    """
    df = add_spend_per_egm(df)
    df = add_rolling_baseline(df)
    df = add_lga_peer_baseline(df, lga_data)
    print(f"✅ Feature engineering tamamlandı ({len(df.columns)} kolon)")
    return df
