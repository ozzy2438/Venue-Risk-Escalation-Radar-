"""
Tüm pipeline parametreleri tek dosyada.
Değiştirmek istediğinde sadece buraya dokun.
"""

# ── Veri Kaynakları ──
# Dataset 1: Venue bazlı (primary)
# ✅ GERÇEK VGCCC venue verisi (525 venue, 2022-2025, 6 yarıyıl)
# Kaynak: https://discover.data.vic.gov.au/dataset/current-gaming-expenditure-by-venue
VENUE_DATA_URL = "https://www.vgccc.vic.gov.au/sites/default/files/2025-07/current_gaming_expenditure_venue_0.xlsx"
VENUE_DATA_LOCAL = "data/raw/venue_real.xlsx"  # Local cache

# Dataset 2: LGA bazlı (aylık, enrichment için)
# ✅ GERÇEK VGCCC VERİSİ (57 LGA, 3 dönem: July-Sep 2025)
LGA_DATA_URL = "data/raw/vgccc_lga_clean.xlsx"  # Real VGCCC data (cleaned)

# Hangi veri setlerini kullanacak
USE_LGA_DATA = True  # ✅ Gerçek LGA verisi ile enrichment yap

# ── Feature Engineering ──
ROLLING_WINDOW = 6          # baseline hesaplanacak dönem sayısı
MIN_PERIODS = 3             # pencerede minimum geçerli dönem

# ── Anomali Eşikleri ──
Z_THRESHOLD = 3.0           # |z| > bu değer → anomali
EPSILON = 1e-6              # sıfıra bölmeyi önle

# ── Forecast ──
FORECAST_HORIZON = 8        # kaç dönem ileriye tahmin

# ── Urgency Ağırlıkları (toplam = 1.0) ──
W_SELF = 0.30               # kendi geçmişine göre sapma
W_PEER = 0.25               # LGA peer grubuna göre sapma
W_SIZE = 0.20               # venue büyüklüğü (ticari etki)
W_FORECAST = 0.25           # forecast sapmasi

# ── Tier Eşikleri (Percentile-Based Adaptive) ──
# Tier'lar veri dağılımına göre otomatik ayarlanır.
# TIER1_PCT = En riskli %5 → acil aksiyon
# TIER2_PCT = Sonraki %15 → uzaktan izleme
# Geri kalan %80 → standart izleme
TIER1_PCT = 5.0              # Top %5 → Tier 1
TIER2_PCT = 20.0             # Top %20 → Tier 1 + Tier 2
# Min absolute z-score: percentile'dan bağımsız, düşük riskli venue'ları filtrele
TIER_MIN_Z = 1.5             # Bu z-score altındaki venue kesinlikle Tier 1 olamaz

# ── Monitoring ──
DRIFT_MEAN_THRESHOLD = 0.15         # ortalama skor bu kadar kayarsa alarm
MAX_TIER1_PCT = 20.0                # Tier 1 oranı bunun üzerindeyse eşikleri kontrol et
MONITORING_DIR = "reports/monitoring"
SCORE_HISTORY_FILE = "reports/monitoring/score_history.csv"

# ── Çıktı Yolları ──
OUTPUT_DATA = "data/processed/scored_venues.parquet"
OUTPUT_MEMO = "reports/weekly_ops_memo.txt"
OUTPUT_CHARTS_DIR = "reports/"
