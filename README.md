# BasketIQ BI – Market Basket Analysis Dashboard (Apriori)

Aplikasi web Business Intelligence berbasis **Flask**, **Pandas**, **Mlxtend**, dan **Bokeh** untuk menganalisis pola pembelian produk menggunakan Association Rule Mining dengan algoritma **Apriori**.

## Fitur Utama

- **Dashboard Overview**: KPI aktual (total transaksi, pelanggan unik, produk unik, frequent itemsets, association rules), tren transaksi harian, Top 10 produk, dan ringkasan parameter.
- **Data Transaksi**: Upload CSV di memori (validasi kolom `TransactionID`, `CustomerID`, `Products`, `Timestamp`), deduplikasi otomatis, pencarian, filter tanggal, dan pagination.
- **Analisis Apriori**: Eksekusi ulang algoritma Apriori dengan konfigurasi `Minimum Support`, `Minimum Confidence`, dan batas panjang kombinasi.
- **Frequent Itemsets & Association Rules**: Tabel interaktif dengan pencarian, filter, sorting metrik, indikator Lift (`> 1` positif, `= 1` netral, `< 1` negatif), dan ekspor CSV.
- **Visualisasi Bokeh**: Bar chart Top 10 produk, Scatter plot Support vs Confidence, Horizontal bar chart Top Rules berdasarkan Lift, Line chart tren tanggal, dan Heatmap ko-okurensi pasangan produk.
- **Rekomendasi Bisnis & Laporan**: Terjemahan non-kausal menjadi strategi bundling, cross-selling, penempatan produk, ide promosi, ekspor CSV, dan cetak laporan.

## Menjalankan Secara Lokal

```bash
pip install -r requirements.txt
python app.py
```

Aplikasi berjalan di `http://localhost:5000`. Jika memiliki file `products.csv`, letakkan di folder `data/products.csv` atau unggah langsung melalui menu **Data Transaksi**.

## Deployment ke Render

1. Push repositori ke GitHub.
2. Buat **Web Service** baru di Render dan hubungkan ke repositori GitHub.
3. Render akan otomatis mendeteksi `render.yaml` atau gunakan konfigurasi berikut:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT`
4. Set environment variable `SECRET_KEY` di dashboard Render.
