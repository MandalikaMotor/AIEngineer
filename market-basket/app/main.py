"""REST API Market Basket Analysis - Bengkel Mandalika Motor."""
import os
import secrets
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query

from app.engine import MBAEngine
from app.explain import explain_rules
from app.schemas import (ExplainRequest, ExplainResponse, RecommendRequest, RecommendResponse)

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.engine = MBAEngine()
    yield


app = FastAPI(
    title="API Market Basket Analysis - Bengkel Mandalika Motor",
    description="Rekomendasi cross-sell (Apriori) untuk kasir dan insight pola belanja untuk owner.",
    version="1.0.0",
    lifespan=lifespan,
)


def verify_api_key(x_api_key: str = Header(default=None)):
    """Jika API_KEY diset di environment, semua endpoint (kecuali /health) wajib header X-API-Key."""
    expected = os.getenv("API_KEY")
    if expected and not (x_api_key and secrets.compare_digest(x_api_key, expected)):
        raise HTTPException(status_code=401, detail="API key tidak valid atau tidak ada")


def get_engine() -> MBAEngine:
    return app.state.engine


@app.get("/health", tags=["Umum"])
def health():
    return {"status": "ok"}


@app.get("/model-info", tags=["Umum"], dependencies=[Depends(verify_api_key)])
def model_info(engine: MBAEngine = Depends(get_engine)):
    return {**engine.config, "n_item_dikenal": len(engine.catalog)}


@app.post("/recommend", response_model=RecommendResponse, tags=["Kasir"], dependencies=[Depends(verify_api_key)])
def recommend(req: RecommendRequest, engine: MBAEngine = Depends(get_engine)):
    """Beri rekomendasi barang/jasa tambahan berdasarkan isi keranjang kasir."""
    dikenal = [i for i in req.items if engine.is_known(i)]
    tidak = [i for i in req.items if not engine.is_known(i)]
    if not dikenal:
        raise HTTPException(status_code=422, detail=f"Tidak ada kode barang yang dikenal: {tidak}")
    return {"items": dikenal, "item_tidak_dikenal": tidak,
            "rekomendasi": engine.recommend(dikenal, req.top_k)}


@app.get("/rules", tags=["Owner"], dependencies=[Depends(verify_api_key)])
def rules(min_support_nota: int = Query(8, ge=0), min_confidence: float = Query(0.3, ge=0, le=1),
          min_lift: float = Query(2.0, ge=0), limit: int = Query(20, ge=1, le=100),
          engine: MBAEngine = Depends(get_engine)):
    """Aturan asosiasi untuk halaman owner (default: filter bisnis yang sama dengan notebook)."""
    data = engine.list_rules(min_support_nota, min_confidence, min_lift, limit)
    return {"jumlah": len(data), "aturan": data}


@app.post("/explain-rules", response_model=ExplainResponse, tags=["Owner"], dependencies=[Depends(verify_api_key)])
def explain(req: ExplainRequest = ExplainRequest(), engine: MBAEngine = Depends(get_engine)):
    """Penjelasan bahasa awam + saran tindakan untuk owner (Gemini, fallback template)."""
    top = engine.list_rules(req.min_support_nota, req.min_confidence, req.min_lift, req.top_n)
    return explain_rules(top)
