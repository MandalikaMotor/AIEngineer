"""Skema request/response API (kontrak untuk backend Express)."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

JenisItem = Literal["jasa", "suku_cadang", "lainnya"]
MetodeBayar = Literal["tunai", "transfer", "qris", "lainnya"]


class ItemNota(BaseModel):
    nama_item: str
    jenis_item: Optional[JenisItem] = None
    qty: Optional[float] = None
    harga_satuan: Optional[int] = None
    subtotal: Optional[int] = None


class NotaResult(BaseModel):
    nama_file: str = Field(description="Nama file sumber")
    nama_usaha: Optional[str] = None
    nomor_nota: Optional[str] = None
    tanggal: Optional[str] = Field(default=None, description="YYYY-MM-DD")
    nama_pelanggan: Optional[str] = None
    plat_nomor: Optional[str] = None
    metode_pembayaran: Optional[MetodeBayar] = None
    items: list[ItemNota] = Field(default_factory=list)
    subtotal: Optional[int] = None
    diskon: Optional[int] = None
    pajak: Optional[int] = None
    total: Optional[int] = None
    catatan: Optional[str] = None
    perlu_diperiksa: bool = Field(
        default=False, description="true jika ada peringatan; periksa manual sebelum dipakai"
    )
    peringatan: list[str] = Field(default_factory=list)


class FileError(BaseModel):
    nama_file: Optional[str] = None
    kode: str
    pesan: str


class OCRResponse(BaseModel):
    status: Literal["sukses", "sebagian", "gagal"]
    jumlah_file: int
    jumlah_nota: int
    jumlah_file_gagal: int
    hasil: list[NotaResult]
    galat: list[FileError]


class ExportRequest(BaseModel):
    hasil: list[NotaResult] = Field(min_length=1)
