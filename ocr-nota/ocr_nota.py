import csv
import io
import os
import sys
import time
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel
from pypdf import PdfReader, PdfWriter

FOLDER_NOTA = Path("nota")
FOLDER_CACHE = Path("hasil_json")
FILE_CSV = Path("hasil_nota.csv")
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


class Item(BaseModel):
    banyaknya: Optional[int] = None
    nama_barang: str
    harga_satuan: Optional[int] = None
    jumlah: Optional[int] = None
    ragu: bool = False


class Nota(BaseModel):
    nomor_nota: Optional[str] = None
    tanggal: Optional[str] = None
    kepada: Optional[str] = None
    items: List[Item]
    total: Optional[int] = None
    total_ragu: bool = False


PROMPT = """Baca nota bengkel motor tulisan tangan ini.
Aturan:
- Salin hanya yang benar-benar tertulis. Kolom kosong = null. Jangan menghitung atau mengisi sendiri.
- Angka rupiah jadi bilangan bulat: "50.000" -> 50000.
- Di kolom Banyaknya, "11" berarti sebelas (bukan dua garis hitungan).
- nomor_nota: tulis semua digit termasuk nol di depan, contoh "003058".
- tanggal: tulis persis seperti di nota, contoh "28/07/26".
- Nama barang yang umum di bengkel: Oli MPX, Oli Gardan, Oli Yamalube Matic, Disc Pad,
  Filter Udara, Ban Dalam, Servis CVT, Servis Injeksi, Kontrol Aki.
  Pakai daftar ini hanya sebagai bantuan; kalau tulisannya berbeda, ikuti tulisannya.
- ragu = true kalau ada bagian baris itu yang sulit dibaca. total_ragu sama untuk total.
- Abaikan watermark CamScanner dan coretan tanda tangan."""


def halaman(path: Path):
    """Hasilkan (nomor_halaman, bytes, mime) untuk gambar atau setiap halaman PDF."""
    if path.suffix.lower() == ".pdf":
        for i, page in enumerate(PdfReader(path).pages, start=1):
            writer = PdfWriter()
            writer.add_page(page)
            buf = io.BytesIO()
            writer.write(buf)
            yield i, buf.getvalue(), "application/pdf"
    else:
        yield 1, path.read_bytes(), MIME[path.suffix.lower()]


def baca_nota(client, model, data, mime) -> Nota:
    for percobaan in range(5):
        try:
            resp = client.models.generate_content(
                model=model,
                contents=[types.Part.from_bytes(data=data, mime_type=mime), PROMPT],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json", response_schema=Nota
                ),
            )
            return Nota.model_validate_json(resp.text)
        except errors.APIError as e:
            if e.code not in (429, 500, 503) or percobaan == 4:
                raise
            tunggu = 20 * (percobaan + 1)
            print(f"  server sibuk / kena limit ({e.code}), tunggu {tunggu} detik")
            time.sleep(tunggu)


def baris_csv(sumber: str, nota: Nota):
    """Satu baris per item, plus kolom cek untuk direview manusia."""
    subtotal = []
    for it in nota.items:
        s = it.jumlah
        if s is None and it.banyaknya is not None and it.harga_satuan is not None:
            s = it.banyaknya * it.harga_satuan
        subtotal.append(s)

    catatan_nota = []
    if nota.total is None:
        catatan_nota.append("total tidak ditulis")
    elif None not in subtotal and sum(subtotal) != nota.total:
        catatan_nota.append(f"total beda: hitung {sum(subtotal)} vs nota {nota.total}")
    if nota.total_ragu:
        catatan_nota.append("total sulit dibaca")

    for it, s in zip(nota.items, subtotal):
        catatan = list(catatan_nota)
        if it.ragu:
            catatan.append("tulisan sulit dibaca")
        if s is None:
            catatan.append("harga kosong")
        if None not in (it.banyaknya, it.harga_satuan, it.jumlah) and it.banyaknya * it.harga_satuan != it.jumlah:
            catatan.append("banyaknya x harga tidak sama dengan jumlah")
        yield {
            "file": sumber,
            "nomor_nota": nota.nomor_nota,
            "tanggal": nota.tanggal,
            "kepada": nota.kepada,
            "banyaknya": it.banyaknya,
            "nama_barang": it.nama_barang,
            "harga_satuan": it.harga_satuan,
            "jumlah_tertulis": it.jumlah,
            "subtotal": s,
            "total_nota": nota.total,
            "perlu_cek": "YA" if catatan else "",
            "catatan": "; ".join(catatan),
        }


def main():
    load_dotenv()
    if not os.getenv("GEMINI_API_KEY"):
        sys.exit("GEMINI_API_KEY belum ada. Buat file .env berisi: GEMINI_API_KEY=kunci_kamu")
    model = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
    client = genai.Client()

    FOLDER_NOTA.mkdir(exist_ok=True)
    FOLDER_CACHE.mkdir(exist_ok=True)
    files = sorted(p for p in FOLDER_NOTA.iterdir() if p.suffix.lower() in {*MIME, ".pdf"})
    if not files:
        sys.exit("Folder 'nota' masih kosong. Isi dengan foto/PDF nota dulu.")

    rows, gagal = [], []
    for path in files:
        try:
            for no, data, mime in halaman(path):
                cache = FOLDER_CACHE / f"{path.name}_h{no}.json"
                if cache.exists():  
                    nota = Nota.model_validate_json(cache.read_text(encoding="utf-8"))
                else:
                    print(f"Membaca {path.name} halaman {no}")
                    nota = baca_nota(client, model, data, mime)
                    cache.write_text(nota.model_dump_json(indent=2), encoding="utf-8")
                rows.extend(baris_csv(f"{path.name}#{no}", nota))
        except Exception as e:
            gagal.append(path.name)
            print(f"  GAGAL {path.name}: {e}")

    if rows:
        with FILE_CSV.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        print(f"Selesai: {len(rows)} baris disimpan di {FILE_CSV}")
    if gagal:
        print("Belum berhasil (jalankan ulang untuk mencoba lagi):", ", ".join(gagal))


if __name__ == "__main__":
    main()
