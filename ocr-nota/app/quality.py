"""Pemeriksaan kewajaran hasil OCR (tanpa AI): hitung ulang angka nota.

Hasil OCR tidak pernah dianggap 100% benar. Jika angka tidak konsisten,
nota ditandai `perlu_diperiksa` agar kasir/owner memeriksanya manual.
"""
from app.schemas import NotaResult

TOLERANSI = 1  # rupiah


def periksa_nota(n: NotaResult) -> list[str]:
    peringatan: list[str] = []

    if not n.items:
        peringatan.append("Tidak ada item yang terbaca.")
    if n.total is None:
        peringatan.append("Total nota tidak terbaca.")
    if n.tanggal is None:
        peringatan.append("Tanggal nota tidak terbaca.")

    for i, it in enumerate(n.items, start=1):
        if None not in (it.qty, it.harga_satuan, it.subtotal):
            if abs(it.qty * it.harga_satuan - it.subtotal) > TOLERANSI:
                peringatan.append(
                    f"Item {i} ({it.nama_item}): qty x harga satuan tidak sama dengan subtotal."
                )

    subtotal_item = [it.subtotal for it in n.items]
    jumlah_item = (
        sum(subtotal_item) if n.items and all(s is not None for s in subtotal_item) else None
    )
    if jumlah_item is not None:
        if n.subtotal is not None and abs(jumlah_item - n.subtotal) > TOLERANSI:
            peringatan.append("Jumlah subtotal item tidak sama dengan subtotal nota.")
        dasar = n.subtotal if n.subtotal is not None else jumlah_item
        if n.total is not None:
            harapan = dasar - (n.diskon or 0) + (n.pajak or 0)
            if abs(harapan - n.total) > TOLERANSI:
                peringatan.append(
                    f"Total nota ({n.total}) tidak sesuai hitungan "
                    f"(subtotal - diskon + pajak = {harapan})."
                )
    return peringatan
