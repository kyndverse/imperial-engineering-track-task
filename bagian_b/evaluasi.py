"""Ukur hasil ekstraksi terhadap data/catatan_label.jsonl.

Pemakaian:
    python -m bagian_b.evaluasi
"""

import argparse
from pathlib import Path

from .ekstrak import baca_jsonl, ekstrak

ATRIBUT = ("waktu_tunggu_menit", "topik", "minta_dihubungi")


def evaluasi(catatan: list[dict], label: list[dict]) -> dict:
    """Bandingkan prediksi dengan label untuk catatan yang berlabel.

    Args:
        catatan: Semua catatan (`id_catatan`, `teks`).
        label: Catatan berlabel (`id_catatan` dan tiga atribut).

    Returns:
        Dict berisi:
          - `n`: jumlah catatan berlabel;
          - `benar`: {atribut: jumlah prediksi yang tepat};
          - `semua_benar`: jumlah catatan yang ketiga atributnya tepat;
          - `salah`: daftar (id, atribut, prediksi, label, teks) untuk analisis.
    """
    teks = {c["id_catatan"]: c for c in catatan}
    benar = dict.fromkeys(ATRIBUT, 0)
    semua_benar = 0
    salah = []
    for lab in label:
        c = teks[lab["id_catatan"]]
        pred = ekstrak(c)
        ok_semua = True
        for a in ATRIBUT:
            if pred[a] == lab[a]:
                benar[a] += 1
            else:
                ok_semua = False
                salah.append((lab["id_catatan"], a, pred[a], lab[a], c["teks"]))
        semua_benar += ok_semua
    return {"n": len(label), "benar": benar, "semua_benar": semua_benar, "salah": salah}


def main(argv=None) -> int:
    """Cetak akurasi per atribut dan daftar kesalahan ke stdout."""
    p = argparse.ArgumentParser(description="Evaluasi ekstraksi Bagian B.")
    p.add_argument("--catatan", default="data/catatan.jsonl")
    p.add_argument("--label", default="data/catatan_label.jsonl")
    args = p.parse_args(argv)

    h = evaluasi(baca_jsonl(Path(args.catatan)), baca_jsonl(Path(args.label)))
    n = h["n"]
    for a in ATRIBUT:
        print(f"{a:20s} {h['benar'][a]:2d}/{n} = {h['benar'][a] / n:.0%}")
    print(f"{'ketiganya benar':20s} {h['semua_benar']:2d}/{n} = {h['semua_benar'] / n:.0%}")
    if h["salah"]:
        print("\nKesalahan:")
        for id_, a, pred, lab, teks in h["salah"]:
            print(f"  {id_} {a}: prediksi={pred!r} label={lab!r} | {teks}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
