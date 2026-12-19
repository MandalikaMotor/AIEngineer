from app import gemini_service
from app.config import get_settings
from app.exceptions import OCRError
from app.gemini_schema import HasilEkstraksi
from tests.conftest import PDF, PNG, hasil, nota


def _fake(monkeypatch, fn):
    monkeypatch.setattr(gemini_service, "extract_nota", fn)


def test_health_dan_root(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200


def test_ocr_json_sukses(client, monkeypatch):
    async def fake(data, mime, nama):
        return hasil(nota())
    _fake(monkeypatch, fake)
    r = client.post("/ocr-nota", files=[("files", ("n.png", PNG, "image/png"))])
    assert r.status_code == 200
    j = r.json()
    assert j["status"] == "sukses" and j["jumlah_nota"] == 1
    assert j["hasil"][0]["total"] == 80000 and j["hasil"][0]["perlu_diperiksa"] is False


def test_pdf_banyak_nota_dalam_satu_file(client, monkeypatch):
    async def fake(data, mime, nama):
        assert mime == "application/pdf"
        return hasil(nota(nomor_nota="1"), nota(nomor_nota="2", total=1))
    _fake(monkeypatch, fake)
    j = client.post("/ocr-nota", files=[("files", ("n.pdf", PDF, "application/pdf"))]).json()
    assert j["jumlah_nota"] == 2
    assert j["hasil"][1]["perlu_diperiksa"] is True


def test_bukan_nota(client, monkeypatch):
    async def fake(data, mime, nama):
        return HasilEkstraksi(adalah_nota=False, alasan_bukan_nota="Foto pemandangan", daftar_nota=[])
    _fake(monkeypatch, fake)
    r = client.post("/ocr-nota", files=[("files", ("n.png", PNG, "image/png"))])
    assert r.status_code == 422
    assert r.json()["galat"][0]["kode"] == "BUKAN_NOTA"
    assert r.json()["status"] == "gagal"


def test_format_tidak_didukung_tidak_memanggil_gemini(client, monkeypatch):
    async def fake(*a):
        raise AssertionError("tidak boleh dipanggil")
    _fake(monkeypatch, fake)
    r = client.post("/ocr-nota", files=[("files", ("x.jpg", b"MZ not an image", "image/jpeg"))])
    assert r.status_code == 415
    assert r.json()["galat"][0]["kode"] == "FORMAT_TIDAK_DIDUKUNG"


def test_file_kosong_dan_terlalu_besar(client):
    r = client.post("/ocr-nota", files=[("files", ("a.png", b"", "image/png"))])
    assert r.status_code == 400 and r.json()["galat"][0]["kode"] == "FILE_KOSONG"
    besar = PNG + b"0" * (1024 * 1024)
    r = client.post("/ocr-nota", files=[("files", ("a.png", besar, "image/png"))])
    assert r.status_code == 413


def test_tanpa_file_dan_terlalu_banyak(client):
    r = client.post("/ocr-nota")
    assert r.status_code == 422 and r.json()["galat"][0]["kode"] == "PERMINTAAN_TIDAK_VALID"
    f = [("files", (f"{i}.png", PNG, "image/png")) for i in range(4)]
    r = client.post("/ocr-nota", files=f)
    assert r.status_code == 400 and r.json()["galat"][0]["kode"] == "TERLALU_BANYAK_FILE"


def test_sebagian_berhasil(client, monkeypatch):
    async def fake(data, mime, nama):
        if nama == "buruk.png":
            raise OCRError(429, "KUOTA_GEMINI_HABIS", "kuota habis")
        return hasil(nota())
    _fake(monkeypatch, fake)
    f = [("files", ("bagus.png", PNG, "image/png")), ("files", ("buruk.png", PNG, "image/png"))]
    r = client.post("/ocr-nota", files=f)
    j = r.json()
    assert r.status_code == 200 and j["status"] == "sebagian"
    assert j["jumlah_file_gagal"] == 1 and j["galat"][0]["kode"] == "KUOTA_GEMINI_HABIS"


def test_kuota_semua_gagal_mengembalikan_429(client, monkeypatch):
    async def fake(*a):
        raise OCRError(429, "KUOTA_GEMINI_HABIS", "kuota habis")
    _fake(monkeypatch, fake)
    r = client.post("/ocr-nota", files=[("files", ("a.png", PNG, "image/png"))])
    assert r.status_code == 429


def test_error_tak_terduga_tidak_bocor(client, monkeypatch):
    async def fake(*a):
        raise RuntimeError("rahasia internal")
    _fake(monkeypatch, fake)
    r = client.post("/ocr-nota", files=[("files", ("a.png", PNG, "image/png"))])
    assert r.status_code == 500
    assert "rahasia" not in r.text


def test_csv_endpoint(client, monkeypatch):
    async def fake(*a):
        return hasil(nota())
    _fake(monkeypatch, fake)
    r = client.post("/ocr-nota/csv", files=[("files", ("a.png", PNG, "image/png"))])
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    assert r.headers["x-jumlah-nota"] == "1"
    assert len(r.content.decode("utf-8-sig").strip().splitlines()) == 3


def test_csv_semua_gagal_mengembalikan_json(client):
    r = client.post("/ocr-nota/csv", files=[("files", ("a.png", b"zzz", "image/png"))])
    assert r.status_code == 415 and r.json()["status"] == "gagal"


def test_export_csv_dari_json_terkoreksi(client):
    body = {"hasil": [{"nama_file": "a.jpg", "total": 5000,
                       "items": [{"nama_item": "Busi", "qty": 1, "harga_satuan": 5000, "subtotal": 5000}]}]}
    r = client.post("/export-csv", json=body)
    assert r.status_code == 200 and "Busi" in r.content.decode("utf-8-sig")
    assert client.post("/export-csv", json={"hasil": []}).status_code == 422


def test_api_key_wajib_jika_diatur(client, monkeypatch):
    monkeypatch.setenv("APP_API_KEY", "rahasia123")
    get_settings.cache_clear()
    f = [("files", ("a.png", PNG, "image/png"))]
    assert client.post("/ocr-nota", files=f).status_code == 401
    assert client.post("/ocr-nota", files=f, headers={"X-API-Key": "salah"}).status_code == 401
    assert client.get("/health").status_code == 200  # health tetap publik
