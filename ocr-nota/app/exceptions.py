"""Exception khusus layanan OCR Nota.

Setiap error membawa kode HTTP, kode mesin (untuk dibaca backend) dan pesan
berbahasa Indonesia (untuk ditampilkan ke pengguna).
"""


class OCRError(Exception):
    def __init__(self, status_code: int, kode: str, pesan: str):
        super().__init__(pesan)
        self.status_code = status_code
        self.kode = kode
        self.pesan = pesan
