# Market Basket Analysis — Bengkel Mandalika Motor

Modul AI *Market Basket Analysis* (Apriori) untuk capstone Asah. Modul ini menemukan barang/jasa yang sering dibeli bersamaan, lalu dipakai untuk **rekomendasi cross-sell di kasir** dan **insight pola belanja untuk owner**, dilayani lewat REST API (FastAPI).

## 1. Permasalahan

**Pengguna sasaran:** kasir (rekomendasi saat transaksi) dan owner (insight pola belanja dan ide promo) Bengkel Mandalika Motor.

**Penanganan sebelum ada solusi:** transaksi dicatat di nota manual. Pengetahuan tentang barang yang sering dibeli bersamaan hanya berasal dari ingatan owner/kasir, tanpa data. Akibatnya peluang cross-selling, bundling promo, dan perencanaan stok tidak berbasis data.

**Solusi:** model aturan asosiasi (Apriori) yang dilatih dari nota historis, menghasilkan aturan *"jika membeli A, maka kemungkinan juga membeli B"* beserta support, confidence, dan lift.

## 2. Data dan sumber

| Sumber | Dipakai untuk | Keterangan |
|---|---|---|
| `transaction_items_clean` (tim DS, internal proyek) | data keranjang utama | 4.386 baris item |
| `transactions_clean` (tim DS) | tanggal & label anomali | 2.399 nota |
| `parts_clean` (tim DS) | nama & kategori barang | 312 barang/jasa |
| `cek_total_clean` (tim DS) | validasi total nota | seluruh nota berstatus OK |
| `stock_movements_clean` (tim DS) | tidak dipakai | tidak memuat informasi pembelian bersama |
| Gemini API (Google) | fitur generatif `/explain-rules` | hanya menjelaskan hasil model, bukan pengganti model |

**Library:** pandas, numpy, matplotlib, [mlxtend](https://rasbt.github.io/mlxtend/) (Apriori & FP-Growth, BSD-3), FastAPI, uvicorn, httpx, python-dotenv, pytest.
**Tidak dipakai:** model pretrained, AutoML, repositori orang lain sebagai basis, maupun API LLM sebagai pengganti model utama.

## 3. Preprocessing

1. Cek integritas kunci antar-tabel (nota dan kode barang): tidak ada yang yatim.
2. Validasi total nota memakai `cek_total` (semua OK).
3. Hapus 5 baris duplikat (nota + barang yang sama).
4. **Buang 840 nota anomali** (harga/jumlah menyimpang ekstrem, diduga salah catat). Tersisa **1.559 nota** dengan **63 jenis barang/jasa**. Pada sistem final, label anomali berasal dari model Isolation Forest + LOF.
5. Ubah tanggal ke `datetime`, bentuk keranjang (satu nota = satu himpunan barang), lalu one-hot encoding.
6. Split berdasarkan waktu: train Jan–Agu, validasi Sep–Okt, test Nov–Des 2025.

## 4. Model dan perbandingan

Evaluasi *leave-one-out*: pada tiap nota berisi ≥ 2 jenis barang, satu barang disembunyikan lalu model menebaknya dari sisa isi keranjang (3 rekomendasi teratas). Metrik: **HitRate@3**, **Coverage**, jumlah aturan, rata-rata lift, waktu proses. Konfigurasi (12 kombinasi `min_support` × `min_confidence` untuk tiap algoritma) dipilih di data validasi, lalu diuji **sekali** pada data test.

Hasil pada **data test (Nov–Des 2025)**, konfigurasi terpilih `min_support=0.01`, `min_confidence=0.1`:

| Model | Config | n_aturan | avg_lift | HitRate@3 | Coverage | waktu_ms |
|---|---|---|---|---|---|---|
| Apriori | sup=0.01, conf=0.1 | 22 | 8.6322 | 0.8924 | 0.9283 | ±5 |
| FP-Growth | sup=0.01, conf=0.1 | 22 | 8.6322 | 0.8924 | 0.9283 | ±5 |
| Baseline Popularitas | top-3 terlaris | 0 | - | 0.3969 | 1.0 | - |

**Alasan pemilihan Apriori:**
- Apriori dan FP-Growth menghasilkan aturan yang **identik** di semua konfigurasi (diverifikasi di notebook); selisih waktu hanya milidetik. Apriori dipilih karena sesuai arahan mentor, mudah dijelaskan ke pengguna non-teknis, dan datanya kecil. Jika data membesar, FP-Growth dapat menggantikannya tanpa mengubah hasil.
- Apriori mengalahkan baseline popularitas (HitRate@3 0,89 vs 0,40), sehingga aturan yang dipelajari menangkap pola belanja, bukan sekadar barang laris.
- `min_confidence` rendah (0.1) dipakai untuk rekomendasi kasir; untuk owner dipakai filter lebih ketat (≥ 8 nota, confidence ≥ 0.3, lift ≥ 2) yang menghasilkan 18 aturan.

**Keterbatasan:** isi keranjang sangat berulang (hanya 134 pola unik dari 1.559 nota; rata-rata ±2 jenis barang per nota), sehingga HitRate test kemungkinan optimistis. Beberapa aturan dengan sedikit nota pendukung tampak janggal secara bisnis dan perlu divalidasi owner sebelum dipakai untuk promo.

Detail lengkap: `notebooks/market_basket_analysis.ipynb`.

## 5. REST API

| Endpoint | Fungsi |
|---|---|
| `GET /health` | cek server |
| `GET /model-info` | info model |
| `POST /recommend` | rekomendasi cross-sell untuk kasir |
| `GET /rules` | aturan asosiasi untuk owner |
| `POST /explain-rules` | penjelasan & saran tindakan untuk owner (Gemini, fallback template) |

Kontrak lengkap dengan contoh request/response: [`KONTRAK_API.md`](KONTRAK_API.md). Swagger UI: `/docs`.

### Fitur generatif (Gemini)
`/explain-rules` mengirim aturan teratas ke Gemini untuk dijadikan ringkasan bahasa awam dan saran tindakan (bundling, promo, stok). Jika Gemini lambat/error/kuota habis, API otomatis memakai penjelasan template (`"sumber": "fallback"`) dengan struktur respons yang sama.

### Menjalankan lokal
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                    # lalu isi GEMINI_API_KEY (opsional untuk uji lokal)
uvicorn app.main:app --reload                           # buka http://127.0.0.1:8000/docs
pytest -q                                               # 15 tes
```

### Konfigurasi environment
| Variabel | Fungsi |
|---|---|
| `GEMINI_API_KEY` | kunci Gemini (tanpa ini `/explain-rules` memakai fallback) |
| `GEMINI_MODEL` | default `gemini-3.5-flash-lite` |
| `GEMINI_TIMEOUT` | batas waktu panggilan Gemini (detik), default 10 |
| `API_KEY` | jika diisi, semua endpoint kecuali `/health` wajib header `X-API-Key` |

### Deploy (Render)
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Isi environment variable di atas lewat dashboard Render (bukan di repo).

## 6. Melatih ulang model

```bash
pip install -r requirements-notebook.txt
mkdir data    # taruh 5 file dari tim DS (folder ini di-.gitignore)
jupyter notebook notebooks/market_basket_analysis.ipynb   # Run All
```
Notebook menulis ulang `artifacts/` (aturan, konfigurasi, katalog). Restart API setelahnya.

## 7. Struktur repo
```
app/            kode API (main, engine, explain, schemas)
artifacts/      model Apriori: rules.json, model_config.json, item_catalog.json, rules_untuk_owner.csv
notebooks/      market_basket_analysis.ipynb
tests/          tes API
KONTRAK_API.md  kontrak untuk tim back end
```
