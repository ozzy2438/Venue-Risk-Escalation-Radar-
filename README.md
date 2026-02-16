# Venue Risk Escalation Radar

> **Who acts first, wins.** This pipeline identifies which EGM venues are most likely to breach compliance thresholds — before your field team gets a complaint.

---

## The Problem

Regulators and operators managing hundreds of EGM venues face the same challenge every cycle: **which venue needs attention right now?** Manual reviews don't scale. Simple threshold alerts produce noise. And by the time a real anomaly surfaces, the window for early intervention has closed.

---

## What This Does

A fully automated, weekly risk-prioritisation pipeline built on real VGCCC public data.

**Input:** VGCCC Gaming Expenditure data (venue-level + LGA-level)
**Output:** Ranked action list — Tier 1 call today, Tier 2 watch this week, Tier 3 stable

```
VGCCC Open Data ──► ETL & Cleaning
                        │
              ┌─────────┴─────────┐
         Venue Data           LGA Data
        (498 venues)        (57 regions)
              └─────────┬─────────┘
                   Feature Engineering
                   ┌────────────────┐
                   │ spend/EGM KPI  │
                   │ rolling median │
                   │ MAD baseline   │
                   │ LGA peer share │
                   └────────┬───────┘
                  Anomaly Detection
              (Robust Z-score · self + peer)
                            │
                      Forecasting
                  (Prophet / ARIMA fallback)
                            │
                  4-Component Urgency Score
                            │
               ┌────────────┼────────────┐
           TIER 1         TIER 2       TIER 3
          Call now      Watch this     Stable
           ~5%           ~15%           ~80%
```

---

## Why It Stays Reliable Across Different Datasets

Most scoring systems break when you change the data — thresholds that worked for Victoria don't work for Queensland. This pipeline uses **adaptive percentile-based tiering**:

- Tier 1 = top 5% riskiest venues by urgency score
- Tier 2 = next 15%
- Tier 3 = the rest

The tiers self-calibrate to whatever data you feed in. Three config parameters control sensitivity:

```python
TIER1_PCT  = 5.0    # "Flag the riskiest 5%"
TIER2_PCT  = 20.0   # "Watch the top 20%"
TIER_MIN_Z = 1.5    # Minimum anomaly signal — blocks false alarms
```

No magic numbers buried in code. No re-tuning when you switch datasets.

---

## Live Results (Feb 2026 · Victorian Data)

| Metric | Value |
| ------ | ----- |
| Venues monitored | **483** |
| Unique venues in dataset | **498** |
| Periods covered | **6 half-years** (Jul 2022 – Jan 2025) |
| LGA regions enriched | **57** |
| Anomalies detected | **239** (8.3%) |
| Forecasts generated | **468 / 498 venues** |
| Tier 1 (act now) | **22 venues** (4.6%) |
| Tier 2 (watch) | **75 venues** (15.5%) |
| Tier 3 (stable) | **386 venues** (79.9%) |

---

## Quickstart

```bash
git clone https://github.com/your-org/venue-risk-radar.git
cd venue-risk-radar
pip install -r requirements.txt

python scripts/run_pipeline.py
```

Data is fetched automatically from the VGCCC open data portal and cached locally. No credentials required.

---

## Outputs

| File | What it is |
| ---- | ---------- |
| `reports/weekly_ops_memo.txt` | One-page action brief — Tier 1 venues, LGA heat map, pipeline health |
| `reports/chart_lga_risk.png` | Regional risk concentration chart |
| `reports/chart_venue_trend_*.png` | Spend trend for top flagged venues |
| `data/processed/scored_venues.parquet` | Full scored dataset — plug into any BI tool |
| `reports/monitoring/*.json` | Data quality, alert distribution, score drift logs |

---

## Tunable Parameters

| Parameter | Default | Purpose |
| --------- | ------- | ------- |
| `TIER1_PCT` | 5.0 | % of venues escalated to Tier 1 |
| `TIER2_PCT` | 20.0 | % of venues in Tier 1 + Tier 2 combined |
| `TIER_MIN_Z` | 1.5 | Minimum Z-score to qualify for Tier 1 |
| `ROLLING_WINDOW` | 6 | Periods used for baseline calculation |
| `Z_THRESHOLD` | 3.0 | Anomaly flag threshold |
| `FORECAST_HORIZON` | 8 | Periods forecast ahead |
| `W_SELF / W_PEER / W_SIZE / W_FORECAST` | 0.30 / 0.25 / 0.20 / 0.25 | Urgency score component weights |

---

## Automation

GitHub Actions runs the full pipeline every Monday at 06:00 UTC. Manual trigger via `workflow_dispatch` also supported.

---

## Architecture

```text
src/
├── config.py            — All parameters in one place
├── data_loader.py       — VGCCC venue + LGA ingestion (auto-detects format)
├── feature_engineering.py — Spend/EGM KPI, rolling baseline, peer share
├── anomaly_detection.py — Robust Z-score (self-history + LGA peer)
├── forecast_module.py   — Prophet with ARIMA fallback
├── scoring.py           — Adaptive urgency score + percentile tiers
├── visualizations.py    — Charts
└── monitoring.py        — Data quality + drift tracking

scripts/
└── run_pipeline.py      — Single-command full pipeline
```

---

## Known Constraints

- Half-yearly data granularity — intra-period spikes not visible
- Prophet requires ≥ 6 data points; newer venues fall back to ARIMA
- Built on public expenditure data — integrating internal meter telemetry would increase precision
- Flags correlation signals, not root causes

---

## Data Source

Victorian Gambling and Casino Control Commission (VGCCC) open data:

- [Current Gaming Expenditure by Venue](https://discover.data.vic.gov.au/dataset/current-gaming-expenditure-by-venue)
- [Current Gaming Expenditure by LGA – Monthly](https://discover.data.vic.gov.au/dataset/current-gaming-expenditure-by-lga-monthly)
