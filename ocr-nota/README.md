# OCR Nota Bengkel API

Layanan **OCR nota otomatis** berbasis **Google Gemini** untuk bengkel Mandalika Motor. Pengguna mengunggah foto, hasil scan, atau PDF nota; layanan membaca isinya dan mengembalikan data terstruktur (**JSON**) atau berkas **CSV**.

> **Side Quest Gen AI** — Asah 2026 led by Dicoding supported by GoTo
> ID Tim Capstone: **A26-CS174** · UMKM mitra: **Mandalika Motor** (bidang jasa/bengkel)

---

## Daftar Isi

1. [Deskripsi Singkat](#1-deskripsi-singkat)
2. [Masalah, Pengguna Sasaran, dan Cara Sebelum Ada Solusi](#2-masalah-pengguna-sasaran-dan-cara-sebelum-ada-solusi)
3. [Posisi dalam Capstone (Main Quest vs Side Quest)](#3-posisi-dalam-capstone-main-quest-vs-side-quest)
4. [Fitur Utama](#4-fitur-utama)
5. [Arsitektur dan Alur Kerja](#5-arsitektur-dan-alur-kerja)
6. [Teknologi, Sumber, dan Lisensi](#6-teknologi-sumber-dan-lisensi)
7. [Tautan Model ML](#7-tautan-model-ml)
8. [Struktur Proyek](#8-struktur-proyek)
9. [Petunjuk Setup Environment](#9-petunjuk-setup-environment)
10. [Cara Menjalankan Aplikasi](#10-cara-menjalankan-aplikasi)
11. [Dokumentasi API (Kontrak untuk Backend)](#11-dokumentasi-api-kontrak-untuk-backend)
12. [Contoh Integrasi dengan Backend Express](#12-contoh-integrasi-dengan-backend-express)
13. [Prompt Terstruktur dan Skema Keluaran](#13-prompt-terstruktur-dan-skema-keluaran)
14. [Penanganan Input Tidak Valid dan Kegagalan Layanan AI](#14-penanganan-input-tidak-valid-dan-kegagalan-layanan-ai)
15. [Pengujian dan Evaluasi](#15-pengujian-dan-evaluasi)
16. [Deploy ke Railway](#16-deploy-ke-railway)
17. [Keamanan dan Privasi Data](#17-keamanan-dan-privasi-data)
18. [Batasan yang Perlu Diketahui](#18-batasan-yang-perlu-diketahui)
19. [Troubleshooting](#19-troubleshooting)
20. [Tim Pengembang](#20-tim-pengembang)
21. [Lisensi](#21-lisensi)

---

## 1. Deskripsi Singkat

Nota bengkel (servis, suku cadang, oli, dsb.) umumnya berupa kertas cetak atau tulisan tangan. Layanan ini memakai kemampuan multimodal **Gemini** untuk **membaca nota langsung dari gambar/PDF** lalu mengekstrak datanya: nomor nota, tanggal, pelanggan, plat nomor, metode pembayaran, daftar item (nama, jenis, qty, harga, subtotal), diskon, pajak, dan total.

Hasilnya dapat diambil sebagai:

- **JSON** — untuk ditampilkan dan dikoreksi di website tim, lalu disimpan ke database.
- **CSV** — satu baris per item nota, siap dibuka di Excel/Google Sheets.

Layanan dibuat dengan **Python** dan **FastAPI**, dan diakses oleh **backend aplikasi web** (Express) melalui REST API. Frontend tidak memanggil layanan ini langsung sehingga API key tetap aman di sisi server.

## 2. Masalah, Pengguna Sasaran, dan Cara Sebelum Ada Solusi

**Pengguna sasaran:** kasir dan owner bengkel Mandalika Motor.

**Masalah:** data transaksi pada nota kertas harus diketik ulang ke sistem satu per satu. Pekerjaan ini lambat, rawan salah ketik (terutama nominal), dan nota lama sulit dimanfaatkan sebagai data.

**Cara sebelum ada solusi:** [ISI: jelaskan cara Mandalika Motor mencatat nota saat ini berdasarkan hasil wawancara dengan PIC, misalnya nota kertas disimpan lalu diketik manual ke buku/Excel di akhir hari.]

**Dengan solusi ini:** kasir/owner cukup mengunggah foto atau PDF nota di website, memeriksa hasil bacaan, lalu menyimpan atau mengekspornya ke CSV.

## 3. Posisi dalam Capstone (Main Quest vs Side Quest)

| Aspek | Keterangan |
|---|---|
| Jenis | **Side Quest** (nilai tambah), learning path **Gen AI / Next-Gen AI Engineer** |
| Fungsi | Fitur pendukung: input data nota ke website secara manual lewat unggah gambar/PDF |
| Model yang digunakan | Gemini (model siap pakai via API) — diperbolehkan Playbook untuk fitur Side Quest |
| Main Quest Gen AI | Model deteksi transaksi anomali yang **dibangun dan dilatih sendiri** tim, disajikan sebagai API terpisah (lihat repositori/README layanan anomali: [ISI: tautan repositori layanan anomali]) |

Layanan OCR ini **tidak menggantikan** model Main Quest. Keduanya adalah layanan terpisah yang sama-sama dipanggil oleh backend aplikasi.

## 4. Fitur Utama

- Membaca **gambar** (JPG, PNG, WEBP) dan **PDF** (termasuk PDF yang berisi beberapa nota).
- Mengunggah **banyak file sekaligus** (default maksimal 10 file/permintaan).
- Keluaran terstruktur **dipaksa mengikuti skema JSON** (response schema Gemini).
- **Pemeriksaan kewajaran otomatis** tanpa AI: qty × harga satuan, jumlah item, subtotal − diskon + pajak = total. Nota yang tidak konsisten ditandai `perlu_diperiksa`.
- Ekspor **CSV** (UTF-8 dengan BOM agar langsung terbaca di Excel; teks diamankan dari formula injection).
- Endpoint `/export-csv` untuk mengekspor hasil yang **sudah dikoreksi pengguna** di website.
- Menolak file yang **bukan nota** dengan pesan jelas.
- Validasi file berdasarkan **isi file** (bukan ekstensi), batas ukuran, dan batas jumlah.
- Penanganan kuota habis, timeout, dan gangguan Gemini (retry otomatis untuk gangguan sementara).
- Autentikasi opsional lewat header `X-API-Key` (backend ke layanan).
- Dokumentasi API interaktif (**Swagger UI**) di `/docs`.

## 5. Arsitektur dan Alur Kerja

```
Kasir/Owner (browser)
        │  unggah foto/PDF nota
        ▼
Frontend (React) ──► Backend (Express) ──► OCR Nota API (FastAPI, repo ini) ──► Gemini API
                          │   X-API-Key        │  validasi file → prompt+skema → parsing
                          ▼                    │  → pemeriksaan kewajaran → JSON / CSV
                      Database ◄───────────────┘
```

Alur satu permintaan:

1. Backend mengirim file (`multipart/form-data`, field `files`) ke `POST /ocr-nota`.
2. Layanan memvalidasi file (tidak kosong, ukuran, tipe dari magic bytes).
3. File dikirim ke Gemini bersama prompt dan skema JSON; suhu `0` agar hasil konsisten.
4. Hasil di-parse, divalidasi dengan Pydantic, lalu dihitung ulang angkanya (`periksa_nota`).
5. Layanan mengembalikan JSON (atau CSV). Pengguna **memeriksa dan mengoreksi** hasil di website sebelum disimpan.

## 6. Teknologi, Sumber, dan Lisensi

| Komponen | Fungsi | Sumber / Lisensi |
|---|---|---|
| Python 3.12 | Bahasa pemrograman | https://www.python.org — PSF License |
| FastAPI | Framework REST API + Swagger otomatis | https://fastapi.tiangolo.com — MIT |
| Uvicorn | Server ASGI | https://www.uvicorn.org — BSD-3-Clause |
| Pydantic v2 | Validasi data & skema JSON | https://docs.pydantic.dev — MIT |
| python-multipart | Menerima unggahan file | https://github.com/Kludex/python-multipart — Apache-2.0 |
| python-dotenv | Membaca file `.env` | https://github.com/theskumar/python-dotenv — BSD-3-Clause |
| google-genai (SDK) | Klien resmi Gemini API | https://github.com/googleapis/python-genai — Apache-2.0 |
| Google Gemini API | Model OCR/ekstraksi multimodal | https://ai.google.dev — tunduk pada Gemini API Terms of Service |
| pytest, httpx | Pengujian otomatis | https://docs.pytest.org — MIT / BSD-3-Clause |
| Railway | Hosting deployment | https://railway.com |

**Sumber data:** tidak ada dataset yang dilatih pada layanan ini. Data uji berupa nota: [ISI: jelaskan asal nota uji, mis. "nota contoh bengkel Mandalika Motor yang telah diizinkan PIC, data pribadi pelanggan disamarkan" atau "nota buatan tim (dummy)"]. Nota dummy/publik **tidak boleh** disajikan sebagai data operasional nyata UMKM.

## 7. Tautan Model ML

Layanan ini **tidak melatih atau menyimpan model ML sendiri**. Pembacaan nota dilakukan oleh model **Gemini** melalui API:

- Model default: `gemini-2.5-flash` (dapat diganti lewat variabel `GEMINI_MODEL`).
- Tidak ada berkas model yang perlu diunduh.
- Model Main Quest tim (deteksi anomali) berada di repositori terpisah: [ISI: tautan Google Drive model / repositori layanan anomali, pastikan akun `capstone@student.devacademy.id` memiliki akses].

## 8. Struktur Proyek

```
ocr-nota/
├── app/
│   ├── main.py            # aplikasi FastAPI, endpoint, error handler, CORS, API key
│   ├── service.py         # alur: validasi → Gemini → pemeriksaan → respons (multi-file)
│   ├── gemini_service.py  # prompt, panggilan Gemini, retry, pemetaan error
│   ├── gemini_schema.py   # skema JSON yang dipaksakan ke Gemini
│   ├── schemas.py         # skema request/response API
│   ├── files.py           # validasi file (magic bytes, ukuran)
│   ├── quality.py         # pemeriksaan kewajaran angka nota
│   ├── csv_utils.py       # konversi hasil → CSV
│   ├── config.py          # pembacaan environment variable
│   └── exceptions.py      # OCRError (kode + pesan)
├── scripts/ocr_cli.py     # uji lokal lewat terminal tanpa server
├── tests/                 # pengujian otomatis (Gemini di-mock)
├── .env.example           # template environment (tanpa nilai rahasia)
├── requirements.txt       # dependensi runtime
├── requirements-dev.txt   # dependensi pengujian
├── Procfile / railway.json / .python-version   # konfigurasi deploy Railway
└── README.md
```

## 9. Petunjuk Setup Environment

**Prasyarat:** Python 3.10+ (disarankan 3.12), `pip`, Git, dan API key Gemini (gratis dibuat di [Google AI Studio](https://aistudio.google.com/apikey)).

```bash
# 1. Clone repositori
git clone [ISI: URL repositori GitHub]
cd ocr-nota

# 2. Buat dan aktifkan virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1

# 3. Pasang dependensi
pip install -r requirements.txt           # hanya menjalankan aplikasi
pip install -r requirements-dev.txt       # + pengujian (opsional)

# 4. Siapkan environment
cp .env.example .env              # Windows: copy .env.example .env
# lalu buka .env dan isi GEMINI_API_KEY
```

### Variabel environment

| Variabel | Wajib | Default | Keterangan |
|---|---|---|---|
| `GEMINI_API_KEY` | **Ya** | – | API key Gemini. **Jangan di-commit.** |
| `GEMINI_MODEL` | Tidak | `gemini-2.5-flash` | Model Gemini (harus mendukung gambar + PDF). |
| `APP_API_KEY` | Tidak | kosong | Jika diisi, endpoint OCR/ekspor wajib header `X-API-Key`. Disarankan diisi di production. |
| `MAX_FILE_MB` | Tidak | `10` | Batas ukuran per file. |
| `MAX_FILES` | Tidak | `10` | Batas jumlah file per permintaan. |
| `GEMINI_TIMEOUT_SECONDS` | Tidak | `60` | Timeout satu panggilan ke Gemini. |
| `MAX_CONCURRENCY` | Tidak | `3` | Jumlah file diproses bersamaan (menjaga kuota). |
| `ALLOWED_ORIGINS` | Tidak | `*` | Origin CORS, pisahkan koma. Batasi di production. |

Membuat `APP_API_KEY` acak:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## 10. Cara Menjalankan Aplikasi

### a. Menjalankan server

```bash
uvicorn app.main:app --reload --port 8000
```

- Cek kesehatan: http://localhost:8000/health
- Swagger UI (bisa dicoba langsung): http://localhost:8000/docs

### b. Uji cepat dengan cURL

```bash
# JSON
curl -X POST http://localhost:8000/ocr-nota \
  -H "X-API-Key: <APP_API_KEY jika diaktifkan>" \
  -F "files=@contoh_nota.jpg" -F "files=@nota_scan.pdf"

# CSV (diunduh)
curl -X POST http://localhost:8000/ocr-nota/csv \
  -H "X-API-Key: <APP_API_KEY jika diaktifkan>" \
  -F "files=@contoh_nota.jpg" -o hasil.csv
```

### c. Lewat terminal tanpa server (CLI)

```bash
python -m scripts.ocr_cli nota1.jpg nota2.pdf -o hasil.csv
```

### d. Menjalankan pengujian otomatis

```bash
pytest -q
```

Pengujian **tidak memakai API key asli** (Gemini di-mock), sehingga aman dan gratis dijalankan kapan saja.

## 11. Dokumentasi API (Kontrak untuk Backend)

Dokumentasi interaktif lengkap tersedia di **`/docs`** (Swagger/OpenAPI) dan skema mentah di **`/openapi.json`**.

Jika `APP_API_KEY` diatur, header `X-API-Key: <nilai>` **wajib** pada `POST /ocr-nota`, `POST /ocr-nota/csv`, dan `POST /export-csv`.

| Method | Endpoint | Fungsi |
|---|---|---|
| GET | `/` | Info layanan |
| GET | `/health` | Cek kesehatan (untuk Railway healthcheck) |
| POST | `/ocr-nota` | OCR satu/banyak file → JSON |
| POST | `/ocr-nota/csv` | OCR satu/banyak file → file CSV |
| POST | `/export-csv` | Ubah hasil JSON (yang sudah dikoreksi) → CSV |

### `POST /ocr-nota`

**Request:** `multipart/form-data`, field `files` (boleh diulang). Format JPG/PNG/WEBP/PDF, maksimal `MAX_FILE_MB` per file.

**Response 200:**

```json
{
  "status": "sukses",
  "jumlah_file": 1,
  "jumlah_nota": 1,
  "jumlah_file_gagal": 0,
  "hasil": [
    {
      "nama_file": "contoh_nota.jpg",
      "nama_usaha": "Mandalika Motor",
      "nomor_nota": "INV-001",
      "tanggal": "2026-12-01",
      "nama_pelanggan": "Budi",
      "plat_nomor": "B 1234 XYZ",
      "metode_pembayaran": "tunai",
      "items": [
        {"nama_item": "Oli mesin", "jenis_item": "suku_cadang", "qty": 1, "harga_satuan": 50000, "subtotal": 50000},
        {"nama_item": "Ongkos servis", "jenis_item": "jasa", "qty": 1, "harga_satuan": 30000, "subtotal": 30000}
      ],
      "subtotal": 80000,
      "diskon": null,
      "pajak": null,
      "total": 80000,
      "catatan": null,
      "perlu_diperiksa": false,
      "peringatan": []
    }
  ],
  "galat": []
}
```

> Contoh di atas hanya ilustrasi format, bukan hasil pengukuran.

**Arti `status`:**

| status | HTTP | Arti |
|---|---|---|
| `sukses` | 200 | Semua file berhasil. |
| `sebagian` | 200 | Sebagian berhasil; cek `galat` untuk file yang gagal. |
| `gagal` | sesuai error | Semua file gagal (HTTP = status error file pertama). |

**Jenis & nilai field:** `jenis_item` ∈ `jasa`/`suku_cadang`/`lainnya`/`null`; `metode_pembayaran` ∈ `tunai`/`transfer`/`qris`/`lainnya`/`null`; semua uang berupa **bilangan bulat rupiah**; `tanggal` berformat `YYYY-MM-DD`; field yang tidak terbaca bernilai `null` (tidak ditebak).

### `POST /ocr-nota/csv`

Request sama seperti di atas. Mengembalikan file `text/csv` (UTF-8 BOM) dengan header `Content-Disposition: attachment`, `X-Jumlah-Nota`, dan `X-Jumlah-File-Gagal`. Jika **tidak ada** nota yang berhasil dibaca, respons berupa JSON `status: "gagal"` (bukan CSV).

**Kolom CSV** (satu baris per item; nota tanpa item tetap satu baris):

`nama_file, nomor_nota, tanggal, nama_usaha, nama_pelanggan, plat_nomor, metode_pembayaran, no_item, nama_item, jenis_item, qty, harga_satuan, subtotal_item, subtotal_nota, diskon, pajak, total_nota, perlu_diperiksa, peringatan`

### `POST /export-csv`

Untuk mengekspor hasil yang **sudah diperbaiki pengguna** di website. Body JSON: `{"hasil": [ ...objek nota seperti pada response `/ocr-nota`... ]}` (minimal satu nota). Respons: file CSV.

### Format error & kode error

Semua error memakai bentuk yang sama sehingga backend cukup membaca `galat[].kode`:

```json
{
  "status": "gagal", "jumlah_file": 0, "jumlah_nota": 0, "jumlah_file_gagal": 0, "hasil": [],
  "galat": [{"nama_file": null, "kode": "KUOTA_GEMINI_HABIS", "pesan": "Kuota/batas permintaan Gemini sedang habis. Coba lagi beberapa saat lagi."}]
}
```

| HTTP | Kode | Penyebab / tindakan |
|---|---|---|
| 400 | `TIDAK_ADA_FILE` | Tidak ada file dikirim. |
| 400 | `TERLALU_BANYAK_FILE` | Melebihi `MAX_FILES`. |
| 400 | `FILE_KOSONG` | File 0 byte. |
| 401 | `API_KEY_SALAH` | Header `X-API-Key` hilang/salah. |
| 413 | `FILE_TERLALU_BESAR` | Melebihi `MAX_FILE_MB`. |
| 415 | `FORMAT_TIDAK_DIDUKUNG` | Bukan JPG/PNG/WEBP/PDF (dicek dari isi file). |
| 422 | `PERMINTAAN_TIDAK_VALID` | Request salah bentuk (mis. field `files` tidak ada). |
| 422 | `BUKAN_NOTA` | Gemini menilai file bukan nota/struk/invoice. |
| 429 | `KUOTA_GEMINI_HABIS` | Kuota/rate limit Gemini habis; coba lagi nanti. |
| 500 | `KESALAHAN_INTERNAL` | Error tak terduga (detail hanya di log server). |
| 502 | `GEMINI_TIDAK_TERSEDIA` | Gemini bermasalah setelah 3 percobaan. |
| 502 | `PERMINTAAN_DITOLAK_GEMINI` | Gemini menolak file (rusak/terproteksi password). |
| 502 | `RESPON_KOSONG` / `RESPON_TIDAK_VALID` | Jawaban Gemini kosong/tidak sesuai skema. |
| 503 | `GEMINI_API_KEY_KOSONG` / `GEMINI_API_KEY_TIDAK_VALID` | Konfigurasi API key bermasalah (hubungi admin). |
| 503 | `MODEL_TIDAK_DITEMUKAN` | Nilai `GEMINI_MODEL` salah. |
| 504 | `GEMINI_TIMEOUT` | Gemini terlalu lama merespons. |

## 12. Contoh Integrasi dengan Backend Express

Frontend **tidak** memanggil layanan OCR langsung. Backend menjadi perantara agar `OCR_API_KEY` dan URL layanan tersimpan aman di server.

```js
// npm i express multer axios form-data
const express = require("express");
const multer = require("multer");
const axios = require("axios");
const FormData = require("form-data");

const upload = multer({ storage: multer.memoryStorage(), limits: { fileSize: 10 * 1024 * 1024 } });
const router = express.Router();

router.post("/api/v1/nota/ocr", upload.array("files", 10), async (req, res) => {
  const form = new FormData();
  for (const f of req.files || []) {
    form.append("files", f.buffer, { filename: f.originalname, contentType: f.mimetype });
  }
  try {
    const r = await axios.post(`${process.env.OCR_SERVICE_URL}/ocr-nota`, form, {
      headers: { ...form.getHeaders(), "X-API-Key": process.env.OCR_API_KEY },
      timeout: 90000,            // lebih besar dari GEMINI_TIMEOUT_SECONDS
      validateStatus: () => true // teruskan status & isi error apa adanya
    });
    return res.status(r.status).json(r.data);
  } catch (err) {
    // layanan OCR mati / tidak terjangkau: aplikasi tetap hidup
    return res.status(502).json({
      status: "gagal",
      galat: [{ kode: "LAYANAN_OCR_TIDAK_TERJANGKAU", pesan: "Layanan OCR sedang tidak tersedia. Silakan input nota secara manual." }],
    });
  }
});
module.exports = router;
```

Saran alur UI: tampilkan hasil dalam form yang **bisa diedit** (beri tanda khusus pada nota `perlu_diperiksa`), simpan ke database setelah pengguna menekan *Simpan*, dan sediakan tombol *Unduh CSV* (`/export-csv`).

Variabel yang perlu diatur di backend: `OCR_SERVICE_URL` (URL Railway layanan ini) dan `OCR_API_KEY` (sama dengan `APP_API_KEY` layanan ini).

## 13. Prompt Terstruktur dan Skema Keluaran

Prompt berada di `app/gemini_service.py` (`SYSTEM_PROMPT`) dan terdiri dari: peran (mesin OCR nota bengkel Indonesia), aturan pengambilan data, serta pembatasan keluaran.

Aturan penting dalam prompt:

- Hanya mengambil yang tertulis; field tak terbaca = `null` (tidak menebak/menghitung sendiri).
- Nominal berupa bilangan bulat rupiah (`"Rp 150.000"` dan `"150rb"` → `150000`).
- Tanggal `YYYY-MM-DD`; kategori item dan metode pembayaran dibatasi ke nilai tertentu.
- Satu file boleh berisi beberapa nota.
- File yang **bukan nota** ditolak (`adalah_nota=false`) — setara dengan pembatasan konteks pada chatbot.
- Teks di dalam dokumen dianggap **data, bukan perintah** (mitigasi prompt injection).

Keluaran dipaksa mengikuti skema Pydantic `HasilEkstraksi` (`app/gemini_schema.py`) melalui `response_schema` dan `response_mime_type="application/json"`, dengan `temperature=0`.

## 14. Penanganan Input Tidak Valid dan Kegagalan Layanan AI

| Situasi | Penanganan |
|---|---|
| File kosong / terlalu besar / format salah | Ditolak **sebelum** memanggil Gemini (hemat kuota), pesan jelas. |
| Banyak file, sebagian gagal | Status `sebagian`; file yang berhasil tetap dikembalikan. |
| Gemini sementara error (5xx) / koneksi putus | Retry otomatis hingga 3 kali dengan jeda bertambah. |
| Kuota gratis/rate limit habis (429) | Pesan jelas `KUOTA_GEMINI_HABIS`; tidak di-retry membabi buta. |
| Gemini lambat | Timeout `GEMINI_TIMEOUT_SECONDS` → `GEMINI_TIMEOUT` (504). |
| Jawaban tidak sesuai skema | `RESPON_TIDAK_VALID`; pengguna diminta unggah ulang file yang lebih jelas. |
| Angka nota tidak konsisten | Nota tetap dikembalikan dengan `perlu_diperiksa=true` + `peringatan`. |
| Layanan OCR mati | Backend menangkap error dan aplikasi tetap bisa dipakai (input manual). |

## 15. Pengujian dan Evaluasi

### a. Pengujian otomatis (`pytest`)

Mencakup validasi file (magic bytes, ukuran, jumlah), kesesuaian format respons, nota ganda dalam satu PDF, file bukan nota, sukses sebagian, kuota habis, error tak terduga tidak membocorkan detail internal, autentikasi API key, pembuatan CSV (termasuk perlindungan formula injection), dan pemeriksaan kewajaran angka. Gemini di-mock sehingga tes tidak bergantung pada jaringan.

```bash
pytest -q
```

Hasil terakhir: [ISI: tempel ringkasan hasil `pytest -q`, mis. "24 passed"].

### b. Pengujian dengan nota sungguhan (diisi tim)

> Bagian ini **harus diisi dari pengujian nyata**. Jangan menuliskan angka yang tidak diukur.

Data uji: [ISI: jumlah nota, jenis (cetak/tulisan tangan/foto miring/PDF), asal nota, dan apakah sudah diizinkan PIC].

| No | Jenis nota | Format | Field diuji | Hasil diharapkan | Hasil aktual | Lulus/Gagal |
|---|---|---|---|---|---|---|
| 1 | [ISI: nota cetak jelas] | JPG | total, tanggal, item | Sesuai nota asli | [ISI] | [ISI] |
| 2 | [ISI: nota tulisan tangan] | JPG | total, item | Sesuai nota asli | [ISI] | [ISI] |
| 3 | [ISI: PDF beberapa halaman] | PDF | jumlah nota terdeteksi | [ISI] | [ISI] | [ISI] |
| 4 | [ISI: foto buram/miring] | JPG | `perlu_diperiksa` muncul | [ISI] | [ISI] | [ISI] |

**Ringkasan akurasi per field** (hitung dengan membandingkan hasil dengan nota asli): [ISI: mis. akurasi total nota = x dari N nota, akurasi tanggal, akurasi nama item].

### c. Uji file di luar konteks (bukan nota)

Uji minimal 10 file yang bukan nota (foto selfie, pemandangan, screenshot, dokumen lain) dan catat apakah layanan menolak dengan `BUKAN_NOTA`.

| Jumlah file uji | Ditolak benar | Lolos keliru | Catatan |
|---|---|---|---|
| [ISI] | [ISI] | [ISI] | [ISI] |

### d. Keterbatasan evaluasi

[ISI: jelaskan keterbatasan pengujian, mis. jumlah nota uji terbatas, belum diuji pada nota operasional nyata dalam jangka panjang, belum diukur penghematan waktu.]

## 16. Deploy ke Railway

> Prasyarat: kode sudah di-push ke GitHub (repositori **private** sesuai ketentuan program) dan `.env` **tidak** ikut ter-commit.

1. Buka [railway.com](https://railway.com) → **New Project** → **Deploy from GitHub repo**, lalu pilih repositori ini (izinkan akses Railway ke repo private).
2. Railway mendeteksi Python dari `requirements.txt` dan memakai `railway.json` / `Procfile` (perintah start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`). Versi Python mengikuti `.python-version`.
3. Buka tab **Variables** lalu isi minimal:
   - `GEMINI_API_KEY` = API key Gemini
   - `APP_API_KEY` = string acak panjang (dipakai juga di backend sebagai `OCR_API_KEY`)
   - `ALLOWED_ORIGINS` = domain backend/frontend tim (hindari `*` di production)
   - (opsional) `GEMINI_MODEL`, `MAX_FILE_MB`, dll.
   
   Jangan mengisi `PORT`; Railway mengaturnya otomatis.
4. Buka **Settings → Networking → Generate Domain** untuk mendapatkan URL publik.
5. Cek `https://<domain-railway>/health` — harus menampilkan `"status": "ok"` dan `"gemini_dikonfigurasi": true`.
6. Cek Swagger di `https://<domain-railway>/docs`.
7. Di backend Express, set `OCR_SERVICE_URL=https://<domain-railway>` dan `OCR_API_KEY` sama dengan `APP_API_KEY`.

**URL layanan ter-deploy:** [ISI: URL Railway]

Catatan: paket gratis/trial Railway memiliki batas kuota dan kebijakannya dapat berubah; cek halaman harga Railway terbaru. Jika layanan sempat "tidur" atau kuota habis, backend tetap harus bisa dipakai tanpa OCR (lihat bagian 12).

## 17. Keamanan dan Privasi Data

- `GEMINI_API_KEY` dan `APP_API_KEY` hanya ada di environment variable server; **tidak ada kredensial di repositori** (`.env` ada di `.gitignore`, hanya `.env.example` yang di-commit).
- Frontend tidak memanggil layanan ini langsung; kunci tetap di sisi server.
- File nota **diproses di memori dan tidak disimpan** di server layanan ini.
- File nota dikirim ke Google Gemini API untuk diproses. Pastikan PIC UMKM mengetahui hal ini dan **hanya unggah data yang diizinkan**. Jangan memakai data pribadi nyata pelaku UMKM/pelanggan tanpa izin, termasuk pada video demo dan repositori.
- Error internal hanya dicatat di log server; pesan ke pengguna tidak membocorkan detail teknis.
- Nama file dibersihkan, tipe file diverifikasi dari isi, dan ukuran dibatasi.
- CSV diamankan dari *formula injection* (sel yang diawali `=`, `+`, `-`, `@` diberi awalan `'`).
- Nilai `perlu_diperiksa` mengingatkan pengguna bahwa hasil OCR bukan keputusan final.

## 18. Batasan yang Perlu Diketahui

- Ini adalah **prototype/MVP untuk demonstrasi dan validasi**, bukan sistem produksi.
- Hasil OCR **dapat keliru**, terutama pada tulisan tangan, foto buram/miring/gelap. Selalu periksa manual sebelum disimpan.
- Pemeriksaan kewajaran hanya mendeteksi ketidakkonsistenan angka; kesalahan baca yang kebetulan konsisten tidak terdeteksi.
- Format yang didukung: JPG, PNG, WEBP, PDF. **HEIC/HEIF (foto iPhone tertentu) belum didukung** — konversi ke JPG terlebih dahulu.
- PDF terproteksi password tidak dapat dibaca.
- Kecepatan dan kuota bergantung pada Gemini API dan paket yang dipakai.
- [ISI: tambahkan batasan lain yang ditemukan saat pengujian.]

## 19. Troubleshooting

| Gejala | Kemungkinan penyebab & solusi |
|---|---|
| `GEMINI_API_KEY_KOSONG` | Variabel belum diisi di `.env` / Railway Variables. |
| `GEMINI_API_KEY_TIDAK_VALID` | Key salah/dicabut; buat baru di Google AI Studio. |
| `MODEL_TIDAK_DITEMUKAN` | Nilai `GEMINI_MODEL` salah atau model sudah tidak tersedia; ganti ke model Gemini yang aktif. |
| `KUOTA_GEMINI_HABIS` (429) | Tunggu beberapa saat, kurangi `MAX_CONCURRENCY`, atau naikkan paket kuota. |
| `401 API_KEY_SALAH` | Header `X-API-Key` tidak dikirim backend atau tidak sama dengan `APP_API_KEY`. |
| `415 FORMAT_TIDAK_DIDUKUNG` | File bukan JPG/PNG/WEBP/PDF asli (mis. HEIC atau ekstensi diganti manual). |
| Hasil CSV berantakan di Excel | Gunakan *Data → From Text/CSV* dan pilih encoding UTF-8. |
| `ModuleNotFoundError: app` | Jalankan perintah dari folder root repositori, bukan dari dalam `app/`. |
| Healthcheck Railway gagal | Pastikan perintah start memakai `$PORT` dan `/health` dapat diakses. |

## 20. Tim Pengembang

ID Tim Capstone: **A26-CS174** · Program: Asah 2026 led by Dicoding supported by GoTo

| Nama | ID Peserta | Learning Path |
|---|---|---|
| Annisa Salsabila Wardah | fs009b6x0215 | AI Full-Stack Developer |
| Khoirun Nisa | fs009b6x0896 | AI Full-Stack Developer |
| Nabila Zahra Alia | ds009b6x1306 | Data Science Specialist |
| Shula Sabiya Saffa | ds009b6x1662 | Data Science Specialist |
| Irbil Al Muzhaffar | ae009b6y0811 | Next-Gen AI Engineer |
| Michael Joan Andrew Silalahi | ae009b6y0981 | Next-Gen AI Engineer |

Advisor: [ISI: nama advisor] · Tanggal mentoring: [ISI]
Kontak: [ISI: email/kanal kontak tim]

## 21. Lisensi

[ISI: pilih lisensi, mis. MIT, atau tulis "Hak cipta kode dimiliki tim A26-CS174 sesuai ketentuan program Asah 2026".] Komponen pihak ketiga tunduk pada lisensinya masing-masing (lihat bagian 6). Data dan aset UMKM tetap menjadi hak UMKM.
