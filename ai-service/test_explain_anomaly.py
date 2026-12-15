"""Tes untuk /explain-anomaly. Gemini ditiru (mock), jadi tidak butuh internet atau API key."""
import httpx
import pytest
from fastapi.testclient import TestClient

import penjelas
from main import app

NOTA_ANOMALI = {
    "no_nota": "MM-20250101-001",
    "jam": "08:14:00",
    "metode_bayar": "QRIS",
    "total": 3200000,
    "expected_amount": 3200000,
    "received_amount": 320000,
    "items": [{"kode_part": "SP-081", "jumlah": 10, "harga_satuan": 320000,
               "harga_jual": 320000, "harga_beli": 241000, "is_jasa": False}],
}
NOTA_NORMAL = {
    "no_nota": "MM-20250101-002",
    "jam": "10:30:00",
    "metode_bayar": "Tunai",
    "total": 85000,
    "expected_amount": 85000,
    "received_amount": 85000,
    "items": [{"kode_part": "SP-120", "jumlah": 1, "harga_satuan": 85000,
               "harga_jual": 85000, "harga_beli": 60000, "is_jasa": False}],
}
JAWABAN_BAGUS = ("Ringkasan: Uang diterima jauh lebih kecil dari tagihan.\n"
                 "Yang perlu dicek: Cocokkan dengan struk pembayaran.")


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:  # "with" supaya model dimuat (lifespan)
        yield c


class FakeResp:
    def __init__(self, status=200, data=None):
        self.status_code = status
        self._data = data

    def json(self):
        if self._data is None:
            raise ValueError("bukan JSON")
        return self._data


def gemini_ok(teks, finish="STOP"):
    return FakeResp(200, {"candidates": [{"content": {"parts": [{"text": teks}]}, "finishReason": finish}]})


@pytest.fixture(autouse=True)
def key_palsu(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "kunci-palsu-untuk-tes")


def pasang_post(monkeypatch, fungsi):
    monkeypatch.setattr(penjelas.httpx, "post", fungsi)


def test_sukses_pakai_gemini(client, monkeypatch):
    pasang_post(monkeypatch, lambda *a, **k: gemini_ok("Baik, ini jawabannya.\n" + JAWABAN_BAGUS))
    r = client.post("/explain-anomaly", json=NOTA_ANOMALI)
    assert r.status_code == 200
    d = r.json()
    assert d["is_anomaly"] is True
    assert d["sumber_penjelasan"] == "gemini"
    assert d["penjelasan"].startswith("Ringkasan:")   # kalimat pembuka dibuang
    assert d["pesan_fallback"] is None
    assert d["faktor_pemicu"]                          # field lama tetap ada


def test_nota_normal_tidak_memanggil_gemini(client, monkeypatch):
    def tidak_boleh_dipanggil(*a, **k):
        raise AssertionError("Gemini tidak boleh dipanggil untuk nota normal")
    pasang_post(monkeypatch, tidak_boleh_dipanggil)
    r = client.post("/explain-anomaly", json=NOTA_NORMAL)
    assert r.status_code == 200
    assert r.json()["sumber_penjelasan"] == "tidak_perlu"
    assert r.json()["is_anomaly"] is False


def test_fallback_timeout(client, monkeypatch):
    def lambat(*a, **k):
        raise httpx.ReadTimeout("terlalu lama")
    pasang_post(monkeypatch, lambat)
    r = client.post("/explain-anomaly", json=NOTA_ANOMALI)
    d = r.json()
    assert r.status_code == 200
    assert d["sumber_penjelasan"] == "sederhana"
    assert d["kode_fallback"] == "TIMEOUT"
    assert "terlalu lama" in d["pesan_fallback"]
    assert "Rp320.000" in d["penjelasan"]              # berasal dari faktor_pemicu


def test_fallback_kuota_habis(client, monkeypatch):
    pasang_post(monkeypatch, lambda *a, **k: FakeResp(429, {"error": {"message": "quota"}}))
    d = client.post("/explain-anomaly", json=NOTA_ANOMALI).json()
    assert d["sumber_penjelasan"] == "sederhana"
    assert d["kode_fallback"] == "KUOTA_HABIS"
    assert "kuota" in d["pesan_fallback"].lower()


@pytest.mark.parametrize("status,kode", [(400, "KEY_DITOLAK"), (403, "KEY_DITOLAK"), (500, "ERROR_GEMINI"), (503, "ERROR_GEMINI")])
def test_fallback_error_http(client, monkeypatch, status, kode):
    pasang_post(monkeypatch, lambda *a, **k: FakeResp(status, {}))
    d = client.post("/explain-anomaly", json=NOTA_ANOMALI).json()
    assert d["sumber_penjelasan"] == "sederhana" and d["kode_fallback"] == kode


def test_fallback_tidak_bisa_terhubung(client, monkeypatch):
    def putus(*a, **k):
        raise httpx.ConnectError("tidak ada internet")
    pasang_post(monkeypatch, putus)
    d = client.post("/explain-anomaly", json=NOTA_ANOMALI).json()
    assert d["kode_fallback"] == "GAGAL_TERHUBUNG"


@pytest.mark.parametrize("resp,kode", [
    (FakeResp(200, {"candidates": []}), "RESPONS_KOSONG"),
    (FakeResp(200, {"promptFeedback": {"blockReason": "SAFETY"}}), "RESPONS_KOSONG"),
    (FakeResp(200, None), "RESPONS_KOSONG"),
    (gemini_ok("Jawaban tanpa format yang diminta."), "FORMAT_TIDAK_SESUAI"),
    (gemini_ok("Ringkasan: terpotong di teng", finish="MAX_TOKENS"), "JAWABAN_TERPOTONG"),
])
def test_fallback_jawaban_tidak_layak(client, monkeypatch, resp, kode):
    pasang_post(monkeypatch, lambda *a, **k: resp)
    d = client.post("/explain-anomaly", json=NOTA_ANOMALI).json()
    assert d["sumber_penjelasan"] == "sederhana" and d["kode_fallback"] == kode


def test_fallback_tanpa_api_key(client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    d = client.post("/explain-anomaly", json=NOTA_ANOMALI).json()
    assert d["sumber_penjelasan"] == "sederhana" and d["kode_fallback"] == "TIDAK_ADA_KEY"


def test_fallback_error_tak_terduga(client, monkeypatch):
    def meledak(*a, **k):
        raise RuntimeError("bug apa pun")
    pasang_post(monkeypatch, meledak)
    r = client.post("/explain-anomaly", json=NOTA_ANOMALI)
    assert r.status_code == 200
    assert r.json()["kode_fallback"] == "KESALAHAN_TAK_TERDUGA"


def test_prompt_berisi_fakta_dan_key_tidak_bocor(client, monkeypatch):
    tertangkap = {}

    def tangkap(url, headers=None, json=None, timeout=None):
        tertangkap.update(url=url, headers=headers, json=json, timeout=timeout)
        return gemini_ok(JAWABAN_BAGUS)
    pasang_post(monkeypatch, tangkap)
    client.post("/explain-anomaly", json=NOTA_ANOMALI)
    isi = tertangkap["json"]["contents"][0]["parts"][0]["text"]
    assert "SP-081" in isi and "Rp3.200.000" in isi and "Rp320.000" in isi
    assert "kunci-palsu" not in tertangkap["url"]       # key lewat header, bukan di URL
    assert tertangkap["headers"]["x-goog-api-key"] == "kunci-palsu-untuk-tes"
    assert tertangkap["timeout"] > 0


def test_data_tidak_valid_tetap_422(client):
    r = client.post("/explain-anomaly", json={"jam": "salah"})
    assert r.status_code == 422
    assert r.json()["error"]["kode"] == "DATA_TIDAK_VALID"


def test_predict_anomaly_lama_tidak_berubah(client):
    r = client.post("/predict-anomaly", json=NOTA_ANOMALI)
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"no_nota", "is_anomaly", "skor", "threshold", "flag_rugi", "faktor_pemicu", "model"}


def test_health_menampilkan_status_penjelas(client, monkeypatch):
    assert client.get("/health").json()["penjelas_ai_siap"] is True
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert client.get("/health").json()["penjelas_ai_siap"] is False
