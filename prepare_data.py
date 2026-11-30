"""
Jalankan SEKALI untuk mengubah dataset mentah menjadi data/processed/returns_clean.csv
(sekitar 17.8 ribu baris, ringan, aman di-commit ke GitHub dan dipakai app Streamlit).

Contoh:
    python prepare_data.py
    python prepare_data.py --input data/raw/online_retail_II.xlsx
"""
import argparse
import sys
from pathlib import Path

import pipeline as pl


def main() -> int:
    parser = argparse.ArgumentParser(description="Siapkan data retur Online Retail II")
    parser.add_argument("--input", default="data/raw/online_retail_II.xlsx",
                        help="Path file mentah (.xlsx atau .csv)")
    parser.add_argument("--output-dir", default="data/processed")
    args = parser.parse_args()

    src = Path(args.input)
    if not src.exists():
        print(f"[!] File tidak ditemukan: {src}\n"
              "    Unduh dataset 'Online Retail II' (UCI / Kaggle) lalu taruh di data/raw/.")
        return 1

    print(f"[1/3] Membaca {src} (file Excel besar, bisa 1-3 menit)...")
    df_raw = pl.load_raw(src)
    print(f"      Baris mentah: {len(df_raw):,}")

    print("[2/3] Cleaning + feature construction...")
    df_clean = pl.clean_returns(df_raw)
    print(f"      Baris retur bersih: {len(df_clean):,}")

    print("[3/3] Menyimpan...")
    path = pl.save_processed(df_clean, args.output_dir)
    print(f"      Tersimpan di {path}")
    print(f"      Total Lost_Revenue: GBP {df_clean['Lost_Revenue'].sum():,.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
