# 📊 Dual Dataset Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    VGCCC DATA SOURCES                            │
└─────────────────────────────────────────────────────────────────┘
                             │
              ┌──────────────┴──────────────┐
              │                             │
              ▼                             ▼
    ┌──────────────────┐         ┌──────────────────┐
    │  VENUE DATA      │         │   LGA DATA       │
    │  (Primary)       │         │  (Enrichment)    │
    │                  │         │                  │
    │ • Venue name     │         │ • LGA name       │
    │ • LGA            │         │ • Period         │
    │ • EGMs           │         │ • Expenditure    │
    │ • Expenditure    │         │ • EGMs (opt)     │
    │ • Period         │         │                  │
    └──────────────────┘         └──────────────────┘
              │                             │
              │ load_and_clean()            │ load_and_clean_lga()
              │                             │
              ▼                             ▼
    ┌──────────────────┐         ┌──────────────────┐
    │  CLEANED VENUE   │         │  CLEANED LGA     │
    │  DataFrame       │         │  DataFrame       │
    └──────────────────┘         └──────────────────┘
              │                             │
              │                             │
              └──────────────┬──────────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │  FEATURE ENGINEERING │
                  │                      │
                  │  1. Spend per EGM    │
                  │  2. Rolling baseline │
                  │  3. Peer comparison  │
                  │     + LGA enrichment │
                  └──────────────────────┘
                             │
                             ▼
              ┌──────────────────────────────┐
              │  ENRICHED VENUE DataFrame    │
              │                              │
              │  • spend_per_egm             │
              │  • rolling_median            │
              │  • rolling_mad               │
              │  • lga_median                │
              │  • lga_mad                   │
              │  • LGA_Expenditure  ←─ NEW  │
              │  • venue_share_of_lga ←─ NEW│
              └──────────────────────────────┘
                             │
                ┌────────────┴────────────┐
                │                         │
                ▼                         ▼
    ┌──────────────────┐      ┌──────────────────┐
    │ ANOMALY          │      │  FORECASTING     │
    │ DETECTION        │      │  (Prophet/ARIMA) │
    │                  │      │                  │
    │ • Self Z-score   │      │ • 8-period       │
    │ • Peer Z-score   │      │   forecast       │
    └──────────────────┘      └──────────────────┘
                │                         │
                └────────────┬────────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │  URGENCY SCORING     │
                  │                      │
                  │  30% Self anomaly    │
                  │  25% Peer anomaly    │
                  │  20% Venue size      │
                  │  25% Forecast dev    │
                  └──────────────────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │  TIER ASSIGNMENT     │
                  │                      │
                  │  Tier 1: ≥ 0.75      │
                  │  Tier 2: ≥ 0.45      │
                  │  Tier 3: < 0.45      │
                  └──────────────────────┘
                             │
                             ▼
              ┌──────────────────────────────┐
              │  OUTPUTS                     │
              │                              │
              │  • Executive Memo            │
              │  • LGA Risk Chart            │
              │  • Venue Trend Charts        │
              │  • Scored Parquet File       │
              │  • Monitoring Logs           │
              └──────────────────────────────┘
```

## Key Benefits of Dual Dataset

### Without LGA Data (Venue Only)
```
Venue → Anomaly Detection → Peer comparison based on venue aggregation
       ↓
  Limited context: Can't distinguish venue vs regional issues
```

### With LGA Data (Venue + LGA)
```
Venue + LGA → Enhanced Peer Comparison → Regional context
            ↓
  Rich context: 
  • Venue problem vs regional trend
  • Market share changes
  • Cross-validation possible
```

## Example Scenarios

### Scenario 1: Venue-Specific Issue
```
Venue Expenditure:  ↓ 20%  (Tier 1 Alert)
LGA Total:          → 0%   (Normal)
→ Equipment failure or operational issue at venue
```

### Scenario 2: Regional Trend
```
Venue Expenditure:  ↓ 15%  (Tier 2 Alert)
LGA Total:          ↓ 18%  (Regional decline)
→ Economic downturn or seasonal effect in region
```

### Scenario 3: Market Share Change
```
Venue Expenditure:  → 0%   (Normal)
venue_share_of_lga: ↓ 25%  (Used to be 30%)
→ New competitor opened or capacity reduced
```

## Configuration Options

### Option 1: Both Datasets (Recommended)
```python
# src/config.py
USE_LGA_DATA = True
VENUE_DATA_URL = "https://..."
LGA_DATA_URL = "https://..."
```
**Features:** 18 columns, enriched peer comparison

### Option 2: Venue Only
```python
# src/config.py
USE_LGA_DATA = False
VENUE_DATA_URL = "https://..."
```
**Features:** 14 columns, basic peer comparison

## Data Quality Checks

```
Pipeline Monitor:
├── Data Quality
│   ├── Venue data completeness
│   └── LGA data completeness (if enabled)
├── Alert Distribution
│   └── Tier 1/2/3 ratios
└── Score Drift
    └── Week-over-week changes
```
