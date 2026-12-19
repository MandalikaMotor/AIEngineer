"""Validasi berkas unggahan. Tipe file dideteksi dari isi (magic bytes),
bukan dari ekstensi atau header Content-Type yang bisa dipalsukan."""
import os
import re
from typing import Optional

from fastapi import UploadFile

from app.config import Settings
from app.exceptions import OCRError

FORMAT_DIDUKUNG = "JPG, PNG, WEBP, atau PDF"


def deteksi_mime(data: bytes) -> Optional[str]:
    if data.startswith(b"%PDF"):
        return "application/pdf"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def bersihkan_nama(nama: Optional[str]) -> str:
    dasar = os.path.basename((nama or "").replace("\\", "/")) or "tanpa-nama"
    dasar = re.sub(r"[\x00-\x1f\x7f]", "", dasar)
    return dasar[:120]


async def baca_dan_validasi(upload: UploadFile, settings: Settings) -> tuple[bytes, str]:
    data = await upload.read(settings.max_file_bytes + 1)
    if not data:
        raise OCRError(400, "FILE_KOSONG", "File kosong. Pilih file nota yang valid.")
    if len(data) > settings.max_file_bytes:
        raise OCRError(
            413,
            "FILE_TERLALU_BESAR",
            f"Ukuran file melebihi batas {settings.max_file_mb} MB.",
        )
    mime = deteksi_mime(data)
    if mime is None:
        raise OCRError(
            415,
            "FORMAT_TIDAK_DIDUKUNG",
            f"Format file tidak didukung. Gunakan {FORMAT_DIDUKUNG}.",
        )
    return data, mime
