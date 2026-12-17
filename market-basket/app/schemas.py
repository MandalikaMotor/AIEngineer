from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class RecommendRequest(BaseModel):
    items: List[str] = Field(..., description="Kode barang/jasa di keranjang kasir", examples=[["SP-226"]])
    top_k: int = Field(3, ge=1, le=10, description="Jumlah rekomendasi")

    @field_validator("items")
    @classmethod
    def clean_items(cls, v):
        cleaned = list(dict.fromkeys(x.strip().upper() for x in v if x and x.strip()))
        if not cleaned:
            raise ValueError("items tidak boleh kosong")
        if len(cleaned) > 30:
            raise ValueError("maksimal 30 item per permintaan")
        return cleaned


class Recommendation(BaseModel):
    kode: str
    nama: str
    kategori: Optional[str] = None
    is_jasa: Optional[bool] = None
    skor: float
    confidence: float
    lift: float
    alasan: str


class RecommendResponse(BaseModel):
    items: List[str]
    item_tidak_dikenal: List[str]
    rekomendasi: List[Recommendation]


class ExplainRequest(BaseModel):
    top_n: int = Field(5, ge=1, le=10, description="Jumlah aturan teratas yang dijelaskan")
    min_confidence: float = Field(0.3, ge=0, le=1)
    min_lift: float = Field(2.0, ge=0)
    min_support_nota: int = Field(8, ge=0)


class ExplainResponse(BaseModel):
    sumber: str = Field(description="'gemini' atau 'fallback'")
    ringkasan: str
    saran_tindakan: List[str]
    aturan_dipakai: list
