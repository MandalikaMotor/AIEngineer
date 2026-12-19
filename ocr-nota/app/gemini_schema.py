"""Skema keluaran terstruktur yang DIPAKSAKAN ke Gemini (response_schema).

Sengaja tanpa nilai default: semua kunci wajib muncul (boleh null) sehingga
model tidak dapat "melewatkan" field secara diam-diam.
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field


class ItemGemini(BaseModel):
    nama_item: str = Field(description="Nama barang/jasa persis seperti tertulis di nota")
    jenis_item: Optional[Literal["jasa", "suku_cadang", "lainnya"]]
    qty: Optional[float] = Field(description="Jumlah. null jika tidak tertulis")
    harga_satuan: Optional[int] = Field(description="Harga satuan, rupiah bulat")
    subtotal: Optional[int] = Field(description="Jumlah harga baris, rupiah bulat")


class NotaGemini(BaseModel):
    nama_usaha: Optional[str]
    nomor_nota: Optional[str]
    tanggal: Optional[str] = Field(description="Format YYYY-MM-DD, null jika tidak utuh/terbaca")
    nama_pelanggan: Optional[str]
    plat_nomor: Optional[str]
    metode_pembayaran: Optional[Literal["tunai", "transfer", "qris", "lainnya"]]
    items: list[ItemGemini]
    subtotal: Optional[int]
    diskon: Optional[int]
    pajak: Optional[int]
    total: Optional[int] = Field(description="Total akhir yang harus dibayar, rupiah bulat")
    catatan: Optional[str]


class HasilEkstraksi(BaseModel):
    adalah_nota: bool = Field(description="true jika dokumen adalah nota/struk/invoice")
    alasan_bukan_nota: Optional[str]
    daftar_nota: list[NotaGemini]
