from decimal import Decimal

import pytest

from laporan.biaya import biaya_valid, parse_biaya


@pytest.mark.parametrize(
    "teks,nilai",
    [
        ("125000", 125000),
        ("Rp 150.000", 150000),
        ("Rp169.500", 169500),
        ("137.500", 137500),  # titik selalu pemisah ribuan, bukan desimal
        ("175.000,00", 175000),
        ("82.500,50", Decimal("82500.50")),
        ("1.250.000.000", 1250000000),
        ("-150000", -150000),
        ("rp 20.000", 20000),
        ("0", 0),
        ("1,000", 1),  # koma = desimal menurut spesifikasi, walau mungkin maksudnya seribu
    ],
)
def test_parse_biaya(teks, nilai):
    assert parse_biaya(teks) == Decimal(nilai)


@pytest.mark.parametrize("teks", ["gratis", "", "Rp", "12.34", "1.2345", "abc123", None])
def test_bukan_angka(teks):
    assert parse_biaya(teks) is None


def test_batas_biaya():
    assert biaya_valid(Decimal("50000000"))
    assert not biaya_valid(Decimal("50000001"))
    assert biaya_valid(Decimal("0"))
    assert not biaya_valid(Decimal("-1"))
    assert not biaya_valid(None)
