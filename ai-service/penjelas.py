"""
Penjelas anomali berbasis Gemini — Bengkel Mandalika Motor

Tugas modul ini: mengubah hasil deteksi (angka + faktor_pemicu) menjadi penjelasan singkat
dalam bahasa yang mudah dipahami owner bengkel.

Prinsip utama: fungsi `buat_penjelasan()` TIDAK PERNAH melempar error. Kalau Gemini lambat,
kuota habis, key salah, atau jawabannya tidak sesuai format, fungsi ini mengembalikan
penjelasan sederhana dari `faktor_pemicu` yang sudah ada, lengkap dengan pesan yang jelas.
"""
import logging
import os
from dataclasses import dataclass
from typing import Optional

import httpx

try:  # membaca file .env saat dijalankan di laptop (di Render, pakai Environment Variables)
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv tidak wajib
    pass

log = logging.getLogger("uvicorn.error")  # tampil di terminal uvicorn

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _model() -> str:
    return os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")


def _timeout() -> float:
    try:
        return float(os.environ.get("GEMINI_TIMEOUT", "8"))
    except ValueError:
        return 8.0


def gemini_siap() -> bool:
    """True jika GEMINI_API_KEY sudah diisi (dipakai /health, tidak membocorkan isi key)."""
    return bool(os.environ.get("GEMINI_API_KEY"))


# --------------------------------------------------------------------------------------
# Prompt: aturan + panduan per jenis temuan + contoh jawaban (supaya format konsisten)
# --------------------------------------------------------------------------------------
SYSTEM_PROMPT = """\
Kamu adalah asisten untuk pemilik bengkel motor (bukan orang teknis). Tugasmu: menjelaskan \
kenapa sebuah nota ditandai untuk diperiksa, berdasarkan data nota yang diberikan.

ATURAN
- Tulis dalam Bahasa Indonesia sehari-hari yang sopan dan singkat.
- Jangan menyebut istilah teknis: skor, threshold, model, algoritma, anomali, Isolation Forest.
- Hanya gunakan angka dan fakta yang ada di data. Jangan mengarang penyebab atau angka.
- Jangan menuduh kasir. Pakai kata "kemungkinan" dan jelaskan bahwa ini hanya penanda untuk dicek, \
bukan keputusan.
- Jika ada beberapa temuan, sebut yang paling penting dulu.
- Maksimal 70 kata. Gunakan format PERSIS seperti ini, tanpa tanda bintang atau markdown:
Ringkasan: <1-2 kalimat tentang apa yang janggal>
Yang perlu dicek: <1-2 kalimat langkah pemeriksaan yang konkret>

PANDUAN PER JENIS TEMUAN
1. Uang diterima beda dari tagihan: sebut kedua nominalnya. Kemungkinan salah ketik nominal \
(kelebihan/kekurangan angka nol). Cek: bandingkan dengan struk pembayaran atau mutasi.
2. Jumlah barang tidak biasa: sebut kode barang dan jumlahnya. Kemungkinan salah ketik jumlah, \
atau memang pembelian borongan. Cek: konfirmasi jumlah ke pelanggan atau stok yang keluar.
3. Harga di nota jauh dari harga katalog: sebut harga nota dan harga katalog. Kemungkinan salah \
ketik harga atau ada diskon yang tidak dicatat. Cek: lihat apakah ada persetujuan diskon.
4. Dijual di bawah harga modal: sebut harga jual dan harga modal. Bengkel kemungkinan rugi pada \
barang itu. Cek: pastikan harga tidak salah ketik dan memang disetujui owner.

CONTOH 1
Data:
Nomor nota: MM-0001
Uang diterima: Rp320.000
Tagihan seharusnya: Rp3.200.000
Item: SP-081 | 10 unit | harga nota Rp320.000 | harga katalog Rp320.000 | harga modal Rp241.000
Temuan sistem:
- Uang diterima (Rp320.000) lebih kecil dari tagihan (Rp3.200.000), sekitar 0.1 kali
- Ada item dengan jumlah tidak biasa (10 unit dalam satu nota)
Jawaban:
Ringkasan: Uang yang diterima (Rp320.000) jauh lebih kecil dari tagihan (Rp3.200.000), dan ada \
barang SP-081 sebanyak 10 unit dalam satu nota. Kemungkinan ada salah ketik nominal atau jumlah.
Yang perlu dicek: Cocokkan nominal dengan struk pembayaran, lalu pastikan jumlah SP-081 benar-benar \
10 unit.

CONTOH 2
Data:
Nomor nota: MM-0002
Uang diterima: Rp85.000
Tagihan seharusnya: Rp85.000
Item: SP-120 | 1 unit | harga nota Rp40.000 | harga katalog Rp85.000 | harga modal Rp60.000
Temuan sistem:
- Harga satuan di nota menyimpang jauh dari harga katalog
- Ada sparepart dijual di bawah harga modal
Jawaban:
Ringkasan: Barang SP-120 dijual Rp40.000, padahal harga katalognya Rp85.000 dan harga modalnya \
Rp60.000, jadi kemungkinan bengkel rugi pada barang ini.
Yang perlu dicek: Pastikan harganya tidak salah ketik, atau tanyakan apakah ada diskon yang \
disetujui owner.
"""

TEMUAN_KOSONG = "- (tidak ada temuan spesifik; pola transaksi secara keseluruhan berbeda dari biasanya)"


def rupiah(x: float) -> str:
    return "Rp" + f"{x:,.0f}".replace(",", ".")


def _bersihkan(teks: str, panjang: int = 40) -> str:
    """Batasi teks bebas dari luar (mis. kode_part) agar tidak menyelipkan instruksi ke prompt."""
    return "".join(c for c in str(teks) if c.isalnum() or c in "-_ ./")[:panjang]


def susun_data_prompt(nota, hasil) -> str:
    """Ubah nota + hasil prediksi menjadi teks fakta untuk Gemini (bagian 'Data:')."""
    baris = [
        "Data:",
        f"Nomor nota: {_bersihkan(nota.no_nota or '-')}",
        f"Metode bayar: {nota.metode_bayar}",
        f"Total nota: {rupiah(nota.total)}",
        f"Uang diterima: {rupiah(nota.received_amount)}",
        f"Tagihan seharusnya: {rupiah(nota.expected_amount)}",
    ]
    for it in nota.items[:10]:  # batasi 10 item agar prompt tidak membengkak
        modal = "-" if it.is_jasa or it.harga_beli is None else rupiah(it.harga_beli)
        jenis = "jasa" if it.is_jasa else "unit"
        baris.append(
            f"Item: {_bersihkan(it.kode_part)} | {it.jumlah} {jenis} | harga nota "
            f"{rupiah(it.harga_satuan)} | harga katalog {rupiah(it.harga_jual)} | harga modal {modal}"
        )
    if len(nota.items) > 10:
        baris.append(f"(masih ada {len(nota.items) - 10} item lain)")
    baris.append("Temuan sistem:")
    if hasil.faktor_pemicu:
        baris.extend(f"- {f}" for f in hasil.faktor_pemicu)
    else:
        baris.append(TEMUAN_KOSONG)
    baris.append("Jawaban:")
    return "\n".join(baris)


# --------------------------------------------------------------------------------------
# Panggilan ke Gemini
# --------------------------------------------------------------------------------------
class GeminiGagal(Exception):
    def __init__(self, kode: str):
        super().__init__(kode)
        self.kode = kode


def panggil_gemini(data_prompt: str) -> str:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise GeminiGagal("TIDAK_ADA_KEY")

    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": data_prompt}]}],
        "generationConfig": {"maxOutputTokens": 1024},
    }
    try:
        r = httpx.post(
            GEMINI_URL.format(model=_model()),
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            json=body,
            timeout=_timeout(),
        )
    except httpx.TimeoutException:
        raise GeminiGagal("TIMEOUT")
    except httpx.HTTPError:
        raise GeminiGagal("GAGAL_TERHUBUNG")

    if r.status_code >= 400:  # catat penyebab sebenarnya di terminal server (isi pesan dari Google, tanpa key)
        log.warning("Gemini HTTP %s (model %s): %s", r.status_code, _model(), str(getattr(r, "text", ""))[:300])
    if r.status_code == 429:
        raise GeminiGagal("KUOTA_HABIS")
    if r.status_code in (400, 401, 403):
        raise GeminiGagal("KEY_DITOLAK")  # key salah/tidak aktif, atau nama model salah
    if r.status_code >= 400:
        raise GeminiGagal("ERROR_GEMINI")

    try:
        kandidat = r.json()["candidates"][0]
        teks = "".join(p.get("text", "") for p in kandidat["content"]["parts"]).strip()
    except (KeyError, IndexError, TypeError, ValueError):
        raise GeminiGagal("RESPONS_KOSONG")  # mis. diblokir filter keamanan
    if not teks:
        raise GeminiGagal("RESPONS_KOSONG")
    if kandidat.get("finishReason") == "MAX_TOKENS":
        raise GeminiGagal("JAWABAN_TERPOTONG")
    if "Ringkasan:" not in teks:
        raise GeminiGagal("FORMAT_TIDAK_SESUAI")
    return teks[teks.index("Ringkasan:"):]  # buang kalimat pembuka jika ada


# --------------------------------------------------------------------------------------
# Fallback & fungsi utama
# --------------------------------------------------------------------------------------
PESAN_FALLBACK = {
    "TIMEOUT": "Penjelas AI terlalu lama merespons, jadi ditampilkan penjelasan sederhana.",
    "KUOTA_HABIS": "Kuota penjelas AI sedang habis, jadi ditampilkan penjelasan sederhana.",
}
PESAN_FALLBACK_UMUM = "Penjelas AI sedang tidak tersedia, jadi ditampilkan penjelasan sederhana."


def penjelasan_sederhana(faktor_pemicu: list) -> str:
    if faktor_pemicu:
        return "Nota ini perlu diperiksa. " + ". ".join(faktor_pemicu) + "."
    return "Nota ini perlu diperiksa karena pola transaksinya berbeda dari biasanya."


@dataclass
class HasilPenjelasan:
    teks: str
    sumber: str  # "gemini" | "sederhana" | "tidak_perlu"
    kode_fallback: Optional[str] = None
    pesan_fallback: Optional[str] = None


def buat_penjelasan(nota, hasil) -> HasilPenjelasan:
    """Selalu mengembalikan penjelasan; tidak pernah melempar error."""
    # Nota normal: tidak perlu memanggil Gemini (hemat kuota dan lebih cepat).
    if not hasil.is_anomaly and not hasil.flag_rugi:
        return HasilPenjelasan("Nota ini tampak wajar, tidak ada yang perlu diperiksa.", "tidak_perlu")

    try:
        teks = panggil_gemini(susun_data_prompt(nota, hasil))
        return HasilPenjelasan(teks, "gemini")
    except GeminiGagal as e:
        kode = e.kode
    except Exception:  # apa pun yang tak terduga: API tetap harus membalas
        kode = "KESALAHAN_TAK_TERDUGA"

    return HasilPenjelasan(
        penjelasan_sederhana(hasil.faktor_pemicu),
        "sederhana",
        kode_fallback=kode,
        pesan_fallback=PESAN_FALLBACK.get(kode, PESAN_FALLBACK_UMUM),
    )