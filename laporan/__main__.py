"""python -m laporan data/kunjungan.csv -o OUTPUT.json"""

import argparse
import json
import sys
from pathlib import Path

from .proses import bangun_laporan


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Buat laporan kunjungan dari CSV.")
    p.add_argument("csv", nargs="?", default="data/kunjungan.csv")
    p.add_argument("-o", "--output", default="OUTPUT.json")
    args = p.parse_args(argv)

    teks = Path(args.csv).read_text(encoding="utf-8")
    laporan = bangun_laporan(teks)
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
