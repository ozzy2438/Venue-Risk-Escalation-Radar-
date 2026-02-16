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

```text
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

## Dashboard

### Regional Risk Heat Map

![LGA Risk Chart](docs/chart_lga_risk.png)

> **What you're looking at:** Top 15 LGAs ranked by average urgency score across their venues. Colour intensity signals risk concentration — dark red = highest. Each bar shows the number of venues in that region and flags any Tier 1 escalations in red. Shire of Colac-Otway, City of Whittlesea, and Rural City of Mildura lead this cycle, with Mildura carrying the highest Tier 1 count (3 venues).

---

### Venue-Level Spend Trend — Top Flagged Venues

Each chart below shows a single venue's **spend per EGM** over time: solid line = actuals, dashed = 6-period rolling median baseline, red dots = flagged anomalies (|z| > 3), blue dashes = Prophet/ARIMA forecast with 90% confidence band.

<table>
<tr>
<td width="50%">

**Dorset Gardens Hotel** · City of Maroondah · Tier 1

![Venue Trend 1](docs/chart_venue_trend_1.png)

Stable spend history throughout 2022–2024. Peer Z-score elevated (5.4) — this venue is outperforming its LGA peers, flagging a potential activity shift relative to the regional baseline.

</td>
<td width="50%">

**Morwell Bowling Club** · City of Latrobe · Tier 1

![Venue Trend 2](docs/chart_venue_trend_2.png)

Two confirmed self-anomalies: z = −17.4 (Jul 2024) and z = −6.1 (Jan 2025) — back-to-back significant drops in spend/EGM. This is the clearest escalation signal in the dataset this cycle.

</td>
</tr>
<tr>
<td width="50%">

**The Chase Hotel** · City of Whitehorse · Tier 1

![Venue Trend 3](docs/chart_venue_trend_3.png)

Flat historical baseline with elevated peer Z-score (3.7). The venue's spend/EGM sits above regional peers across multiple periods, warranting a closer look at machine mix and customer concentration.

</td>
<td width="50%">

#### How to read these charts

| Element | Meaning |
| ------- | ------- |
| Dark line | Actual spend per EGM each period |
| Dashed line | Rolling 6-period median (your baseline) |
| Red dot | Anomaly — z-score exceeds ±3 |
| z = value | How many standard deviations from baseline |
| Blue dashes | Forecast (Prophet / ARIMA fallback) |
| Blue band | 90% confidence interval |

</td>
</tr>
</table>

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
