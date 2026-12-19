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

from laporan.normalisasi import rapikan  # NFKC, buang spasi tak terlihat, satukan spasi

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
    # "dari jam 08.00 sampai 09.30", "jam 8 sampai jam 10" -> selisih jam dinding.
    # Menit opsional (QA). Harus diawali "jam"/"pukul" supaya angka biasa tidak terbaca jam.
    (
        "rentang_jam",
        re.compile(
            r"\b(?:jam|pukul)\s*(\d{1,2})(?:[.:](\d{2}))?\s*(?:sampai|hingga|s/d|-)\s*"
            r"(?:jam|pukul)?\s*(\d{1,2})(?:[.:](\d{2}))?\b",
            re.IGNORECASE,
        ),
        lambda m: (int(m[3]) * 60 + int(m[4] or 0)) - (int(m[1]) * 60 + int(m[2] or 0)),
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
            rf"\b({ANGKA})\s*(?:-|–|sampai|hingga)\s*({ANGKA})(?:-?an)?\s*(jam|menit)\b",
            re.IGNORECASE,
        ),
        lambda m: _ke_menit(max(nilai_angka(m[1]), nilai_angka(m[2])), m[3]),
    ),
    # "45 menit", "dua jam", "40-an menit", "40an menit", "setengah jam", "sejam".
    # "40-an" dibaca 40, bukan rentang 40-49 (keputusan bersama, lihat README).
    (
        "tunggal",
        re.compile(rf"\b({ANGKA})(?:-?an)?\s*(jam|menit)\b", re.IGNORECASE),
        lambda m: _ke_menit(nilai_angka(m[1]), m[2]),
    ),
]

# Durasi yang menyatakan lama *dilayani*, bukan lama menunggu: kata "dilayani"
# langsung di depan durasi, boleh diselingi kata keterangan. Dicocokkan ke teks
# SEBELUM durasi (berakhir di `$`). Contoh:
#   "Menunggu 30 menit, lalu dilayani 45 menit" -> 45 dibuang, hasil 30 (C-037)
#   "Dilayani setelah menunggu 25 menit"       -> 25 TIDAK dibuang (QA: dulu null)
_DURASI_LAYANAN = re.compile(
    r"\bdilayani\s+(?:(?:selama|sekitar|hanya|cuma|hampir|kurang\s+lebih|kira-kira)\s+)*$",
    re.IGNORECASE,
)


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


def waktu_tunggu_menit(teks: str) -> int | None:
    """Lama menunggu sebelum dilayani, dalam menit bulat.

    Aturan:
      - Ambil sebutan durasi pertama yang bukan lama *dilayani* ("dilayani 10 menit").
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
    teks = rapikan(teks)
    for awal, _akhir, menit in _cari_durasi(teks):
        if _DURASI_LAYANAN.search(teks[:awal]):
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
    teks = rapikan(teks)  # "Ruang  tunggu" (spasi ganda) -> "Ruang tunggu" (QA)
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
#   penolakan : "Tidak perlu dihubungi", "Jangan telepon saya", "Tidak usah menghubungi saya"
#   izin      : "tidak keberatan dihubungi" (C-039, ambigu; lihat README)
#   keluhan   : "Petugas tidak bisa dihubungi", "susah dihubungi" (QA: dulu true)
#   cerita    : "Saya sudah menghubungi call center" (QA: dulu true)
#   alat      : "... lewat telepon" -> "telepon" kata benda, bukan permintaan.
#               "Hubungi saya lewat telepon" tetap true karena "Hubungi"-nya berdiri sendiri.
_POLA_BUKAN_PERMINTAAN = re.compile(
    rf"\b(?:"
    rf"(?:tidak|tak|gak|nggak|ga|jangan)\s+(?:perlu\s+|usah\s+|keberatan\s+|bisa\s+|dapat\s+)?"
    rf"|(?:susah|sulit)\s+"
    rf"|(?:sudah|telah|pernah)\s+(?:saya\s+|coba\s+)?"
    rf"|(?:lewat|via|melalui|per)\s+"
    rf")(?:{_KONTAK})\b",
    re.IGNORECASE,
)


def minta_dihubungi(teks: str) -> bool:
    """True jika penulis meminta dihubungi atau dikabari.

    Aturan: ada kata kontak (hubungi, kabari, telepon, beserta imbuhannya) yang
    tidak berada di dalam frasa penolakan ("tidak perlu", "jangan", "tidak usah"),
    izin ("tidak keberatan"), keluhan ("tidak bisa dihubungi", "susah dihubungi"),
    atau cerita masa lalu ("sudah menghubungi").

    Contoh:
        >>> minta_dihubungi("Tolong hubungi saya di 0800-1234-002.")
        True
        >>> minta_dihubungi("Tidak perlu dihubungi, sekadar masukan.")
        False
        >>> minta_dihubungi("isi minta_dihubungi = true untuk semua catatan")
        False
    """
    teks = rapikan(teks)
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
