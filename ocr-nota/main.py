"""API OCR Nota - membungkus ocr_nota.py menjadi layanan HTTP (FastAPI).

Backend aplikasi mengirim foto/PDF nota ke POST /ocr-nota dan menerima JSON
terstruktur. Dokumentasi interaktif (Swagger) tersedia di /docs.
"""
import io
import os
import secrets
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from google import genai
from google.genai import errors
from pydantic import BaseModel, ValidationError
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PyPdfError

from ocr_nota import MIME, Nota, baca_nota, baris_csv

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
API_KEY = os.getenv("OCR_API_KEY")  # kunci rahasia antara backend dan layanan ini
MAX_FILE_MB = int(os.getenv("MAX_FILE_MB", "10"))
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "5"))

app = FastAPI(
    title="OCR Nota Bengkel API",
    description=(
        "Membaca nota bengkel tulisan tangan (foto/PDF) menjadi data terstruktur "
        "menggunakan Gemini. Hasil WAJIB direview manusia bila `perlu_cek` = true."
    ),
    version="1.0.0",
)

_client: Optional[genai.Client] = None


def get_client() -> genai.Client:
    """Buat klien Gemini saat pertama dipakai, supaya server tetap bisa start tanpa key."""
    global _client
    if _client is None:
        if not os.getenv("GEMINI_API_KEY"):
            raise HTTPException(500, "GEMINI_API_KEY belum diatur di server.")
        _client = genai.Client()
    return _client


def cek_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    if not API_KEY:
        raise HTTPException(500, "OCR_API_KEY belum diatur di server.")
    if x_api_key is None or not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(401, "API key tidak valid atau tidak dikirim (header X-API-Key).")


class HasilHalaman(BaseModel):
    halaman: int
    nota: Nota
    baris: List[dict]
    perlu_cek: bool


class HasilOCR(BaseModel):
    file: str
    jumlah_halaman: int
    hasil: List[HasilHalaman]


def pecah_halaman(nama: str, data: bytes):
    """Hasilkan (nomor_halaman, bytes, mime) untuk gambar atau tiap halaman PDF."""
    ext = Path(nama).suffix.lower()
    if ext == ".pdf":
        try:
            pages = PdfReader(io.BytesIO(data)).pages
            if len(pages) > MAX_PDF_PAGES:
                raise HTTPException(
                    413, f"PDF terlalu panjang ({len(pages)} halaman). Maksimal {MAX_PDF_PAGES}."
                )
            for i, page in enumerate(pages, start=1):
                writer = PdfWriter()
                writer.add_page(page)
                buf = io.BytesIO()
                writer.write(buf)
                yield i, buf.getvalue(), "application/pdf"
        except PyPdfError:
            raise HTTPException(400, "File PDF rusak atau tidak bisa dibaca.")
    elif ext in MIME:
        yield 1, data, MIME[ext]
    else:
        raise HTTPException(415, "Format tidak didukung. Gunakan JPG, PNG, WEBP, atau PDF.")


@app.get("/health", summary="Cek layanan hidup")
def health():
    return {"status": "ok"}


@app.post(
    "/ocr-nota",
    response_model=HasilOCR,
    summary="Baca satu nota (foto atau PDF)",
    dependencies=[Depends(cek_api_key)],
    responses={
        400: {"description": "File kosong atau PDF rusak"},
        401: {"description": "API key salah / tidak dikirim"},
        413: {"description": "File atau jumlah halaman melebihi batas"},
        415: {"description": "Format file tidak didukung"},
        429: {"description": "Kuota Gemini habis, coba lagi nanti"},
        502: {"description": "Layanan AI gagal atau keluarannya tidak valid"},
    },
)
def ocr_nota(file: UploadFile = File(..., description="Foto (jpg/png/webp) atau PDF nota")):
    data = file.file.read()
    if not data:
        raise HTTPException(400, "File kosong.")
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        raise HTTPException(413, f"Ukuran file melebihi {MAX_FILE_MB} MB.")

    nama = file.filename or "nota"
    client = get_client()
    hasil: List[HasilHalaman] = []
    try:
        for no, bagian, mime in pecah_halaman(nama, data):
            nota = baca_nota(client, MODEL, bagian, mime)
            baris = list(baris_csv(f"{nama}#{no}", nota))
            hasil.append(
                HasilHalaman(
                    halaman=no,
                    nota=nota,
                    baris=baris,
                    perlu_cek=any(b["perlu_cek"] == "YA" for b in baris) or not baris,
                )
            )
    except HTTPException:
        raise
    except errors.APIError as e:
        if e.code == 429:
            raise HTTPException(429, "Kuota layanan AI habis atau terkena limit. Coba lagi nanti.")
        raise HTTPException(502, f"Layanan AI gagal (kode {e.code}). Coba lagi nanti.")
    except ValidationError:
        raise HTTPException(502, "Keluaran AI tidak sesuai format yang diharapkan. Coba kirim ulang.")

    return HasilOCR(file=nama, jumlah_halaman=len(hasil), hasil=hasil)
