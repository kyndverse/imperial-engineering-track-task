"""Jalankan semua kasus di data/contoh_tes.json (hanya kunci yang disebut di `harapan`)."""

import json

import pytest
from conftest import AKAR

from laporan.proses import bangun_laporan

KASUS = json.loads((AKAR / "data" / "contoh_tes.json").read_text(encoding="utf-8"))["kasus"]

SALAH_DI_CONTOH = {
    "lintas zona": (
        "Contoh tes salah: 09:00+08:00 sampai 09:30+07:00 adalah 01:00Z sampai 02:30Z = 90 menit, "
        "bukan 30. Spesifikasi: offset di teks yang berlaku. Lihat README."
    ),
}


def _param(k):
    """Bungkus satu kasus jadi pytest.param dengan nama kasus sebagai id.

    Kasus yang harapannya salah di contoh_tes.json ditandai xfail(strict=True):
    tes akan *gagal* bila suatu saat hasilnya cocok, supaya perubahan perilaku
    tidak lewat tanpa disadari.
    """
    marks = []
    if k["nama"] in SALAH_DI_CONTOH:
        marks.append(pytest.mark.xfail(reason=SALAH_DI_CONTOH[k["nama"]], strict=True))
    return pytest.param(k, id=k["nama"], marks=marks)


@pytest.mark.parametrize("kasus", [_param(k) for k in KASUS])
def test_contoh(kasus):
    lap = bangun_laporan(kasus["csv"])
    for kunci, harapan in kasus["harapan"].items():
        assert lap[kunci] == harapan, kunci


def test_lintas_zona_menurut_spesifikasi():
    """Versi yang benar dari kasus 'lintas zona': 90 menit."""
    (k,) = [k for k in KASUS if k["nama"] == "lintas zona"]
    lap = bangun_laporan(k["csv"])
    assert lap["per_layanan"][0]["durasi_total_menit"] == 90
