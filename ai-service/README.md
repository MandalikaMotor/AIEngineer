# AI Service — Deteksi Transaksi Anomali (Bengkel Mandalika Motor)

Layanan AI untuk capstone **Asah 2026 led by Dicoding supported by GoTo**, Tim **A26-CS174**.
Layanan ini menilai setiap nota penjualan, menandai nota yang janggal, dan menjelaskannya dalam bahasa sehari-hari untuk pemilik bengkel.

---

## 1. Deskripsi Singkat Proyek

**UMKM:** Bengkel Mandalika Motor (penjualan sparepart dan jasa servis motor).
**Produk dan judul use case:** **Pengembangan Dasbor Kasir dengan Integrasi Sistem Verifikasi Pembayaran Non-Tunai Berbasis Payment Gateway untuk Meningkatkan Efisiensi Transaksi Kasir**

### Masalah UMKM
Bengkel menerima pembayaran lewat QRIS, transfer, dan tunai, lalu mencatatnya sebagai nota. Kesalahan pencatatan mudah terlewat, misalnya:
- uang yang diterima berbeda jauh dari tagihan (salah ketik nominal atau kurang bayar),
- jumlah barang dalam satu nota tidak wajar,
- harga di nota menyimpang jauh dari harga katalog,
- sparepart terjual di bawah harga modal sehingga bengkel rugi.

### Pengguna sasaran
| Pengguna | Kebutuhan |
|---|---|
| **Pemilik (owner)** | Melihat nota yang perlu diperiksa beserta penjelasan singkat yang mudah dipahami |
| **Kasir** | Nota yang ditandai bisa dicek ulang sebelum menjadi masalah |
| **Server backend (Express)** | Satu-satunya pemanggil layanan ini. Browser/frontend tidak memanggilnya langsung, sehingga API key tetap aman di server |

### Solusi
Layanan ini menerima data **satu nota** dan mengembalikan:
1. **Skor dan penanda anomali** dari model **Isolation Forest** yang dilatih tim (`is_anomaly`, `skor`, `threshold`).
2. **Faktor pemicu** berupa kalimat singkat yang bisa langsung ditampilkan (`faktor_pemicu`).
3. **Penanda rugi** dari aturan bisnis terpisah: ada sparepart dijual di bawah harga modal (`flag_rugi`).
4. **Penjelasan untuk owner** yang ditulis **Gemini API** (`/explain-anomaly`). Jika Gemini lambat, gagal, atau kuota habis, layanan tetap menjawab `200` dengan penjelasan sederhana.

> **Penting:** hasil layanan ini adalah *penanda untuk diperiksa*, bukan keputusan. Status pembayaran tetap ditentukan oleh payment gateway.

### Posisi dalam sistem
```
Browser (Frontend) ──> Backend Express ──> AI Service (FastAPI, repositori ini) ──> Gemini API
                         (menyimpan nota,      /predict-anomaly   (model Isolation Forest)   (hanya untuk
                          memanggil API)       /explain-anomaly                               penjelasan)
```
Aplikasi tetap berjalan jika layanan ini tidak aktif: backend memakai *timeout* dan menyimpan transaksi seperti biasa tanpa penanda (lihat [KONTRAK_API.md](KONTRAK_API.md)).

### Endpoint
| Endpoint | Fungsi | Perlu API key |
|---|---|---|
| `GET /health` | Cek layanan hidup, model termuat, dan penjelas AI siap | Tidak |
| `POST /predict-anomaly` | Deteksi anomali satu nota (cepat, tanpa Gemini) | Ya (jika `API_KEY` diatur) |
| `POST /explain-anomaly` | Deteksi + penjelasan untuk owner (memanggil Gemini, ada fallback) | Ya (jika `API_KEY` diatur) |
| `GET /docs` | Dokumentasi interaktif Swagger (bisa dicoba langsung) | Tidak |

---

## 2. Cara Masalah Ditangani Sebelum Ada Solusi

Sebelum ada solusi, seluruh proses berjalan manual dengan **nota kertas** sebagai satu-satunya alat bantu.

### Alur yang berjalan
1. Customer datang ke bengkel untuk servis atau membeli suku cadang, lalu servis dikerjakan atau suku cadang diberikan.
2. **Kasir mencatat transaksi pada nota kertas.**
3. Customer memilih metode pembayaran: tunai, transfer, atau QRIS.
4. Untuk transfer dan QRIS, **kasir meminta konfirmasi ke pemilik** karena rekening dan QRIS dipegang pemilik. Kasir memotret bukti pembayaran, mengirimnya ke pemilik, lalu menunggu pemilik mengecek mutasi dan membalas. Jika balasan lama, kasir menelepon pemilik.
5. Setelah pemilik mengonfirmasi, transaksi dianggap selesai dan customer menerima barang atau motornya.
6. Di akhir hari, **pemilik dan kasir melakukan rekap harian**: nota dicocokkan ulang dengan mutasi pembayaran (tunai, transfer, QRIS). Rekap ini memakan waktu hingga sekitar 1,5 jam.

### Siapa yang memeriksa dan seberapa sering
| Pemeriksaan | Dilakukan oleh | Frekuensi |
|---|---|---|
| Pencatatan transaksi di nota | Kasir | Setiap transaksi |
| Verifikasi pembayaran transfer/QRIS | Pemilik (lewat foto bukti dari kasir) | Setiap transaksi non-tunai |
| Pencocokan nota dengan mutasi pembayaran | Pemilik bersama kasir | Setiap hari (rekap harian) |
| Rekap stok suku cadang | Pemilik, berdasarkan perkiraan | Berkala |

### Kendala yang dialami
- **Pelayanan lambat saat ramai.** Ketika beberapa customer membayar bersamaan lewat transfer atau QRIS, kasir harus mengirim bukti satu per satu dan menunggu konfirmasi pemilik. Customer belum bisa menerima motor atau barangnya dan antrean di kasir menumpuk.
- **Transaksi terlewat dari laporan harian.** Contoh kejadian: saat bengkel hendak tutup dan kasir sibuk, satu transaksi tidak sempat ditulis di nota. Kekurangan ini baru terlihat ketika pemilik melakukan rekap.
- **Uang tunai pernah tidak sesuai dengan nota**, dan risiko pencatatan yang terlewat dapat memengaruhi keuangan bengkel, terutama saat pemilik seharian tidak di bengkel.
- **Rekap harian lama**, karena pemilik harus mencocokkan ulang nota dengan mutasi pembayaran secara manual.
- **Riwayat transaksi sulit dimanfaatkan.** Nota lama sering terbuang sehingga data transaksi tidak bisa dijadikan informasi bisnis.

### Masalah prioritas dan peran layanan AI
Masalah yang dipilih pemilik sebagai prioritas adalah **verifikasi pembayaran transfer dan QRIS yang masih bergantung pada konfirmasi manual pemilik**. Perubahan yang diharapkan: kasir dapat memastikan status pembayaran langsung dan transaksi tercatat digital, sehingga antrean tidak menumpuk, ketergantungan pada pemilik berkurang, serta risiko transaksi terlewat dan waktu rekap harian berkurang.

Layanan AI di repositori ini mendukung tujuan tersebut dengan **menandai nota yang janggal** (misalnya uang diterima berbeda dari tagihan, jumlah barang atau harga yang tidak wajar) beserta penjelasannya, sehingga pemilik dapat memprioritaskan nota yang perlu diperiksa dan tidak mencocokkan semuanya satu per satu.

---

## 3. Petunjuk Setup Environment dan Instalasi

### Isi repositori
| Berkas | Fungsi |
|---|---|
| `main.py` | Kode API (FastAPI): `/health`, `/predict-anomaly`, `/explain-anomaly`, pembuatan fitur, validasi, penanganan error |
| `penjelas.py` | Penjelas berbahasa sehari-hari memakai Gemini, lengkap dengan penjelasan cadangan (fallback) |
| `model_anomali_mandalika.joblib` | Model hasil pelatihan (Isolation Forest + scaler + threshold) |
| `notebook/Notebook_Deteksi_Anomali_Mandalika.ipynb` | Kode pelatihan model (Google Colab): data, fitur, perbandingan model, tuning, uji akhir |
| `test_explain_anomaly.py` | Tes otomatis (Gemini ditiru, tidak butuh internet atau key) |
| `requirements.txt` | Daftar dependensi (`scikit-learn` dikunci ke versi saat model dilatih) |
| `.env.example` | Contoh variabel environment (tanpa nilai rahasia) |
| `.gitignore` | Mengecualikan `.env`, `venv/`, `data/`, cache |
| `KONTRAK_API.md` | Kontrak API untuk tim backend (endpoint, format request/response, kode error) |
| `README_API.md` | Catatan operasional API (ringkasan menjalankan dan deploy) |
| `data/` | Data dari tim Data Science. **Tidak ikut ke GitHub** (lihat [bagian 7](#7-sumber-data-dataset-dan-library)) |

### Prasyarat
- **Python 3.12** (versi yang dipakai saat pengembangan dan deploy).
- **Git**.
- *(Opsional)* API key Gemini dari [Google AI Studio](https://aistudio.google.com). Tanpa key, `/explain-anomaly` tetap berjalan dengan penjelasan sederhana.

### Langkah instalasi

**1. Ambil kode** (repositori private, pastikan akun kamu punya akses):
```bash
git clone [ISI: URL repositori GitHub private]
cd ai-service
```

**2. Buat virtual environment dan pasang dependensi**

Windows:
```
py -3.12 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
macOS / Linux:
```bash
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```
> `scikit-learn` **harus** `1.6.1` (sudah dikunci di `requirements.txt`) karena model dilatih dengan versi tersebut. Versi lain bisa membuat model gagal dimuat atau memberi hasil berbeda.

**3. Buat file `.env`** dari contoh, lalu isi nilainya:
```
copy .env.example .env      # Windows
cp .env.example .env        # macOS / Linux
```
File `.env` harus bernama persis `.env`, berada satu folder dengan `main.py`, ditulis tanpa tanda kutip, dan **tidak boleh masuk GitHub**. Contoh isi:
```
API_KEY=isi_kunci_rahasia_untuk_backend
GEMINI_API_KEY=isi_kunci_gemini_di_sini
GEMINI_MODEL=gemini-3.5-flash-lite
```

### Variabel environment
| Nama | Wajib | Fungsi |
|---|---|---|
| `API_KEY` | Disarankan di server | Jika diisi, backend wajib mengirim header `X-API-Key`. **Jika kosong, endpoint prediksi terbuka untuk siapa saja**, jadi selalu isi di server produksi |
| `GEMINI_API_KEY` | Untuk `/explain-anomaly` | Key dari aistudio.google.com. Tanpa ini penjelasan jatuh ke versi sederhana |
| `GEMINI_MODEL` | Tidak | Model Gemini yang dipakai. Jika tidak diisi, kode memakai `gemini-3.5-flash-lite` |
| `GEMINI_TIMEOUT` | Tidak | Batas tunggu Gemini dalam detik (default `8`) |
| `MODEL_PATH` | Tidak | Lokasi file model jika bukan default (`model_anomali_mandalika.joblib` di folder yang sama dengan `main.py`) |
| `RAILPACK_PYTHON_VERSION` | Hanya di Railway (opsional) | Isi `3.12` agar sama dengan versi pengembangan. Jika tidak diisi, Railway memakai versi Python bawaannya |

Di laptop, variabel ini ditulis di `.env`. Di Railway, ditulis di tab **Variables** pada service. **Jangan pernah** menuliskan nilai key di README, kode, atau GitHub.

---

## 4. Cara Menjalankan Aplikasi

### Di komputer sendiri
```bash
python -m uvicorn main:app --reload
```
1. Buka `http://127.0.0.1:8000/health`. Hasil yang diharapkan:
   ```json
   { "status": "ok", "model_dimuat": true, "nama_model": "Isolation Forest",
     "versi_scikit_learn_server": "1.6.1", "error_muat_model": null, "penjelas_ai_siap": true }
   ```
   `penjelas_ai_siap` bernilai `false` bila `GEMINI_API_KEY` belum terbaca.
2. Buka `http://127.0.0.1:8000/docs` untuk mencoba endpoint langsung dari browser.
3. Coba dari terminal (bash; di Windows gunakan halaman `/docs`):
   ```bash
   curl -X POST http://127.0.0.1:8000/predict-anomaly \
     -H "Content-Type: application/json" -H "X-API-Key: isi_kunci_rahasia_untuk_backend" \
     -d '{"no_nota":"MM-20250101-001","jam":"08:14:00","metode_bayar":"QRIS","total":3200000,
          "expected_amount":3200000,"received_amount":320000,
          "items":[{"kode_part":"SP-081","jumlah":10,"harga_satuan":320000,
                    "harga_jual":320000,"harga_beli":241000,"is_jasa":false}]}'
   ```
   Hasil yang diharapkan: `is_anomaly: true`, `skor` sekitar `0.6064`, dan `faktor_pemicu` yang menyebut uang diterima jauh lebih kecil dari tagihan serta jumlah barang tidak biasa.
   Jika `API_KEY` tidak diisi di `.env`, header `X-API-Key` boleh dihilangkan.

### Tes otomatis
```bash
python -m pytest -q
```
Tes memakai Gemini tiruan sehingga **tidak butuh internet maupun key**. Hasil saat README ini ditulis: **20 tes lulus** (lihat [bagian 9.6](#96-pengujian-layanan)).


### Deploy ke Railway
1. Unggah folder ini ke GitHub (repo **private**). Pastikan `.env` dan `venv/` **tidak ikut**.
2. Buka [railway.com](https://railway.com) → **New Project** → **Deploy from GitHub repo** → pilih repo ini (beri akses GitHub ke repo private jika diminta). Railway mengenali proyek Python dan memasang `requirements.txt` secara otomatis.
3. Jika API berada di subfolder repo, buka service → tab **Settings** → isi **Root Directory** dengan nama subfolder itu.
4. Pada **Settings**, isi **Start Command** dengan:
   ```
   uvicorn main:app --host 0.0.0.0 --port $PORT
   ```
   Railway mengisi `PORT` otomatis, jadi nilainya tidak perlu ditulis sendiri.
5. Buka tab **Variables**, lalu tambahkan `API_KEY`, `GEMINI_API_KEY`, dan `RAILPACK_PYTHON_VERSION` (isi `3.12`). `GEMINI_MODEL` boleh ditambahkan jika ingin mengganti model.
6. Pada **Settings → Networking**, klik **Generate Domain**. Service tidak bisa diakses publik sebelum domain dibuat.
7. *(Disarankan)* Pada **Settings**, atur **Healthcheck Path** ke `/health` agar Railway memastikan layanan sehat sebelum menerima trafik.
8. Setelah deploy selesai, buka `<url>/health` dan pastikan `model_dimuat` dan `penjelas_ai_siap` bernilai `true`.

> Pada paket gratis Railway, service bisa "tidur" jika lama tidak menerima permintaan, dan berhenti jika kredit bulanan habis. Panggilan pertama setelah tidur bisa lebih lambat. Backend sebaiknya memanggil `GET /health` terlebih dahulu sebelum memakai layanan ini, dan pemilik repo perlu memantau sisa kredit.

### Jika `/explain-anomaly` menjawab `"sumber_penjelasan": "sederhana"`
Lihat `kode_fallback` pada responsnya:
| Kode | Artinya dan solusi |
|---|---|
| `TIDAK_ADA_KEY` | `GEMINI_API_KEY` belum terbaca. Di laptop: file harus bernama persis `.env`, satu folder dengan `main.py`. Di Railway: cek tab Variables |
| `KEY_DITOLAK` | Key salah/nonaktif atau nama model salah. Lihat pesan dari Google di terminal (baris `Gemini HTTP ...`) |
| `KUOTA_HABIS` | Kuota gratis harian/menit habis. Tunggu; penjelasan sederhana tetap tampil |
| `TIMEOUT`, `GAGAL_TERHUBUNG` | Gemini lambat atau tidak terjangkau. Coba lagi |
| `JAWABAN_TERPOTONG` | Jawaban terpotong. Naikkan `maxOutputTokens` di `penjelas.py` (mis. dari 1024 ke 2048) |

---

## 5. Panduan Penggunaan Produk

Bentuk panduan: **dokumen guideline** (bagian README ini). Rincian teknis endpoint ada di [KONTRAK_API.md](KONTRAK_API.md).

### 5.1 Untuk owner dan kasir: membaca penanda anomali
Layanan ini bekerja di belakang aplikasi web. Pengguna tidak membuka layanan ini langsung; yang terlihat adalah penanda pada nota di dasbor.

**Langkah penggunaan (owner):**
1. Buka aplikasi web melalui browser. Halaman pertama yang tampil adalah **halaman login**.
2. Masuk menggunakan **akun pribadi owner**.
3. Pada **sidebar di sebelah kiri**, klik **Analisis AI**.
4. Halaman **Deteksi Anomali** terbuka. Di halaman ini owner dapat melihat:
   - **ringkasan daftar anomali per periode**,
   - **jumlah anomali yang menunggu konfirmasi**,
   - **jumlah anomali bulan ini**,
   - **ringkasan deteksi**,
   - **tren jumlah anomali per hari** dalam bentuk grafik batang,
   - **anomali terbaru**.

Cara membaca hasilnya:
| Yang terlihat | Artinya | Tindakan yang disarankan |
|---|---|---|
| Nota bertanda **perlu diperiksa** (`is_anomaly = true`) | Pola nota berbeda dari kebiasaan transaksi bengkel | Buka detail nota dan baca penjelasannya. Ini penanda, **bukan tuduhan** dan bukan keputusan |
| **Uang diterima lebih kecil/besar dari tagihan** | Selisih nominal sekitar 1,26 kali atau lebih (ambang `BATAS_NOMINAL = 0.1` pada skala log10) | Cocokkan dengan struk pembayaran atau mutasi |
| **Jumlah barang tidak biasa** | Ada item dengan jumlah 10 unit atau lebih dalam satu nota | Konfirmasi jumlah ke pelanggan atau stok yang keluar |
| **Harga menyimpang dari katalog** | Harga di nota berbeda jauh dari harga jual standar | Periksa apakah ada diskon yang disetujui atau salah ketik harga |
| **Dijual di bawah harga modal** (`flag_rugi = true`) | Ada sparepart dijual lebih murah dari harga beli. Ini aturan bisnis, terpisah dari model | Pastikan harga tidak salah ketik dan memang disetujui owner |
| Penjelasan bertuliskan **"Ringkasan:"** dan **"Yang perlu dicek:"** | Ditulis Gemini dalam bahasa sehari-hari | Ikuti langkah pemeriksaan yang disebutkan |
| Penjelasan singkat diawali **"Nota ini perlu diperiksa."** disertai pesan *penjelas AI sedang tidak tersedia/kuota habis* | Gemini sedang tidak bisa dipakai, yang tampil adalah versi sederhana | Tetap bisa dipakai; coba buka lagi nanti untuk penjelasan lengkap |
| *"Nota ini tampak wajar, tidak ada yang perlu diperiksa."* | Nota normal | Tidak ada tindakan |

### 5.2 Untuk tim backend: cara memanggil layanan
- Panggil `POST /predict-anomaly` saat nota disimpan (cepat), dan `POST /explain-anomaly` hanya saat owner membuka detail nota yang ditandai.
- Kirim header `X-API-Key` dan data nota. **Ambil `harga_jual`, `harga_beli`, dan `is_jasa` dari database katalog** tiap item.
- Pasang *timeout* dan **jangan menggagalkan transaksi** jika layanan AI tidak menjawab. Saran: 15 detik untuk `/predict-anomaly` dan 20 detik untuk `/explain-anomaly`.
- Contoh request dan response lengkap, format error (`401`, `422`, `503`, `500`), serta contoh kode Node.js ada di [KONTRAK_API.md](KONTRAK_API.md).

---

## 6. Tautan Model ML

| Keterangan | Isi |
|---|---|
| Nama berkas | `model_anomali_mandalika.joblib` |
| **Tautan unduh (Google Drive pribadi)** | **https://drive.google.com/drive/folders/1rX7KgvPFWgsW6qhm3r5RKJSkRPrK895k?usp=sharing**|
| Akses yang harus diberikan | Akun **capstone@student.devacademy.id** harus bisa **melihat dan mengunduh** berkas |
| Salinan di repositori | Ada di folder yang sama dengan `main.py` (ukuran sekitar 3,6 MB) |
| Kode pelatihan model | `notebook/Notebook_Deteksi_Anomali_Mandalika.ipynb` (lihat [bagian 7.5](#75-kode-pelatihan)) |

### Isi berkas model
Berkas `.joblib` berisi satu *dictionary* dengan kunci berikut:
| Kunci | Isi |
|---|---|
| `nama_model` | `"Isolation Forest"` |
| `model` | `IsolationForest(n_estimators=300, max_features=0.75, random_state=42)` |
| `scaler` | `StandardScaler` untuk 14 fitur |
| `fitur` | Daftar 14 nama fitur beserta urutan kolomnya (lihat [bagian 8](#8-preprocessing-data)) |
| `threshold` | `0.457982...` (nota dianggap anomali jika `skor >= threshold`) |
| `params`, `metrik_test`, `catatan` | Parameter, metrik pada data uji, dan catatan pelatihan |

### Cara memuat model
Ambil berkas dari tautan Drive di atas, taruh di folder yang sama dengan `main.py` (atau atur `MODEL_PATH`), lalu:
```python
import joblib
bundle = joblib.load("model_anomali_mandalika.joblib")   # butuh scikit-learn==1.6.1
print(bundle["nama_model"], bundle["threshold"])
```
API memuat model otomatis saat server menyala. Jika gagal, `/health` menampilkan `"status": "model_belum_siap"` dan pesan pada `error_muat_model`.

---

## 7. Sumber Data, Dataset, dan Library

### 7.1 Dataset
Semua dataset berasal dari **tim Data Science** (hasil pembersihan) dan dipakai apa adanya. Berkas berada di folder `data/`.
Folder ini **dikecualikan dari GitHub** lewat `.gitignore` karena berisi data bisnis, dan **tidak dibutuhkan saat API berjalan** (hanya dipakai saat pelatihan di notebook). Salinan: **https://drive.google.com/drive/folders/1h_djFj5s86VmS8t0bkWbaPJLa9k6VA1o?usp=sharing**.

> Berkas berekstensi `.xls`, tetapi isinya adalah **teks CSV** (buka dengan `pandas.read_csv`, bukan `read_excel`). Notebook sudah menangani hal ini.

| Dataset / sumber | Isi | Jenis data | Fungsi dalam proyek |
|---|---|---|---|
| `transactions_clean.xls` (tim Data Science) | 2.399 nota, 1 Jan–31 Des 2025. Kolom: `no_nota`, `tanggal`, `jam`, `metode_bayar`, `total`, `expected_amount`, `received_amount`, `payment_status`, `gateway_ref`, `kasir_id`, `is_anomaly`, `anomaly_type`, `anomaly_score`, `is_synthetic`, `tanggal_invalid` | Primer milik UMKM | Melatih (tanpa label) dan mengevaluasi model deteksi anomali. Label `is_anomaly` dan `anomaly_type` hanya untuk evaluasi |
| `transaction_items_clean.xls` (tim Data Science) | 4.386 baris item. Kolom: `no_nota`, `kode_part`, `jumlah`, `harga_satuan`, `subtotal` | Primer milik UMKM | Sumber fitur jumlah dan harga per nota |
| `parts_clean.xls` (tim Data Science) | Katalog 312 item (302 sparepart, 10 jasa). Kolom: `kode`, `nama`, `kategori`, `harga_beli`, `harga_jual`, `stok_awal`, `stok_minimum`, `is_jasa`, `is_active` | Primer milik UMKM | Harga jual standar dan harga modal untuk fitur harga dan aturan `flag_rugi` |

### 7.2 Hasil pemeriksaan data (assessing di notebook)
- Label: **840 anomali (35,0%)** dan 1.559 normal (65,0%). Tiga jenis anomali (`nominal tidak wajar`, `jumlah barang tidak biasa`, `harga tidak wajar`) masing-masing 280 nota. Margin negatif (jual di bawah modal) **tidak dilabeli**.
- Tidak ada `no_nota` duplikat, tidak ada item tanpa nota atau nota tanpa item, dan semua `kode_part` ada di katalog.
- Metode bayar: QRIS 1.217, Transfer 699, Tunai 483.
- **Kolom yang tidak dipakai model:** `gateway_ref`, `kasir_id`, `anomaly_score` (kosong semua), `payment_status` (seragam "Berhasil"), serta `is_synthetic` dan `tanggal_invalid` (semua `False`).
- Data hanya mencakup satu tahun dan satu bengkel, sehingga hasil model belum mewakili kondisi lain.
- Data pribadi pelanggan tidak digunakan. Jangan mengunggah data bisnis sensitif tanpa izin UMKM.

### 7.3 Layanan eksternal
| Layanan | Fungsi | Catatan |
|---|---|---|
| **Gemini API** (Google AI Studio, `generativelanguage.googleapis.com`) | Menulis penjelasan untuk owner pada `/explain-anomaly` | Hanya fitur tambahan. **Bukan pengganti model**: deteksi anomali dilakukan model Isolation Forest buatan tim. Key disimpan di environment variable |

### 7.4 Library
| Library | Versi | Dipakai di | Fungsi |
|---|---|---|---|
| `fastapi` | terbaru saat instalasi | API | Kerangka REST API dan dokumentasi Swagger |
| `uvicorn[standard]` | terbaru saat instalasi | API | Server ASGI |
| `pydantic` | `>=2` | API | Validasi data masuk |
| `scikit-learn` | **`==1.6.1`** | API dan notebook | `IsolationForest`, `LocalOutlierFactor`, `StandardScaler`, `train_test_split`, metrik evaluasi |
| `numpy`, `pandas` | terbaru saat instalasi | API dan notebook | Perhitungan fitur dan data tabular |
| `joblib` | terbaru saat instalasi | API dan notebook | Menyimpan dan memuat model |
| `httpx` | terbaru saat instalasi | API | Memanggil Gemini API |
| `python-dotenv` | terbaru saat instalasi | API | Membaca file `.env` |
| `matplotlib` | bawaan Google Colab | Notebook | Kurva precision-recall, confusion matrix, grafik per jenis |
| `pytest` | terbaru saat instalasi | Tes | Tes otomatis (opsional) |

Notebook pelatihan dijalankan di **Google Colab**. Model dilatih sendiri oleh tim dengan scikit-learn (bukan model siap pakai dari TensorFlow Hub dan bukan AutoML).

### 7.5 Kode pelatihan
Seluruh proses pelatihan ada di `notebook/Notebook_Deteksi_Anomali_Mandalika.ipynb` (Tahap 1–5: muat dan periksa data, feature engineering, latih dan bandingkan model, tuning, uji akhir, simpan `.joblib`).
Cara menjalankan di Colab: **Runtime → Run all**, lalu unggah tiga berkas data saat diminta. Di komputer lokal, isi variabel `DATA_DIR` dengan folder data. Hasil pelatihan diulang persis sama karena memakai `SEED = 42`.

---

## 8. Preprocessing Data

Ada empat tahap: pemeriksaan data, penyusunan tabel per nota, rekayasa fitur, lalu pembagian data dan penskalaan. Tahap 2 dan 3 memakai **rumus yang sama** saat pelatihan (`buat_fitur()` di notebook) dan saat API melayani nota baru (`hitung_fitur()` di `main.py`), agar fitur saat pelatihan sama dengan fitur saat prediksi.

### 8.1 Pembersihan dan pemeriksaan data
Data diterima dalam bentuk berkas `*_clean` yang sudah dibersihkan tim Data Science.
Di notebook dilakukan pemeriksaan ulang (hasil di [bagian 7.2](#72-hasil-pemeriksaan-data-assessing-di-notebook)): label, kolom kosong, duplikat, kecocokan nota dengan item, dan kecocokan kode part dengan katalog. Kolom yang kosong atau seragam tidak dipakai, dan nilai kosong `harga_beli` hanya pada jasa sehingga tidak perlu diisi. Setelah rekayasa fitur, notebook memastikan tidak ada nilai `NaN` atau `inf` pada 14 fitur (`assert`).

### 8.2 Penyusunan data per nota
Setiap baris item digabung dengan katalog (`kode_part` = `kode`, *left join*) untuk mendapatkan `harga_jual` (harga standar), `harga_beli` (modal), dan `is_jasa`. Item dikelompokkan per `no_nota`, lalu digabung dengan tabel transaksi sehingga **satu baris = satu nota**. Bentuk yang sama dikirim backend ke API pada setiap request.

### 8.3 Validasi input di API
Sebelum diproses, setiap nota divalidasi (Pydantic):
- `jam` harus `HH:MM` atau `HH:MM:SS` (jam 00–23, menit 00–59), `metode_bayar` hanya `QRIS`, `Transfer`, atau `Tunai`.
- `total >= 0`, `expected_amount > 0`, `received_amount >= 0`, minimal 1 item.
- Tiap item: `jumlah > 0` (bilangan bulat), `harga_satuan > 0`, `harga_jual > 0`, `harga_beli >= 0` atau kosong untuk jasa.
- Data yang tidak sesuai ditolak dengan HTTP `422` dan kode `DATA_TIDAK_VALID`, lengkap dengan daftar field yang salah.

### 8.4 Rekayasa fitur (14 fitur per nota)
Fitur dirancang untuk menangkap tiga kriteria anomali yang berlabel, ditambah fitur pendukung. Skala **log10** dipakai agar "kelebihan nol" (×10) dan "kekurangan nol" (÷10) terlihat simetris: rasio 10 menjadi +1, rasio 0,1 menjadi −1, dan rasio normal 1 menjadi 0.

| Kriteria | Fitur | Rumus | Makna |
|---|---|---|---|
| Nominal tidak wajar | `log_rasio_nominal` | log10( max(received,1) / max(expected,1) ) | Rasio uang diterima terhadap tagihan. Nilai 0 = pas |
| | `log_selisih_abs` | log10( 1 + \|received − expected\| ) | Besar selisih nominal |
| Jumlah tidak biasa | `max_jumlah` | jumlah terbesar pada satu item | Ada tidaknya jumlah barang tidak biasa |
| | `total_unit` | jumlah seluruh unit | Ukuran nota |
| | `n_baris` | banyak baris item | Ukuran nota |
| Harga tidak wajar | `log_rasio_harga_min` | min log10( harga_satuan / harga_jual ) | Harga terendah relatif terhadap katalog |
| | `log_rasio_harga_max` | max log10( harga_satuan / harga_jual ) | Harga tertinggi relatif terhadap katalog |
| | `log_rasio_harga_mean` | rata-rata log10( harga_satuan / harga_jual ) | Kecenderungan harga pada nota |
| | `maks_dev_harga` | max \|log10( harga_satuan / harga_jual )\| | Penyimpangan harga terbesar dari katalog |
| Pendukung | `log_total` | log10( 1 + total ) | Besar nota |
| | `jam_desimal` | jam + menit/60 + detik/3600 | Waktu transaksi |
| | `metode_QRIS`, `metode_Transfer`, `metode_Tunai` | *one-hot* (0/1) | Metode pembayaran |

Pemeriksaan di notebook menunjukkan fitur memang membedakan anomali. Median per jenis nota:

| Jenis nota | `log_rasio_nominal` | `max_jumlah` | `maks_dev_harga` | `total_unit` | Jumlah nota |
|---|---|---|---|---|---|
| Normal | 0,000 | 1 | 0,000 | 2 | 1.559 |
| Nominal tidak wajar | −0,999 | 1 | 0,000 | 2 | 280 |
| Jumlah barang tidak biasa | 0,000 | 27 | 0,523 | 28 | 280 |
| Harga tidak wajar | 0,000 | 1 | 1,836 | 2 | 280 |

### 8.5 Pembagian data dan penskalaan
- Data dibagi **60% latih / 20% validasi / 20% uji**, *stratified* menurut jenis nota, dengan `random_state = 42` (rincian di [bagian 9.1](#91-tugas-dan-cara-evaluasi)).
- `StandardScaler` **hanya belajar dari data latih** (mencegah kebocoran data; LOF peka terhadap skala), lalu dipakai untuk mengubah data validasi dan uji.
- Saat API berjalan, fitur disusun mengikuti urutan `fitur` di dalam berkas model, diskalakan dengan scaler hasil pelatihan, lalu dinilai model. Skor yang dilaporkan adalah `-score_samples(...)`: **makin tinggi makin mencurigakan**, dan nota dianggap anomali jika `skor >= threshold`.

### 8.6 Aturan tambahan (di luar model)
| Aturan | Ketentuan |
|---|---|
| `flag_rugi` | `true` jika ada item **bukan jasa** dengan `harga_satuan < harga_beli`. Margin negatif sengaja tidak dimasukkan ke model karena tidak dilabeli |
| Faktor pemicu: nominal | `\|log_rasio_nominal\| >= 0.1` |
| Faktor pemicu: jumlah | `max_jumlah >= 10` |
| Faktor pemicu: harga | `maks_dev_harga >= 0.8` |
| Nota normal tanpa `flag_rugi` | Gemini tidak dipanggil (`sumber_penjelasan = "tidak_perlu"`) |

Pengamanan prompt Gemini: teks bebas dari luar (mis. `kode_part`) dibersihkan dan dibatasi 40 karakter, maksimal 10 item dikirim, dan API key tidak pernah dimasukkan ke prompt.

---

## 9. Evaluasi Model

### 9.1 Tugas dan cara evaluasi
Deteksi anomali bersifat **unsupervised**: model dilatih **tanpa label**. Kolom `is_anomaly` dan `anomaly_type` hanya dipakai untuk (a) memilih threshold dan hyperparameter pada **data validasi** dan (b) menghitung metrik. Kelas anomali dianggap kelas positif.

| Aspek | Isi |
|---|---|
| Pembagian data | 60/20/20 (latih/validasi/uji), *stratified* menurut jenis nota, `random_state = 42` |
| Skenario A (data asli, dipakai untuk model final) | 2.399 nota: latih **1.439**, validasi **480** (168 anomali), uji **480** (168 anomali) |
| Pencegahan kebocoran data | Scaler dan model hanya belajar dari data latih. Data uji baru dipakai di akhir, setelah model dan hyperparameter dipilih |
| Threshold | Dicari di data validasi: nilai dengan F1-score tertinggi pada kurva precision-recall |
| Pemilihan hyperparameter dan model | PR-AUC pada data validasi skenario A (bukan data uji) |
| Metrik | Precision, Recall, F1-score, ROC-AUC, PR-AUC (anomali = kelas positif), **sama untuk semua model** |

### 9.2 Perbandingan model
Hasil pada **data uji skenario A** (480 nota, 168 anomali). Threshold tiap model diambil dari data validasi.

| Model | Konfigurasi | Precision | Recall | F1-score | ROC-AUC | PR-AUC | PR-AUC validasi | Dipilih |
|---|---|---|---|---|---|---|---|---|
| Isolation Forest | Baseline: `n_estimators=100` | 0,931 | 0,964 | 0,947 | 0,993 | 0,985 | 0,987 | Tidak |
| **Isolation Forest** | **Tuning: `n_estimators=300`, `max_samples="auto"`, `max_features=0.75`** | **0,923** | **0,994** | **0,957** | **0,994** | **0,985** | **0,990** | **Ya** |
| Local Outlier Factor (LOF) | Baseline: `n_neighbors=20` | 0,347 | 0,988 | 0,514 | 0,476 | 0,319 | 0,387 | Tidak |
| Local Outlier Factor (LOF) | Tuning: `n_neighbors=100`, `metric="manhattan"` | 0,805 | 0,417 | 0,549 | 0,684 | 0,615 | 0,639 | Tidak |

Angka Isolation Forest hasil tuning sama dengan `metrik_test` di dalam berkas model (Precision 0,9227, Recall 0,9940, F1 0,9570, ROC-AUC 0,9939, PR-AUC 0,9852).

### 9.3 Alasan pemilihan model
**Isolation Forest (hasil tuning)** dipilih sebagai model akhir karena:
- PR-AUC validasi tertinggi (0,990 dibanding 0,639 untuk LOF terbaik). Pemilihan memakai data validasi sehingga data uji tetap bersih.
- Pada data uji, F1-score 0,957 dan ROC-AUC 0,994, jauh di atas LOF (F1 0,549 dan ROC-AUC 0,684). Recall 0,994 berarti hampir semua nota anomali tertangkap.
- LOF dengan konfigurasi terbaiknya hanya menangkap 41,7% anomali. Dugaan penyebabnya: nota anomali jumlahnya besar (35%), sehingga banyak yang saling berdekatan dan terlihat "normal" bagi metode berbasis kepadatan tetangga. Dugaan ini belum diuji lebih lanjut.
- Menilai satu nota baru dengan cepat sehingga aman dipanggil saat transaksi berlangsung, dan skornya kontinu sehingga threshold bisa diatur.
- Hasilnya bisa dipadukan dengan faktor pemicu berbasis aturan yang mudah dijelaskan kepada owner.

### 9.4 Threshold
Threshold akhir adalah **0,458**, dicari pada data validasi skenario A sebagai nilai dengan F1-score tertinggi pada kurva precision-recall. Skor `>= 0,458` dianggap anomali.

### 9.5 Hasil rinci model akhir pada data uji
Confusion matrix (baris = label sebenarnya, kolom = prediksi):

| | Prediksi normal | Prediksi anomali |
|---|---|---|
| **Normal (312)** | 298 | 14 |
| **Anomali (168)** | 1 | 167 |

Proporsi nota yang terdeteksi per jenis:

| Jenis nota di data uji | Terdeteksi | Jumlah nota | Proporsi |
|---|---|---|---|
| Harga tidak wajar | 56 | 56 | 100% |
| Jumlah barang tidak biasa | 56 | 56 | 100% |
| Nominal tidak wajar | 55 | 56 | 98,2% |
| **Normal (= *false positive*)** | **14** | **312** | **4,5%** |

Notebook juga menghasilkan grafik kurva precision-recall kedua model, confusion matrix, dan proporsi terdeteksi per jenis (Tahap 5).

### 9.6 Pengujian layanan
Pengujian otomatis ada di `test_explain_anomaly.py` (`python -m pytest -q`, **20 tes lulus**). Gemini ditiru sehingga tes tidak butuh internet atau key.

| Aspek diuji | Hasil yang diharapkan | Status |
|---|---|---|
| Penjelasan sukses memakai Gemini | `sumber_penjelasan = "gemini"`, teks berformat "Ringkasan / Yang perlu dicek" | Lulus |
| Nota normal | Gemini tidak dipanggil, `sumber_penjelasan = "tidak_perlu"` | Lulus |
| Gemini lambat (timeout) | Tetap `200`, penjelasan sederhana, `kode_fallback = "TIMEOUT"` | Lulus |
| Kuota Gemini habis | Tetap `200`, penjelasan sederhana, `kode_fallback = "KUOTA_HABIS"` | Lulus |
| Error HTTP dari Gemini | Tetap `200`, `kode_fallback` sesuai jenis error | Lulus |
| Gemini tidak terjangkau | Tetap `200`, `kode_fallback = "GAGAL_TERHUBUNG"` | Lulus |
| Jawaban Gemini tidak layak (kosong, terpotong, format salah) | Tetap `200`, penjelasan sederhana | Lulus |
| `GEMINI_API_KEY` tidak ada | Tetap `200`, `kode_fallback = "TIDAK_ADA_KEY"` | Lulus |
| Error tak terduga | Tetap `200`, `kode_fallback = "KESALAHAN_TAK_TERDUGA"` | Lulus |
| Isi prompt | Berisi fakta nota, **API key tidak bocor** ke prompt | Lulus |
| Data tidak valid | Ditolak `422` dengan kode `DATA_TIDAK_VALID` | Lulus |
| `/predict-anomaly` tidak berubah oleh fitur penjelas | Respons tetap sesuai kontrak | Lulus |
| `/health` | Menampilkan status penjelas AI | Lulus |

### 9.7 Keterbatasan
- **Asal label anomali.** Label berasal dari tim Data Science dan jumlahnya besar (35%, tiga jenis masing-masing 280 nota). Pada operasional nyata anomali biasanya jauh lebih jarang, sehingga precision di lapangan bisa lebih rendah dari angka di atas, dan threshold perlu dikalibrasi ulang saat data nyata tersedia.
- **Nota normal tidak sepenuhnya bersih.** Menurut catatan notebook, nota berlabel normal masih memuat variasi harga yang tidak sesuai konfirmasi owner (tidak ada diskon). Data dipakai apa adanya.
- **Label hanya tiga jenis.** Margin negatif tidak dilabeli, sehingga ditangani aturan `flag_rugi`. Pada data ini `flag_rugi` menyala di **425 dari 2.399 nota (17,7%)**, termasuk 177 dari 1.559 nota berlabel normal. Penanda ini bisa sering muncul dan perlu dibaca sebagai "periksa harga", bukan "pasti salah".
- **False positive.** Pada data uji, 4,5% nota normal ikut ditandai (14 dari 312). Penanda ini untuk diperiksa, bukan bukti kesalahan.
- **Data terbatas** pada satu tahun dan satu bengkel.
- Kualitas penjelasan Gemini belum diukur secara kuantitatif. Pengamanannya adalah format jawaban yang dipaksa, fallback otomatis, dan aturan prompt agar tidak menuduh kasir.
- Paket gratis Gemini dan Railway punya batas kuota/kredit, dan layanan di Railway bisa "tidur", sehingga respons pertama bisa lambat.

---

## 10. Side Quest

### 10.1 Penanganan ketidakseimbangan data antarkelas
- **Pemeriksaan:** data asli **1.559 normal (65,0%)** dan **840 anomali (35,0%)**. Pada kondisi nyata, anomali biasanya jauh lebih jarang.
- **Penanganan:** karena model *unsupervised* (label tidak dipakai melatih), **tidak dilakukan resampling**. Ketidakseimbangan ditangani lewat: (a) pembagian data *stratified* menurut jenis nota, (b) threshold dicari di data validasi, dan (c) **skenario B** sebagai uji ketahanan.
- **Skenario B:** semua nota normal ditambah anomali acak, seimbang di tiga jenis. Hasilnya 1.640 nota dengan **4,9% anomali** (1.559 normal + 81 anomali, 27 per jenis), dibagi 984 latih / 328 validasi (16 anomali) / 328 uji (17 anomali). Pemilihan hyperparameter dan threshold diulang dengan alur yang sama.

Hasil skenario B pada data uji:

| Model | Konfigurasi | Precision | Recall | F1-score | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|---|
| Isolation Forest | Baseline: `n_estimators=100` | 0,917 | 0,647 | 0,759 | 0,993 | 0,894 |
| Isolation Forest | Tuning: `n_estimators=100`, `max_samples=512`, `max_features=1.0` | 0,909 | 0,588 | 0,714 | 0,996 | 0,927 |
| LOF | Baseline: `n_neighbors=20` | 0,632 | 0,706 | 0,667 | 0,990 | 0,870 |
| LOF | Tuning: `n_neighbors=50`, `metric="euclidean"` | 1,000 | 0,941 | 0,970 | 1,000 | 1,000 |

### 10.2 Teknik peningkatan kinerja dan pengaruhnya
**Penyetelan hyperparameter** dengan *grid search* (semua kombinasi dicoba), dipilih berdasarkan PR-AUC data validasi:

| Model | Ruang pencarian | Jumlah kombinasi |
|---|---|---|
| Isolation Forest | `n_estimators` ∈ {100, 200, 300}, `max_samples` ∈ {auto, 256, 512}, `max_features` ∈ {0,5; 0,75; 1,0} | 27 |
| LOF | `n_neighbors` ∈ {10, 20, 35, 50, 100}, `metric` ∈ {euclidean, manhattan} | 10 |

Pengaruh tuning pada **data uji** (baseline → tuning):

| Skenario | Model | F1-score | Selisih F1 | PR-AUC | Selisih PR-AUC |
|---|---|---|---|---|---|
| A | **Isolation Forest** | 0,947 → **0,957** | **+0,010** | 0,985 → 0,985 | 0,000 |
| A | LOF | 0,514 → 0,549 | +0,035 | 0,319 → 0,615 | +0,296 |
| B | Isolation Forest | 0,759 → 0,714 | −0,045 | 0,894 → 0,927 | +0,033 |
| B | LOF | 0,667 → 0,970 | +0,303 | 0,870 → 1,000 | +0,130 |

Pada skenario A, tuning menaikkan PR-AUC validasi Isolation Forest dari 0,987 menjadi 0,990 dan F1 uji dari 0,947 menjadi 0,957, terutama karena recall naik dari 0,964 menjadi 0,994. Pada skenario B, F1 Isolation Forest sedikit turun meski PR-AUC naik. Penyebab yang mungkin: threshold dicari pada data validasi yang hanya berisi 16 anomali sehingga mudah berfluktuasi.

### 10.3 Pengujian dengan data uji terpisah
Model akhir (Isolation Forest, skenario A) diuji pada **480 nota uji** yang tidak dipakai untuk melatih maupun memilih model:

| Precision | Recall | F1-score | ROC-AUC | PR-AUC |
|---|---|---|---|---|
| 0,9227 | 0,9940 | 0,9570 | 0,9939 | 0,9852 |

F1-score dipilih karena cocok untuk klasifikasi anomali pada kelas yang tidak seimbang. Rincian (confusion matrix dan hasil per jenis anomali) ada di [bagian 9.5](#95-hasil-rinci-model-akhir-pada-data-uji).

### 10.4 Rekomendasi Side Quest lain yang dikerjakan
| Item | Bukti |
|---|---|
| Prompt terstruktur (aturan + panduan per jenis temuan + contoh *few-shot*) agar hasil konsisten dan tidak menuduh kasir | `SYSTEM_PROMPT` di `penjelas.py` |
| Kontrak API tertulis (endpoint, format request/response, kode error) | `KONTRAK_API.md` |
| Penanganan input tidak valid dan kegagalan layanan AI (Gemini lambat atau kuota habis) dengan pesan jelas | Bagian 8.3 dan 9.6, `main.py`, `penjelas.py` |
| Dokumentasi API yang dapat dicoba langsung | `/docs` (Swagger) pada layanan |
| Deploy ke layanan cloud | Railway, lihat [bagian 4](#4-cara-menjalankan-aplikasi). Alamat: **adorable-passion-production-c4135911.up.railway.app/docs** |

---

## 11. Lokasi Bukti per Learning Path

### Gen AI

| Item Main Quest | Status | Lokasi bukti |
|---|---|---|
| Menjelaskan permasalahan, pengguna sasaran, dan cara penanganan sebelum solusi | Terpenuhi | README [bagian 1](#1-deskripsi-singkat-proyek) dan [bagian 2](#2-cara-masalah-ditangani-sebelum-ada-solusi) |
| Membangun model AI yang disesuaikan dengan data dari tim Data Science | Terpenuhi | Berkas model `model_anomali_mandalika.joblib`, README [bagian 6](#6-tautan-model-ml); kode pelatihan: `notebook/Notebook_Deteksi_Anomali_Mandalika.ipynb` |
| Tahapan preprocessing sebelum digunakan model | Terpenuhi | README [bagian 8](#8-preprocessing-data); `buat_fitur()` di notebook Tahap 2; `hitung_fitur()` di `main.py` |
| Mencantumkan sumber API, dataset, dan library | Terpenuhi | README [bagian 7](#7-sumber-data-dataset-dan-library); `requirements.txt` |
| Fitur tambahan generatif AI dengan API proprietary | Terpenuhi | `/explain-anomaly`, `penjelas.py` (Gemini API) |
| Perbandingan minimal 2 model/konfigurasi dengan metrik yang sama, tabel, dan alasan pemilihan | Terpenuhi | README [bagian 9.2](#92-perbandingan-model) dan [9.3](#93-alasan-pemilihan-model); notebook Tahap 3–5 |
| REST API (FastAPI) untuk serving model ke back-end bersama Full-stack | Terpenuhi | `main.py`, `KONTRAK_API.md`, `/docs` |

---

## Keamanan
- Repositori ini **private**. File `.env`, `venv/`, dan folder `data/` dikecualikan lewat `.gitignore`.
- README, kode, dan `.env.example` **tidak** memuat API key, password, atau data sensitif.
- Backend memanggil layanan ini dengan header `X-API-Key`; kunci diberikan lewat kanal terbatas.
- Frontend tidak pernah memanggil layanan ini langsung.
