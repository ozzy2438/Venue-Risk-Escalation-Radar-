"""
Gerçek VGCCC verilerini indir
"""
import requests
import pandas as pd
from pathlib import Path

# VGCCC dosya URL'leri (Güncellenmiş - Şubat 2026)
VENUE_URL = "https://www.vgccc.vic.gov.au/sites/default/files/current_gaming_expenditure_venue_0_2_0.xlsx"
LGA_URL = "https://www.vgccc.vic.gov.au/sites/default/files/2025-10/current_monthly_lga_data_release-24Oct25.xlsx"

def download_file(url: str, save_path: str):
    """Dosyayı indir ve kaydet"""
    print(f"📥 İndiriliyor: {url}")
    
    try:
        # Headers ekle (bazı siteler user-agent ister)
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        # Dosyayı kaydet
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        
        with open(save_path, 'wb') as f:
            f.write(response.content)
        
        # Dosya boyutu
        size_mb = len(response.content) / (1024 * 1024)
        print(f"✅ İndirildi: {save_path} ({size_mb:.2f} MB)")
        
        # İçeriğini hızlıca kontrol et
        try:
            df = pd.read_excel(save_path)
            print(f"   • {len(df)} satır, {len(df.columns)} kolon")
            print(f"   • Kolonlar: {df.columns.tolist()[:5]}...")
        except Exception as e:
            print(f"   ⚠ Excel okunamadı (normal olabilir): {e}")
        
        return save_path
        
    except Exception as e:
        print(f"❌ Hata: {e}")
        return None

# Ana işlem
if __name__ == "__main__":
    print("=" * 60)
    print("  VGCCC GERÇEK VERİ İNDİRME")
    print("=" * 60)
    print()
    
    # 1. Venue verisi
    print("1️⃣  VENUE BAZLI VERİ")
    print("-" * 60)
    venue_file = download_file(VENUE_URL, "data/raw/vgccc_venue_real.xls")
    print()
    
    # 2. LGA verisi
    print("2️⃣  LGA BAZLI VERİ")
    print("-" * 60)
    lga_file = download_file(LGA_URL, "data/raw/vgccc_lga_real.xls")
    print()
    
    print("=" * 60)
    if venue_file and lga_file:
        print("✅ Her iki dosya da başarıyla indirildi!")
        print()
        print("Sonraki adım:")
        print("  1. config.py'yi güncelle:")
        print(f"     VENUE_DATA_URL = '{venue_file}'")
        print(f"     LGA_DATA_URL = '{lga_file}'")
        print("  2. Pipeline'ı çalıştır:")
        print("     python scripts/run_pipeline.py")
    else:
        print("⚠ Bazı dosyalar indirilemedi")
    print("=" * 60)
