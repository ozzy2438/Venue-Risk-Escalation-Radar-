"""
Test verisi oluştur - Gerçek VGCCC yapısında
"""
import pandas as pd
import numpy as np
from pathlib import Path

# Seed
np.random.seed(42)

# Test verisi parametreleri
n_venues = 50
n_periods = 12  # 12 aylık veri

venues = [f"Venue_{i:03d}" for i in range(n_venues)]
lgas = ["Melbourne", "Yarra", "Geelong", "Ballarat", "Bendigo"] * 10
municipalities = lgas  # Basitleştirme

# Dönem isimleri
periods = [f"2024-{i+1:02d}" for i in range(n_periods)]

# Venue listesi
venue_data = {
    "Venue": venues,
    "LGA": lgas,
    "Municipality": municipalities,
    "EGMs": np.random.randint(10, 100, n_venues)
}

# Her dönem için expenditure ekle
for period in periods:
    # Her venue için harcama oluştur
    expenditures = []
    for i in range(n_venues):
        egms = venue_data["EGMs"][i]
        # Makine başına ortalama 3000-8000 AUD/ay
        spend_per_egm = np.random.uniform(3000, 8000)
        # Rastgele %20 varyasyon
        noise = np.random.normal(1.0, 0.2)
        total_expenditure = egms * spend_per_egm * noise
        expenditures.append(max(0, total_expenditure))
    
    venue_data[period] = expenditures

# DataFrame oluştur
df = pd.DataFrame(venue_data)

# Kaydet
Path("data/raw").mkdir(parents=True, exist_ok=True)
df.to_excel("data/raw/venue_expenditure.xlsx", index=False)

print(f"✅ Test verisi oluşturuldu!")
print(f"  • {n_venues} venue")
print(f"  • {n_periods} dönem")
print(f"  • {len(df.columns)} kolon")
print(f"\nKolonlar: {df.columns.tolist()[:5]}...")
print(f"\nİlk 3 satır:")
print(df.head(3))
