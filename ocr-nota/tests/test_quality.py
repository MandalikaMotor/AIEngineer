from app.quality import periksa_nota
from app.schemas import ItemNota, NotaResult


def _n(**kw):
    dasar = dict(nama_file="a", tanggal="2026-12-01", total=80000, subtotal=80000,
                 items=[ItemNota(nama_item="A", qty=1, harga_satuan=50000, subtotal=50000),
                        ItemNota(nama_item="B", qty=1, harga_satuan=30000, subtotal=30000)])
    dasar.update(kw)
    return NotaResult(**dasar)


def test_nota_konsisten_tanpa_peringatan():
    assert periksa_nota(_n()) == []


def test_total_tidak_cocok():
    assert any("Total nota" in w for w in periksa_nota(_n(total=90000)))


def test_diskon_dihitung():
    assert periksa_nota(_n(diskon=10000, total=70000)) == []


def test_qty_kali_harga_salah():
    n = _n(items=[ItemNota(nama_item="A", qty=2, harga_satuan=50000, subtotal=50000)],
           subtotal=50000, total=50000)
    assert any("Item 1" in w for w in periksa_nota(n))


def test_field_hilang():
    w = periksa_nota(NotaResult(nama_file="a"))
    assert len(w) == 3
