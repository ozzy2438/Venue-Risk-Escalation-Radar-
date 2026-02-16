"""
Ekleme 3: Pipeline sağlık izleme.
- Data quality kontrolleri
- Alert dağılımı kontrolü
- Score drift tespiti
"""

import pandas as pd
import numpy as np
import json
from datetime import datetime
from pathlib import Path
from src.config import (
    MAX_TIER1_PCT, DRIFT_MEAN_THRESHOLD,
    MONITORING_DIR, SCORE_HISTORY_FILE,
)


class PipelineMonitor:
    """Her haftalık çalıştırmada otomatik koşan sağlık kontrolleri."""

    def __init__(self):
        self.log_dir = Path(MONITORING_DIR)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.checks = []
        self.run_ts = datetime.now().isoformat()

    # ─────────── DATA QUALITY ───────────

    def check_data_quality(self, df: pd.DataFrame) -> dict:
        """Ham veri üzerinde temel sağlık kontrolleri."""
        report = {
            "timestamp": self.run_ts,
            "total_rows": len(df),
            "total_venues": int(df["Venue"].nunique()),
            "missing_expenditure_pct": round(
                df["Expenditure"].isna().mean() * 100, 2
            ),
            "zero_egm_rows": int((df.get("EGMs", pd.Series()) == 0).sum()),
            "negative_expenditure": int((df["Expenditure"] < 0).sum()),
            "expenditure_stats": {
                "min": float(df["Expenditure"].min()),
                "max": float(df["Expenditure"].max()),
                "median": float(df["Expenditure"].median()),
            },
            "flags": [],
        }

        if report["missing_expenditure_pct"] > 5:
            report["flags"].append("HIGH_MISSING_EXPENDITURE")
        if report["negative_expenditure"] > 0:
            report["flags"].append("NEGATIVE_EXPENDITURE_FOUND")
        if report["total_venues"] < 50:
            report["flags"].append("LOW_VENUE_COUNT — CHECK SOURCE")

        self.checks.append({"type": "data_quality", "result": report})

        flag_str = ", ".join(report["flags"]) if report["flags"] else "none"
        print(f"  📊 Data Quality — {report['total_venues']} venue, flags: {flag_str}")

        return report

    # ─────────── ALERT DISTRIBUTION ───────────

    def check_alert_distribution(self, latest: pd.DataFrame) -> dict:
        """Tier dağılımının makul olup olmadığını kontrol et."""
        total = len(latest)
        tier_counts = latest["tier"].value_counts().to_dict()

        tier1_n = sum(v for k, v in tier_counts.items() if "TIER 1" in k)
        tier1_pct = round(tier1_n / total * 100, 1) if total > 0 else 0

        report = {
            "timestamp": self.run_ts,
            "tier_distribution": tier_counts,
            "tier1_pct": tier1_pct,
            "flags": [],
        }

        if tier1_pct > MAX_TIER1_PCT:
            report["flags"].append(
                f"TOO_MANY_TIER1 ({tier1_pct}%) — eşikleri yükselt"
            )
        if tier1_pct == 0:
            report["flags"].append("NO_TIER1 — hassasiyeti kontrol et")

        self.checks.append({"type": "alert_distribution", "result": report})

        flag_str = ", ".join(report["flags"]) if report["flags"] else "none"
        print(f"  📊 Alert Distribution — Tier 1: {tier1_pct}%, flags: {flag_str}")

        return report

    # ─────────── SCORE DRIFT ───────────

    def check_score_drift(self, scores: pd.Series) -> dict:
        """Urgency score dağılımının geçen haftaya göre kayıp kaymadığını ölç."""
        history_file = Path(SCORE_HISTORY_FILE)

        current = {
            "mean": float(scores.mean()),
            "median": float(scores.median()),
            "std": float(scores.std()),
            "p95": float(scores.quantile(0.95)),
        }

        report = {
            "timestamp": self.run_ts,
            "current_stats": current,
            "drift_detected": False,
            "flags": [],
        }

        # Geçmiş varsa karşılaştır
        if history_file.exists():
            history = pd.read_csv(history_file)
            if len(history) > 0:
                last_mean = history.iloc[-1]["mean"]
                shift = abs(current["mean"] - last_mean)
                report["mean_shift"] = round(shift, 4)
                if shift > DRIFT_MEAN_THRESHOLD:
                    report["drift_detected"] = True
                    report["flags"].append(
                        f"SCORE_DRIFT (shift={shift:.3f})"
                    )

        # Geçmişe ekle
        new_row = pd.DataFrame([{"timestamp": self.run_ts, **current}])
        if history_file.exists():
            history = pd.read_csv(history_file)
            history = pd.concat([history, new_row], ignore_index=True)
        else:
            history = new_row
        history.to_csv(history_file, index=False)

        self.checks.append({"type": "score_drift", "result": report})

        drift_str = "⚠ DRIFT" if report["drift_detected"] else "ok"
        print(f"  📊 Score Drift — mean={current['mean']:.3f}, status: {drift_str}")

        return report

    # ─────────── RAPOR KAYDET ───────────

    def save_report(self) -> str:
        """Tüm kontrol sonuçlarını JSON'a yaz."""
        date_str = self.run_ts[:10]
        path = self.log_dir / f"monitor_{date_str}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.checks, f, indent=2, default=str, ensure_ascii=False)
        print(f"✅ Monitoring raporu kaydedildi: {path}")
        return str(path)
