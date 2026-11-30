# 📦 Evaluasi Kerugian Akibat Retur / Pembatalan Transaksi

Analisis *data mining & visualization* pada dataset **Online Retail II** (UCI) untuk mengukur seberapa besar
nilai transaksi yang hilang karena pembatalan (invoice berawalan **C**), siapa pelanggan dan produk yang paling
berkontribusi, dan kapan lonjakannya terjadi. Proyek mencakup pipeline pra-pemrosesan di notebook dan
**dashboard interaktif Streamlit**.

> Tugas kelompok mata kuliah Data Mining and Visualization (Kelompok 1).

<!-- Tambahkan screenshot dashboard di sini setelah app jalan, mis.:
![Dashboard](images/dashboard.png) -->

![Visualisasi utama dari notebook](images/notebook_overview.png)

## 🔍 Temuan utama

| Dimensi | Temuan |
|---|---|
| **Pelanggan** | Customer ID **16446** menyumbang **£168.469,60** (80.995 unit) hanya dalam **1 invoice**. Kerugian sangat terkonsentrasi pada segelintir pelanggan. |
| **Produk** | *PAPER CRAFT, LITTLE BIRDIE* (> £168 ribu) dan *MEDIUM CERAMIC TOP STORAGE JAR* (> £77 ribu) mendominasi. Produk dengan kerugian terbesar **bukan** yang paling sering dikomplain, melainkan yang pesanan massalnya dibatalkan. |
| **Waktu** | Retur paling padat (> 300 invoice/bulan) terjadi pada pertengahan–akhir 2010. Namun kerugian nominal tertinggi justru **Des 2011 (£174.091,36)** dengan hanya 137 invoice (data bulan itu berakhir 9 Des). |
| **Kualitas data** | Dari 19.104 baris invoice 'C': 1 baris anomali (Quantity positif) dan 1.298 baris noise administratif (StockCode non-produk seperti `POST`, `M`) dibuang → **17.805 baris retur valid**. |

> *Lost Revenue* di sini = nilai pesanan yang dibatalkan (|Quantity| × Price), bukan laba/rugi akuntansi.

## 🧭 Pipeline

1. **Data Integration**: gabung sheet 2009-2010 dan 2010-2011 (1.067.371 baris), hapus 34.335 duplikat.
2. **Quality Assessment**: filter invoice 'C', buang anomali Quantity, buang StockCode non-produk (regex `^\d{5}[a-zA-Z]?$`), tangani missing `Customer ID` (328 baris dipertahankan, hanya dikeluarkan di analisis pelanggan).
3. **Feature Construction**: `Lost_Revenue` + ekstraksi tahun, bulan, hari, jam.
4. **Aggregation, Reduction & Discretization**: tiga dataset *mining-ready*:
   - **Pelanggan**: Aman (≤ £50) / Warning (£51–200) / Bahaya (> £200)
   - **Produk**: Kualitas Aman (≤ 5×) / Evaluasi Minor (6–30×) / Indikasi Cacat Massal (> 30×)
   - **Waktu**: Normal / Banyak Retur (> 300 invoice per bulan)

Ambang diskritisasi adalah asumsi analis; di dashboard bisa diubah lewat sidebar.

## 🗂️ Struktur repo

```
├── app.py                  # Dashboard Streamlit
├── pipeline.py             # Fungsi cleaning, feature construction, agregasi (dipakai app & script)
├── prepare_data.py         # Ubah dataset mentah -> data/processed/returns_clean.csv
├── notebooks/
│   └── return_loss_analysis.ipynb
├── data/
│   ├── raw/                # taruh online_retail_II.xlsx di sini (tidak di-commit)
│   └── processed/          # returns_clean.csv (di-commit, ringan)
├── images/
├── requirements.txt
└── .streamlit/config.toml
```

## 🚀 Menjalankan secara lokal

```bash
git clone <url-repo-kamu>
cd <nama-repo>
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

1. Unduh dataset **Online Retail II** dari [UCI](https://archive.ics.uci.edu/dataset/502/online+retail+ii) atau Kaggle, simpan sebagai `data/raw/online_retail_II.xlsx`.
2. Siapkan data olahan (sekali saja, ±1–3 menit):
   ```bash
   python prepare_data.py
   ```
3. Jalankan dashboard:
   ```bash
   streamlit run app.py
   ```

Tanpa langkah 2, dashboard tetap bisa dipakai dengan **mengunggah file mentah** lewat sidebar.

## ☁️ Deploy gratis (Streamlit Community Cloud)

1. Pastikan `data/processed/returns_clean.csv` sudah ter-commit (repo ini tidak membutuhkan file Excel besar saat deploy).
2. Buka [share.streamlit.io](https://share.streamlit.io), pilih repo ini, *Main file path*: `app.py`.
3. Salin URL aplikasi ke bagian atas README ini.

## 🛠️ Tech stack

Python · pandas · NumPy · Plotly · Streamlit · Matplotlib/Seaborn (notebook)

## 👥 Tim

| Nama | Kontribusi |
|---|---|
| Prasasti Ratu Kinasih | Data Integration & Quality Assessment |
| Gregorius Sebastian Maitimo | Feature Construction, Data Aggregation, Reduction & Discretization |
| Nazhira Alifa Prasetya | Data Visualization & Data Interpretation |

## 📄 Sumber data

*Online Retail II* [Dataset]. UCI Machine Learning Repository (lisensi CC BY 4.0).
