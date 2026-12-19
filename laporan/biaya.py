"""Parsing biaya rupiah: titik pemisah ribuan, koma pemisah desimal, boleh diawali `Rp`."""

import re
from decimal import Decimal

BIAYA_MAKS = Decimal("50000000")

# Dengan pemisah ribuan yang konsisten (1.250.000) atau tanpa pemisah (125000),
# lalu opsional desimal koma (,00).
_POLA = re.compile(r"^-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?$")


def parse_biaya(teks: str | None) -> Decimal | None:
    """Kembalikan nilai Decimal, atau None jika bukan angka."""
    if teks is None:
        return None
    t = re.sub(r"\s+", "", teks)
    t = re.sub(r"^(-?)rp\.?", r"\1", t, flags=re.IGNORECASE)
    if not _POLA.match(t):
        return None
    return Decimal(t.replace(".", "").replace(",", "."))


def biaya_valid(nilai: Decimal | None) -> bool:
    return nilai is not None and Decimal(0) <= nilai <= BIAYA_MAKS
