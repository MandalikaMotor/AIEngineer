import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.gemini_schema import HasilEkstraksi, ItemGemini, NotaGemini

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
PDF = b"%PDF-1.7\n" + b"0" * 64


def item(nama="Ganti oli", jenis="suku_cadang", qty=1, harga=50000, sub=50000):
    return ItemGemini(nama_item=nama, jenis_item=jenis, qty=qty, harga_satuan=harga, subtotal=sub)


def nota(**kw):
    dasar = dict(
        nama_usaha="Mandalika Motor", nomor_nota="INV-001", tanggal="2026-12-01",
        nama_pelanggan="Budi", plat_nomor="B 1234 XYZ", metode_pembayaran="tunai",
        items=[item(), item("Servis ringan", "jasa", 1, 30000, 30000)],
        subtotal=80000, diskon=None, pajak=None, total=80000, catatan=None,
    )
    dasar.update(kw)
    return NotaGemini(**dasar)


def hasil(*notas):
    return HasilEkstraksi(adalah_nota=True, alasan_bukan_nota=None, daftar_nota=list(notas))


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    monkeypatch.setenv("APP_API_KEY", "")
    monkeypatch.setenv("MAX_FILE_MB", "1")
    monkeypatch.setenv("MAX_FILES", "3")
    get_settings.cache_clear()
    from app.main import app
    yield TestClient(app)
    get_settings.cache_clear()
