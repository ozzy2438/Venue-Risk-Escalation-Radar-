"""Monitoring modülünün testleri."""

import pandas as pd
import numpy as np
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.monitoring import PipelineMonitor


class TestDataQuality:

    def test_clean_data_no_flags(self):
        df = pd.DataFrame({
            "Venue": [f"V{i}" for i in range(100)],
            "Expenditure": np.random.uniform(1000, 50000, 100),
            "EGMs": np.random.randint(5, 80, 100),
        })
        monitor = PipelineMonitor()
        report = monitor.check_data_quality(df)
        assert report["total_venues"] == 100
        assert len(report["flags"]) == 0

    def test_high_missing_flagged(self):
        df = pd.DataFrame({
            "Venue": [f"V{i}" for i in range(100)],
            "Expenditure": [np.nan] * 10 + list(np.random.uniform(1000, 50000, 90)),
            "EGMs": np.random.randint(5, 80, 100),
        })
        monitor = PipelineMonitor()
        report = monitor.check_data_quality(df)
        assert "HIGH_MISSING_EXPENDITURE" in report["flags"]

    def test_negative_expenditure_flagged(self):
        df = pd.DataFrame({
            "Venue": ["V1", "V2"],
            "Expenditure": [-500, 1000],
            "EGMs": [10, 20],
        })
        monitor = PipelineMonitor()
        report = monitor.check_data_quality(df)
        assert "NEGATIVE_EXPENDITURE_FOUND" in report["flags"]


class TestAlertDistribution:

    def test_too_many_tier1(self):
        df = pd.DataFrame({
            "tier": ["TIER 1 — Acil Arama + Saha Ziyareti"] * 30
                  + ["TIER 3 — Aksiyon Gerekmez"] * 70
        })
        monitor = PipelineMonitor()
        report = monitor.check_alert_distribution(df)
        assert any("TOO_MANY_TIER1" in f for f in report["flags"])

    def test_no_tier1(self):
        df = pd.DataFrame({
            "tier": ["TIER 3 — Aksiyon Gerekmez"] * 100
        })
        monitor = PipelineMonitor()
        report = monitor.check_alert_distribution(df)
        assert any("NO_TIER1" in f for f in report["flags"])
