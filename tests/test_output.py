"""Cek OUTPUT.json yang di-commit: skema persis, invarian, dan sama dengan hasil program saat ini."""

import json

import pytest
from conftest import AKAR

from laporan.normalisasi import LAYANAN_RESMI
from laporan.proses import bangun_laporan

OUTPUT = AKAR / "OUTPUT.json"


@pytest.fixture(scope="module")
def lap():
    """Isi OUTPUT.json yang di-commit, dibaca sekali untuk semua tes di modul ini."""
    return json.loads(OUTPUT.read_text(encoding="utf-8"))


def _int(x):
    """True untuk bilangan bulat sungguhan. `bool` dikecualikan karena di Python True adalah int."""
    return isinstance(x, int) and not isinstance(x, bool)


def test_kunci_dan_tipe_persis(lap):
    assert list(lap) == ["baris_dibaca", "baris_dobel_dibuang", "kunjungan_valid", "peserta_unik",
                         "ditolak", "per_layanan", "per_tanggal"]
    for k in ["baris_dibaca", "baris_dobel_dibuang", "kunjungan_valid", "peserta_unik"]:
        assert _int(lap[k]), k
    for d in lap["ditolak"]:
        assert list(d) == ["id_kunjungan", "alasan"]
    for x in lap["per_layanan"]:
        assert list(x) == ["layanan", "kunjungan", "durasi_total_menit", "durasi_median_menit",
                           "biaya_total"]
        assert _int(x["kunjungan"]) and _int(x["durasi_total_menit"]) and _int(x["biaya_total"])
        assert isinstance(x["durasi_median_menit"], (int, float))
    for t in lap["per_tanggal"]:
        assert list(t) == ["tanggal", "kunjungan"] and _int(t["kunjungan"])


def test_invarian(lap):
    assert lap["baris_dibaca"] == lap["kunjungan_valid"] + len(lap["ditolak"]) + lap["baris_dobel_dibuang"]
    assert sum(x["kunjungan"] for x in lap["per_layanan"]) == lap["kunjungan_valid"]
    assert sum(t["kunjungan"] for t in lap["per_tanggal"]) == lap["kunjungan_valid"]


def test_urutan_dan_isi(lap):
    ids = [d["id_kunjungan"] for d in lap["ditolak"]]
    assert ids == sorted(ids) and len(ids) == len(set(ids))
    nama = [x["layanan"] for x in lap["per_layanan"]]
    assert nama == sorted(nama) and set(nama) <= set(LAYANAN_RESMI)
    tgl = [t["tanggal"] for t in lap["per_tanggal"]]
    assert tgl == sorted(tgl)


def test_angka_kunci_data_asli(lap):
    assert lap["baris_dibaca"] == 297  # 300 baris fisik, 3 catatan multi-baris
    assert lap["baris_dobel_dibuang"] == 17
    alasan = {d["id_kunjungan"]: d["alasan"] for d in lap["ditolak"]}
    assert alasan["K-0214"] == "biaya_tidak_valid"  # versi terbaru biaya negatif
    assert "K-0063" not in alasan  # versi terbaru selesai terisi
    assert "K-0031" not in alasan and "K-0077" not in alasan  # tampak negatif jika offset diabaikan
    assert alasan["K-0188"] == "durasi_negatif"
    assert alasan["K-0066"] == alasan["K-0175"] == "durasi_tidak_wajar"


def test_output_sesuai_program_saat_ini(lap):
    teks = (AKAR / "data" / "kunjungan.csv").read_text(encoding="utf-8")
    assert bangun_laporan(teks) == lap, "OUTPUT.json basi: jalankan ulang python -m laporan"
