# OCR Nota Bengkel

Layanan AI yang **membaca nota bengkel tulisan tangan** (foto atau PDF) dan mengubahnya menjadi **data terstruktur** (JSON dan CSV), sehingga admin bengkel tidak perlu mengetik ulang isi nota satu per satu.

Project ini adalah **Side Quest Gen AI** pada Capstone Asah 2026. Layanan ini dipakai oleh backend aplikasi lewat REST API, dan di-deploy ke Railway agar bisa diakses online.

> **Catatan penting:** Hasil OCR tulisan tangan tidak 100% akurat. Setiap baris yang diragukan ditandai `perlu_cek` supaya dicek manusia sebelum dipakai.

---

## Daftar Isi

1. [Latar Belakang dan Masalah](#1-latar-belakang-dan-masalah)
2. [Posisi dalam Capstone (Side Quest)](#2-posisi-dalam-capstone-side-quest)
3. [Cara Kerja](#3-cara-kerja)
4. [Struktur Folder](#4-struktur-folder)
5. [Teknologi dan Sumber](#5-teknologi-dan-sumber)
6. [Setup Environment (Lokal)](#6-setup-environment-lokal)
7. [Cara Menjalankan](#7-cara-menjalankan)
8. [Dokumentasi API dan Kontrak](#8-dokumentasi-api-dan-kontrak)
9. [Contoh Pemanggilan dari Backend](#9-contoh-pemanggilan-dari-backend)
10. [Deployment ke Railway](#10-deployment-ke-railway)
11. [Penanganan Error dan Validasi Hasil](#11-penanganan-error-dan-validasi-hasil)
12. [Evaluasi Akurasi OCR](#12-evaluasi-akurasi-ocr)
13. [Keterbatasan](#13-keterbatasan)
14. [Privasi dan Keamanan Data](#14-privasi-dan-keamanan-data)
15. [Troubleshooting](#15-troubleshooting)

---

## 1. Latar Belakang dan Masalah

| Pertanyaan | Jawaban |
|---|---|
| **Siapa penggunanya?** | Pemilik atau admin bengkel motor mitra UMKM (**[ISI: nama UMKM]**). |
| **Masalahnya apa?** | Transaksi dicatat di nota kertas tulisan tangan. Untuk membuat rekap penjualan atau analisis, isi nota harus diketik ulang secara manual. Ini lama, rawan salah ketik, dan datanya tidak siap dianalisis. |
| **Bagaimana sebelum ada solusi?** | Admin membaca nota satu per satu lalu mengetiknya ke spreadsheet atau aplikasi. |
| **Solusi di project ini** | Admin memfoto atau mengunggah nota, AI membaca isinya (nomor nota, tanggal, nama pelanggan, daftar barang, harga, total), lalu hasilnya diteruskan ke aplikasi untuk disimpan setelah dicek. |
| **Manfaat yang diharapkan** | Pengetikan ulang berkurang dan data transaksi menjadi terstruktur. *Penghematan waktu belum diukur* (lihat [Evaluasi](#12-evaluasi-akurasi-ocr)). |

---

## 2. Posisi dalam Capstone (Side Quest)

Layanan ini memakai **model siap pakai (Gemini)** untuk membaca gambar. Menurut Capstone Playbook, model pendukung siap pakai seperti OCR atau LLM **boleh** dipakai pada **Side Quest**. Layanan ini **bukan** model AI utama Main Quest.

Status terhadap checklist Side Quest Gen AI (jujur sesuai kondisi saat ini):

| Item checklist | Status | Bukti di README ini |
|---|---|---|
| Menangani input tidak valid dan kegagalan layanan AI (termasuk API lambat / kuota habis) dengan pesan jelas | ✅ Terpenuhi | [Bagian 11](#11-penanganan-error-dan-validasi-hasil) |
| Dokumentasi API yang bisa dicoba langsung (Swagger/OpenAPI) | ✅ Terpenuhi | `/docs` pada layanan, lihat [Bagian 8](#8-dokumentasi-api-dan-kontrak) |
| Kontrak API (endpoint, format request/response, kode error) | ✅ Tertulis di [Bagian 8](#8-dokumentasi-api-dan-kontrak). Konfirmasi dengan Full-stack: **[ISI: nama, tanggal]** | Bagian 8 |
| Prompt terstruktur agar hasil konsisten | ⚠️ Sebagian: ada template aturan baca di `PROMPT` dan skema JSON wajib. Few-shot belum ada. | `ocr_nota.py` |
| Menguji model dengan data uji dan metrik yang sesuai | ⚠️ **[ISI setelah Bagian 12 dikerjakan, ubah menjadi ✅]** | [Bagian 12](#12-evaluasi-akurasi-ocr) |
| Integrasi ke kanal (WhatsApp/Telegram) | ❌ Tidak dikerjakan | - |

> Ubah status hanya jika buktinya benar-benar ada. Asesor memeriksa tautan bukti.

---

## 3. Cara Kerja

```mermaid
flowchart LR
    A[Admin foto / unggah nota] --> B[Backend aplikasi]
    B -- "POST /ocr-nota + X-API-Key" --> C[Layanan OCR Nota<br/>FastAPI di Railway]
    C --> D[Pecah PDF per halaman]
    D --> E[Gemini membaca nota<br/>keluaran JSON sesuai skema]
    E --> F[Validasi hitungan<br/>banyaknya x harga = jumlah<br/>jumlah semua = total]
    F --> G[JSON + penanda perlu_cek]
    G --> B
    B --> H[Admin review lalu simpan]
```

Langkah rinci:

1. File nota (JPG/PNG/WEBP atau PDF) diterima. PDF dipecah per halaman, satu halaman dianggap satu nota.
2. Gemini diminta membaca nota dengan **aturan ketat** (lihat `PROMPT` di `ocr_nota.py`). AI hanya boleh menyalin yang tertulis, kolom kosong menjadi `null`, dan AI tidak boleh menghitung atau mengisi sendiri.
3. Keluaran AI dipaksa mengikuti skema `Nota` dan `Item` (pydantic). Jika bentuknya tidak sesuai, hasil ditolak.
4. Sistem **menghitung ulang** subtotal dan total, lalu membandingkannya dengan tulisan di nota. Selisih dan bagian yang sulit dibaca ditandai `perlu_cek`.
5. Hasil dikembalikan sebagai JSON (mode API) atau ditulis ke CSV (mode CLI).

Mode penggunaan:

| Mode | File | Dipakai untuk |
|---|---|---|
| **API** | `main.py` | Dipanggil backend aplikasi (versi yang di-deploy). |
| **CLI (batch)** | `ocr_nota.py` | Membaca banyak nota sekaligus dari folder `nota/` menjadi `hasil_nota.csv`, misalnya untuk menyiapkan dataset analisis. |

---

## 4. Struktur Folder

```
ocr-nota/
├── main.py              # API FastAPI (endpoint /ocr-nota, /health, /docs)
├── ocr_nota.py          # Logika baca nota + mode CLI batch
├── requirements.txt     # Daftar dependensi
├── Procfile             # Perintah start untuk Railway
├── .python-version      # Versi Python untuk Railway
├── .env.example         # Template environment (tanpa nilai rahasia)
├── .gitignore           # Mengecualikan .env, nota/, hasil_json/, hasil_nota.csv
└── README.md
```

Folder yang dibuat saat mode CLI dijalankan (tidak ikut di-commit): `nota/` (input), `hasil_json/` (cache hasil per halaman), dan `hasil_nota.csv` (output).

---

## 5. Teknologi dan Sumber

| Komponen | Fungsi | Sumber |
|---|---|---|
| Gemini API (`google-genai`) | Membaca nota (model siap pakai, bukan model yang dilatih sendiri) | https://ai.google.dev/ |
| FastAPI + Uvicorn | Membuat REST API dan dokumentasi Swagger | https://fastapi.tiangolo.com/ |
| Pydantic | Skema dan validasi keluaran AI | https://docs.pydantic.dev/ |
| pypdf | Memecah PDF per halaman | https://pypdf.readthedocs.io/ |
| python-dotenv | Membaca file `.env` | https://pypi.org/project/python-dotenv/ |
| Railway | Hosting layanan | https://railway.com/ |

**Data:** foto nota bengkel tulisan tangan dari **[ISI: asal data, misalnya "nota asli bengkel [nama UMKM], dipakai dengan izin PIC pada [tanggal]"]**. Data asli **tidak** disertakan di repository.

---

## 6. Setup Environment (Lokal)

Kebutuhan: **Python 3.12** (atau yang kompatibel) dan **Gemini API key** dari https://aistudio.google.com/.

```bash
# 1. Masuk ke folder project
cd ocr-nota

# 2. Buat dan aktifkan virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Pasang dependensi
pip install -r requirements.txt

# 4. Siapkan environment
cp .env.example .env               # Windows: copy .env.example .env
```

Isi file `.env`:

| Variabel | Wajib | Penjelasan |
|---|---|---|
| `GEMINI_API_KEY` | Ya | Kunci API Gemini. **Jangan di-commit.** |
| `GEMINI_MODEL` | Tidak | Nama model Gemini. Pastikan tersedia di akunmu. Bawaan: `gemini-3.6-flash`. |
| `OCR_API_KEY` | Ya (mode API) | Kunci rahasia yang harus dikirim backend di header `X-API-Key`. Buat string acak panjang. |
| `MAX_FILE_MB` | Tidak | Batas ukuran file, bawaan 10. |
| `MAX_PDF_PAGES` | Tidak | Batas halaman PDF, bawaan 5. |

Cara membuat `OCR_API_KEY` acak:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

---

## 7. Cara Menjalankan

### A. Mode API (untuk backend)

```bash
uvicorn main:app --reload
```

- Server berjalan di http://127.0.0.1:8000
- Swagger (bisa dicoba langsung): http://127.0.0.1:8000/docs
- Cek hidup: http://127.0.0.1:8000/health

Coba dari terminal:

```bash
curl -X POST http://127.0.0.1:8000/ocr-nota \
  -H "X-API-Key: ISI_OCR_API_KEY_KAMU" \
  -F "file=@contoh_nota.jpg"
```

Di Swagger: buka endpoint `POST /ocr-nota`, klik **Try it out**, isi kolom `X-API-Key`, pilih file, lalu klik **Execute**.

### B. Mode CLI (batch banyak nota)

```bash
mkdir nota                  # lalu isi folder ini dengan foto/PDF nota
python ocr_nota.py
```

Hasil: `hasil_nota.csv` (satu baris per barang) dan `hasil_json/` (cache). Jika dijalankan ulang, nota yang sudah dibaca tidak dikirim lagi ke API, jadi hemat kuota. Nota yang gagal bisa dicoba lagi dengan menjalankan ulang perintah yang sama.

Kolom CSV:

| Kolom | Arti |
|---|---|
| `file` | Nama file dan nomor halaman, contoh `nota1.pdf#2` |
| `nomor_nota`, `tanggal`, `kepada` | Header nota (teks persis seperti tertulis) |
| `banyaknya`, `nama_barang`, `harga_satuan` | Isi baris barang |
| `jumlah_tertulis` | Jumlah yang tertulis di nota |
| `subtotal` | Jumlah tertulis, atau hasil `banyaknya x harga_satuan` jika tidak tertulis |
| `total_nota` | Total tertulis di nota |
| `perlu_cek` | `YA` jika ada yang perlu direview manusia |
| `catatan` | Alasan perlu dicek (lihat [Bagian 11](#11-penanganan-error-dan-validasi-hasil)) |

---

## 8. Dokumentasi API dan Kontrak

Dokumentasi interaktif selalu tersedia di **`/docs`** (Swagger) dan **`/openapi.json`**.

### Endpoint

| Method | Path | Butuh API key | Fungsi |
|---|---|---|---|
| `GET` | `/health` | Tidak | Cek layanan hidup |
| `POST` | `/ocr-nota` | **Ya** | Membaca satu file nota |

### `POST /ocr-nota`

**Request** (`multipart/form-data`)

| Bagian | Nilai |
|---|---|
| Header `X-API-Key` | Sama dengan `OCR_API_KEY` di server |
| Field `file` | Foto `.jpg/.jpeg/.png/.webp` atau `.pdf`, maksimal 10 MB (PDF maksimal 5 halaman) |

**Response sukses** `200` (contoh dengan data fiktif):

```json
{
  "file": "nota_001.jpg",
  "jumlah_halaman": 1,
  "hasil": [
    {
      "halaman": 1,
      "nota": {
        "nomor_nota": "003058",
        "tanggal": "28/07/26",
        "kepada": "Budi",
        "items": [
          {
            "banyaknya": 2,
            "nama_barang": "Oli MPX",
            "harga_satuan": 50000,
            "jumlah": 100000,
            "ragu": false
          }
        ],
        "total": 100000,
        "total_ragu": false
      },
      "baris": [
        {
          "file": "nota_001.jpg#1",
          "nomor_nota": "003058",
          "tanggal": "28/07/26",
          "kepada": "Budi",
          "banyaknya": 2,
          "nama_barang": "Oli MPX",
          "harga_satuan": 50000,
          "jumlah_tertulis": 100000,
          "subtotal": 100000,
          "total_nota": 100000,
          "perlu_cek": "",
          "catatan": ""
        }
      ],
      "perlu_cek": false
    }
  ]
}
```

Arti field penting:

- `nota` adalah hasil baca mentah AI. Nilai `null` berarti kolom itu kosong di nota.
- `baris` adalah versi per barang, sama dengan baris CSV, beserta `catatan` pengecekan.
- `perlu_cek: true` berarti **minimal satu baris perlu direview manusia** sebelum disimpan.
- Nominal rupiah berupa bilangan bulat (`50.000` menjadi `50000`). `nomor_nota` dan `tanggal` berupa teks persis seperti di nota.

**Response error**

Semua error berbentuk `{"detail": "pesan yang jelas"}`.

| Kode | Penyebab | Saran untuk backend |
|---|---|---|
| `400` | File kosong atau PDF rusak | Minta user mengunggah ulang |
| `401` | `X-API-Key` salah atau tidak dikirim | Periksa konfigurasi backend |
| `413` | File lebih dari 10 MB atau PDF lebih dari 5 halaman | Minta user memperkecil/memecah file |
| `415` | Format bukan JPG/PNG/WEBP/PDF | Tolak di sisi upload |
| `429` | Kuota Gemini habis atau kena limit | Tampilkan "coba lagi nanti" |
| `502` | Gemini gagal atau keluarannya tidak sesuai skema | Izinkan user mencoba lagi |
| `500` | Konfigurasi server belum lengkap (key belum diisi) | Periksa variabel di Railway |

> **Waktu respons:** biasanya beberapa detik per halaman. Jika Gemini sibuk, server mencoba ulang otomatis (jeda 20, 40, 60, 80 detik), sehingga pada kondisi terburuk bisa memakan beberapa menit. Atur *timeout* di backend minimal **240 detik**.

### Kesepakatan dengan tim Full-stack

- Disepakati dengan: **[ISI: nama anggota Full-stack]** pada **[ISI: tanggal]**.
- Perubahan setelah kesepakatan: **[ISI atau "tidak ada"]**.

---

## 9. Contoh Pemanggilan dari Backend

Contoh Node.js (Express + `multer`, Node 18 ke atas). Frontend tidak memanggil layanan OCR langsung, sehingga **API key dan URL layanan tetap aman di sisi server**.

```js
import multer from "multer";
const upload = multer({ storage: multer.memoryStorage() });

app.post("/api/v1/nota/scan", upload.single("nota"), async (req, res) => {
  try {
    const form = new FormData();
    form.append(
      "file",
      new Blob([req.file.buffer], { type: req.file.mimetype }),
      req.file.originalname
    );

    const resp = await fetch(`${process.env.OCR_SERVICE_URL}/ocr-nota`, {
      method: "POST",
      headers: { "X-API-Key": process.env.OCR_API_KEY }, // jangan set Content-Type manual
      body: form,
      signal: AbortSignal.timeout(240_000),
    });

    const data = await resp.json();
    if (!resp.ok) return res.status(resp.status).json({ message: data.detail });
    return res.json(data); // tampilkan ke admin untuk direview, simpan setelah dikonfirmasi
  } catch (err) {
    return res.status(504).json({ message: "Layanan OCR tidak merespons. Coba lagi." });
  }
});
```

Variabel di sisi backend:

```
OCR_SERVICE_URL=https://nama-layanan-kamu.up.railway.app
OCR_API_KEY=<sama persis dengan OCR_API_KEY di layanan OCR>
```

---

## 10. Deployment ke Railway

Tujuan: layanan OCR berjalan online 24 jam dengan URL publik (`https://....up.railway.app`) agar backend bisa memanggilnya tanpa menjalankan kode secara lokal.

### Sebelum mulai

- [ ] Akun Railway (https://railway.com/) dan akun GitHub sudah terhubung.
- [ ] Kode sudah di-push ke GitHub. Pastikan **`.env` tidak ikut ter-push**. Cek dengan `git status` dan lihat `.gitignore`.
- [ ] Folder berisi `main.py`, `ocr_nota.py`, `requirements.txt`, dan `Procfile`.
- [ ] Gemini API key siap.

### Langkah deploy lewat GitHub (disarankan)

1. Buka Railway, klik **New Project**, pilih **Deploy from GitHub repo**, lalu pilih repository ini. Jika repo pribadi, izinkan akses Railway ke repo tersebut.
2. **Jika `ocr-nota` berada di dalam folder pada repo yang lebih besar** (monorepo), buka service lalu **Settings > Source > Root Directory** dan isi dengan nama folder, misalnya `ocr-nota`.
3. Buka tab **Variables**, lalu tambahkan:

   | Variabel | Nilai |
   |---|---|
   | `GEMINI_API_KEY` | Kunci Gemini kamu |
   | `OCR_API_KEY` | String acak panjang (yang sama akan dipasang di backend) |
   | `GEMINI_MODEL` | `gemini-3.6-flash` (atau model lain yang tersedia di akunmu) |
   | `MAX_FILE_MB` / `MAX_PDF_PAGES` | Opsional |

   Jangan menambahkan `PORT`. Railway mengisinya otomatis.
4. **Start command.** File `Procfile` di repo sudah berisi perintah yang benar, dan Railway biasanya membacanya otomatis:
   ```
   web: uvicorn main:app --host 0.0.0.0 --port $PORT
   ```
   Jika build gagal karena Railway tidak tahu cara menjalankan aplikasi, isi manual di **Settings > Deploy > Start Command**:
   ```
   uvicorn main:app --host 0.0.0.0 --port $PORT
   ```
   Aplikasi **harus** memakai `0.0.0.0` dan `$PORT`, kalau tidak layanan tidak bisa dijangkau dari luar.
5. Tunggu build dan deploy selesai. Pantau di tab **Deployments** (klik deployment untuk melihat log).
6. Buka **Settings > Networking** dan klik **Generate Domain**. Salin URL yang muncul.
7. **Uji layanan:**
   ```bash
   curl https://URL-KAMU.up.railway.app/health
   # harus menjawab: {"status":"ok"}
   ```
   Lalu buka `https://URL-KAMU.up.railway.app/docs` untuk mencoba endpoint, dan uji dengan satu nota asli:
   ```bash
   curl -X POST https://URL-KAMU.up.railway.app/ocr-nota \
     -H "X-API-Key: ISI_OCR_API_KEY" \
     -F "file=@contoh_nota.jpg"
   ```
8. **Hubungkan ke backend:** isi `OCR_SERVICE_URL` (URL dari langkah 6) dan `OCR_API_KEY` pada environment backend. Jika backend juga di-deploy di Railway, isi lewat tab Variables servicenya.

Setiap kali kamu `git push` ke branch yang terhubung, Railway otomatis membangun ulang dan merilis versi baru.

### Alternatif: deploy lewat Railway CLI

```bash
npm install -g @railway/cli
railway login
railway init        # buat project baru
railway up          # unggah dan deploy folder ini
```

Variabel tetap diisi di dashboard (tab Variables), dan domain dibuat di Settings > Networking.

### Hal yang perlu diperhatikan

- **Penyimpanan sementara.** Mode API tidak menulis hasil ke disk, jadi aman. Simpan data permanen di database backend, bukan di layanan ini. Folder `hasil_json/` dan CSV hanya untuk mode CLI lokal.
- **Biaya dan kuota.** Cek paket dan kredit Railway yang kamu pakai, serta kuota gratis Gemini. Layanan bisa berhenti jika kredit habis. **Periksa kondisi layanan sebelum demo ke UMKM dan sebelum penilaian.**
- **Keamanan.** URL layanan bersifat publik, tetapi `/ocr-nota` hanya menerima permintaan dengan `X-API-Key` yang benar. Jika key bocor, ganti nilai `OCR_API_KEY` di Railway dan di backend, lalu deploy ulang.
- **Jangan** menaruh API key di kode, README, screenshot, atau video demo.

---

## 11. Penanganan Error dan Validasi Hasil

### Kegagalan layanan AI

| Situasi | Perilaku sistem |
|---|---|
| Gemini sibuk atau kena limit (kode 429/500/503) | Mencoba ulang otomatis sampai 5 kali dengan jeda bertambah (20, 40, 60, 80 detik). Jika tetap gagal, API mengembalikan `429` (kuota) atau `502` (gagal) dengan pesan jelas. |
| Keluaran AI tidak sesuai skema | Ditolak dan API mengembalikan `502`. |
| Satu file gagal di mode CLI | Dicatat sebagai gagal, file lain tetap diproses, dan bisa dijalankan ulang tanpa membaca ulang file yang sudah berhasil (cache). |

### Input tidak valid

File kosong (`400`), PDF rusak (`400`), format tidak didukung (`415`), file atau halaman terlalu besar (`413`), dan API key salah (`401`).

### Validasi isi nota (kolom `catatan`)

| Catatan | Arti |
|---|---|
| `tulisan sulit dibaca` | AI menandai baris ini sulit dibaca (`ragu`) |
| `total sulit dibaca` | Total nota sulit dibaca |
| `total tidak ditulis` | Total kosong di nota |
| `total beda: hitung X vs nota Y` | Jumlah semua subtotal tidak sama dengan total tertulis |
| `harga kosong` | Harga atau jumlah baris tidak terbaca |
| `banyaknya x harga tidak sama dengan jumlah` | Hitungan di satu baris tidak cocok |

Prinsipnya: **AI tidak diminta menghitung**. AI hanya menyalin, dan perhitungan dilakukan kode. Jika tidak cocok, nota ditandai untuk dicek manusia.

---

## 12. Evaluasi Akurasi OCR

> **Bagian ini wajib diisi dengan angka dari hasil uji sebenarnya.** Jangan memakai angka perkiraan. Panduan Playbook meminta pengujian dengan data uji dan metrik yang sesuai jenis tugas.

### Cara menguji

1. Ambil **[ISI: jumlah]** nota yang berbeda (disarankan minimal 20-30) dan campurkan nota yang jelas dan yang tulisannya sulit dibaca.
2. Untuk tiap nota, tulis **jawaban benar secara manual** di spreadsheet (nomor nota, tanggal, nama barang, banyaknya, harga, total).
3. Jalankan layanan atau `python ocr_nota.py`, lalu bandingkan hasil dengan jawaban benar per kolom.
4. Hitung akurasi per kolom: `jumlah nilai benar / jumlah nilai yang diuji`. Untuk nilai angka, anggap benar hanya jika **persis sama**.
5. Hitung juga **berapa persen baris yang ditandai `perlu_cek`** dan **berapa persen kesalahan yang berhasil terdeteksi** oleh penanda itu.

### Hasil

| Kolom | Jumlah diuji | Benar | Akurasi |
|---|---|---|---|
| Nomor nota | [ISI] | [ISI] | [ISI]% |
| Tanggal | [ISI] | [ISI] | [ISI]% |
| Nama pelanggan | [ISI] | [ISI] | [ISI]% |
| Nama barang | [ISI] | [ISI] | [ISI]% |
| Banyaknya | [ISI] | [ISI] | [ISI]% |
| Harga satuan | [ISI] | [ISI] | [ISI]% |
| Total nota | [ISI] | [ISI] | [ISI]% |

| Ukuran lain | Nilai |
|---|---|
| Baris yang ditandai `perlu_cek` | [ISI]% |
| Kesalahan nyata yang tertangkap oleh `perlu_cek` | [ISI]% |
| Rata-rata waktu proses per nota | [ISI] detik |

### Perbandingan konfigurasi (opsional, nilai tambah)

Jika sempat, bandingkan misalnya dua model Gemini atau dua versi prompt pada nota uji yang sama dan dengan metrik yang sama.

| Konfigurasi | Akurasi rata-rata | Waktu/nota | Catatan |
|---|---|---|---|
| [ISI: model/prompt A] | [ISI] | [ISI] | [ISI] |
| [ISI: model/prompt B] | [ISI] | [ISI] | [ISI] |

**Kesimpulan:** [ISI: konfigurasi yang dipilih dan alasannya berdasarkan angka di atas].

Catatan pengujian lengkap: **[ISI: tautan spreadsheet pengujian]**.

---

## 13. Keterbatasan

- Memakai **model siap pakai** (Gemini). Kualitas bergantung pada model, prompt, dan kualitas foto.
- Tulisan tangan yang buruk, foto buram atau miring, serta coretan dapat menyebabkan salah baca. Hasil **tidak boleh disimpan otomatis tanpa review** jika `perlu_cek` bernilai true.
- Prompt dibuat untuk **format nota bengkel mitra** (kolom Banyaknya, Nama Barang, Harga, Jumlah). Format nota lain belum diuji.
- Daftar nama barang di prompt hanya bantuan membaca dan bukan database produk. Nama barang tidak dinormalisasi ke katalog.
- Menggunakan layanan eksternal sehingga butuh internet, tunduk pada kuota dan limit Gemini, dan bisa lambat saat server sibuk.
- Evaluasi baru memakai sampel nota yang terbatas (lihat [Bagian 12](#12-evaluasi-akurasi-ocr)). Hasil belum menggambarkan seluruh kondisi operasional bengkel.
- Ini **prototype/MVP untuk demonstrasi dan validasi**, belum untuk produksi.

---

## 14. Privasi dan Keamanan Data

- Nota berisi **nama pelanggan**. Pemakaian data nota dilakukan dengan izin PIC UMKM (**[ISI: tanggal/bukti izin]**).
- Foto nota asli, `hasil_json/`, dan `hasil_nota.csv` **tidak** di-commit (sudah ada di `.gitignore`).
- Jangan memasang foto nota asli yang memuat data pelanggan di README, slide, atau video tanpa izin. Gunakan nota contoh atau samarkan nama.
- Foto nota dikirim ke Google Gemini untuk diproses. Beri tahu PIC UMKM tentang hal ini.
- Semua kunci (`GEMINI_API_KEY`, `OCR_API_KEY`) hanya disimpan di `.env` lokal dan Variables Railway. Repository hanya berisi `.env.example`.

---

## 15. Troubleshooting

| Masalah | Penyebab umum | Solusi |
|---|---|---|
| `401` saat memanggil API | `X-API-Key` salah atau tidak dikirim | Samakan nilainya dengan `OCR_API_KEY` di Railway |
| `500` "GEMINI_API_KEY belum diatur" | Variabel belum diisi di Railway | Tambahkan di tab Variables, lalu deploy ulang |
| Build Railway gagal | `requirements.txt` salah atau Root Directory keliru | Lihat log di tab Deployments dan periksa Root Directory |
| Deploy sukses tetapi URL tidak bisa dibuka | Domain belum dibuat atau aplikasi tidak memakai `$PORT` | Klik Generate Domain dan periksa Start Command |
| `429` terus-menerus | Kuota Gemini habis | Tunggu reset kuota atau gunakan key/paket lain |
| `502` sesekali | Gemini sibuk atau keluaran tidak valid | Coba kirim ulang |
| Backend kena timeout | Timeout terlalu pendek | Naikkan minimal 240 detik |
| `404 model not found` dari Gemini | Nama model di `GEMINI_MODEL` tidak tersedia | Ganti ke model yang tersedia di akunmu |
| Hasil banyak salah baca | Foto buram atau miring | Foto ulang dari atas, cahaya cukup, nota rata |
| Di backend `Content-Type` bermasalah | Header dipasang manual | Biarkan `fetch`/`FormData` mengatur sendiri |

---

## Tim

- AI Engineer: **[ISI: nama / ID Dicoding]**
- Full-stack (integrasi backend): **[ISI]**
- Data Science (pengguna data hasil OCR): **[ISI atau hapus baris ini]**
- Capstone Asah 2026 led by Dicoding supported by GoTo. ID Tim: **[ISI]**
