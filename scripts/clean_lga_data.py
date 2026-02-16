"""
Gerçek VGCCC LGA verisini düzenle ve kaydet
"""
import pandas as pd
import numpy as np
from pathlib import Path

# Gerçek VGCCC LGA verisini oku
df = pd.read_excel(
    'data/raw/vgccc_lga_real.xls', 
    sheet_name='Detail Data 2025-2026',
    header=9
)

print("=== GERÇEK VGCCC LGA VERİSİNİ DÜZENLİYORUZ ===")
print(f"Ham boyut: {df.shape}")

# Boş satırları temizle
df = df.dropna(subset=['LGA Name'])

# LGA Name ve Region kolonlarını al
lga_names = df['LGA Name'].values
regions = df['Region'].values

# Player Loss kolonlarını topla
# Kolonlar: 'Player Loss', 'Player Loss.1', 'Player Loss.2', ... 'Player Loss.12'
player_loss_cols = ['Player Loss'] + [f'Player Loss.{i}' for i in range(1, 13)]
player_loss_cols = [col for col in player_loss_cols if col in df.columns]

print(f"\nPlayer Loss kolonları: {len(player_loss_cols)}")
print(f"LGA sayısı: {len(lga_names)}")

# Uzun formata çevir
rows = []
for i, lga in enumerate(lga_names):
    region = regions[i]
    for month_idx, col in enumerate(player_loss_cols):
        value = df[col].iloc[i]
        if pd.notna(value) and value > 0:
            # 2025-07'den başla (July 2025)
            month = 7 + month_idx
            year = 2025
            if month > 12:
                month = month - 12
                year = 2026
            
            period = f"{year}-{month:02d}-01"
            
            rows.append({
                'LGA': lga,
                'Region': region,
                'Period': period,
                'LGA_Expenditure': value
            })

result_df = pd.DataFrame(rows)

print(f"\nDüzenlenmiş boyut: {result_df.shape}")
print(f"Benzersiz LGA: {result_df['LGA'].nunique()}")
print(f"Benzersiz dönem: {result_df['Period'].nunique()}")

print(f"\nİlk 10 satır:")
print(result_df.head(10))

# Kaydet
output_path = 'data/raw/vgccc_lga_clean.xlsx'
result_df.to_excel(output_path, index=False)
print(f"\n✅ Temizlenmiş LGA verisi kaydedildi: {output_path}")
print(f"   • {len(result_df)} satır")
print(f"   • {result_df['LGA'].nunique()} LGA")
print(f"   • {result_df['Period'].nunique()} dönem")
