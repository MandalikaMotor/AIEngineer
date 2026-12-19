"""OCR Nota Bengkel - FastAPI service (Side Quest Gen AI, Asah 2026 A26-CS174)."""
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, FastAPI, File, Header, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app import service
from app.config import get_settings
from app.csv_utils import buat_csv
from app.exceptions import OCRError
from app.schemas import ExportRequest, FileError, OCRResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

DESKRIPSI = """
Layanan OCR nota bengkel berbasis **Gemini**. Unggah foto/scan/PDF nota,
dapatkan data terstruktur (JSON) atau berkas **CSV**.

* Format: JPG, PNG, WEBP, PDF
* Hasil OCR bisa keliru: nota dengan `perlu_diperiksa = true` harus dicek manual.
* Jika `APP_API_KEY` diatur, kirim header `X-API-Key`. Tombol **Authorize**
  di bawah dapat dipakai untuk mencoba di Swagger.
"""

app = FastAPI(
    title="OCR Nota Bengkel API",
    version="1.0.0",
    description=DESKRIPSI,
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_settings.allowed_origins),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Jumlah-Nota", "X-Jumlah-File-Gagal"],
)


# ---------- error handling (format seragam untuk backend) ----------
def _body_error(kode: str, pesan: str) -> dict:
    return OCRResponse(
        status="gagal",
        jumlah_file=0,
        jumlah_nota=0,
        jumlah_file_gagal=0,
        hasil=[],
        galat=[FileError(nama_file=None, kode=kode, pesan=pesan)],
    ).model_dump()


@app.exception_handler(OCRError)
async def ocr_error_handler(_: Request, exc: OCRError):
    return JSONResponse(status_code=exc.status_code, content=_body_error(exc.kode, exc.pesan))


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content=_body_error(
            "PERMINTAAN_TIDAK_VALID",
            "Permintaan tidak valid. Kirim file pada field 'files' (multipart/form-data).",
        ),
    )


async def verifikasi_api_key(x_api_key: Optional[str] = Header(default=None)):
    wajib = get_settings().app_api_key
    if wajib and not secrets.compare_digest(x_api_key or "", wajib):
        raise OCRError(401, "API_KEY_SALAH", "API key tidak valid atau tidak dikirim.")


def _nama_csv() -> str:
    wib = timezone(timedelta(hours=7))
    return f"ocr-nota-{datetime.now(wib).strftime('%Y%m%d-%H%M%S')}.csv"


def _csv_response(isi: bytes, jumlah_nota: int, jumlah_gagal: int = 0) -> Response:
    return Response(
        content=isi,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{_nama_csv()}"',
            "X-Jumlah-Nota": str(jumlah_nota),
            "X-Jumlah-File-Gagal": str(jumlah_gagal),
        },
    )


# ---------- endpoints ----------
@app.get("/", tags=["Info"], summary="Info layanan")
async def root():
    return {
        "layanan": "OCR Nota Bengkel API",
        "versi": app.version,
        "dokumentasi": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["Info"], summary="Cek kesehatan layanan")
async def health():
    s = get_settings()
    return {
        "status": "ok",
        "model": s.gemini_model,
        "gemini_dikonfigurasi": bool(s.gemini_api_key),
        "api_key_aplikasi_aktif": bool(s.app_api_key),
    }


@app.post(
    "/ocr-nota",
    response_model=OCRResponse,
    tags=["OCR"],
    summary="OCR nota -> JSON",
    dependencies=[Depends(verifikasi_api_key)],
)
async def ocr_nota(files: list[UploadFile] = File(..., description="Satu atau lebih file nota")):
    hasil, http = await service.proses_banyak(files, get_settings())
    return JSONResponse(status_code=http, content=hasil.model_dump())


@app.post(
    "/ocr-nota/csv",
    tags=["OCR"],
    summary="OCR nota -> CSV (unduh)",
    response_class=Response,
    dependencies=[Depends(verifikasi_api_key)],
)
async def ocr_nota_csv(files: list[UploadFile] = File(..., description="Satu atau lebih file nota")):
    hasil, http = await service.proses_banyak(files, get_settings())
    if not hasil.hasil:
        return JSONResponse(status_code=http, content=hasil.model_dump())
    return _csv_response(buat_csv(hasil.hasil), hasil.jumlah_nota, hasil.jumlah_file_gagal)


@app.post(
    "/export-csv",
    tags=["OCR"],
    summary="Ubah hasil OCR (JSON, boleh sudah dikoreksi) -> CSV",
    response_class=Response,
    dependencies=[Depends(verifikasi_api_key)],
)
async def export_csv(body: ExportRequest):
    return _csv_response(buat_csv(body.hasil), len(body.hasil))
