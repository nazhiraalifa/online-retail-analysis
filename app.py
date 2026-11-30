"""
Dashboard Streamlit: Evaluasi Kerugian Akibat Retur / Pembatalan Transaksi
Dataset: Online Retail II (UCI Machine Learning Repository)

Jalankan:  streamlit run app.py
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import pipeline as pl

PROCESSED_PATH = Path("data/processed/returns_clean.csv")
DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
RED, GREY = "#B22222", "#8DA0B3"

st.set_page_config(page_title="Dashboard Kerugian Retur", page_icon="📦", layout="wide")


# --------------------------------------------------------------------------- #
# Data loading
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner="Memuat data...")
def load_processed(path: str) -> pd.DataFrame:
    return pl.load_clean_csv(path)


@st.cache_data(show_spinner="Memproses file yang diunggah (file Excel besar bisa 1-3 menit)...")
def process_upload(data: bytes, name: str) -> pd.DataFrame:
    buf = io.BytesIO(data)
    buf.name = name
    if name.lower().endswith(".csv"):
        df = pd.read_csv(io.BytesIO(data))
        if "Lost_Revenue" in df.columns:  # sudah berupa returns_clean.csv
            return pl.load_clean_csv(io.BytesIO(data))
    return pl.clean_returns(pl.load_raw(buf))


def gbp(x: float) -> str:
    return f"£{x:,.0f}"


def get_data() -> pd.DataFrame:
    with st.sidebar:
        st.header("📂 Sumber data")
        up = st.file_uploader(
            "Unggah data sendiri (opsional)",
            type=["xlsx", "csv"],
            help="Boleh file mentah Online Retail II (.xlsx/.csv) atau returns_clean.csv.",
        )
    if up is not None:
        try:
            return process_upload(up.getvalue(), up.name)
        except Exception as e:  # noqa: BLE001
            st.error(f"Gagal memproses file: {e}")
            st.stop()
    if PROCESSED_PATH.exists():
        return load_processed(str(PROCESSED_PATH))

    st.title("📦 Dashboard Kerugian Akibat Retur")
    st.warning("Data olahan belum ditemukan (`data/processed/returns_clean.csv`).")
    st.markdown(
        """
**Cara menyiapkan data (cukup sekali):**
1. Unduh dataset *Online Retail II* (UCI / Kaggle), simpan sebagai `data/raw/online_retail_II.xlsx`.
2. Jalankan `python prepare_data.py`.
3. Muat ulang halaman ini.

Atau langsung unggah file mentah lewat panel di sebelah kiri.
"""
    )
    st.stop()


df_all = get_data()

# --------------------------------------------------------------------------- #
# Sidebar: filter
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("🔎 Filter")
    d_min, d_max = df_all["InvoiceDate"].min().date(), df_all["InvoiceDate"].max().date()
    date_range = st.date_input("Rentang tanggal", (d_min, d_max), min_value=d_min, max_value=d_max)
    if not (isinstance(date_range, tuple) and len(date_range) == 2):
        st.info("Pilih tanggal akhir untuk menerapkan filter.")
        st.stop()

    countries = sorted(df_all["Country"].dropna().unique())
    sel_countries = st.multiselect("Negara", countries, default=countries,
                                   help="Kosongkan/ubah untuk fokus ke negara tertentu.")

    st.subheader("Outlier")
    drop_outlier = st.checkbox(
        "Sembunyikan invoice retur ekstrem", value=False,
        help="Beberapa pembatalan massal (puluhan ribu unit) mendominasi grafik. "
             "Aktifkan untuk melihat pola retur 'normal'.",
    )
    outlier_limit = st.number_input("Batas nilai per invoice (£)", 1000, 200000, 10000, 1000,
                                    disabled=not drop_outlier)

    with st.expander("⚙️ Ambang batas diskritisasi"):
        c_aman = st.number_input("Pelanggan 'Aman' hingga (£)", 1, 10000, pl.DEFAULT_CUSTOMER_BINS[0])
        c_warn = st.number_input("Pelanggan 'Warning' hingga (£)", 2, 100000, pl.DEFAULT_CUSTOMER_BINS[1])
        p_aman = st.number_input("Produk 'Aman' hingga (kali dikomplain)", 1, 1000, pl.DEFAULT_PRODUCT_BINS[0])
        p_minor = st.number_input("Produk 'Minor' hingga (kali dikomplain)", 2, 5000, pl.DEFAULT_PRODUCT_BINS[1])
        m_thr = st.number_input("Bulan 'Banyak Retur' jika invoice >", 1, 5000, pl.DEFAULT_MONTH_THRESHOLD)
        st.caption("Default = ambang yang dipakai di notebook.")

if c_warn <= c_aman or p_minor <= p_aman:
    st.sidebar.error("Batas atas harus lebih besar dari batas bawah.")
    st.stop()

# Terapkan filter
mask = (
    (df_all["InvoiceDate"].dt.date >= date_range[0])
    & (df_all["InvoiceDate"].dt.date <= date_range[1])
    & (df_all["Country"].isin(sel_countries))
)
df = df_all[mask]
if drop_outlier and not df.empty:
    inv_loss = df.groupby("Invoice")["Lost_Revenue"].transform("sum")
    df = df[inv_loss <= outlier_limit]

st.title("📦 Evaluasi Kerugian Akibat Retur / Pembatalan Transaksi")
st.caption("Online Retail II (UK online gift retailer, Des 2009 – Des 2011) • "
           "Kerugian = nilai transaksi yang dibatalkan (|Quantity| × Price)")

if df.empty:
    st.warning("Tidak ada data untuk filter ini. Ubah rentang tanggal atau negara.")
    st.stop()

df_cust = pl.build_customer(df, (c_aman, c_warn))
df_prod = pl.build_product(df, (p_aman, p_minor))
df_time = pl.build_waktu(df, m_thr)

# --------------------------------------------------------------------------- #
# KPI
# --------------------------------------------------------------------------- #
total_loss = df["Lost_Revenue"].sum()
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total kerugian", gbp(total_loss))
k2.metric("Invoice retur", f"{df['Invoice'].nunique():,}")
k3.metric("Pelanggan terdampak", f"{df['Customer ID'].nunique():,}",
          help="Tidak termasuk transaksi tanpa Customer ID.")
k4.metric("Produk terdampak", f"{df['Description'].nunique():,}")

# --------------------------------------------------------------------------- #
# Temuan otomatis (dihitung dari data terfilter)
# --------------------------------------------------------------------------- #
top_c = df_cust.iloc[0] if not df_cust.empty else None
top_p = df_prod.iloc[0]
peak = df_time.loc[df_time["Total_Kerugian_Bulanan"].idxmax()]
top5_share = df_cust["Total_Kerugian"].head(5).sum() / total_loss if not df_cust.empty else 0

with st.container(border=True):
    st.subheader("💡 Temuan utama (mengikuti filter)")
    if top_c is not None:
        st.markdown(
            f"- **Pelanggan terbesar:** ID `{int(top_c.name)}` menyumbang **{gbp(top_c['Total_Kerugian'])}** "
            f"({top_c['Total_Kerugian'] / total_loss:.0%} dari total) lewat "
            f"{int(top_c['Frekuensi_Retur'])} invoice. 5 pelanggan teratas = **{top5_share:.0%}** total kerugian."
        )
    st.markdown(
        f"- **Produk terbesar:** *{top_p.name}* — **{gbp(top_p['Total_Kerugian_Produk'])}** "
        f"dari {int(top_p['Total_Unit_Retur']):,} unit, hanya {int(top_p['Frekuensi_Dikomplain'])}× dikomplain."
    )
    st.markdown(
        f"- **Bulan terparah:** **{peak['Periode']}** dengan kerugian **{gbp(peak['Total_Kerugian_Bulanan'])}** "
        f"dari {int(peak['Total_Frekuensi_Retur'])} invoice retur."
    )
    st.caption("Kerugian terbesar umumnya berasal dari *sedikit pembatalan bernilai besar*, "
               "bukan dari retur yang paling sering terjadi. Coba aktifkan 'Sembunyikan invoice retur ekstrem' di sidebar.")

# --------------------------------------------------------------------------- #
# Tabs
# --------------------------------------------------------------------------- #
tab_ov, tab_cust, tab_prod, tab_time, tab_data = st.tabs(
    ["📊 Ringkasan", "👤 Pelanggan", "🛍️ Produk", "📅 Waktu", "🗂️ Data & Metodologi"]
)

# ---- Ringkasan ----
with tab_ov:
    n_top = st.slider("Jumlah produk teratas", 5, 20, 10)
    left, right = st.columns(2)

    top_n = df_prod.head(n_top).reset_index()
    fig = px.bar(top_n, x="Total_Kerugian_Produk", y="Description", orientation="h",
                 color="Total_Kerugian_Produk", color_continuous_scale="Reds",
                 labels={"Total_Kerugian_Produk": "Kerugian (£)", "Description": ""},
                 title=f"Top {n_top} produk berdasarkan kerugian retur")
    fig.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False,
                      template="plotly_white", margin=dict(l=0, r=10, t=50, b=0))
    left.plotly_chart(fig, width="stretch")

    fig = px.line(df_time, x="Periode", y="Total_Kerugian_Bulanan", markers=True,
                  labels={"Total_Kerugian_Bulanan": "Kerugian (£)", "Periode": "Periode"},
                  title="Tren kerugian bulanan")
    fig.update_traces(line_color=RED)
    fig.update_layout(template="plotly_white", margin=dict(l=0, r=10, t=50, b=0))
    fig.update_xaxes(tickangle=-45)
    right.plotly_chart(fig, width="stretch")
    right.caption(f"Data berakhir {df['InvoiceDate'].max():%d %b %Y}; bulan terakhir bisa belum penuh.")

# ---- Pelanggan ----
with tab_cust:
    if df_cust.empty:
        st.info("Tidak ada transaksi dengan Customer ID pada filter ini.")
    else:
        lab = (df_cust.groupby("Label_Pelanggan", observed=False)
               .agg(Jumlah_Pelanggan=("Total_Kerugian", "size"), Total_Kerugian=("Total_Kerugian", "sum"))
               .reset_index())
        c1, c2 = st.columns(2)
        color_map = {"Aman": "#4C9F70", "Warning": "#E0A030", "Bahaya": RED}
        f1 = px.bar(lab, x="Label_Pelanggan", y="Jumlah_Pelanggan", color="Label_Pelanggan",
                    color_discrete_map=color_map, title="Jumlah pelanggan per label",
                    labels={"Label_Pelanggan": "", "Jumlah_Pelanggan": "Pelanggan"}, text_auto=True)
        f2 = px.bar(lab, x="Label_Pelanggan", y="Total_Kerugian", color="Label_Pelanggan",
                    color_discrete_map=color_map, title="Total kerugian per label (£)",
                    labels={"Label_Pelanggan": "", "Total_Kerugian": "Kerugian (£)"})
        for f in (f1, f2):
            f.update_layout(showlegend=False, template="plotly_white", margin=dict(l=0, r=10, t=50, b=0))
        c1.plotly_chart(f1, width="stretch")
        c2.plotly_chart(f2, width="stretch")

        sel = st.multiselect("Filter label", pl.CUSTOMER_LABELS, default=pl.CUSTOMER_LABELS, key="cust_lab")
        show = df_cust[df_cust["Label_Pelanggan"].isin(sel)].reset_index()
        show["Customer ID"] = show["Customer ID"].astype(str)
        st.dataframe(
            show, width="stretch", hide_index=True,
            column_config={"Total_Kerugian": st.column_config.NumberColumn("Total Kerugian", format="£%.2f"),
                           "Total_Barang_Retur": st.column_config.NumberColumn("Unit Diretur"),
                           "Frekuensi_Retur": st.column_config.NumberColumn("Frekuensi Retur")},
        )
        st.download_button("⬇️ Unduh tabel pelanggan (CSV)", df_cust.reset_index().to_csv(index=False),
                           "customer_returns.csv", "text/csv")

# ---- Produk ----
with tab_prod:
    prod = df_prod.reset_index()
    fig = px.scatter(
        prod, x="Frekuensi_Dikomplain", y="Total_Kerugian_Produk", color="Status_Kualitas",
        size="Total_Unit_Retur", size_max=40, hover_name="Description", log_x=True, log_y=True,
        color_discrete_map={"Kualitas Aman": "#4C9F70", "Evaluasi Minor": "#E0A030",
                            "Indikasi Cacat Massal": RED},
        labels={"Frekuensi_Dikomplain": "Frekuensi dikomplain (invoice, log)",
                "Total_Kerugian_Produk": "Total kerugian £ (log)", "Status_Kualitas": "Status"},
        title="Frekuensi komplain vs nilai kerugian per produk (ukuran = unit diretur)",
    )
    fig.update_layout(template="plotly_white", margin=dict(l=0, r=10, t=50, b=0))
    st.plotly_chart(fig, width="stretch")
    st.caption("Produk di kiri-atas = jarang dikomplain tetapi kerugiannya besar (pesanan massal dibatalkan). "
               "Produk di kanan = sering dikomplain, kandidat masalah kualitas.")

    sel = st.multiselect("Filter status kualitas", pl.PRODUCT_LABELS, default=pl.PRODUCT_LABELS, key="prod_lab")
    q = st.text_input("Cari nama produk")
    show = prod[prod["Status_Kualitas"].isin(sel)]
    if q:
        show = show[show["Description"].str.contains(q, case=False, na=False)]
    st.dataframe(
        show, width="stretch", hide_index=True,
        column_config={"Total_Kerugian_Produk": st.column_config.NumberColumn("Total Kerugian", format="£%.2f"),
                       "Rata_Rata_Harga": st.column_config.NumberColumn("Rata-rata Harga", format="£%.2f")},
    )
    st.download_button("⬇️ Unduh tabel produk (CSV)", prod.to_csv(index=False), "product_returns.csv", "text/csv")

# ---- Waktu ----
with tab_time:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    colors = df_time["Status_Musim"].map({"Normal": GREY, "Banyak Retur": RED}).astype(str)
    fig.add_bar(x=df_time["Periode"], y=df_time["Total_Kerugian_Bulanan"], marker_color=colors,
                name="Kerugian (£)", secondary_y=False)
    fig.add_trace(go.Scatter(x=df_time["Periode"], y=df_time["Total_Frekuensi_Retur"], mode="lines+markers",
                             name="Invoice retur", line=dict(color="#1f3b57")), secondary_y=True)
    fig.add_hline(y=m_thr, line_dash="dot", line_color="#1f3b57", secondary_y=True,
                  annotation_text=f"Ambang 'Banyak Retur' ({m_thr})")
    fig.update_yaxes(title_text="Kerugian (£)", secondary_y=False)
    fig.update_yaxes(title_text="Jumlah invoice retur", secondary_y=True)
    fig.update_xaxes(tickangle=-45)
    fig.update_layout(template="plotly_white", title="Kerugian vs frekuensi retur per bulan "
                      "(batang merah = bulan 'Banyak Retur')", margin=dict(l=0, r=10, t=60, b=0),
                      legend=dict(orientation="h", y=-0.25))
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    dow = (df.groupby("Return_DayOfWeek")["Invoice"].nunique().reindex(DAY_ORDER).fillna(0).reset_index())
    dow.columns = ["Hari", "Invoice"]
    f1 = px.bar(dow, x="Hari", y="Invoice", title="Invoice retur per hari", color_discrete_sequence=[RED])
    hour = df.groupby("Return_Hour")["Invoice"].nunique().reset_index()
    f2 = px.bar(hour, x="Return_Hour", y="Invoice", title="Invoice retur per jam",
                labels={"Return_Hour": "Jam"}, color_discrete_sequence=[RED])
    for f in (f1, f2):
        f.update_layout(template="plotly_white", margin=dict(l=0, r=10, t=50, b=0))
    c1.plotly_chart(f1, width="stretch")
    c2.plotly_chart(f2, width="stretch")

    st.dataframe(df_time.drop(columns="Periode"), width="stretch", hide_index=True,
                 column_config={"Total_Kerugian_Bulanan": st.column_config.NumberColumn("Kerugian", format="£%.2f")})
    st.download_button("⬇️ Unduh tabel waktu (CSV)", df_time.to_csv(index=False), "time_returns.csv", "text/csv")

# ---- Data & metodologi ----
with tab_data:
    st.markdown(
        """
### Alur pemrosesan
| Tahap | Aksi |
|---|---|
| Data Integration | Gabung sheet 2009-2010 dan 2010-2011, hapus baris duplikat persis |
| Quality Assessment | Ambil invoice berawalan **C** (cancelled); buang baris `Quantity > 0` (anomali); buang `StockCode` non-produk (POST, M, DOT, dst.) |
| Missing Data | Baris tanpa `Customer ID` dipertahankan, hanya dikeluarkan pada analisis pelanggan |
| Feature Construction | `Lost_Revenue = abs(Quantity) × Price`; ekstraksi tahun, bulan, hari, jam |
| Aggregation + Discretization | Dataset pelanggan, produk, dan waktu, masing-masing dengan label kategori |

### Catatan interpretasi
- *Lost Revenue* adalah **nilai pesanan yang dibatalkan**, bukan laba/rugi akuntansi.
- Pembatalan massal tunggal (puluhan ribu unit) sangat memengaruhi total; gunakan toggle outlier untuk membandingkan.
- Ambang diskritisasi bersifat asumsi analis dan bisa diubah di sidebar.
"""
    )
    st.subheader("Data retur bersih (setelah filter)")
    st.dataframe(df.head(1000), width="stretch", hide_index=True)
    st.caption(f"Menampilkan 1.000 baris pertama dari {len(df):,} baris.")
    st.download_button("⬇️ Unduh data retur bersih (CSV)", df.to_csv(index=False), "returns_clean.csv", "text/csv")
