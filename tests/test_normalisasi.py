import pytest

from laporan.normalisasi import normalisasi_layanan, normalisasi_peserta


@pytest.mark.parametrize(
    "teks,hasil",
    [
        ("Farmasi ", "Farmasi"),
        ("Farmasi\u200b", "Farmasi"),  # spasi tak terlihat (K-0018)
        ("\u200bLaboratorium", "Laboratorium"),  # K-0121
        ("  Radiologi", "Radiologi"),
        ("RADIOLOGI ", "Radiologi"),
        ("konsultasi  umum", "Konsultasi Umum"),  # spasi ganda (K-0167)
        ("KONSULTASI\u00a0UMUM", "Konsultasi Umum"),  # spasi tak putus
        ("\ufeffpendaftaran", "Pendaftaran"),
        ("Parkir", "Parkir"),  # tetap tidak dikenal
    ],
)
def test_layanan(teks, hasil):
    assert normalisasi_layanan(teks) == hasil


@pytest.mark.parametrize("teks", [" P-0024", "P-0024 ", "p-0024", "p-0024\u200b"])
def test_peserta(teks):
    assert normalisasi_peserta(teks) == "P-0024"
