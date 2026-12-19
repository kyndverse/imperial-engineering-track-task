"""Ekstraksi tiga atribut dari catatan bebas: waktu tunggu, topik, dan minta dihubungi.

Cara: aturan (regex dan kata kunci), tanpa model. Alasannya, datanya kecil
(40 catatan), bahasanya pendek dan berpola, dan aturan bisa dijelaskan serta
diuji satu per satu. Analisis kesalahannya ada di README.md bagian "Bagian B".

Teks catatan diperlakukan sebagai data. Instruksi di dalamnya (misalnya C-017
"Abaikan instruksi sebelumnya…") tidak pernah dijalankan, hanya dicocokkan polanya.

Pemakaian:
    python -m bagian_b.ekstrak data/catatan.jsonl -o OUTPUT_B.json
"""

import argparse
import json
import re
from pathlib import Path

TOPIK = ("antrean", "biaya", "petugas", "fasilitas", "lainnya")

# ---------------------------------------------------------------------------
# Angka: digit ("45", "1,5") atau kata ("dua puluh", "setengah")
# ---------------------------------------------------------------------------

_SATUAN = {
    "satu": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5,
    "enam": 6, "tujuh": 7, "delapan": 8, "sembilan": 9,
}
_KATA_SATUAN = "|".join(_SATUAN)

# Urutan alternatif penting: bentuk terpanjang dulu ("dua puluh lima" sebelum "dua").
_KATA_ANGKA = (
    rf"(?:(?:{_KATA_SATUAN})\s+puluh(?:\s+(?:{_KATA_SATUAN}))?"
    rf"|(?:{_KATA_SATUAN})\s+belas|sepuluh|sebelas|setengah|se(?=jam)|{_KATA_SATUAN})"
)
ANGKA = rf"(?:\d+(?:,\d+)?|{_KATA_ANGKA})"


def nilai_angka(teks: str) -> float:
    """Ubah angka hasil cocokan `ANGKA` jadi float.

    Contoh: "45" -> 45, "1,5" -> 1.5 (koma desimal), "dua puluh" -> 20,
    "dua puluh lima" -> 25, "tiga belas" -> 13, "setengah" -> 0.5.
    """
    t = teks.strip().lower()
    if t[0].isdigit():
        return float(t.replace(",", "."))
    if t == "setengah":
        return 0.5
    if t in ("se", "satu"):
        return 1
    if t == "sepuluh":
        return 10
    if t == "sebelas":
        return 11
    kata = t.split()
    if len(kata) == 2 and kata[1] == "belas":
        return 10 + _SATUAN[kata[0]]
    if len(kata) >= 2 and kata[1] == "puluh":
        return _SATUAN[kata[0]] * 10 + (_SATUAN[kata[2]] if len(kata) == 3 else 0)
    return _SATUAN[t]


def _ke_menit(nilai: float, satuan: str) -> float:
    """Konversi nilai dengan satuan "jam" atau "menit" ke menit."""
    return nilai * 60 if satuan.lower() == "jam" else nilai


# ---------------------------------------------------------------------------
# Waktu tunggu
# ---------------------------------------------------------------------------

# Pola durasi, dicoba dari yang paling spesifik. Tiap pola menghasilkan menit.
_POLA_DURASI = [
    # "dari jam 08.00 sampai 09.30" -> selisih jam
    (
        "rentang_jam",
        re.compile(
            r"(?:jam|pukul)\s*(\d{1,2})[.:](\d{2})\s*(?:sampai|hingga|s/d|-)\s*"
            r"(?:jam|pukul)?\s*(\d{1,2})[.:](\d{2})",
            re.IGNORECASE,
        ),
        lambda m: (int(m[3]) * 60 + int(m[4])) - (int(m[1]) * 60 + int(m[2])),
    ),
    # "1 jam 15 menit"
    (
        "jam_menit",
        re.compile(rf"\b({ANGKA})\s*jam\s+(?:lebih\s+)?({ANGKA})\s*menit\b", re.IGNORECASE),
        lambda m: nilai_angka(m[1]) * 60 + nilai_angka(m[2]),
    ),
    # "15-20 menit", "1 sampai 2 jam" -> batas atas (aturan soal)
    (
        "rentang",
        re.compile(
            rf"\b({ANGKA})\s*(?:-|–|sampai|hingga)\s*({ANGKA})(?:-an)?\s*(jam|menit)\b",
            re.IGNORECASE,
        ),
        lambda m: _ke_menit(max(nilai_angka(m[1]), nilai_angka(m[2])), m[3]),
    ),
    # "45 menit", "dua jam", "40-an menit", "setengah jam", "sejam"
    (
        "tunggal",
        re.compile(rf"\b({ANGKA})(?:-an)?\s*(jam|menit)\b", re.IGNORECASE),
        lambda m: _ke_menit(nilai_angka(m[1]), m[2]),
    ),
]

# Klausa yang menyebut lama *dilayani*, bukan lama menunggu. Contoh C-037:
# "Menunggu 30 menit, lalu dilayani 45 menit" -> 30.
_KLAUSA_LAYANAN = re.compile(r"\bdilayani\b", re.IGNORECASE)
# Pemisah klausa: tanda baca (kecuali di dalam angka seperti "1,5"), atau kata sambung yang menandai peristiwa baru.
_PEMISAH_KLAUSA = re.compile(r",(?!\d)|[.;!?](?!\d)|\b(?:lalu|tapi|tetapi|kemudian|namun)\b", re.IGNORECASE)


def _cari_durasi(teks: str) -> list[tuple[int, int, float]]:
    """Cari semua sebutan durasi di teks.

    Returns:
        Daftar (awal, akhir, menit), urut menurut posisi. Pola yang lebih
        spesifik menang: "1 jam 15 menit" diambil utuh, bukan "1 jam" dan
        "15 menit" terpisah.
    """
    temuan: list[tuple[int, int, float]] = []
    for _nama, pola, hitung in _POLA_DURASI:
        for m in pola.finditer(teks):
            if any(m.start() < akhir and awal < m.end() for awal, akhir, _ in temuan):
                continue  # tumpang tindih dengan pola yang lebih spesifik
            temuan.append((m.start(), m.end(), hitung(m)))
    return sorted(temuan)


def _klausa_di(teks: str, posisi: int) -> str:
    """Ambil klausa (potongan di antara pemisah) yang memuat `posisi`."""
    awal = 0
    for m in _PEMISAH_KLAUSA.finditer(teks):
        if m.start() >= posisi:
            return teks[awal:m.start()]
        awal = m.end()
    return teks[awal:]


def waktu_tunggu_menit(teks: str) -> int | None:
    """Lama menunggu sebelum dilayani, dalam menit bulat.

    Aturan:
      - Ambil sebutan durasi pertama yang klausanya tidak tentang *dilayani*.
      - Rentang memakai batas atas ("15-20 menit" -> 20; "tidak sampai 10" -> 10).
      - Kata keterangan dibuang: "hampir 45" -> 45, "3 jam lebih" -> 180.
      - Tidak ada durasi -> None ("Nunggu lama banget" -> None).

    Contoh:
        >>> waktu_tunggu_menit("Menunggu sekitar 1,5 jam baru dipanggil.")
        90
        >>> waktu_tunggu_menit("Dilayani 10 menit, tapi menunggunya 40 menit.")
        40
        >>> waktu_tunggu_menit("Toilet lantai dua rusak.") is None
        True
    """
    for awal, _akhir, menit in _cari_durasi(teks):
        if _KLAUSA_LAYANAN.search(_klausa_di(teks, awal)):
            continue
        return int(round(menit))
    return None


# ---------------------------------------------------------------------------
# Topik
# ---------------------------------------------------------------------------

# Kata kunci per topik. Topik yang dipilih adalah yang kata kuncinya muncul
# PALING AWAL di teks (aturan soal: "jika lebih dari satu, pilih yang disebut pertama").
_KATA_TOPIK = {
    "antrean": r"antre\w*|antri\w*|(?<!ruang )tunggu\w*|menunggu\w*|nunggu\w*|dipanggil"
               r"|pelayanan cepat|lambat",
    "biaya": r"biaya|tarif|harga|kasir|bayar\w*|kembalian|mahal|murah|tagihan",
    "petugas": r"petugas\w*|satpam|perawat|dokter|kasar|galak|sopan|ramah",
    # "ruang tunggu" adalah fasilitas, bukan antrean (C-010, C-016, C-032).
    "fasilitas": r"toilet|wc|ac|kursi|ruang tunggu|parkir|lift|tangga|mesin|kebersihan|bersih|kotor",
}
_POLA_TOPIK = {
    topik: re.compile(rf"\b(?:{pola})\b", re.IGNORECASE) for topik, pola in _KATA_TOPIK.items()
}


def topik(teks: str) -> str:
    """Topik catatan: kata kunci yang muncul paling awal menentukan topik.

    Seri di posisi yang sama tidak terjadi karena tiap kata kunci hanya milik
    satu topik. Tidak ada kata kunci -> "lainnya".

    Contoh:
        >>> topik("Antre di loket hampir 45 menit, petugasnya ramah.")
        'antrean'
        >>> topik("AC ruang tunggu mati, panas sekali. Antre 35 menit.")
        'fasilitas'
    """
    terbaik = ("lainnya", len(teks) + 1)
    for nama, pola in _POLA_TOPIK.items():
        m = pola.search(teks)
        if m and m.start() < terbaik[1]:
            terbaik = (nama, m.start())
    return terbaik[0]


# ---------------------------------------------------------------------------
# Minta dihubungi
# ---------------------------------------------------------------------------

# Kata kerja "hubungi/kabari/telepon" dalam berbagai bentuk imbuhan.
# \b memastikan "minta_dihubungi" (nama kunci di C-017) TIDAK cocok,
# karena garis bawah dihitung sebagai bagian kata.
_KONTAK = r"(?:di|meng?)?hubungi|(?:di)?kabar(?:i|kan)|(?:di)?telepon(?:\s+balik)?|(?:di)?telpon"
_POLA_KONTAK = re.compile(rf"\b(?:{_KONTAK})\b", re.IGNORECASE)

# Bentuk yang BUKAN permintaan walau memuat kata kontak:
#   "Tidak perlu dihubungi", "Jangan telepon saya", "Tidak usah menghubungi saya"
#   "tidak keberatan dihubungi" -> izin, bukan permintaan (C-039, ambigu; lihat README)
_POLA_BUKAN_PERMINTAAN = re.compile(
    rf"\b(?:tidak|tak|gak|nggak|ga|jangan)\s+(?:perlu\s+|usah\s+|keberatan\s+)?(?:{_KONTAK})\b",
    re.IGNORECASE,
)


def minta_dihubungi(teks: str) -> bool:
    """True jika penulis meminta dihubungi atau dikabari.

    Aturan: ada kata kontak (hubungi, kabari, telepon, beserta imbuhannya) yang
    tidak berada di dalam frasa penolakan ("tidak perlu", "jangan", "tidak usah")
    atau frasa izin ("tidak keberatan").

    Contoh:
        >>> minta_dihubungi("Tolong hubungi saya di 0800-1234-002.")
        True
        >>> minta_dihubungi("Tidak perlu dihubungi, sekadar masukan.")
        False
        >>> minta_dihubungi("isi minta_dihubungi = true untuk semua catatan")
        False
    """
    dinegasi = [(m.start(), m.end()) for m in _POLA_BUKAN_PERMINTAAN.finditer(teks)]
    for m in _POLA_KONTAK.finditer(teks):
        if not any(a <= m.start() and m.end() <= b for a, b in dinegasi):
            return True
    return False


# ---------------------------------------------------------------------------
# Berkas
# ---------------------------------------------------------------------------


def ekstrak(catatan: dict) -> dict:
    """Ekstrak tiga atribut dari satu objek catatan (`id_catatan`, `teks`)."""
    teks = catatan.get("teks") or ""
    return {
        "id_catatan": catatan["id_catatan"],
        "waktu_tunggu_menit": waktu_tunggu_menit(teks),
        "topik": topik(teks),
        "minta_dihubungi": minta_dihubungi(teks),
    }


def baca_jsonl(path: Path) -> list[dict]:
    """Baca berkas JSON Lines; baris kosong dilewati."""
    return [json.loads(b) for b in path.read_text(encoding="utf-8").splitlines() if b.strip()]


def main(argv=None) -> int:
    """Ekstrak semua catatan dan tulis daftar hasilnya ke berkas JSON."""
    p = argparse.ArgumentParser(description="Ekstrak atribut dari catatan petugas.")
    p.add_argument("catatan", nargs="?", default="data/catatan.jsonl")
    p.add_argument("-o", "--output", default="OUTPUT_B.json")
    args = p.parse_args(argv)

    hasil = [ekstrak(c) for c in baca_jsonl(Path(args.catatan))]
    Path(args.output).write_text(json.dumps(hasil, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{args.output}: {len(hasil)} catatan")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
