"""CLI untuk uji lokal tanpa menjalankan server.

Contoh:
    python -m scripts.ocr_cli nota1.jpg nota2.pdf -o hasil.csv
"""
import argparse
import asyncio
import io
import sys
from pathlib import Path

from starlette.datastructures import UploadFile

from app.config import get_settings
from app.csv_utils import buat_csv
from app.service import proses_banyak


async def _main(paths: list[Path], out: Path) -> int:
    uploads = [UploadFile(file=io.BytesIO(p.read_bytes()), filename=p.name) for p in paths]
    resp, _ = await proses_banyak(uploads, get_settings())
    for g in resp.galat:
        print(f"[GAGAL] {g.nama_file}: {g.kode} - {g.pesan}", file=sys.stderr)
    if resp.hasil:
        out.write_bytes(buat_csv(resp.hasil))
        print(f"{resp.jumlah_nota} nota ditulis ke {out}")
        for n in resp.hasil:
            if n.perlu_diperiksa:
                print(f"[PERIKSA] {n.nama_file} / {n.nomor_nota}: {'; '.join(n.peringatan)}")
        return 0
    return 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="OCR nota ke CSV (lokal)")
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("-o", "--output", type=Path, default=Path("hasil_ocr_nota.csv"))
    a = ap.parse_args()
    sys.exit(asyncio.run(_main(a.files, a.output)))
