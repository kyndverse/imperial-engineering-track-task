"""Parsing biaya rupiah.

Spesifikasi: titik adalah pemisah ribuan, koma adalah pemisah desimal, boleh
diawali `Rp`. Nilai dihitung dengan `Decimal`, bukan float, supaya
penjumlahan rupiah tidak terkena galat pembulatan.
"""

import re
from decimal import Decimal

# Batas atas biaya yang masih sah (inklusif). Di atasnya: biaya_tidak_valid.
BIAYA_MAKS = Decimal("50000000")

# Angka rupiah yang diterima, setelah `Rp` dan spasi dibuang:
#   -?                      tanda minus opsional (diterima agar bisa ditolak sebagai "negatif")
#   \d{1,3}(\.\d{3})+       dengan pemisah ribuan konsisten: 1.250.000
#   | \d+                   atau tanpa pemisah: 125000
#   (,\d+)?                 desimal koma opsional: ,00
# Contoh yang tidak cocok: "12.34" (kelompok titik bukan 3 digit), "gratis".
_POLA = re.compile(r"^-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?$")


def parse_biaya(teks: str | None) -> Decimal | None:
    """Ubah teks biaya menjadi angka.

    Args:
        teks: Isi kolom `biaya`, misalnya `Rp 150.000`, `137.500`,
            `175.000,00`, `-150000`.

    Returns:
        Nilai `Decimal` (boleh negatif atau sangat besar; batasnya dicek
        `biaya_valid`), atau `None` jika teks bukan angka (`gratis`,
        kosong, format titik yang tidak berkelompok tiga digit).

    Contoh:
        >>> parse_biaya("Rp 150.000")
        Decimal('150000')
        >>> parse_biaya("175.000,00")
        Decimal('175000.00')
        >>> parse_biaya("gratis") is None
        True
    """
    if teks is None:
        return None
    t = re.sub(r"\s+", "", teks)  # "Rp 150.000" -> "Rp150.000"
    t = re.sub(r"^(-?)rp\.?", r"\1", t, flags=re.IGNORECASE)  # buang "Rp"/"Rp.", jaga tanda minus
    if not _POLA.match(t):
        return None
    # "1.250.000,50" -> "1250000.50"
    return Decimal(t.replace(".", "").replace(",", "."))


def biaya_valid(nilai: Decimal | None) -> bool:
    """True jika biaya sah: berupa angka, tidak negatif, dan paling besar Rp50.000.000.

    `None` (bukan angka), nilai negatif, dan nilai di atas batas menghasilkan
    False, sehingga baris ditolak sebagai `biaya_tidak_valid`. Biaya 0 sah.
    """
    return nilai is not None and Decimal(0) <= nilai <= BIAYA_MAKS
