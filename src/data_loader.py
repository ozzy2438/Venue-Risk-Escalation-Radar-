"""
Adım 1: VGCCC verisini indir, temizle, uzun formata çevir.
Desteklenen veri setleri:
  1. Venue bazlı (primary)
  2. LGA bazlı (enrichment/validation)
"""

import pandas as pd
import numpy as np
from pathlib import Path


def download_data(url: str, save_path: str = "data/raw/expenditure_latest.xlsx") -> str:
    """Excel veya CSV dosyasını indir ve diske kaydet. Local dosya da destekler."""
    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Eğer local dosya ise
    if not url.startswith('http'):
        import shutil
        if Path(url).exists():
            # Eğer kaynak ve hedef aynı değilse kopyala
            if Path(url).resolve() != Path(save_path).resolve():
                shutil.copy(url, save_path)
            df = pd.read_excel(url) if url.endswith('.xlsx') else pd.read_csv(url)
            print(f"✅ Local veri yüklendi: {save_path}  ({len(df)} satır)")
            return save_path
        else:
            raise FileNotFoundError(f"Local dosya bulunamadı: {url}")
    
    # URL ise indir
    if url.lower().endswith('.csv'):
        df = pd.read_csv(url)
        df.to_csv(save_path, index=False)
    else:
        df = pd.read_excel(url, sheet_name=0)
        df.to_excel(save_path, index=False)
    
    print(f"✅ Veri indirildi: {save_path}  ({len(df)} satır)")
    return save_path


def load_and_clean(filepath: str) -> pd.DataFrame:
    """
    Ham Excel'i oku → uzun formata çevir → temizle.
    
    VGCCC dosyası genellikle şu yapıda:
      Venue | LGA | Municipality | EGMs | Dönem1 | Dönem2 | ...
    
    Dönem sütunları expenditure değerlerini içerir.
    """
    raw = pd.read_excel(filepath, sheet_name=0)

    # ── Kolon isimlerini standartlaştır ──
    raw.columns = raw.columns.str.strip()

    # Sabit (id) kolonları bul — sayısal olmayanlar + EGMs
    # Heuristik: ilk birkaç kolon genelde venue bilgisi
    potential_id_cols = []
    for col in raw.columns:
        # Eğer kolonun çoğunluğu string ise → id kolonu
        if raw[col].dtype == "object" or col.upper() in ["VENUE", "LGA", "MUNICIPALITY", "REGION"]:
            potential_id_cols.append(col)

    # EGMs kolonu bul
    egm_col = None
    for col in raw.columns:
        if "egm" in col.lower() or "machine" in col.lower():
            egm_col = col
            break

    if egm_col and egm_col not in potential_id_cols:
        potential_id_cols.append(egm_col)

    # Geri kalan kolonlar → dönem (expenditure) kolonları
    value_cols = [c for c in raw.columns if c not in potential_id_cols]

    if not value_cols:
        raise ValueError(
            f"Dönem sütunları bulunamadı. Mevcut kolonlar: {raw.columns.tolist()}"
        )

    print(f"  ID kolonları  : {potential_id_cols}")
    print(f"  Dönem kolonları: {len(value_cols)} adet")

    # ── Uzun formata çevir ──
    df = raw.melt(
        id_vars=potential_id_cols,
        value_vars=value_cols,
        var_name="Period",
        value_name="Expenditure",
    )

    # ── Kolon isimlerini standartlaştır ──
    rename_map = {}
    for col in df.columns:
        cl = col.lower().strip()
        if cl in ["venue", "venue name", "venue_name"]:
            rename_map[col] = "Venue"
        elif cl in ["lga", "local government area"]:
            rename_map[col] = "LGA"
        elif "egm" in cl or "machine" in cl:
            rename_map[col] = "EGMs"
        elif cl in ["municipality", "region"]:
            rename_map[col] = "Municipality"

    df = df.rename(columns=rename_map)

    # ── Tip dönüşümleri ──
    df["Expenditure"] = pd.to_numeric(df["Expenditure"], errors="coerce")
    if "EGMs" in df.columns:
        df["EGMs"] = pd.to_numeric(df["EGMs"], errors="coerce")

    # ── Temizlik ──
    initial_len = len(df)
    df = df.dropna(subset=["Expenditure"])

    if "EGMs" in df.columns:
        df = df[df["EGMs"] > 0].copy()

    if "Venue" in df.columns:
        df = df[df["Venue"].notna() & (df["Venue"].str.strip() != "")].copy()

    print(f"  Temizlik: {initial_len} → {len(df)} satır")
    print(f"  Benzersiz venue: {df['Venue'].nunique()}")

    return df.reset_index(drop=True)


def load_and_clean_real_venue(filepath: str) -> pd.DataFrame:
    """
    Gerçek VGCCC venue Excel dosyasını yükle ve uzun formata çevir.

    Dosya yapısı (her yıl için ayrı sheet):
      Sheet: 'Detail Data YYYY - YYYY'
      Header satırı: 8 (0-indexed)
      Kolonlar: Name | Region | LGA Name | Venue type |
                Expenditure H1 | Expenditure H2 | Expenditure Full Year |
                Average EGM Numbers

    Her sheet'ten H1 ve H2 dönemleri ayrı satır olarak çıkarılır.
    """
    xl = pd.ExcelFile(filepath)
    detail_sheets = [s for s in xl.sheet_names if s.startswith("Detail Data")]

    if not detail_sheets:
        raise ValueError(
            f"Gerçek VGCCC formatı bulunamadı. "
            f"'Detail Data' sheet'i yok. Mevcut sheet'ler: {xl.sheet_names}"
        )

    all_rows = []
    for sheet in detail_sheets:
        raw = pd.read_excel(filepath, sheet_name=sheet, header=8)

        # Kolon isimlerini normalize et
        raw.columns = raw.columns.str.strip().str.replace(r"\s+", " ", regex=True)

        # Dolu venue satırlarını filtrele
        name_col = [c for c in raw.columns if c.lower().startswith("name")][0]
        raw = raw[raw[name_col].notna() & (raw[name_col].astype(str).str.strip() != "")].copy()

        # Expenditure ve EGM kolonlarını tespit et
        exp_cols = [c for c in raw.columns if "expenditure" in c.lower()]
        egm_col = [c for c in raw.columns if "egm" in c.lower() or "machine" in c.lower()]
        egm_col = egm_col[0] if egm_col else None

        lga_col = [c for c in raw.columns if "lga" in c.lower()][0] if any("lga" in c.lower() for c in raw.columns) else None
        region_col = [c for c in raw.columns if "region" in c.lower()][0] if any("region" in c.lower() for c in raw.columns) else None
        type_col = [c for c in raw.columns if "venue type" in c.lower() or "type" in c.lower()][0] if any("type" in c.lower() for c in raw.columns) else None

        # H1, H2, Full Year kolonlarını ayırt et
        # Full year kolonu en büyük tarihi aralığı kapsar (3. expenditure kolonu)
        if len(exp_cols) >= 2:
            h1_col = exp_cols[0]
            h2_col = exp_cols[1]
            # full_col = exp_cols[2] if len(exp_cols) >= 3 else None  # kullanmıyoruz
        else:
            h1_col = exp_cols[0] if exp_cols else None
            h2_col = None

        # H1 dönem başlangıç tarihini çıkar (forecast ve sort için datetime)
        def extract_period_start(col_name: str) -> "pd.Timestamp":
            """Kolon adından dönem başlangıç tarihini Timestamp olarak döndür."""
            import re
            # Örn: "1 Jul 24 - 31 Dec 24" → 2024-07-01
            match = re.search(r"(\d{1,2}\s+\w+\s+\d{2,4})", col_name)
            if match:
                try:
                    return pd.to_datetime(match.group(1), dayfirst=True)
                except Exception:
                    pass
            # Fallback: sheet adından yıl al (H1 → Temmuz, H2 → Ocak)
            year_match = re.search(r"(\d{4})\s*-\s*(\d{4})", sheet)
            if year_match:
                start_year = int(year_match.group(1))
                return pd.Timestamp(f"{start_year}-07-01")
            return pd.Timestamp("1900-01-01")

        id_info = {}
        id_info["Venue"] = raw[name_col].str.strip()
        if region_col:
            id_info["Region"] = raw[region_col].str.strip()
        if lga_col:
            id_info["LGA"] = raw[lga_col].str.strip()
        if type_col:
            id_info["VenueType"] = raw[type_col].str.strip()
        if egm_col:
            id_info["EGMs"] = pd.to_numeric(raw[egm_col], errors="coerce")

        base_df = pd.DataFrame(id_info)

        # H1 satırları
        if h1_col:
            h1 = base_df.copy()
            h1["Period"] = extract_period_start(h1_col)
            h1["PeriodLabel"] = h1_col.replace("\n", " ").strip()
            h1["Expenditure"] = pd.to_numeric(raw[h1_col].values, errors="coerce")
            all_rows.append(h1)

        # H2 satırları
        if h2_col:
            h2 = base_df.copy()
            h2["Period"] = extract_period_start(h2_col)
            h2["PeriodLabel"] = h2_col.replace("\n", " ").strip()
            h2["Expenditure"] = pd.to_numeric(raw[h2_col].values, errors="coerce")
            all_rows.append(h2)

    df = pd.concat(all_rows, ignore_index=True)

    # Temizlik
    initial_len = len(df)
    df = df.dropna(subset=["Expenditure"])
    df = df[df["Expenditure"] > 0]
    if "EGMs" in df.columns:
        df = df[df["EGMs"] > 0]

    print(f"  Temizlik: {initial_len} → {len(df)} satır")
    print(f"  Benzersiz venue : {df['Venue'].nunique()}")
    print(f"  Benzersiz dönem : {df['Period'].nunique()} — {sorted(df['Period'].unique())}")
    print(f"  Son dönem       : {df['Period'].max().strftime('%Y-%m-%d')}")

    return df.reset_index(drop=True)


def load_and_clean_lga(filepath: str) -> pd.DataFrame:
    """
    LGA bazlı aylık veriyi yükle ve temizle.
    
    Tipik format:
      LGA | Month/Period | Expenditure | EGMs (opsiyonel)
    
    Bu veri peer baseline hesaplamalarını güçlendirmek için kullanılır.
    """
    # Dosya tipine göre okuma
    if filepath.lower().endswith('.csv'):
        raw = pd.read_csv(filepath)
    else:
        raw = pd.read_excel(filepath, sheet_name=0)
    
    # Kolon isimlerini standartlaştır
    raw.columns = raw.columns.str.strip()

    # Eğer dosya zaten uzun formatta ise (Period + LGA_Expenditure kolonları var)
    if "LGA_Expenditure" in raw.columns and "Period" in raw.columns:
        print(f"  LGA verisi zaten uzun formatta ({len(raw)} satır).")
        df = raw.copy()
        df["LGA_Expenditure"] = pd.to_numeric(df["LGA_Expenditure"], errors="coerce")
        df = df.dropna(subset=["LGA_Expenditure"])
        if "LGA" in df.columns:
            df = df[df["LGA"].notna() & (df["LGA"].str.strip() != "")].copy()
        print(f"  Temizlik sonrası: {len(df)} satır")
        print(f"  Benzersiz LGA: {df['LGA'].nunique()}")
        return df.reset_index(drop=True)

    # LGA bazlı verinin yapısını tespit et
    # Genellikle: LGA | dönem kolonları...
    potential_id_cols = []

    for col in raw.columns:
        if raw[col].dtype == "object" or col.upper() in ["LGA", "REGION", "LOCAL GOVERNMENT AREA"]:
            potential_id_cols.append(col)

    # EGMs varsa ekle
    egm_col = None
    for col in raw.columns:
        if "egm" in col.lower() or "machine" in col.lower():
            egm_col = col
            potential_id_cols.append(col)
            break

    # Value kolonları
    value_cols = [c for c in raw.columns if c not in potential_id_cols]

    if not value_cols:
        raise ValueError(
            f"LGA verisinde dönem sütunları bulunamadı. Kolonlar: {raw.columns.tolist()}"
        )

    print(f"  LGA ID kolonları  : {potential_id_cols}")
    print(f"  LGA dönem kolonları: {len(value_cols)} adet")
    
    # Uzun formata çevir
    df = raw.melt(
        id_vars=potential_id_cols,
        value_vars=value_cols,
        var_name="Period",
        value_name="LGA_Expenditure",
    )
    
    # Kolon isimlendirme
    rename_map = {}
    for col in df.columns:
        cl = col.lower().strip()
        if cl in ["lga", "local government area", "region"]:
            rename_map[col] = "LGA"
        elif "egm" in cl or "machine" in cl:
            rename_map[col] = "LGA_EGMs"
    
    df = df.rename(columns=rename_map)
    
    # Tip dönüşümleri
    df["LGA_Expenditure"] = pd.to_numeric(df["LGA_Expenditure"], errors="coerce")
    if "LGA_EGMs" in df.columns:
        df["LGA_EGMs"] = pd.to_numeric(df["LGA_EGMs"], errors="coerce")
    
    # Temizlik
    initial_len = len(df)
    df = df.dropna(subset=["LGA_Expenditure"])
    
    if "LGA" in df.columns:
        df = df[df["LGA"].notna() & (df["LGA"].str.strip() != "")].copy()
    
    print(f"  LGA temizlik: {initial_len} → {len(df)} satır")
    print(f"  Benzersiz LGA: {df['LGA'].nunique()}")
    
    return df.reset_index(drop=True)
