# Kontrak API — Deteksi Transaksi Anomali (Bengkel Mandalika Motor)

Layanan ini dipanggil oleh **server backend (Express)**, bukan oleh browser/frontend.
Hasilnya adalah **penanda untuk diperiksa**, bukan keputusan. Status pembayaran tetap ditentukan payment gateway.

- **Base URL:** `https://<alamat-api-setelah-deploy>` (akan diisi setelah deploy)
- **Dokumentasi interaktif (bisa dicoba langsung):** `<base-url>/docs`
- **Autentikasi:** header `X-API-Key: <kunci>` (kunci diberikan terpisah, jangan ditulis di GitHub)
- **Format:** JSON, `Content-Type: application/json`

## 1. `GET /health`
Cek layanan hidup dan model sudah dimuat. Tidak butuh API key.

```json
{ "status": "ok", "model_dimuat": true, "nama_model": "Isolation Forest",
  "versi_scikit_learn_server": "1.x.x", "error_muat_model": null, "penjelas_ai_siap": true }
```
`status` bernilai `"model_belum_siap"` jika model gagal dimuat.
`penjelas_ai_siap` bernilai `false` jika key Gemini belum diatur di server (endpoint `/explain-anomaly` tetap menjawab, tetapi dengan penjelasan sederhana).

## 2. `POST /predict-anomaly`
Mengirim **satu nota**, menerima hasil deteksi.

### Request
| Field | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `no_nota` | string | tidak | dikembalikan apa adanya |
| `jam` | string | ya | `HH:MM` atau `HH:MM:SS` |
| `metode_bayar` | string | ya | `QRIS`, `Transfer`, atau `Tunai` |
| `total` | angka | ya | total nota (>= 0) |
| `expected_amount` | angka | ya | tagihan seharusnya (> 0) |
| `received_amount` | angka | ya | uang yang diterima kasir (>= 0) |
| `items` | array | ya | minimal 1 item |

Tiap item di `items`:
| Field | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `kode_part` | string | ya | mis. `SP-081` / `JS-002` |
| `jumlah` | integer | ya | > 0 |
| `harga_satuan` | angka | ya | harga yang tertulis di nota (> 0) |
| `harga_jual` | angka | ya | harga jual standar di katalog (> 0) |
| `harga_beli` | angka / null | tidak | harga modal; boleh `null` untuk jasa |
| `is_jasa` | boolean | tidak | default `false` |

Contoh:
```json
{
  "no_nota": "MM-20250101-001",
  "jam": "08:14:00",
  "metode_bayar": "QRIS",
  "total": 3200000,
  "expected_amount": 3200000,
  "received_amount": 320000,
  "items": [
    { "kode_part": "SP-081", "jumlah": 10, "harga_satuan": 320000,
      "harga_jual": 320000, "harga_beli": 241000, "is_jasa": false }
  ]
}
```

### Response `200`
```json
{
  "no_nota": "MM-20250101-001",
  "is_anomaly": true,
  "skor": 0.6064,
  "threshold": 0.458,
  "flag_rugi": false,
  "faktor_pemicu": [
    "Uang diterima (Rp320.000) lebih kecil dari tagihan (Rp3.200.000), sekitar 0.1 kali",
    "Ada item dengan jumlah tidak biasa (10 unit dalam satu nota)"
  ],
  "model": "Isolation Forest"
}
```
- `is_anomaly`: `true` = nota perlu diperiksa (tampilkan sebagai penanda di dasbor).
- `skor`: makin tinggi makin mencurigakan. Anomali jika `skor >= threshold`.
- `flag_rugi`: `true` jika ada sparepart dijual di bawah harga modal (aturan bisnis, terpisah dari model).
- `faktor_pemicu`: kalimat singkat yang bisa langsung ditampilkan. Bisa kosong (`[]`).

### Format error
Semua error memakai bentuk yang sama:
```json
{ "error": { "kode": "DATA_TIDAK_VALID", "pesan": "…", "detail": [ { "field": "jam", "pesan": "…" } ] } }
```
| HTTP | `kode` | Artinya | Saran untuk backend |
|---|---|---|---|
| 401 | `API_KEY_SALAH` | header `X-API-Key` kosong/salah | periksa konfigurasi |
| 422 | `DATA_TIDAK_VALID` | ada field kosong/salah format (lihat `detail`) | perbaiki data yang dikirim |
| 503 | `MODEL_BELUM_SIAP` | model belum dimuat | coba lagi nanti |
| 500 | `KESALAHAN_SERVER` | kesalahan tak terduga | coba lagi nanti |

## 3. `POST /explain-anomaly`
Sama seperti `/predict-anomaly` (**request-nya persis sama**), tetapi respons ditambah `penjelasan`: kalimat berbahasa sehari-hari untuk owner, ditulis oleh Gemini. Cocok ditampilkan saat owner membuka detail nota yang ditandai.

### Response `200`
```json
{
  "no_nota": "MM-20250101-001",
  "is_anomaly": true,
  "skor": 0.6064,
  "threshold": 0.458,
  "flag_rugi": false,
  "faktor_pemicu": [
    "Uang diterima (Rp320.000) lebih kecil dari tagihan (Rp3.200.000), sekitar 0.1 kali",
    "Ada item dengan jumlah tidak biasa (10 unit dalam satu nota)"
  ],
  "model": "Isolation Forest",
  "penjelasan": "Ringkasan: Uang yang diterima (Rp320.000) jauh lebih kecil dari tagihan (Rp3.200.000) ...\nYang perlu dicek: Cocokkan nominal dengan struk pembayaran ...",
  "sumber_penjelasan": "gemini",
  "kode_fallback": null,
  "pesan_fallback": null
}
```
| Field baru | Keterangan |
|---|---|
| `penjelasan` | Teks untuk ditampilkan ke owner. Format: baris `Ringkasan: ...` lalu baris `Yang perlu dicek: ...` (dipisah `\n`). |
| `sumber_penjelasan` | `"gemini"` = ditulis Gemini. `"sederhana"` = cadangan dari `faktor_pemicu` karena Gemini gagal. `"tidak_perlu"` = nota normal, Gemini tidak dipanggil. |
| `kode_fallback` | Hanya terisi jika `sumber_penjelasan = "sederhana"`. Untuk log backend (mis. `TIMEOUT`, `KUOTA_HABIS`). |
| `pesan_fallback` | Pesan ramah yang boleh ditampilkan jika `sumber_penjelasan = "sederhana"`. |

### Jika Gemini lambat atau kuota habis
Endpoint **tetap membalas `200`**. `penjelasan` berisi versi sederhana yang dirangkai dari `faktor_pemicu`, dan `pesan_fallback` menjelaskan situasinya. Backend tidak perlu menangani error khusus untuk kasus ini.

Contoh respons cadangan (bagian yang berbeda saja):
```json
{
  "penjelasan": "Nota ini perlu diperiksa. Uang diterima (Rp320.000) lebih kecil dari tagihan (Rp3.200.000), sekitar 0.1 kali. Ada item dengan jumlah tidak biasa (10 unit dalam satu nota).",
  "sumber_penjelasan": "sederhana",
  "kode_fallback": "KUOTA_HABIS",
  "pesan_fallback": "Kuota penjelas AI sedang habis, jadi ditampilkan penjelasan sederhana."
}
```
Nilai `kode_fallback`: `TIMEOUT`, `KUOTA_HABIS`, `GAGAL_TERHUBUNG`, `KEY_DITOLAK`, `ERROR_GEMINI`, `RESPONS_KOSONG`, `JAWABAN_TERPOTONG`, `FORMAT_TIDAK_SESUAI`, `TIDAK_ADA_KEY`, `KESALAHAN_TAK_TERDUGA`.

### Format error
Sama dengan `/predict-anomaly` (401, 422, 503, 500). Kegagalan Gemini **bukan** error.

### Catatan waktu respons
Endpoint ini lebih lambat daripada `/predict-anomaly` karena menunggu Gemini (batas tunggu di server 8 detik). **Saran timeout backend: 20 detik** (lebih lama lagi untuk panggilan pertama saat server baru bangun). Untuk deteksi saat transaksi, tetap pakai `/predict-anomaly`; pakai `/explain-anomaly` hanya saat owner membuka detail nota.

## Catatan penting untuk backend
1. **Aplikasi harus tetap jalan jika API ini tidak aktif.** Pasang *timeout* (saran: 15 detik untuk panggilan pertama) dan jika gagal, simpan transaksi seperti biasa tanpa penanda anomali.
2. Di paket gratis Render/Railway, layanan bisa "tidur" saat lama tidak dipakai, sehingga **panggilan pertama bisa lambat** (sekitar 30–60 detik). Panggil `GET /health` sesekali untuk membangunkan.
3. Kirim `harga_jual` dan `harga_beli` dari **database katalog** tiap item.

## Contoh pemanggilan dari Node.js (Express)
```js
// Node 18+ (fetch bawaan). URL dan kunci disimpan di environment variable.
async function cekAnomali(nota) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);   // timeout 15 detik
  try {
    const res = await fetch(`${process.env.AI_API_URL}/predict-anomaly`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": process.env.AI_API_KEY },
      body: JSON.stringify(nota),
      signal: controller.signal,
    });
    const data = await res.json();
    if (!res.ok) { console.warn("AI error:", data.error); return null; }   // aplikasi tetap jalan
    return data;
  } catch (e) {
    console.warn("API AI tidak dapat dihubungi:", e.message);
    return null;                                                           // aplikasi tetap jalan
  } finally {
    clearTimeout(timer);
  }
}
```
