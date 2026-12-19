"""Parsing waktu dan zona waktu.

Aturan spesifikasi: jika teks waktu memuat offset atau `Z`, offset itu yang
berlaku. Jika tidak, pakai kolom `zona`.
"""

import re
from datetime import datetime, timedelta, timezone

WIB = timezone(timedelta(hours=7), "WIB")

_ZONA_NAMA = {
    "WIB": timedelta(hours=7),
    "WITA": timedelta(hours=8),
    "WIT": timedelta(hours=9),
}

# UTC+8, UTC+08:00, UTC+0800, +08:00, +8, -05:30
_ZONA_OFFSET = re.compile(r"^(?:UTC|GMT)?\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?$", re.IGNORECASE)

# Hanya terima bentuk tanggal-waktu lengkap seperti di spesifikasi, supaya
# teks setengah jadi (mis. "2027-03-02") tidak diam-diam dianggap tengah malam.
_POLA_WAKTU = re.compile(
    r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$",
    re.IGNORECASE,
)


def parse_zona(teks: str | None) -> timezone | None:
    """`WIB`/`WITA`/`WIT`, `UTC+8`, `+08:00` -> timezone. Tidak dikenal -> None."""
    if teks is None:
        return None
    teks = teks.strip()
    if not teks:
        return None
    if teks.upper() in _ZONA_NAMA:
        return timezone(_ZONA_NAMA[teks.upper()])
    if teks.upper() in ("UTC", "GMT", "Z"):
        return timezone.utc
    m = _ZONA_OFFSET.match(teks)
    if not m:
        return None
    tanda, jam, menit = m.group(1), int(m.group(2)), int(m.group(3) or 0)
    if jam > 14 or menit >= 60:
        return None
    delta = timedelta(hours=jam, minutes=menit)
    return timezone(-delta if tanda == "-" else delta)


def parse_waktu(teks: str | None, zona: timezone | None) -> datetime | None:
    """Kembalikan datetime ber-zona, atau None jika teks bukan waktu
    (kosong, `-`, `NULL`, format lain) atau tidak ada zona yang bisa dipakai."""
    if teks is None:
        return None
    teks = teks.strip()
    if not _POLA_WAKTU.match(teks):
        return None
    try:
        dt = datetime.fromisoformat(teks)
    except ValueError:
        return None
    if dt.tzinfo is None:
        if zona is None:
            return None
        dt = dt.replace(tzinfo=zona)
    return dt
