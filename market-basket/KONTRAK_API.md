# Kontrak API — Market Basket Analysis (Bengkel Mandalika Motor)

**Base URL:** `https://<diisi-setelah-deploy>.onrender.com`
**Autentikasi:** header `X-API-Key: <API_KEY>` pada semua endpoint **kecuali** `/health`. (Nilai `API_KEY` diatur di environment Render dan dikirim terpisah ke tim back end, tidak pernah di GitHub.)
**Format:** JSON, UTF-8. Dokumentasi interaktif: `GET /docs`.

| Endpoint | Metode | Dipakai di | Fungsi |
|---|---|---|---|
| `/health` | GET | monitoring | Cek server hidup |
| `/model-info` | GET | admin | Info model (algoritma, konfigurasi, skor test) |
| `/recommend` | POST | **halaman kasir** | Rekomendasi barang/jasa tambahan dari isi keranjang |
| `/rules` | GET | **halaman owner** | Daftar pola belanja (aturan asosiasi) |
| `/explain-rules` | POST | **halaman owner** | Penjelasan bahasa awam + saran tindakan (Gemini, fallback template) |

## POST `/recommend`
Request:
```json
{ "items": ["SP-226"], "top_k": 3 }
```
- `items`: kode barang/jasa di keranjang (wajib, 1–30). Huruf besar/kecil dan spasi diabaikan, duplikat dibuang.
- `top_k`: 1–10, default 3.

Response `200`:
```json
{
  "items": ["SP-226"],
  "item_tidak_dikenal": [],
  "rekomendasi": [
    {
      "kode": "JS-005", "nama": "Jasa Servis CVT Lengkap", "kategori": "Jasa Servis", "is_jasa": true,
      "skor": 18.2778, "confidence": 1.0, "lift": 18.277778,
      "alasan": "Pelanggan yang membeli Rantai Roda 428H sering juga membeli Jasa Servis CVT Lengkap"
    }
  ]
}
```
- `rekomendasi` bisa **kosong** (tidak ada aturan yang cocok); itu bukan error, UI cukup tidak menampilkan saran.
- Kode yang tidak dikenal dilaporkan di `item_tidak_dikenal`. Jika **semua** kode tidak dikenal → `422`.

## GET `/rules`
Query (semua opsional): `min_support_nota` (default 8), `min_confidence` (0.3), `min_lift` (2.0), `limit` (20, maks 100).

Response `200`:
```json
{
  "jumlah": 1,
  "aturan": [
    {
      "jika_beli": ["SP-226"], "jika_beli_nama": "Rantai Roda 428H",
      "maka_juga_beli": ["JS-005"], "maka_juga_beli_nama": "Jasa Servis CVT Lengkap",
      "support_nota": 16, "confidence": 1.0, "lift": 18.277778
    }
  ]
}
```
Urutan: lift tertinggi dulu.

## POST `/explain-rules`
Request (body boleh kosong; semua field opsional):
```json
{ "top_n": 5, "min_confidence": 0.3, "min_lift": 2.0, "min_support_nota": 8 }
```
Response `200`:
```json
{
  "sumber": "gemini",
  "ringkasan": "Teks 2–3 kalimat untuk owner",
  "saran_tindakan": ["saran 1", "saran 2", "saran 3"],
  "aturan_dipakai": [ { "...": "objek aturan seperti di /rules" } ]
}
```
- `sumber`: `"gemini"` atau `"fallback"`. Fallback (penjelasan template) dipakai otomatis bila Gemini lambat, error, atau kuota habis; **struktur respons tetap sama**, jadi UI tidak perlu penanganan khusus.
- Hasil Gemini disimpan sementara (cache) agar hemat kuota.
- Gemini hanya menjelaskan hasil model Apriori, bukan menggantikannya.

## Kode error
| Kode | Arti |
|---|---|
| 401 | `X-API-Key` salah/tidak ada |
| 422 | Input tidak valid (items kosong, `top_k` di luar 1–10, semua kode tidak dikenal) |

Contoh `422` untuk kode tak dikenal: `{"detail": "Tidak ada kode barang yang dikenal: ['XX-1']"}`

## Kode barang
Kode mengikuti tabel `parts` dari tim DS: `SP-xxx` untuk sparepart, `JS-xxx` untuk jasa. Daftar lengkap ada di `artifacts/item_catalog.json`.
