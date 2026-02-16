"""
═══════════════════════════════════════════════════════════════
  ONYX GAMING — VENUE ANOMALY DETECTION PIPELINE
  Tek komutla her şeyi çalıştırır:
    python scripts/run_pipeline.py
═══════════════════════════════════════════════════════════════
"""

import sys
from pathlib import Path
from datetime import datetime

# Proje kökünü path'e ekle
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import (
    VENUE_DATA_URL, VENUE_DATA_LOCAL, LGA_DATA_URL, USE_LGA_DATA,
    OUTPUT_DATA, OUTPUT_MEMO, OUTPUT_CHARTS_DIR,
    Z_THRESHOLD, ROLLING_WINDOW, FORECAST_HORIZON,
    W_SELF, W_PEER, W_SIZE, W_FORECAST,
    MONITORING_DIR,
)
from src.data_loader import download_data, load_and_clean, load_and_clean_lga, load_and_clean_real_venue
from src.feature_engineering import engineer_features
from src.anomaly_detection import detect_all_anomalies
from src.forecast_module import run_forecasts, compute_forecast_deviation
from src.scoring import score_and_tier
from src.monitoring import PipelineMonitor
from src.visualizations import generate_all_charts


def generate_executive_memo(latest, forecasts, monitor_checks, run_date):
    """1 sayfalık operasyonel memo üret."""

    tier1 = latest[latest["tier"].str.contains("TIER 1")]
    tier2 = latest[latest["tier"].str.contains("TIER 2")]
    tier3 = latest[latest["tier"].str.contains("TIER 3")]

    latest_period = latest["Period"].iloc[0] if "Period" in latest.columns else "N/A"

    memo = f"""
{'═' * 70}
  ONYX GAMING — HAFTALIK VENUE ANOMALİ RAPORU
  Oluşturma Tarihi : {run_date}
  Veri Dönemi       : {latest_period}
{'═' * 70}

1. ÖZET
{'─' * 40}
  • Toplam izlenen venue       : {len(latest)}
  • TIER 1 (acil aksiyon)      : {len(tier1)} venue
  • TIER 2 (uzaktan izleme)    : {len(tier2)} venue
  • TIER 3 (standart izleme)   : {len(tier3)} venue
  • Forecast yapılan venue     : {forecasts['Venue'].nunique() if not forecasts.empty else 0}

  Parametreler:
    Z-score eşiği  = ±{Z_THRESHOLD}
    Rolling pencere = {ROLLING_WINDOW} dönem
    Forecast horizon = {FORECAST_HORIZON} dönem
    Ağırlıklar: self={W_SELF} | peer={W_PEER} | size={W_SIZE} | forecast={W_FORECAST}

2. TIER 1 — ACİL AKSİYON GEREKTİREN MEKÂNLAR
{'─' * 40}"""

    if len(tier1) == 0:
        memo += "\n  ✅ Bu dönemde Tier 1 venue bulunmuyor.\n"
    else:
        for _, row in tier1.iterrows():
            direction = "▲ ARTIŞ" if row.get("robust_z", 0) > 0 else "▼ DÜŞÜŞ"
            memo += f"""
  ■ {row['Venue']}  ({row.get('LGA', 'N/A')})
    EGM Sayısı     : {int(row.get('EGMs', 0))}
    Harcama        : ${row.get('Expenditure', 0):,.0f}
    Spend/EGM      : ${row.get('spend_per_egm', 0):,.0f}  (medyan: ${row.get('rolling_median', 0):,.0f})
    Self Z-Score   : {row.get('robust_z', 0):+.2f}  {direction}
    Peer Z-Score   : {row.get('peer_z', 0):+.2f}
    Forecast Sapma : {row.get('forecast_deviation', 0):.1%}
    Urgency Score  : {row.get('urgency_score', 0):.3f}
    ➜ AKSİYON: Hemen ara + 48 saat içinde saha ziyareti planla
"""

    memo += f"""
3. TIER 2 — UZAKTAN İZLEME GEREKTİREN MEKÂNLAR (İlk 10)
{'─' * 40}"""

    for _, row in tier2.head(10).iterrows():
        memo += f"""
  • {row['Venue']} ({row.get('LGA', 'N/A')}) — Urgency: {row.get('urgency_score', 0):.3f}, Z: {row.get('robust_z', 0):+.1f}"""

    memo += f"""

4. LGA BAZINDA RİSK YOĞUNLUĞU (Top 10)
{'─' * 40}"""

    lga_risk = (
        latest.groupby("LGA")
        .agg(
            venues=("Venue", "count"),
            tier1=("tier", lambda x: x.str.contains("TIER 1").sum()),
            avg_urgency=("urgency_score", "mean"),
        )
        .sort_values("avg_urgency", ascending=False)
        .head(10)
    )

    memo += "\n  {'LGA':<25} {'Venue':>6} {'Tier1':>6} {'Avg Urgency':>12}\n"
    for lga_name, row in lga_risk.iterrows():
        memo += f"  {lga_name:<25} {row['venues']:>6} {row['tier1']:>6} {row['avg_urgency']:>12.3f}\n"

    memo += f"""
5. ÖNERİLEN ALARM EŞİKLERİ
{'─' * 40}
  • Self Z-Score  > |{Z_THRESHOLD}|   → anomali flag
  • Peer Z-Score  > |{Z_THRESHOLD}|   → peer anomali flag
  • Urgency ≥ 0.75           → Tier 1 (acil)
  • Urgency ≥ 0.45           → Tier 2 (izleme)

6. HAFTALIK TAKİP METRİKLERİ
{'─' * 40}
  1. Tier 1 venue sayısındaki haftalık değişim
  2. Ortalama urgency score trendi
  3. LGA bazında anomali yoğunluğu
  4. Çözülmüş vs. açık anomali oranı
  5. Forecast accuracy (MAPE) — gerçek değer gelince kontrol et

7. PİPELINE SAĞLIK DURUMU
{'─' * 40}"""

    for check in monitor_checks:
        check_type = check["type"]
        flags = check["result"].get("flags", [])
        status = "⚠ " + ", ".join(flags) if flags else "✅ OK"
        memo += f"\n  • {check_type}: {status}"

    memo += f"""

{'═' * 70}
  Grafik dosyaları: reports/ klasöründe
  Veri dosyası    : {OUTPUT_DATA}
  Monitoring log  : reports/monitoring/
{'═' * 70}
"""

    return memo


def main():
    """Ana pipeline — tüm adımları sırayla çalıştır."""

    run_date = datetime.now().strftime("%d %B %Y, %H:%M")
    print(f"\n{'═' * 60}")
    print(f"  ONYX GAMING — VENUE ANOMALY PIPELINE")
    print(f"  {run_date}")
    print(f"{'═' * 60}\n")

    # ── Monitoring başlat ──
    monitor = PipelineMonitor()

    # ── ADIM 1a: Venue Verisi İndir + Temizle ──
    print("📥 ADIM 1a: Gerçek VGCCC venue verisi yükleniyor...")
    import os
    if os.path.exists(VENUE_DATA_LOCAL):
        venue_path = VENUE_DATA_LOCAL
        print(f"  → Local cache kullanılıyor: {venue_path}")
    else:
        venue_path = download_data(VENUE_DATA_URL, save_path=VENUE_DATA_LOCAL)
    df = load_and_clean_real_venue(venue_path)

    # ── ADIM 1b: LGA Verisi (opsiyonel) ──
    lga_df = None
    if USE_LGA_DATA:
        print("\n📥 ADIM 1b: LGA verisi indiriliyor (enrichment için)...")
        try:
            lga_path = download_data(LGA_DATA_URL, save_path="data/raw/lga_expenditure.xlsx")
            lga_df = load_and_clean_lga(lga_path)
            print(f"  ✓ LGA verisi yüklendi: {len(lga_df)} satır, {lga_df['LGA'].nunique()} LGA")
        except Exception as e:
            print(f"  ⚠ LGA verisi yüklenemedi (opsiyonel): {e}")
            print(f"  → Sadece venue verisi ile devam ediliyor...")
            lga_df = None

    dq_report = monitor.check_data_quality(df)

    # ── ADIM 2-3: Feature Engineering ──
    print("\n⚙️  ADIM 2-3: Feature engineering...")
    df = engineer_features(df, lga_data=lga_df)

    # ── ADIM 4: Anomali Tespiti ──
    print("\n🔍 ADIM 4: Anomali tespiti...")
    df = detect_all_anomalies(df)

    # ── ADIM 5a: Forecast ──
    print("\n🔮 ADIM 5a: Forecast üretiliyor...")
    forecasts = run_forecasts(df)

    # ── Son dönemi al → scoring için ──
    latest_period = df["Period"].max()
    latest = df[df["Period"] == latest_period].copy()
    print(f"\n📅 Son dönem: {latest_period} ({len(latest)} venue)")

    # Forecast sapmasını ekle
    latest = compute_forecast_deviation(latest, forecasts)

    # ── ADIM 5b-6: Scoring + Tier ──
    print("\n📊 ADIM 5-6: Urgency scoring + tier ataması...")
    latest = score_and_tier(latest)

    # ── Monitoring devam ──
    monitor.check_alert_distribution(latest)
    monitor.check_score_drift(latest["urgency_score"])
    monitor.save_report()

    # ── Grafikler ──
    generate_all_charts(latest, df, forecasts, output_dir=OUTPUT_CHARTS_DIR)

    # ── Veriyi kaydet ──
    Path(OUTPUT_DATA).parent.mkdir(parents=True, exist_ok=True)
    latest.to_parquet(OUTPUT_DATA, index=False)
    print(f"\n💾 Skorlanmış veri kaydedildi: {OUTPUT_DATA}")

    # ── Executive Memo ──
    memo = generate_executive_memo(latest, forecasts, monitor.checks, run_date)
    Path(OUTPUT_MEMO).parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_MEMO, "w", encoding="utf-8") as f:
        f.write(memo)
    print(f"📝 Executive memo kaydedildi: {OUTPUT_MEMO}")

    # ── Konsola da yazdır ──
    print(memo)

    # ── Özet ──
    print(f"\n{'═' * 60}")
    print(f"  ✅ PIPELINE TAMAMLANDI")
    print(f"  Çıktılar:")
    print(f"    • {OUTPUT_DATA}")
    print(f"    • {OUTPUT_MEMO}")
    print(f"    • {OUTPUT_CHARTS_DIR}/chart_lga_risk.png")
    print(f"    • {OUTPUT_CHARTS_DIR}/chart_venue_trend_*.png")
    print(f"    • {MONITORING_DIR}/")
    print(f"{'═' * 60}\n")


if __name__ == "__main__":
    main()
