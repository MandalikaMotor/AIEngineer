# API Deteksi Anomali — Cara Pakai

## Isi folder
| File | Fungsi |
|---|---|
| `main.py` | Kode API (FastAPI): endpoint `/health`, `/predict-anomaly`, `/explain-anomaly` |
| `penjelas.py` | Penjelas berbahasa sehari-hari memakai Gemini (dengan penjelasan cadangan jika Gemini gagal) |
| `requirements.txt` | Daftar library (scikit-learn dikunci ke versi saat model dilatih) |
| `model_anomali_mandalika.joblib` | Model hasil Colab |
| `tests/` | Tes otomatis (Gemini ditiru, tidak butuh internet atau key) |
| `KONTRAK_API.md` | Dokumen untuk tim backend |
| `.env` | **Rahasia, hanya di laptop, tidak boleh masuk GitHub.** Contoh isi: lihat `.env.example` |

## Menjalankan di komputer sendiri (Windows, VS Code)
Gunakan **Python 3.12** (scikit-learn 1.6.1 belum mendukung Python yang lebih baru).
```
py -3.12 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn main:app --reload
```
- Cek `http://127.0.0.1:8000/health`: harus `"model_dimuat": true` dan `"penjelas_ai_siap": true`.
- Coba di `http://127.0.0.1:8000/docs`.
- Tes otomatis: `python -m pytest -q`

## Variabel environment
| Nama | Wajib | Fungsi |
|---|---|---|
| `API_KEY` | disarankan di server | Jika diisi, backend wajib mengirim header `X-API-Key` |
| `GEMINI_API_KEY` | untuk `/explain-anomaly` | Key dari aistudio.google.com. Tanpa ini, penjelasan jatuh ke versi sederhana |
| `GEMINI_MODEL` | tidak | Default `gemini-3.5-flash-lite` |
| `GEMINI_TIMEOUT` | tidak | Batas tunggu Gemini dalam detik (default 8) |
| `MODEL_PATH` | tidak | Lokasi file model jika bukan default |
| `PYTHON_VERSION` | di Render | Isi `3.12.8` |

Di laptop, variabel ini ditulis di file `.env`. Di Render, ditulis di menu **Environment**.

## Deploy ke Render (gratis)
1. Unggah folder ini ke GitHub (repo **private**). Pastikan `.env` dan `venv/` **tidak ikut**.
2. Render → **New → Web Service** → pilih repo. Jika API berada di subfolder repo, isi **Root Directory** dengan nama subfolder itu.
3. **Runtime:** Python. **Build Command:** `pip install -r requirements.txt`. **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`. **Instance Type:** Free.
4. Di **Environment** tambahkan `PYTHON_VERSION`, `API_KEY`, dan `GEMINI_API_KEY`.
5. Setelah status **Live**, buka `<url>/health` dan pastikan `model_dimuat` dan `penjelas_ai_siap` bernilai `true`.

Catatan paket gratis: layanan "tidur" setelah sekitar 15 menit tidak dipakai. Panggilan pertama sesudahnya bisa butuh 30–60 detik.

## Jika `/explain-anomaly` menjawab `"sumber_penjelasan": "sederhana"`
Lihat `kode_fallback` di responsnya:
| Kode | Artinya dan solusi |
|---|---|
| `TIDAK_ADA_KEY` | `GEMINI_API_KEY` belum terbaca. Di laptop: file harus bernama persis `.env`, satu folder dengan `main.py`, isinya `GEMINI_API_KEY=kunci_anda` (tanpa tanda kutip). Di Render: cek menu Environment |
| `KEY_DITOLAK` | Key salah/nonaktif atau nama model salah. Lihat pesan dari Google di terminal (baris `Gemini HTTP ...`) |
| `KUOTA_HABIS` | Kuota gratis harian/menit habis. Tunggu, penjelasan sederhana tetap tampil |
| `TIMEOUT`, `GAGAL_TERHUBUNG` | Gemini lambat atau tidak terjangkau. Coba lagi |
| `JAWABAN_TERPOTONG` | Jawaban terpotong. Naikkan `maxOutputTokens` di `penjelas.py` (mis. dari 1024 ke 2048) |
