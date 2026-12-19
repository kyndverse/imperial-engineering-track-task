"""Normalisasi teks: huruf besar-kecil, spasi berlebih, dan spasi tak terlihat."""

import re
import unicodedata

LAYANAN_RESMI = (
    "Pendaftaran",
    "Laboratorium",
    "Radiologi",
    "Farmasi",
    "Konsultasi Umum",
    "Fisioterapi",
)

_KUNCI_LAYANAN = {nama.casefold(): nama for nama in LAYANAN_RESMI}


def rapikan(teks: str | None) -> str:
    """NFKC, buang karakter format (U+200B, U+FEFF, dst.), satukan spasi, trim."""
    if teks is None:
        return ""
    teks = unicodedata.normalize("NFKC", teks)
    teks = "".join(c for c in teks if unicodedata.category(c) != "Cf")
    return re.sub(r"\s+", " ", teks).strip()


def normalisasi_layanan(teks: str | None) -> str:
    """Kembalikan ejaan resmi jika cocok (abaikan huruf besar-kecil), selain itu teks yang sudah dirapikan."""
    bersih = rapikan(teks)
    return _KUNCI_LAYANAN.get(bersih.casefold(), bersih)


def layanan_dikenal(nama: str) -> bool:
    return nama in LAYANAN_RESMI


def normalisasi_peserta(teks: str | None) -> str:
    return rapikan(teks).upper()


def normalisasi_id_kunjungan(teks: str | None) -> str:
    return rapikan(teks).upper()
