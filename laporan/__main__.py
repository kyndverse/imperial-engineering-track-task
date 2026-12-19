"""Titik masuk baris perintah.

Pemakaian:
    python -m laporan data/kunjungan.csv -o OUTPUT.json
"""

import argparse
import json
import sys
from pathlib import Path

from .proses import bangun_laporan


def main(argv=None) -> int:
    """Baca CSV, bangun laporan, lalu tulis ke berkas JSON.

    Args:
        argv: Daftar argumen baris perintah. `None` berarti pakai `sys.argv`.
            Parameter ini ada supaya fungsi mudah dipanggil dari tes.

    Returns:
        Kode keluar proses (0 = sukses, 1 = berkas masukan tidak bisa dipakai).

    Ringkasan hitungan dicetak ke stderr, supaya stdout tetap bersih bila
    nanti dipakai di pipeline.
    """
    p = argparse.ArgumentParser(description="Buat laporan kunjungan dari CSV.")
    p.add_argument("csv", nargs="?", default="data/kunjungan.csv", help="berkas CSV masukan")
    p.add_argument("-o", "--output", default="OUTPUT.json", help="berkas JSON keluaran")
    args = p.parse_args(argv)

    teks = Path(args.csv).read_text(encoding="utf-8")
    try:
        laporan = bangun_laporan(teks)
    except ValueError as e:  # mis. kolom wajib tidak ada di baris judul
        print(f"Galat: {e}", file=sys.stderr)
        return 1
    # ensure_ascii=False: biarkan karakter non-ASCII apa adanya; indent=2: mudah dibaca dan di-diff.
    Path(args.output).write_text(
        json.dumps(laporan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"{args.output}: dibaca={laporan['baris_dibaca']} dobel={laporan['baris_dobel_dibuang']} "
        f"valid={laporan['kunjungan_valid']} ditolak={len(laporan['ditolak'])}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
