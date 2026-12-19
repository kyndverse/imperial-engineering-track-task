"""Parsing waktu dan zona waktu.

Aturan spesifikasi: jika teks waktu memuat offset atau `Z`, offset itu yang
berlaku. Jika tidak, pakai kolom `zona`. WIB = UTC+7, WITA = UTC+8, WIT = UTC+9.

Semua waktu yang keluar dari modul ini ber-zona (aware datetime). Akibatnya
perbandingan dan pengurangan selalu dihitung sebagai waktu absolut, walau
dua teks waktu memakai offset berbeda (misalnya K-0031: `+08:00` vs `+07:00`).
"""

import re
from datetime import datetime, timedelta, timezone

# Zona laporan: semua tanggal di laporan memakai WIB (keputusan D2 di README).
WIB = timezone(timedelta(hours=7), "WIB")

# Nama zona Indonesia -> selisih dari UTC.
_ZONA_NAMA = {
    "WIB": timedelta(hours=7),
    "WITA": timedelta(hours=8),
    "WIT": timedelta(hours=9),
}

# Bentuk offset yang diterima di kolom `zona`:
#   UTC+8, UTC+08:00, UTC+0800, GMT+7, +08:00, +8, -05:30
# Grup: (1) tanda, (2) jam, (3) menit (opsional).
_ZONA_OFFSET = re.compile(r"^(?:UTC|GMT)?\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?$", re.IGNORECASE)

# Bentuk tanggal-waktu lengkap seperti di spesifikasi:
#   2027-03-02 08:15:00 | 2027-03-02T08:15:00+08:00 | 2027-03-02T08:15:00Z
# Sengaja ketat: teks setengah jadi seperti "2027-03-02" (tanpa jam) ditolak,
# supaya tidak diam-diam dianggap tengah malam oleh `fromisoformat`.
# Dipakai juga oleh `proses.validasi` untuk memutuskan `selesai_kosong`.
_POLA_WAKTU = re.compile(
    r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$",
    re.IGNORECASE,
)


def parse_zona(teks: str | None) -> timezone | None:
    """Ubah isi kolom `zona` menjadi objek `timezone`.

    Args:
        teks: Isi kolom `zona`, misalnya `WIB`, `wita`, `UTC+8`, `+08:00`.

    Returns:
        `timezone` dengan offset yang sesuai, atau `None` jika teks kosong
        atau tidak dikenal (misalnya "Jakarta", atau offset di luar
        -14..+14 jam). Pemanggil memutuskan apa artinya `None`. Di
        `proses.validasi` hasilnya alasan `lainnya`, tetapi hanya bila teks
        waktunya juga tanpa offset.

    Contoh:
        >>> parse_zona("WITA").utcoffset(None)
        datetime.timedelta(seconds=28800)
    """
    if teks is None:
        return None
    teks = teks.strip()
    if not teks:
        return None

    # 1. Nama zona Indonesia (tidak peka huruf besar-kecil).
    if teks.upper() in _ZONA_NAMA:
        return timezone(_ZONA_NAMA[teks.upper()])
    if teks.upper() in ("UTC", "GMT", "Z"):
        return timezone.utc

    # 2. Offset numerik.
    m = _ZONA_OFFSET.match(teks)
    if not m:
        return None
    tanda, jam, menit = m.group(1), int(m.group(2)), int(m.group(3) or 0)
    if jam > 14 or menit >= 60:  # di luar rentang offset yang ada di dunia nyata
        return None
    delta = timedelta(hours=jam, minutes=menit)
    return timezone(-delta if tanda == "-" else delta)


def parse_waktu(teks: str | None, zona: timezone | None) -> datetime | None:
    """Ubah teks waktu menjadi datetime ber-zona.

    Urutan prioritas zona (sesuai spesifikasi):
      1. Offset atau `Z` di dalam teks, jika ada.
      2. Jika tidak ada, `zona` dari kolom `zona` (hasil `parse_zona`).

    Args:
        teks: Teks waktu dari CSV (`mulai`, `selesai`, atau `diperbarui_pada`).
        zona: Zona cadangan untuk teks tanpa offset. Boleh `None`.

    Returns:
        Datetime ber-zona, atau `None` jika:
          - teks kosong, `-`, `NULL`, atau bukan tanggal-waktu lengkap;
          - tanggal tidak ada di kalender (misalnya bulan 13);
          - teks tanpa offset dan `zona` juga `None`.

    Contoh:
        >>> parse_waktu("2027-03-03T06:14:48Z", parse_zona("WITA")).utcoffset()
        datetime.timedelta(0)
    """
    if teks is None:
        return None
    teks = teks.strip()
    if not _POLA_WAKTU.match(teks):
        return None
    try:
        # Python >= 3.11 menerima pemisah spasi dan akhiran `Z`, tetapi tidak `z`
        # atau `t` kecil. Teks sudah lolos `_POLA_WAKTU`, jadi huruf yang ada hanya
        # T dan Z; upper() aman. `z` kecil = UTC (keputusan bersama, sesuai ISO 8601).
        dt = datetime.fromisoformat(teks.upper())
    except ValueError:
        return None  # bentuknya benar tetapi nilainya mustahil, mis. 2027-02-30 atau jam 25
    if dt.tzinfo is None:
        if zona is None:
            return None
        dt = dt.replace(tzinfo=zona)  # tempelkan zona tanpa menggeser jam
    return dt


def adalah_waktu(teks: str | None) -> bool:
    """True jika teks adalah tanggal-waktu yang sah, apa pun zonanya.

    Berbeda dari `parse_waktu(...) is not None`: teks tanpa offset yang zonanya
    tidak dikenal tetap dianggap waktu di sini. Dipakai `proses.validasi` untuk
    memisahkan `selesai_kosong` ("bukan waktu") dari `lainnya` (zona tidak dikenal).

    Contoh:
        >>> adalah_waktu("2027-03-02 08:00:00")
        True
        >>> adalah_waktu("2027-02-30 09:00:00")  # tanggal tidak ada di kalender
        False
        >>> adalah_waktu("NULL")
        False
    """
    return parse_waktu(teks, timezone.utc) is not None
