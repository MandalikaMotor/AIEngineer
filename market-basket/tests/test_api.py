import pytest
from fastapi.testclient import TestClient

from app import explain as explain_mod
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    explain_mod._cache.clear()
    with TestClient(app) as c:      # 'with' agar lifespan (muat model) berjalan
        yield c


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_model_info(client):
    d = client.get("/model-info").json()
    assert d["algorithm"] == "apriori" and d["n_rules"] == 22


def test_recommend_sama_dengan_notebook(client):
    # Hasil yang sama dengan demo di notebook bagian 9
    r = client.post("/recommend", json={"items": ["SP-226"]}).json()
    assert [x["kode"] for x in r["rekomendasi"]] == ["JS-005"]
    r = client.post("/recommend", json={"items": ["JS-009"]}).json()
    assert r["rekomendasi"][0]["kode"] == "SP-046"
    assert "alasan" in r["rekomendasi"][0]


def test_recommend_normalisasi_dan_duplikat(client):
    r = client.post("/recommend", json={"items": [" sp-226 ", "SP-226"]}).json()
    assert r["items"] == ["SP-226"]


def test_recommend_tidak_merekomendasikan_item_yang_sudah_ada(client):
    r = client.post("/recommend", json={"items": ["SP-081", "JS-004"]}).json()
    assert all(x["kode"] not in ("SP-081", "JS-004") for x in r["rekomendasi"])


def test_recommend_sebagian_tidak_dikenal(client):
    r = client.post("/recommend", json={"items": ["SP-226", "XX-999"]})
    assert r.status_code == 200 and r.json()["item_tidak_dikenal"] == ["XX-999"]


def test_recommend_semua_tidak_dikenal(client):
    assert client.post("/recommend", json={"items": ["XX-999"]}).status_code == 422


def test_recommend_input_tidak_valid(client):
    assert client.post("/recommend", json={"items": []}).status_code == 422
    assert client.post("/recommend", json={"items": ["SP-226"], "top_k": 0}).status_code == 422
    assert client.post("/recommend", json={}).status_code == 422


def test_rules_filter(client):
    d = client.get("/rules").json()
    assert d["jumlah"] == 18
    assert all(a["lift"] >= 2 and a["confidence"] >= 0.3 and a["support_nota"] >= 8 for a in d["aturan"])
    assert client.get("/rules", params={"min_lift": 100}).json()["jumlah"] == 0
    assert client.get("/rules", params={"limit": 3}).json()["jumlah"] == 3


def test_explain_fallback_tanpa_gemini_key(client):
    d = client.post("/explain-rules").json()          # body kosong boleh
    assert d["sumber"] == "fallback" and d["saran_tindakan"] and len(d["aturan_dipakai"]) == 5


def test_explain_gemini_berhasil(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    monkeypatch.setattr(explain_mod, "call_gemini",
                        lambda *a, **k: {"ringkasan": "Ringkasan uji", "saran_tindakan": ["a", "b", "c"]})
    d = client.post("/explain-rules", json={"top_n": 3}).json()
    assert d["sumber"] == "gemini" and d["ringkasan"] == "Ringkasan uji" and len(d["aturan_dipakai"]) == 3


def test_explain_gemini_error_jatuh_ke_fallback(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")

    def boom(*a, **k):
        raise TimeoutError("lambat")

    monkeypatch.setattr(explain_mod, "call_gemini", boom)
    r = client.post("/explain-rules")
    assert r.status_code == 200 and r.json()["sumber"] == "fallback"


def test_api_key_wajib_bila_diset(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "rahasia")
    assert client.get("/health").status_code == 200                      # health selalu terbuka
    assert client.get("/rules").status_code == 401
    assert client.get("/rules", headers={"X-API-Key": "salah"}).status_code == 401
    assert client.get("/rules", headers={"X-API-Key": "rahasia"}).status_code == 200
    assert client.post("/recommend", json={"items": ["SP-226"]}).status_code == 401


def test_call_gemini_parsing_dan_header(monkeypatch):
    """Pastikan format request/response REST Gemini diproses benar (tanpa jaringan)."""
    import httpx
    seen = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        seen.update(url=url, headers=headers, body=json)
        payload = {"candidates": [{"content": {"parts": [
            {"text": '{"ringkasan": "ok", "saran_tindakan": ["x"]}'}]}}]}
        return httpx.Response(200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(explain_mod.httpx, "post", fake_post)
    out = explain_mod.call_gemini("prompt", "KEY123", "gemini-3.5-flash-lite")
    assert out == {"ringkasan": "ok", "saran_tindakan": ["x"]}
    assert seen["headers"]["x-goog-api-key"] == "KEY123"
    assert seen["url"].endswith("gemini-3.5-flash-lite:generateContent")
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"


def test_call_gemini_json_rusak_error(monkeypatch):
    import httpx

    def fake_post(url, **kw):
        payload = {"candidates": [{"content": {"parts": [{"text": "bukan json"}]}}]}
        return httpx.Response(200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(explain_mod.httpx, "post", fake_post)
    with pytest.raises(Exception):
        explain_mod.call_gemini("p", "k", "m")
