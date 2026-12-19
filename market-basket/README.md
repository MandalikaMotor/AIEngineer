# Market Basket Analysis Service (AI Engineer) — Rekomendasi produk dan suku cadang berbasis Market Basket Analysis (Association Rules)

Deskripsi singkat proyek: **Layanan ini merupakan API rekomendasi produk dan suku cadang berbasis Market Basket Analysis (Association Rules) untuk bengkel Mandalika Motor. Tujuannya adalah membantu pemilik dan kasir memanfaatkan riwayat transaksi digital untuk mengetahui pola pembelian barang secara bersamaan guna mendukung keputusan bisnis, paket bundling, dan pengelolaan stok. Layanan ini disajikan menggunakan FastAPI dan terintegrasi secara online sebagai layanan terpisah yang dikonsumsi oleh backend aplikasi web utama tim Full-Stack.**

---

## 1. Identitas Proyek & Tim

* **ID Tim Capstone:** `A26-CS174`
* **Mitra UMKM:** `Mandalika Motor`

---

## 2. Permasalahan yang Diselesaikan Model (Main Quest AI)

Sesuai ketentuan *Main Quest* Gen AI, berikut adalah konteks permasalahan yang diselesaikan oleh model/layanan ini:

* **Pengguna Sasaran:** `Pemilik (Owner) dan Kasir Bengkel Mandalika Motor.`
* **Cara Penanganan Sebelum Solusi:** `Sebelum adanya sistem ini, pencatatan transaksi hanya dilakukan di nota kertas manual yang sebagian sudah terbuang sehingga riwayat transaksi sulit dimanfaatkan sebagai informasi bisnis, sementara rekap maupun pemantauan stok suku cadang masih dilakukan berdasarkan perkiraan manual pemilik tanpa adanya analisis pola transaksi.`
* **Solusi AI yang Dibangun:** Layanan rekomendasi berbasis Market Basket Analysis (Association Rules) yang diolah dari data transaksi yang disediakan oleh tim Data Science, dilengkapi fitur penjelasan rekomendasi (explainability) dan disajikan sebagai REST API menggunakan FastAPI agar dapat dikonsumsi secara online oleh backend aplikasi Full-Stack.

---

## 3. Sumber Data, API, Library & Keterbatasan

Sesuai ketentuan dokumentasi sumber:

### A. Dataset yang Digunakan
*(Data disiapkan bersama tim Data Science)*

| File Dataset | Jenis Data | Sumber / Asal | Fungsi dalam Model |
| :--- | :--- | :--- | :--- |
| `data/transactions_clean.xls` | `Primer UMKM` | `Izin UMKM` | Data header transaksi |
| `data/transaction_items_clean.xls` | `Primer UMKM` | `Izin UMKM` | Detail item per transaksi untuk pembentukan keranjang belanja |
| `data/parts_clean.xls` | `Primer UMKM` | `Izin UMKM` | Master katalog produk / *sparepart* |
| `data/stock_movements_clean.xls` | `Primer UMKM` | `Izin UMKM` | Referensi pergerakan stok |
| `data/cek_total_clean.xls` | `Primer UMKM` | `Izin UMKM` | Validasi total nilai transaksi |

* **Izin & Keterbatasan Data:** Menggunakan data transaksi internal Bengkel Mandalika Motor yang telah dibersihkan oleh tim Data Science (parts_clean.xls, stock_movements_clean.xls, transaction_items_clean.xls, transactions_clean.xls, dan cek_total_clean.xls). (Catatan: sesuaikan/tambahkan kalimat persetujuan resmi dari pemilik UMKM jika diperlukan oleh format laporan Anda). Rentang Periode Transaksi: Januari 2025 – Desember 2025 (1 tahun), yang dibagi secara kronologis menjadi:
- Train: Jan – Agu 2025 (929 nota)
- Validasi: Sep – Okt 2025 (387 nota)
- Test: Nov – Des 2025 (243 nota)   
Keterbatasan Data: Dari total 2.399 nota awal, sebanyak 840 nota harus dibuang karena berlabel anomali (misalnya penyimpangan harga ekstrem 0,04× hingga 540× dari harga master atau jumlah barang hingga 30 pcs per nota yang diduga salah catat), sehingga hanya tersisa 1.559 nota bersih dengan 63 barang/jasa unik untuk pemodelan. Selain itu, variasi pola belanja cukup terkonsentrasi (10 pola teratas menutupi 56,1% dari total nota).   

### B. Library & API Pendukung
* **Framework API:** FastAPI, Uvicorn, Pydantic
* **Pemodelan & Analisis Data:** pandas, numpy, matplotlib, mlxtend (TransactionEncoder, apriori, fpgrowth, association_rules)  
* **Layanan AI Generatif Tambahan (Jika Ada):** Google Gemini API (gemini-3.5-flash-lite) via REST API menggunakan library httpx, dipakai khusus pada modul app/explain.py untuk menerjemahkan aturan asosiasi Apriori menjadi ringkasan dan saran bisnis berbahasa awam bagi pemilik UMKM.

Penjelasan Fitur Gemini (app/explain.py) untuk Dokumentasi: Gemini tidak digunakan untuk menghitung atau memprediksi pola belanja (perhitungan murni dilakukan oleh algoritma Apriori), melainkan hanya sebagai lapisan penerjemah (explainer) yang mengubah metrik teknis (support_nota, confidence, lift) menjadi bahasa sehari-hari yang mudah dipahami owner UMKM.   Teknis Pemanggilan: Mengirim HTTP POST ke endpoint generateContent menggunakan httpx dengan model default gemini-3.5-flash-lite, temperature: 0.4, serta memaksa output berformat JSON (responseMimeType: "application/json") agar konsisten dengan skema ExplainResponse (ringkasan dan saran_tindakan).   Pengamanan Prompt (Grounding): Prompt secara eksplisit menginstruksikan Gemini untuk hanya menggunakan data aturan yang diberikan dan tidak mengarang angka baru, sehingga rekomendasi tetap akurat sesuai transaksi asli bengkel.   Optimasi & Keandalan (Caching & Fallback): Hasil dari Gemini disimpan sementara di memori (_cache) agar tidak memanggil API berulang kali untuk aturan yang sama. Jika terjadi timeout (default 10 detik), error jaringan, kuota habis, atau GEMINI_API_KEY belum diisi, sistem otomatis beralih ke penjelasan template (fallback) sehingga endpoint /explain-rules tetap merespons tanpa error.  
 
---

## 4. Preprocessing Data & Pemodelan

Seluruh proses *preprocessing*, analisis eksploratif, dan pembentukan aturan asosiasi didokumentasikan di: **`notebooks/market_basket_analysis.ipynb`**.

* **Tahapan Preprocessing Data:**
  1. Pengecekan Integritas Kunci & Validasi Total Nota: Memastikan seluruh no_nota di tabel transaction_items ada di tabel transactions, seluruh kode_part ada di master parts, dan menyaring hanya nota yang berstatus OK pada tabel cek_total (2.399 nota).
  2. Pembersihan Duplikat & Nota Anomali: Menghapus 5 baris duplikat (no_nota, kode_part) serta membuang 840 nota yang memiliki flag is_anomaly == True (karena rasio harga terhadap master dan kuantitasnya tidak wajar sehingga bukan representasi kebiasaan belanja pelanggan).
  3. Transformasi Keranjang Belanja (One-Hot Encoding): Mengelompokkan item per no_nota menjadi format frozenset keranjang belanja menggunakan 1.559 nota bersih (63 barang/jasa unik), lalu mengubahnya ke matriks biner menggunakan TransactionEncoder dari mlxtend.
* **Penanganan Ketidakseimbangan / Peningkatan Kinerja (Side Quest):**
  * Melakukan grid search tuning pada kombinasi parameter min_support ([0.003, 0.005, 0.01, 0.02]) dan min_confidence ([0.1, 0.3, 0.5]), menyaring hanya aturan dengan hubungan positif (lift > 1), serta menerapkan filter bisnis yang lebih ketat (confidence >= 0.3 dan lift >= 2) khusus untuk ringkasan rekomendasi bagi pemilik UMKM.
* **Tautan Model / Artefak AI (Google Drive):**
  * Link Google Drive: `https://drive.google.com/drive/folders/155rbN1NQWhzh6fSZWPHigeqN5YlalO27?usp=sharing`
* **Artefak Model di Repositori (`artifacts/`):**
  * `artifacts/rules.json` — Aturan asosiasi (*association rules*) yang dimuat oleh mesin rekomendasi.
  * `artifacts/item_catalog.json` — Katalog produk untuk pencocokan nama/ID item.
  * `artifacts/model_config.json` — Konfigurasi parameter model terpilih.
  * `artifacts/rules_untuk_owner.csv` — Ringkasan rekomendasi siap baca untuk pemilik UMKM.

---

## 5. Perbandingan & Evaluasi Model (Wajib Gen AI)

Perbandingan minimal 2 model atau konfigurasi dengan metrik yang sama untuk menentukan konfigurasi terbaik:

| Model / Konfigurasi | Parameter Utama | Jumlah Aturan | Rata-rata Confidence | Rata-rata Lift | Catatan Evaluasi |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Model 1` | `Apriori, min_support=0.01, min_conf=0.1` | `22` | `(tidak dihitung rata-ratanya di notebook)` | `8.6322` | `HitRate@3: 0.8924, Coverage: 0.9283, waktu proses: 12.96 ms` |
| `Model 2` | `FP-Growth, min_support=0.01, min_conf=0.1]` | `22` | `(tidak dihitung rata-ratanya di notebook)` | `8.6322` | `HitRate@3: 0.8924, Coverage: 0.9283, waktu proses: 65.81 ms` |


* **Model / Konfigurasi Terpilih:** Apriori dengan min_support=0.01 dan min_confidence=0.1 (menghasilkan 22 aturan asosiasi untuk kasir, dan 18 aturan lolos filter bisnis untuk owner).
* **Alasan Pemilihan:** 
- Pada tahap validasi, konfigurasi min_support=0.01, min_confidence=0.1 dipilih berdasarkan aturan seleksi HitRate@3 tertinggi, Coverage tertinggi, dan jumlah aturan paling sedikit.
- Pada data test, Apriori jauh mengalahkan baseline Popularitas (HitRate@3 89,24% vs 39,69%), membuktikan bahwa model benar-benar menangkap pola belanja bersamaan, bukan sekadar menebak barang terlaris.
- Apriori dan FP-Growth menghasilkan aturan dan skor evaluasi yang identik, namun Apriori dipilih karena sesuai arahan mentor, lebih mudah dijelaskan kepada pemilik UMKM (non-teknis), dan lebih cepat pada dataset berukuran kecil (12,96 ms vs 65,81 ms).
* **Keterbatasan Model:** 
- Belum dapat merekomendasikan produk atau jasa baru yang belum memiliki riwayat transaksi (cold-start problem).
- Sangat bergantung pada kelengkapan dan kebersihan data historis (hanya mempelajari 63 item yang ada di nota bersih).
- Jika di masa depan jumlah transaksi bengkel berkembang hingga jutaan nota, Apriori perlu diganti ke FP-Growth agar komputasi tetap efisien.

---

## 6. Fitur Generatif AI & Penjelasan Rekomendasi (Explainability)

* **Modul Penjelasan (`app/explain.py`):** `Modul ini menerjemahkan angka metrik hasil model Apriori (support_nota, confidence, dan lift) menjadi kalimat pola belanja yang mudah dibaca (misalnya: "Pelanggan yang membeli X cenderung juga membeli Y (C% dari N nota, lift L×)"), lalu mengirimkannya ke Gemini API (gemini-3.5-flash-lite) menggunakan prompt khusus berbahasa awam tanpa istilah teknis untuk menghasilkan ringkasan 2–3 kalimat serta 3 saran tindakan konkret (paket bundling, promo, atau pengaturan stok) bagi pemilik UMKM. Selain itu, modul ini menerapkan mekanisme in-memory caching agar tidak memanggil API berulang kali untuk aturan yang sama, serta fallback ke penjelasan template otomatis apabila API gagal, lambat (timeout), atau kuota habis sehingga endpoint tetap merespons dengan stabil.`

---

## 7. Struktur Direktori Proyek

```text
market-basket/
├── app/
│   ├── __init__.py
│   ├── main.py              # Entry point FastAPI & routing endpoint
│   ├── engine.py            # Mesin inferensi rekomendasi Market Basket
│   ├── explain.py           # Pembentukan penjelasan rekomendasi
│   └── schemas.py           # Validasi input/output (Pydantic)
├── artifacts/               # Artefak model & konfigurasi (JSON & CSV)
├── data/                    # Dataset hasil pembersihan (.xls)
├── notebooks/               # Notebook preprocessing, EDA & pemodelan
├── tests/                   # Pengujian otomatis API (test_api.py)
├── .env.example             # Template environment variable (tanpa kredensial)
├── KONTRAK_API.md           # Kontrak API yang disepakati bersama tim Full-Stack
├── requirements.txt         # Dependensi utama untuk server / Railway
├── requirements-dev.txt     # Dependensi tambahan untuk pengujian (pytest)
└── requirements-notebook.txt # Dependensi tambahan untuk menjalankan notebook
```

---

## 8. Setup Environment & Instalasi (Lokal)

### Prasyarat
* Python 3.10+ (atau sesuaikan versi Python yang digunakan)
* Git

### Langkah Instalasi
1. **Clone repositori:**
   ```bash
   git clone [ISI: URL Repository GitHub Tim Anda]
   cd market-basket
   ```

2. **Buat dan aktifkan *virtual environment*:**
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # Linux / macOS:
   source venv/bin/activate
   ```

3. **Install dependensi:**
   ```bash
   pip install -r requirements.txt
   # Untuk menjalankan pengujian API:
   pip install -r requirements-dev.txt
   # Untuk menjalankan notebook analisis:
   pip install -r requirements-notebook.txt
   ```

4. **Konfigurasi Environment Variables:**
   Salin file template `.env.example` menjadi `.env`, lalu sesuaikan nilainya (jangan pernah melakukan *commit* file `.env` ke GitHub):
   ```bash
   cp .env.example .env
   ```

---

## 9. Cara Menjalankan Aplikasi & Pengujian

### Menjalankan Server Lokal
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
* **Base URL Lokal:** `http://localhost:8000`
* **Dokumentasi API Interaktif (Swagger UI):** `http://localhost:8000/docs`

### Menjalankan Unit / Integration Test
```bash
pytest
```
* **Ringkasan Hasil Uji (`tests/test_api.py`):** `[ISI: Contoh: Seluruh X skenario uji lulus tanpa error.]`

---

## 10. Kontrak API & Contoh Penggunaan

Detail lengkap seluruh *endpoint*, kode status *error*, dan spesifikasi integrasi dengan tim Full-Stack tercantum pada file **`KONTRAK_API.md`**.

* **Endpoint Utama:**
  * `[ISI: Contoh: GET /health]` — Mengecek status layanan.
  * `[ISI: Contoh: POST /recommend]` — Menghasilkan rekomendasi produk pendamping.

**Contoh Request:**
```json
{
  "isi_contoh": "Salin contoh request JSON dari file KONTRAK_API.md"
}
```

**Contoh Response:**
```json
{
  "isi_contoh": "Salin contoh response JSON dari file KONTRAK_API.md"
}
```

---

## 11. Deployment ke Railway

Layanan FastAPI `market-basket` ini telah di-*deploy* secara *online* menggunakan **Railway** yang terhubung langsung ke repositori GitHub tim, sehingga backend tim Full-Stack dapat mengakses model secara langsung.

* **URL Production API:** `aiengineer-production-227b3b13.up.railway.app`
* **Swagger UI Production:** `aiengineer-production-227b3b13.up.railway.app/docs`
* **Start Command di Railway:**
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port $PORT
  ```
* **Penjelasan Mekanisme Deployment:**
  1. Repositori GitHub tim dihubungkan langsung ke proyek di **Railway** (*auto-deploy* aktif setiap ada *push* ke branch utama).
  2. Railway otomatis mendeteksi proyek Python dan memasang seluruh pustaka dari `requirements.txt`.
  3. Variabel lingkungan (*environment variables*) dikonfigurasi langsung pada menu **Variables** di dashboard Railway mengikuti daftar yang ada di `.env.example` — tidak ada kredensial atau API key yang disimpan di repositori publik.
  4. Railway menyuntikkan variabel `$PORT` secara otomatis saat menjalankan server `uvicorn` agar layanan dapat diakses melalui protokol HTTPS publik.