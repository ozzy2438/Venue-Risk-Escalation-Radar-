# Changelog

## [1.1.0] - 2026-02-15
### Eklenen
- **Dual Dataset Support:** Venue + LGA bazlı veri desteği
- LGA bazlı veri ile enrichment (bölgesel context)
- Yeni metrik: `venue_share_of_lga` (venue'nun LGA içindeki payı)
- CSV dosya formatı desteği (XLSX'e ek olarak)
- `load_and_clean_lga()` fonksiyonu
- Opsiyonel LGA verisi kullanımı (`USE_LGA_DATA` config)

### Değiştirildi
- `config.py`: `DATA_URL` → `VENUE_DATA_URL` + `LGA_DATA_URL`
- `feature_engineering.py`: `add_lga_peer_baseline()` LGA enrichment desteği
- `run_pipeline.py`: İki aşamalı veri yükleme (venue + LGA)

### Dokümantasyon
- `DUAL_DATASET_GUIDE.md` eklendi
- README.md güncellendi (dual dataset bilgisi)

## [1.0.0] - 2026-02-15
### Eklenen
- Tam pipeline: veri indirme → temizleme → feature engineering
- Robust Z-score anomali tespiti (self + peer)
- Prophet/ARIMA forecast modülü (8-dönem horizon)
- 4 bileşenli urgency scoring
- 3-tier operasyonel sınıflandırma
- Executive memo üretici
- Pipeline monitoring (data quality, alert dist., score drift)
- LGA risk bar chart + venue trend grafikleri
- GitHub Actions haftalık otomasyon
- pytest test suite (anomaly, scoring, monitoring)
- README + CHANGELOG dokümantasyonu

