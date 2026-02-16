"""Scoring modülünün ek testleri."""

import pandas as pd
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.scoring import _min_max_normalize, compute_urgency_score, assign_tiers


class TestMinMaxNormalize:

    def test_basic_normalization(self):
        s = pd.Series([0, 50, 100])
        result = _min_max_normalize(s)
        assert result.iloc[0] == 0.0
        assert result.iloc[1] == 0.5
        assert result.iloc[2] == 1.0

    def test_constant_series(self):
        """Tüm değerler aynıysa 0.5 dönmeli."""
        s = pd.Series([42, 42, 42])
        result = _min_max_normalize(s)
        assert (result == 0.5).all()

    def test_negative_values(self):
        s = pd.Series([-10, 0, 10])
        result = _min_max_normalize(s)
        assert result.min() == 0.0
        assert result.max() == 1.0


class TestTierAssignment:

    def test_high_score_gets_tier1(self):
        df = pd.DataFrame({
            "urgency_score": [0.90],
            "robust_z": [4.0], "peer_z": [3.5],
            "Expenditure": [100000], "forecast_deviation": [0.3],
            "norm_z_self": [0.9], "norm_z_peer": [0.8],
            "norm_revenue": [0.9], "norm_fc_dev": [0.7],
        })
        result = assign_tiers(df)
        assert "TIER 1" in result.iloc[0]["tier"]

    def test_low_score_gets_tier3(self):
        df = pd.DataFrame({
            "urgency_score": [0.10],
            "robust_z": [0.5], "peer_z": [0.3],
            "Expenditure": [5000], "forecast_deviation": [0.01],
            "norm_z_self": [0.1], "norm_z_peer": [0.05],
            "norm_revenue": [0.1], "norm_fc_dev": [0.02],
        })
        result = assign_tiers(df)
        assert "TIER 3" in result.iloc[0]["tier"]
