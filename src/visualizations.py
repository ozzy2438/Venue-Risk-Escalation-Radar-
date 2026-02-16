"""
Ekleme 6: Memo'ya eklenecek 2 temel grafik.
  1) LGA bazında risk yoğunluğu (yatay bar)
  2) Venue zaman serisi (geçmiş + anomali + forecast)
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
import pandas as pd
import numpy as np
from pathlib import Path

sns.set_theme(style="whitegrid", font_scale=1.05)


def plot_lga_risk_bar(latest: pd.DataFrame, save_path: str = "reports/chart_lga_risk.png"):
    """
    Grafik 1: Top 15 LGA, ortalama urgency score'a göre sıralı.
    Bar rengi urgency yoğunluğuyla kırmızıya döner.
    Tier 1 venue sayısı bar sonuna yazılır.
    """
    lga_agg = (
        latest.groupby("LGA")
        .agg(
            avg_urgency=("urgency_score", "mean"),
            tier1_count=("tier", lambda x: x.str.contains("TIER 1").sum()),
            venue_count=("Venue", "count"),
        )
        .sort_values("avg_urgency", ascending=False)
        .head(15)
    )

    fig, ax = plt.subplots(figsize=(12, 7))

    norm_vals = lga_agg["avg_urgency"] / lga_agg["avg_urgency"].max()
    colors = plt.cm.RdYlGn_r(norm_vals)

    bars = ax.barh(lga_agg.index, lga_agg["avg_urgency"], color=colors, edgecolor="white")

    for bar, (_, row) in zip(bars, lga_agg.iterrows()):
        label = f'{row["venue_count"]} venue'
        if row["tier1_count"] > 0:
            label += f'  ⚠ {int(row["tier1_count"])} Tier 1'
        ax.text(
            bar.get_width() + 0.008,
            bar.get_y() + bar.get_height() / 2,
            label,
            va="center", fontsize=9,
            color="#c0392b" if row["tier1_count"] > 0 else "#555",
            fontweight="bold" if row["tier1_count"] > 0 else "normal",
        )

    ax.set_xlabel("Average Urgency Score")
    ax.set_title("Regional Risk Concentration — Top 15 LGAs", fontweight="bold", fontsize=14)
    ax.invert_yaxis()
    ax.set_xlim(0, lga_agg["avg_urgency"].max() * 1.4)

    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📈 LGA risk grafiği kaydedildi: {save_path}")


def plot_venue_trend(
    df: pd.DataFrame,
    venue_name: str,
    forecasts: pd.DataFrame = None,
    save_path: str = None,
):
    """
    Grafik 2: Tek bir venue'nun zaman serisi.
    Geçmiş değerler + rolling medyan baseline + anomali noktaları + forecast.
    """
    vd = df[df["Venue"] == venue_name].sort_values("Period").copy()
    vd["Period"] = pd.to_datetime(vd["Period"], errors="coerce")

    fig, ax = plt.subplots(figsize=(14, 5.5))

    # Geçmiş
    ax.plot(
        vd["Period"], vd["spend_per_egm"],
        marker="o", color="#2c3e50", linewidth=2, markersize=5,
        label="Actual (spend/EGM)", zorder=3,
    )

    # Baseline
    ax.plot(
        vd["Period"], vd["rolling_median"],
        linestyle="--", color="#95a5a6", linewidth=1.5,
        label="6-Period Median Baseline", zorder=2,
    )

    # Anomaliler
    anom = vd[vd["is_self_anomaly"]]
    if len(anom) > 0:
        ax.scatter(
            anom["Period"], anom["spend_per_egm"],
            color="#e74c3c", s=110, zorder=4, edgecolors="black", linewidths=0.8,
            label=f"Anomali (|z| > 3)",
        )
        for _, row in anom.iterrows():
            ax.annotate(
                f'z={row["robust_z"]:+.1f}',
                xy=(row["Period"], row["spend_per_egm"]),
                xytext=(0, 14), textcoords="offset points",
                fontsize=8, color="#e74c3c", fontweight="bold", ha="center",
            )

    # Forecast
    if forecasts is not None and not forecasts.empty:
        fc = forecasts[forecasts["Venue"] == venue_name].copy()
        if len(fc) > 0:
            fc["ds"] = pd.to_datetime(fc["ds"])
            fc["yhat"] = fc["yhat"].clip(lower=0)
            fc["yhat_lower"] = fc["yhat_lower"].clip(lower=0)
            ax.plot(
                fc["ds"], fc["yhat"],
                marker="^", color="#2980b9", linewidth=2, linestyle="-.",
                label="Forecast (Prophet/ARIMA)", zorder=3,
            )
            ax.fill_between(
                fc["ds"], fc["yhat_lower"], fc["yhat_upper"],
                alpha=0.15, color="#2980b9", label="90% Confidence Band",
            )

    ax.set_xlabel("Period")
    ax.set_ylabel("Spend per EGM (AUD)")
    ax.set_title(f"Venue Trend: {venue_name}", fontweight="bold", fontsize=13)
    ax.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
    ax.set_ylim(bottom=0)  # Spend/EGM cannot be negative

    plt.tight_layout()
    if save_path:
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(save_path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"  📈 Venue trend kaydedildi: {save_path}")
    else:
        plt.show()


def generate_all_charts(
    latest: pd.DataFrame,
    df: pd.DataFrame,
    forecasts: pd.DataFrame = None,
    output_dir: str = "reports/",
):
    """Memo'ya eklenecek tüm grafikleri üret."""
    print("\n🎨 Grafikler oluşturuluyor...")

    # Grafik 1: LGA risk bar chart
    plot_lga_risk_bar(latest, save_path=f"{output_dir}/chart_lga_risk.png")

    # Grafik 2: Top 3 Tier 1 venue'nun trend grafiği
    tier1 = (
        latest[latest["tier"].str.contains("TIER 1")]
        .sort_values("urgency_score", ascending=False)
        .head(3)
    )

    if len(tier1) == 0:
        # Tier 1 yoksa en yüksek urgency'li 3 venue'yu göster
        tier1 = latest.head(3)

    for i, (_, row) in enumerate(tier1.iterrows(), 1):
        plot_venue_trend(
            df=df,
            venue_name=row["Venue"],
            forecasts=forecasts,
            save_path=f"{output_dir}/chart_venue_trend_{i}.png",
        )

    print("✅ Tüm grafikler oluşturuldu")
