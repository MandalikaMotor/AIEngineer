"""
API Deteksi Transaksi Anomali — Bengkel Mandalika Motor
Capstone Asah 2026 (A26-CS174) · AI Engineer

Cara menjalankan di komputer sendiri:
    pip install -r requirements.txt
    uvicorn main:app --reload
Lalu buka http://127.0.0.1:8000/docs  (halaman Swagger untuk mencoba API langsung).
"""
import math
import os
from contextlib import asynccontextmanager
from typing import List, Literal, Optional

import joblib
import numpy as np
import pandas as pd
import sklearn
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

import penjelas

# --------------------------------------------------------------------------------------
# Pengaturan
# --------------------------------------------------------------------------------------
MODEL_PATH = os.environ.get(
    "MODEL_PATH", os.path.join(os.path.dirname(__file__), "model_anomali_mandalika.joblib")
)
API_KEY = os.environ.get("API_KEY")  # kalau diisi, backend wajib mengirim header X-API-Key

# Batas "pemicu" untuk penjelasan singkat di respons (dasar: data normal tidak pernah melewati batas ini).
BATAS_NOMINAL = 0.1     # |log10(diterima / tagihan)| — data normal selalu 0
BATAS_JUMLAH = 10       # jumlah per item — data normal maksimal 4
BATAS_HARGA = 0.8       # |log10(harga nota / harga katalog)| — data normal maksimal ~0,67

state = {"bundle": None, "error_muat": None}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Dijalankan sekali saat server menyala: memuat model ke memori."""
    try:
        state["bundle"] = joblib.load(MODEL_PATH)
    except Exception as e:  # server tetap nyala supaya /health bisa melapor
        state["error_muat"] = f"{type(e).__name__}: {e}"
    yield


app = FastAPI(
    title="API Deteksi Transaksi Anomali — Bengkel Mandalika Motor",
    description=(
        "Menerima data satu nota, mengembalikan skor dan penanda anomali.\n\n"
        "**Catatan:** hasil ini adalah *penanda untuk diperiksa*, bukan keputusan. "
        "Status pembayaran tetap ditentukan oleh payment gateway."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


# --------------------------------------------------------------------------------------
# Skema data (kontrak API)
# --------------------------------------------------------------------------------------
class Item(BaseModel):
    kode_part: str = Field(..., min_length=1, examples=["SP-081"])
    jumlah: int = Field(..., gt=0, description="Jumlah unit, harus > 0")
    harga_satuan: float = Field(..., gt=0, description="Harga satuan yang tertulis di nota")
    harga_jual: float = Field(..., gt=0, description="Harga jual standar di katalog")
    harga_beli: Optional[float] = Field(None, ge=0, description="Harga modal. Boleh kosong untuk jasa")
    is_jasa: bool = Field(False, description="True jika jasa (bukan sparepart)")


class Nota(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "no_nota": "MM-20250101-001",
                "jam": "08:14:00",
                "metode_bayar": "QRIS",
                "total": 3200000,
                "expected_amount": 3200000,
                "received_amount": 320000,
                "items": [
                    {"kode_part": "SP-081", "jumlah": 10, "harga_satuan": 320000,
                     "harga_jual": 320000, "harga_beli": 241000, "is_jasa": False}
                ],
            }
        }
    )
    no_nota: Optional[str] = Field(None, description="Nomor nota (hanya dikembalikan apa adanya)")
    jam: str = Field(..., description="Format HH:MM atau HH:MM:SS", examples=["08:14:00"])
    metode_bayar: Literal["QRIS", "Transfer", "Tunai"]
    total: float = Field(..., ge=0)
    expected_amount: float = Field(..., gt=0, description="Tagihan yang seharusnya")
    received_amount: float = Field(..., ge=0, description="Uang yang diterima kasir")
    items: List[Item] = Field(..., min_length=1, description="Minimal 1 item")

    @field_validator("jam")
    @classmethod
    def cek_jam(cls, v: str) -> str:
        bagian = v.split(":")
        try:
            angka = [int(x) for x in bagian]
        except ValueError:
            raise ValueError("format jam harus HH:MM atau HH:MM:SS")
        if len(angka) not in (2, 3) or not (0 <= angka[0] <= 23) or not (0 <= angka[1] <= 59) \
                or (len(angka) == 3 and not (0 <= angka[2] <= 59)):
            raise ValueError("format jam harus HH:MM atau HH:MM:SS (jam 00-23, menit 00-59)")
        return v


class HasilPrediksi(BaseModel):
    no_nota: Optional[str]
    is_anomaly: bool = Field(..., description="True = perlu diperiksa")
    skor: float = Field(..., description="Makin tinggi makin mencurigakan")
    threshold: float = Field(..., description="Skor >= threshold dianggap anomali")
    flag_rugi: bool = Field(..., description="True jika ada item sparepart dijual di bawah harga modal (aturan bisnis)")
    faktor_pemicu: List[str] = Field(..., description="Penjelasan singkat yang bisa langsung ditampilkan")
    model: str


class HasilPenjelasan(HasilPrediksi):
    penjelasan: str = Field(..., description="Penjelasan untuk owner (dari Gemini, atau versi sederhana)")
    sumber_penjelasan: Literal["gemini", "sederhana", "tidak_perlu"] = Field(
        ..., description="gemini = ditulis Gemini; sederhana = cadangan karena Gemini gagal; "
                         "tidak_perlu = nota normal, Gemini tidak dipanggil")
    kode_fallback: Optional[str] = Field(None, description="Alasan teknis jika sumber = sederhana (untuk log)")
    pesan_fallback: Optional[str] = Field(None, description="Pesan ramah yang boleh ditampilkan jika sumber = sederhana")


# --------------------------------------------------------------------------------------
# Fitur: harus SAMA PERSIS dengan fungsi buat_fitur() di notebook
# --------------------------------------------------------------------------------------
def hitung_fitur(nota: Nota):
    log_rasio_harga = [math.log10(i.harga_satuan / i.harga_jual) for i in nota.items]
    rugi = any(
        (not i.is_jasa) and i.harga_beli is not None and i.harga_satuan < i.harga_beli
        for i in nota.items
    )
    bagian = [int(x) for x in nota.jam.split(":")]
    jam_desimal = bagian[0] + bagian[1] / 60 + (bagian[2] / 3600 if len(bagian) == 3 else 0)

    fitur = {
        "log_rasio_nominal": math.log10(max(nota.received_amount, 1) / max(nota.expected_amount, 1)),
        "log_selisih_abs": math.log10(1 + abs(nota.received_amount - nota.expected_amount)),
        "max_jumlah": max(i.jumlah for i in nota.items),
        "total_unit": sum(i.jumlah for i in nota.items),
        "n_baris": len(nota.items),
        "log_rasio_harga_min": min(log_rasio_harga),
        "log_rasio_harga_max": max(log_rasio_harga),
        "log_rasio_harga_mean": float(np.mean(log_rasio_harga)),
        "maks_dev_harga": max(abs(x) for x in log_rasio_harga),
        "log_total": math.log10(1 + nota.total),
        "jam_desimal": jam_desimal,
        "metode_QRIS": int(nota.metode_bayar == "QRIS"),
        "metode_Transfer": int(nota.metode_bayar == "Transfer"),
        "metode_Tunai": int(nota.metode_bayar == "Tunai"),
    }
    return fitur, rugi


def rupiah(x: float) -> str:
    return "Rp" + f"{x:,.0f}".replace(",", ".")


def susun_faktor(f: dict, rugi: bool, nota: Nota) -> List[str]:
    faktor = []
    if abs(f["log_rasio_nominal"]) >= BATAS_NOMINAL:
        kali = nota.received_amount / max(nota.expected_amount, 1)
        arah = "lebih besar" if kali > 1 else "lebih kecil"
        faktor.append(f"Uang diterima ({rupiah(nota.received_amount)}) {arah} dari tagihan "
                      f"({rupiah(nota.expected_amount)}), sekitar {kali:.2g} kali")
    if f["max_jumlah"] >= BATAS_JUMLAH:
        faktor.append(f"Ada item dengan jumlah tidak biasa ({int(f['max_jumlah'])} unit dalam satu nota)")
    if f["maks_dev_harga"] >= BATAS_HARGA:
        faktor.append("Harga satuan di nota menyimpang jauh dari harga katalog")
    if rugi:
        faktor.append("Ada sparepart dijual di bawah harga modal")
    return faktor


# --------------------------------------------------------------------------------------
# Keamanan sederhana & penanganan error (pesan jelas dalam Bahasa Indonesia)
# --------------------------------------------------------------------------------------
def cek_api_key(x_api_key: Optional[str] = Header(None)):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail={"kode": "API_KEY_SALAH",
                                                      "pesan": "API key tidak ada atau salah."})


def respons_error(status: int, kode: str, pesan: str, detail=None):
    isi = {"error": {"kode": kode, "pesan": pesan}}
    if detail:
        isi["error"]["detail"] = detail
    return JSONResponse(status_code=status, content=isi)


@app.exception_handler(RequestValidationError)
async def data_tidak_valid(request: Request, exc: RequestValidationError):
    detail = [{"field": ".".join(str(x) for x in e["loc"] if x != "body"), "pesan": e["msg"]}
              for e in exc.errors()]
    return respons_error(422, "DATA_TIDAK_VALID",
                         "Data nota tidak valid. Periksa kolom pada 'detail'.", detail)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict) and "kode" in exc.detail:
        return respons_error(exc.status_code, exc.detail["kode"], exc.detail["pesan"])
    return respons_error(exc.status_code, "KESALAHAN", str(exc.detail))


@app.exception_handler(Exception)
async def error_tak_terduga(request: Request, exc: Exception):
    return respons_error(500, "KESALAHAN_SERVER",
                         "Terjadi kesalahan di layanan model. Coba lagi beberapa saat.")


# --------------------------------------------------------------------------------------
# Endpoint
# --------------------------------------------------------------------------------------
@app.get("/health", summary="Cek apakah layanan dan model siap")
def health():
    b = state["bundle"]
    return {
        "status": "ok" if b else "model_belum_siap",
        "model_dimuat": b is not None,
        "nama_model": b["nama_model"] if b else None,
        "versi_scikit_learn_server": sklearn.__version__,
        "error_muat_model": state["error_muat"],
        "penjelas_ai_siap": penjelas.gemini_siap(),
    }


def jalankan_prediksi(nota: Nota) -> HasilPrediksi:
    b = state["bundle"]
    if b is None:
        raise HTTPException(503, detail={"kode": "MODEL_BELUM_SIAP",
                                         "pesan": "Model belum dimuat. Coba lagi sebentar lagi."})
    fitur, rugi = hitung_fitur(nota)
    x = pd.DataFrame([fitur])[b["fitur"]]          # urutan kolom harus sama dengan saat training
    skor = float(-b["model"].score_samples(b["scaler"].transform(x))[0])
    return HasilPrediksi(
        no_nota=nota.no_nota,
        is_anomaly=skor >= b["threshold"],
        skor=round(skor, 4),
        threshold=round(float(b["threshold"]), 4),
        flag_rugi=rugi,
        faktor_pemicu=susun_faktor(fitur, rugi, nota),
        model=b["nama_model"],
    )


@app.post("/predict-anomaly", response_model=HasilPrediksi, summary="Deteksi anomali satu nota",
          dependencies=[Depends(cek_api_key)])
def predict_anomaly(nota: Nota):
    return jalankan_prediksi(nota)


@app.post("/explain-anomaly", response_model=HasilPenjelasan,
          summary="Deteksi anomali + penjelasan untuk owner (Gemini)",
          dependencies=[Depends(cek_api_key)])
def explain_anomaly(nota: Nota):
    """Sama seperti /predict-anomaly, ditambah penjelasan berbahasa sehari-hari.
    Jika Gemini lambat/gagal/kuota habis, tetap membalas 200 dengan penjelasan sederhana."""
    hasil = jalankan_prediksi(nota)
    p = penjelas.buat_penjelasan(nota, hasil)
    return HasilPenjelasan(
        **hasil.model_dump(),
        penjelasan=p.teks,
        sumber_penjelasan=p.sumber,
        kode_fallback=p.kode_fallback,
        pesan_fallback=p.pesan_fallback,
    )
