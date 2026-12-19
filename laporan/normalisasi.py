"""Normalisasi teks (aturan 1 SPEC-LAPORAN).

Nama layanan dan `id_peserta` dirapikan sebelum dipakai: abaikan huruf
besar-kecil dan spasi berlebih, termasuk spasi tak terlihat. Kode peserta
ditulis huruf besar.
"""

import re
import unicodedata

# Daftar resmi layanan menurut spesifikasi, dengan ejaan yang dipakai di laporan.
LAYANAN_RESMI = (
    "Pendaftaran",
    "Laboratorium",
    "Radiologi",
    "Farmasi",
    "Konsultasi Umum",
    "Fisioterapi",
)

# Kunci pencarian tanpa memedulikan huruf besar-kecil: "konsultasi umum" -> "Konsultasi Umum".
_KUNCI_LAYANAN = {nama.casefold(): nama for nama in LAYANAN_RESMI}


def rapikan(teks: str | None) -> str:
    """Bersihkan teks dari spasi berlebih dan karakter tak terlihat.

    Langkahnya:
      1. NFKC: menyeragamkan bentuk Unicode, misalnya spasi tak putus (U+00A0)
         menjadi spasi biasa.
      2. Buang karakter kategori `Cf` (format), yaitu zero-width space U+200B
         dan BOM U+FEFF. Karakter ini tidak terlihat di layar tetapi membuat
         "Farmasi" != "Farmasi\u200b" (kasus K-0018, K-0121).
      3. Satukan semua whitespace berurutan menjadi satu spasi, lalu trim.

    Args:
        teks: Teks mentah dari CSV. `None` diperlakukan sebagai teks kosong.

    Returns:
        Teks bersih. Huruf besar-kecil tidak diubah.

    Contoh:
        >>> rapikan("  konsultasi  umum\u200b ")
        'konsultasi umum'
    """
    if teks is None:
        return ""
    teks = unicodedata.normalize("NFKC", teks)
    teks = "".join(c for c in teks if unicodedata.category(c) != "Cf")
    return re.sub(r"\s+", " ", teks).strip()


def normalisasi_layanan(teks: str | None) -> str:
    """Petakan nama layanan mentah ke ejaan resmi.

    Pencocokan tidak memedulikan huruf besar-kecil, setelah teks dirapikan.
    Nama yang tidak ada di daftar resmi (misalnya "Parkir") dikembalikan apa
    adanya dalam bentuk rapi, supaya nanti ditolak sebagai
    `layanan_tidak_dikenal`, bukan hilang diam-diam.

    Contoh:
        >>> normalisasi_layanan("RADIOLOGI ")
        'Radiologi'
        >>> normalisasi_layanan("Parkir")
        'Parkir'
    """
    bersih = rapikan(teks)
    return _KUNCI_LAYANAN.get(bersih.casefold(), bersih)


def layanan_dikenal(nama: str) -> bool:
    """True jika `nama` (hasil `normalisasi_layanan`) ada di daftar resmi."""
    return nama in LAYANAN_RESMI


def normalisasi_peserta(teks: str | None) -> str:
    """Rapikan kode peserta dan jadikan huruf besar.

    Contoh: " p-0024\u200b" -> "P-0024". Hasilnya dipakai untuk
    menghitung `peserta_unik`, jadi variasi penulisan tidak dihitung dobel.
    """
    return rapikan(teks).upper()


def normalisasi_id_kunjungan(teks: str | None) -> str:
    """Rapikan kode kunjungan dan jadikan huruf besar.

    Spesifikasi tidak menyebut normalisasi `id_kunjungan`. Tetap dilakukan
    supaya " k-0001 " dan "K-0001" dikenali sebagai kunjungan yang sama saat
    pengecekan dobel.
    """
    return rapikan(teks).upper()
