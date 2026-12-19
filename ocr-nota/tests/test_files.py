from app.files import bersihkan_nama, deteksi_mime


def test_deteksi_mime():
    assert deteksi_mime(b"%PDF-1.4xxx") == "application/pdf"
    assert deteksi_mime(b"\xff\xd8\xff\xe0abc") == "image/jpeg"
    assert deteksi_mime(b"\x89PNG\r\n\x1a\nabc") == "image/png"
    assert deteksi_mime(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert deteksi_mime(b"MZ\x90\x00 exe") is None


def test_bersihkan_nama():
    assert bersihkan_nama("../../etc/passwd") == "passwd"
    assert bersihkan_nama(None) == "tanpa-nama"
    assert bersihkan_nama("C:\\x\\nota.jpg") == "nota.jpg"
