from app.csv_utils import KOLOM, buat_csv
from app.schemas import ItemNota, NotaResult


def test_satu_baris_per_item_dan_bom():
    n = NotaResult(
        nama_file="a.jpg", nomor_nota="1", total=80000,
        items=[ItemNota(nama_item="Oli", qty=2.0, harga_satuan=40000, subtotal=80000),
               ItemNota(nama_item="Jasa", qty=1, harga_satuan=0, subtotal=0)],
    )
    teks = buat_csv([n]).decode("utf-8")
    assert teks.startswith("\ufeff")
    baris = teks.strip().split("\r\n")
    assert len(baris) == 3  # header + 2 item
    assert baris[0].lstrip("\ufeff").split(",") == KOLOM
    assert ",2,40000,80000," in baris[1]  # qty 2.0 ditulis "2"


def test_nota_tanpa_item_tetap_satu_baris():
    n = NotaResult(nama_file="a.jpg", total=1000, perlu_diperiksa=True, peringatan=["x", "y"])
    baris = buat_csv([n]).decode().strip().split("\r\n")
    assert len(baris) == 2
    assert "ya" in baris[1] and "x | y" in baris[1]


def test_csv_injection_diamankan():
    n = NotaResult(nama_file="a.jpg", nama_pelanggan="=HYPERLINK(\"http://x\")",
                   items=[ItemNota(nama_item="+cmd|' /C calc'!A0")])
    teks = buat_csv([n]).decode()
    assert "'=HYPERLINK" in teks
    assert "'+cmd" in teks
