"""
Pipeline pemrosesan data retur (pembatalan transaksi) - Online Retail II.

Logika di sini mengikuti notebook `notebooks/return_loss_analysis.ipynb`:
  1. Data integration  : gabung semua sheet / file, hapus duplikat
  2. Quality assessment: ambil invoice berawalan 'C', buang anomali & noise StockCode
  3. Feature construction: Lost_Revenue + komponen waktu
  4. Agregasi + diskritisasi: dataset pelanggan, produk, dan waktu
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- #
# Konstanta (sama dengan notebook)
# --------------------------------------------------------------------------- #
STOCKCODE_PATTERN = r"^\d{5}[a-zA-Z]?$"  # 5 angka, opsional 1 huruf

DEFAULT_CUSTOMER_BINS = (50, 200)    # <=50 Aman, 51-200 Warning, >200 Bahaya (GBP)
DEFAULT_PRODUCT_BINS = (5, 30)       # <=5 Aman, 6-30 Minor, >30 Cacat Massal (kali)
DEFAULT_MONTH_THRESHOLD = 300        # >300 invoice retur / bulan = Banyak Retur

CUSTOMER_LABELS = ["Aman", "Warning", "Bahaya"]
PRODUCT_LABELS = ["Kualitas Aman", "Evaluasi Minor", "Indikasi Cacat Massal"]
MONTH_LABELS = ["Normal", "Banyak Retur"]

REQUIRED_COLUMNS = [
    "Invoice", "StockCode", "Description", "Quantity",
    "InvoiceDate", "Price", "Customer ID", "Country",
]

CLEAN_COLUMNS = REQUIRED_COLUMNS + [
    "Lost_Revenue", "Return_Year", "Return_Month", "Return_DayOfWeek", "Return_Hour",
]


# --------------------------------------------------------------------------- #
# 1-3. Load + cleaning + feature construction
# --------------------------------------------------------------------------- #
def load_raw(source) -> pd.DataFrame:
    """Baca dataset mentah (.xlsx dengan banyak sheet, atau .csv) lalu gabungkan.

    `source` boleh path (str/Path) atau file-like object (mis. dari st.file_uploader).
    """
    name = str(getattr(source, "name", source)).lower()
    if name.endswith(".csv"):
        frames = [pd.read_csv(source)]
    else:
        # sheet_name=None -> semua sheet (Year 2009-2010 & Year 2010-2011)
        frames = list(pd.read_excel(source, sheet_name=None, engine="openpyxl").values())

    df = pd.concat(frames, ignore_index=True)

    # Beberapa versi dataset memakai nama kolom berbeda
    df = df.rename(columns={"InvoiceNo": "Invoice", "UnitPrice": "Price", "CustomerID": "Customer ID"})
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Kolom wajib tidak ditemukan: {missing}")
    return df[REQUIRED_COLUMNS]


def clean_returns(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Dari data mentah -> tabel retur bersih lengkap dengan fitur turunan."""
    df = df_raw.copy()
    df["Invoice"] = df["Invoice"].astype(str).str.strip().str.upper()

    # Hanya invoice pembatalan ('C'). Duplikat persis hanya relevan di subset ini,
    # jadi filter dulu agar jauh lebih hemat memori (hasil identik dengan notebook).
    df = df[df["Invoice"].str.startswith("C")]
    df = df.drop_duplicates()

    # Anomali: invoice 'C' tetapi Quantity tidak negatif
    df = df[df["Quantity"] < 0]

    # Noise administratif: StockCode bukan produk fisik (POST, M, DOT, BANK CHARGES, dst.)
    df["StockCode"] = df["StockCode"].astype(str).str.strip()
    df = df[df["StockCode"].str.match(STOCKCODE_PATTERN)].copy()
    df = df.reset_index(drop=True)

    # Feature construction
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    df["Lost_Revenue"] = (df["Quantity"].abs() * df["Price"]).round(2)
    df["Return_Year"] = df["InvoiceDate"].dt.year
    df["Return_Month"] = df["InvoiceDate"].dt.month
    df["Return_DayOfWeek"] = df["InvoiceDate"].dt.day_name()
    df["Return_Hour"] = df["InvoiceDate"].dt.hour

    # Customer ID sebagai integer nullable (tanpa '.0')
    df["Customer ID"] = df["Customer ID"].astype("Int64")
    return df[CLEAN_COLUMNS]


def load_clean_csv(source) -> pd.DataFrame:
    """Baca returns_clean.csv hasil prepare_data.py."""
    df = pd.read_csv(source, parse_dates=["InvoiceDate"])
    df["Customer ID"] = df["Customer ID"].astype("Int64")
    return df


# --------------------------------------------------------------------------- #
# 4. Agregasi + diskritisasi
# --------------------------------------------------------------------------- #
def build_customer(df: pd.DataFrame, bins=DEFAULT_CUSTOMER_BINS) -> pd.DataFrame:
    out = (
        df.dropna(subset=["Customer ID"])
        .groupby("Customer ID")
        .agg(
            Total_Barang_Retur=("Quantity", lambda x: abs(x.sum())),
            Total_Kerugian=("Lost_Revenue", "sum"),
            Frekuensi_Retur=("Invoice", "nunique"),
        )
        .sort_values("Total_Kerugian", ascending=False)
    )
    out["Label_Pelanggan"] = pd.cut(
        out["Total_Kerugian"], bins=[-1, bins[0], bins[1], np.inf], labels=CUSTOMER_LABELS
    )
    return out


def build_product(df: pd.DataFrame, bins=DEFAULT_PRODUCT_BINS) -> pd.DataFrame:
    out = (
        df.groupby("Description")
        .agg(
            Total_Unit_Retur=("Quantity", lambda x: abs(x.sum())),
            Total_Kerugian_Produk=("Lost_Revenue", "sum"),
            Rata_Rata_Harga=("Price", "mean"),
            Frekuensi_Dikomplain=("Invoice", "nunique"),
        )
        .sort_values("Total_Kerugian_Produk", ascending=False)
    )
    out["Status_Kualitas"] = pd.cut(
        out["Frekuensi_Dikomplain"], bins=[-1, bins[0], bins[1], np.inf], labels=PRODUCT_LABELS
    )
    return out


def build_waktu(df: pd.DataFrame, threshold=DEFAULT_MONTH_THRESHOLD) -> pd.DataFrame:
    out = (
        df.groupby(["Return_Year", "Return_Month"])
        .agg(
            Total_Kerugian_Bulanan=("Lost_Revenue", "sum"),
            Total_Frekuensi_Retur=("Invoice", "nunique"),
        )
        .sort_values(by=["Return_Year", "Return_Month"])
        .reset_index()
    )
    out["Status_Musim"] = pd.cut(
        out["Total_Frekuensi_Retur"], bins=[-1, threshold, np.inf], labels=MONTH_LABELS
    )
    out["Periode"] = (
        out["Return_Year"].astype(str) + "-" + out["Return_Month"].astype(str).str.zfill(2)
    )
    return out


# --------------------------------------------------------------------------- #
# Util
# --------------------------------------------------------------------------- #
def save_processed(df_clean: pd.DataFrame, out_dir: str | Path = "data/processed") -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "returns_clean.csv"
    df_clean.to_csv(path, index=False)
    return path
