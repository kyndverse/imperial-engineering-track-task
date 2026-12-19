from datetime import timedelta

import pytest

from laporan.proses import durasi_menit
from laporan.waktu import WIB, parse_waktu, parse_zona


@pytest.mark.parametrize(
    "teks,jam",
    [("WIB", 7), ("WITA", 8), ("WIT", 9), ("wita", 8), ("UTC+8", 8), ("+08:00", 8),
     ("+09:00", 9), ("UTC+7", 7), (" WIT ", 9)],
)
def test_zona_dikenal(teks, jam):
    assert parse_zona(teks).utcoffset(None) == timedelta(hours=jam)


@pytest.mark.parametrize("teks", ["", None, "Jakarta", "UTC+99", "+7:99"])
def test_zona_tidak_dikenal(teks):
    assert parse_zona(teks) is None


def test_offset_di_teks_mengalahkan_kolom_zona():
    # Kolom zona WITA, tetapi teks memuat Z: Z yang berlaku.
    dt = parse_waktu("2027-03-03T06:14:48Z", parse_zona("WITA"))
    assert dt.utcoffset() == timedelta(0)


def test_tanpa_offset_pakai_kolom_zona():
    dt = parse_waktu("2027-03-02 08:15:00", parse_zona("WITA"))
    assert dt.utcoffset() == timedelta(hours=8)


@pytest.mark.parametrize("teks", ["", " ", "-", "NULL", "2027-03-02", "kemarin", "2027-13-02 08:00:00"])
def test_bukan_waktu(teks):
    assert parse_waktu(teks, parse_zona("WIB")) is None


def test_tanpa_offset_dan_zona_tidak_dikenal():
    assert parse_waktu("2027-03-02 08:15:00", None) is None


def _d(a, b, zona="WIB"):
    """Durasi (menit, dibulatkan ke atas) antara teks waktu `a` dan `b` dengan kolom zona `zona`."""
    z = parse_zona(zona)
    return durasi_menit(parse_waktu(a, z), parse_waktu(b, z))


def test_durasi_dibulatkan_ke_atas():
    # Spesifikasi menulis "12 menit" untuk contoh ini; aturan "ke atas" menghasilkan 13 (keputusan D3).
    assert _d("2027-03-02 08:00:00", "2027-03-02 08:12:40") == 13


def test_durasi_tepat_menit_tidak_naik():
    assert _d("2027-03-02 08:00:00", "2027-03-02 08:30:00") == 30


def test_durasi_satu_detik_jadi_satu_menit():
    assert _d("2027-03-02 08:00:00", "2027-03-02 08:00:01") == 1


def test_durasi_nol():
    assert _d("2027-03-02 08:00:00", "2027-03-02 08:00:00") == 0


def test_durasi_lintas_zona_campuran():
    # K-0031: kalau dibaca naif tampak negatif, padahal 26 menit.
    assert _d("2027-03-03T10:10:12+08:00", "2027-03-03T09:35:40+07:00", "WITA") == 26
    # K-0014: mulai pakai Z, selesai naif WIB.
    assert _d("2027-03-04T10:51:28Z", "2027-03-04 18:09:43", "WIB") == 19


def test_tanggal_wib_bergeser_dari_jam_setempat():
    # K-0254: 00:05 WITA tanggal 7 = 23:05 WIB tanggal 6 (keputusan D2).
    dt = parse_waktu("2027-03-07 00:05:30", parse_zona("WITA"))
    assert dt.astimezone(WIB).date().isoformat() == "2027-03-06"
