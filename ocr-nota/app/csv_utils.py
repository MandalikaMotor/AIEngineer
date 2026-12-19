"""Konversi hasil OCR ke CSV (satu baris per item nota)."""
import csv
import io

from app.schemas import NotaResult

KOLOM = [
    "nama_file",
    "nomor_nota",
    "tanggal",
    "nama_usaha",
    "nama_pelanggan",
    "plat_nomor",
    "metode_pembayaran",
    "no_item",
    "nama_item",
    "jenis_item",
    "qty",
    "harga_satuan",
    "subtotal_item",
    "subtotal_nota",
    "diskon",
    "pajak",
    "total_nota",
    "perlu_diperiksa",
    "peringatan",
]


def _aman(teks: str) -> str:
    """Cegah CSV/formula injection di Excel & Sheets (teks hasil OCR tidak tepercaya)."""
    teks = teks.replace("\r", " ").replace("\n", " ").strip()
    if teks and teks[0] in "=+-@\t":
        return "'" + teks
    return teks


def _fmt(nilai) -> str:
    if nilai is None:
        return ""
    if isinstance(nilai, bool):
        return "ya" if nilai else "tidak"
    if isinstance(nilai, float):
        return str(int(nilai)) if nilai.is_integer() else f"{nilai:g}"
    if isinstance(nilai, str):
        return _aman(nilai)
    return str(nilai)


def nota_ke_baris(n: NotaResult) -> list[dict]:
    dasar = {
        "nama_file": n.nama_file,
        "nomor_nota": n.nomor_nota,
        "tanggal": n.tanggal,
        "nama_usaha": n.nama_usaha,
        "nama_pelanggan": n.nama_pelanggan,
        "plat_nomor": n.plat_nomor,
        "metode_pembayaran": n.metode_pembayaran,
        "subtotal_nota": n.subtotal,
        "diskon": n.diskon,
        "pajak": n.pajak,
        "total_nota": n.total,
        "perlu_diperiksa": n.perlu_diperiksa,
        "peringatan": " | ".join(n.peringatan),
    }
    if not n.items:
        return [dasar]
    baris = []
    for i, it in enumerate(n.items, start=1):
        baris.append(
            {
                **dasar,
                "no_item": i,
                "nama_item": it.nama_item,
                "jenis_item": it.jenis_item,
                "qty": it.qty,
                "harga_satuan": it.harga_satuan,
                "subtotal_item": it.subtotal,
            }
        )
    return baris


def buat_csv(hasil: list[NotaResult]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(KOLOM)
    for nota in hasil:
        for baris in nota_ke_baris(nota):
            writer.writerow([_fmt(baris.get(k)) for k in KOLOM])
    # BOM agar Excel membaca UTF-8 dengan benar
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
