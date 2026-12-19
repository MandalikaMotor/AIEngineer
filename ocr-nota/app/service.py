"""Alur pemrosesan: validasi file -> Gemini -> pemeriksaan kewajaran -> hasil."""
import asyncio
import logging
from dataclasses import dataclass
from typing import Optional

from fastapi import UploadFile

from app import gemini_service
from app.config import Settings
from app.exceptions import OCRError
from app.files import baca_dan_validasi, bersihkan_nama
from app.quality import periksa_nota
from app.schemas import FileError, NotaResult, OCRResponse

logger = logging.getLogger("ocr-nota.service")


@dataclass
class _Hasil:
    nota: list[NotaResult]
    galat: Optional[FileError] = None
    http_status: int = 200


async def _proses_satu(upload: UploadFile, settings: Settings, sem: asyncio.Semaphore) -> _Hasil:
    nama = bersihkan_nama(upload.filename)
    try:
        data, mime = await baca_dan_validasi(upload, settings)
        async with sem:
            ekstraksi = await gemini_service.extract_nota(data, mime, nama)

        if not ekstraksi.adalah_nota or not ekstraksi.daftar_nota:
            alasan = ekstraksi.alasan_bukan_nota or "Tidak ditemukan data nota pada file."
            raise OCRError(422, "BUKAN_NOTA", f"File ini tidak terbaca sebagai nota. {alasan}")

        hasil: list[NotaResult] = []
        for n in ekstraksi.daftar_nota:
            nota = NotaResult(nama_file=nama, **n.model_dump())
            nota.peringatan = periksa_nota(nota)
            nota.perlu_diperiksa = bool(nota.peringatan)
            hasil.append(nota)
        return _Hasil(nota=hasil)

    except OCRError as e:
        return _Hasil([], FileError(nama_file=nama, kode=e.kode, pesan=e.pesan), e.status_code)
    except Exception:  # jaring pengaman; detail hanya di log server
        logger.exception("Kesalahan tak terduga saat memproses %s", nama)
        return _Hasil(
            [],
            FileError(
                nama_file=nama,
                kode="KESALAHAN_INTERNAL",
                pesan="Terjadi kesalahan tidak terduga saat memproses file ini.",
            ),
            500,
        )
    finally:
        await upload.close()


async def proses_banyak(
    uploads: list[UploadFile], settings: Settings
) -> tuple[OCRResponse, int]:
    """Proses beberapa file. Kembalikan (response, http_status).

    http_status = 200 jika minimal satu file berhasil; jika semua gagal, memakai
    status error file pertama.
    """
    if not uploads:
        raise OCRError(400, "TIDAK_ADA_FILE", "Tidak ada file yang diunggah.")
    if len(uploads) > settings.max_files:
        raise OCRError(
            400,
            "TERLALU_BANYAK_FILE",
            f"Maksimal {settings.max_files} file per permintaan.",
        )

    sem = asyncio.Semaphore(settings.max_concurrency)
    outcomes = await asyncio.gather(*[_proses_satu(u, settings, sem) for u in uploads])

    hasil = [n for o in outcomes for n in o.nota]
    galat = [o.galat for o in outcomes if o.galat is not None]
    gagal = len(galat)

    if gagal == 0:
        status, http = "sukses", 200
    elif gagal == len(uploads):
        status = "gagal"
        http = next(o.http_status for o in outcomes if o.galat is not None)
    else:
        status, http = "sebagian", 200

    return (
        OCRResponse(
            status=status,
            jumlah_file=len(uploads),
            jumlah_nota=len(hasil),
            jumlah_file_gagal=gagal,
            hasil=hasil,
            galat=galat,
        ),
        http,
    )
