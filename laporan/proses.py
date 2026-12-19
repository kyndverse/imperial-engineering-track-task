"""Alur utama: baca CSV -> normalisasi -> dobel -> validasi -> laporan.

Urutan ini mengikuti aturan 6 SPEC-LAPORAN (normalisasi, lalu dobel, lalu
validasi). Keputusan untuk aturan yang tidak jelas (D1-D3 dan keputusan
turunan) dijelaskan di README.md bagian "Keputusan".

Titik masuk publik: `bangun_laporan(teks_csv) -> dict`.
"""

import csv
import io
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from .biaya import biaya_valid, parse_biaya
from .normalisasi import (
    layanan_dikenal,
    normalisasi_id_kunjungan,
    normalisasi_layanan,
    normalisasi_peserta,
    rapikan,
)
from .waktu import WIB, adalah_waktu, parse_waktu, parse_zona

# Durasi di atas batas ini (lebih dari, bukan sama dengan) -> durasi_tidak_wajar.
BATAS_DURASI = timedelta(hours=24)

# Semua alasan penolakan, dalam urutan pengecekan di `validasi`.
ALASAN = (
    "selesai_kosong",
    "durasi_negatif",
    "durasi_tidak_wajar",
    "layanan_tidak_dikenal",
    "biaya_tidak_valid",
    "lainnya",  # mulai/zona (dicek sebelum durasi) atau id_peserta kosong (dicek terakhir)
)

# Kolom yang dipakai program; `lokasi` dan `catatan` tidak dipakai dalam hitungan.
KOLOM_WAJIB = ("id_kunjungan", "id_peserta", "layanan", "mulai", "selesai", "zona",
               "biaya", "diperbarui_pada")


@dataclass
class Baris:
    """Satu baris CSV setelah normalisasi.

    Kolom `*_teks` menyimpan teks yang sudah dirapikan (untuk validasi dan
    pesan galat). Kolom tanpa akhiran berisi nilai hasil parsing, atau `None`
    jika tidak bisa dibaca.
    """

    urutan: int  # posisi di berkas, 0-based; penentu seri saat memilih dobel
    id_kunjungan: str
    id_peserta: str
    layanan: str  # sudah dipetakan ke ejaan resmi bila dikenal
    mulai_teks: str
    selesai_teks: str
    zona_teks: str
    biaya_teks: str
    mulai: datetime | None = None  # ber-zona
    selesai: datetime | None = None  # ber-zona
    biaya: Decimal | None = None
    diperbarui_pada: datetime | None = None  # ber-zona; dipakai memilih dobel (D1)
    mentah: dict = field(default_factory=dict, repr=False)  # baris asli dari CSV, untuk debug


def baca_csv(teks: str) -> list[dict]:
    """Parse teks CSV menjadi daftar dict (satu dict per baris data).

    Memakai parser CSV sungguhan, bukan `split("\\n")`. Catatan multi-baris
    yang dikutip (K-0040, K-0118, K-0222) dan tanda kutip ganda `""` di
    dalamnya terbaca sebagai satu baris. Karena itu `baris_dibaca` = 297,
    bukan 300 baris teks.

    Args:
        teks: Isi lengkap berkas CSV, termasuk baris judul.

    Returns:
        Daftar dict dengan kunci nama kolom. Baris judul tidak ikut.

    Raises:
        ValueError: jika ada kolom wajib (`KOLOM_WAJIB`) yang tidak ada di baris
            judul. Tanpa pengecekan ini, judul yang salah tulis (misalnya
            `Selesai `) membuat semua baris diam-diam ditolak (temuan QA B5).
            Nama judul dicocokkan persis, tidak dinormalisasi.
    """
    if teks.startswith("\ufeff"):  # BOM UTF-8 dari Excel/Windows
        teks = teks[1:]
    pembaca = csv.DictReader(io.StringIO(teks, newline=""))
    hilang = [k for k in KOLOM_WAJIB if k not in (pembaca.fieldnames or [])]
    if hilang:
        raise ValueError(
            f"Kolom wajib tidak ditemukan di baris judul CSV: {', '.join(hilang)}. "
            f"Judul yang terbaca: {pembaca.fieldnames}"
        )
    return list(pembaca)


def normalisasi(baris_mentah: list[dict]) -> list[Baris]:
    """Tahap 1: rapikan semua kolom dan parse waktu serta biaya untuk setiap baris.

    Belum ada yang dibuang atau ditolak di tahap ini. Nilai yang tidak bisa
    dibaca disimpan sebagai `None` dan baru dinilai di `validasi`.

    Args:
        baris_mentah: Keluaran `baca_csv`.

    Returns:
        Daftar `Baris` dengan urutan sama seperti di berkas.
    """
    hasil = []
    for i, r in enumerate(baris_mentah):
        # Zona dari kolom `zona` hanya dipakai untuk teks waktu yang tidak punya offset.
        zona = parse_zona(rapikan(r.get("zona")))
        b = Baris(
            urutan=i,
            id_kunjungan=normalisasi_id_kunjungan(r.get("id_kunjungan")),
            id_peserta=normalisasi_peserta(r.get("id_peserta")),
            layanan=normalisasi_layanan(r.get("layanan")),
            mulai_teks=rapikan(r.get("mulai")),
            selesai_teks=rapikan(r.get("selesai")),
            zona_teks=rapikan(r.get("zona")),
            biaya_teks=rapikan(r.get("biaya")),
            mentah=r,
        )
        b.mulai = parse_waktu(b.mulai_teks, zona)
        b.selesai = parse_waktu(b.selesai_teks, zona)
        b.biaya = parse_biaya(b.biaya_teks)
        b.diperbarui_pada = parse_waktu(rapikan(r.get("diperbarui_pada")), zona)
        hasil.append(b)
    return hasil


def pilih_dobel(semua: list[Baris]) -> tuple[list[Baris], int]:
    """Tahap 2: sisakan satu baris per `id_kunjungan`.

    Aturan pemilihan (keputusan D1, mengikuti contoh K-0042 dari tim operasional):
      - Pakai baris dengan `diperbarui_pada` paling baru (dibandingkan sebagai
        waktu absolut, offset dihitung).
      - Kalau seri, pakai baris yang muncul pertama di berkas.
      - Baris tanpa `diperbarui_pada` yang sah kalah dari baris yang punya.

    Args:
        semua: Semua baris hasil `normalisasi`.

    Returns:
        Tuple `(dipakai, jumlah_dibuang)`:
          - `dipakai`: satu baris per `id_kunjungan`, dalam urutan berkas;
          - `jumlah_dibuang`: nilai `baris_dobel_dibuang` di laporan.
    """
    terpilih: dict[str, Baris] = {}
    for b in semua:
        lama = terpilih.get(b.id_kunjungan)
        if lama is None or _lebih_baru(b, lama):
            terpilih[b.id_kunjungan] = b
    dipakai = sorted(terpilih.values(), key=lambda b: b.urutan)
    return dipakai, len(semua) - len(dipakai)


def _lebih_baru(baru: Baris, lama: Baris) -> bool:
    """True jika `baru` harus menggantikan `lama` sebagai wakil `id_kunjungan`.

    `baru` selalu muncul lebih belakang di berkas daripada `lama`, jadi
    "tidak lebih baru" (termasuk seri) berarti baris pertama tetap dipakai.
    """
    if baru.diperbarui_pada is None:
        return False  # tanpa waktu sah, tidak bisa membuktikan dirinya lebih baru
    if lama.diperbarui_pada is None:
        return True  # yang punya waktu sah menang atas yang tidak
    return baru.diperbarui_pada > lama.diperbarui_pada  # seri -> tetap yang lama (pertama)


def durasi_menit(mulai: datetime, selesai: datetime) -> int:
    """Hitung durasi kunjungan dalam menit, dibulatkan ke atas (aturan 4, keputusan D3).

    Dihitung dengan bilangan bulat mikrodetik, bukan float, supaya tidak ada
    galat pembulatan (misalnya 30 menit tepat tidak jadi 31 karena
    30.000000001).

    Args:
        mulai, selesai: Datetime ber-zona. Boleh beda offset; selisihnya absolut.

    Returns:
        Menit penuh, dibulatkan ke atas. Contoh: 12:40 -> 13, 30:00 -> 30,
        00:01 -> 1, 00:00 -> 0.
    """
    mikro = (selesai - mulai) // timedelta(microseconds=1)
    return -(-mikro // 60_000_000)  # ceil(a / b) == -(-a // b) untuk bilangan bulat


def validasi(b: Baris) -> str | None:
    """Tahap 3: periksa satu baris dan kembalikan alasan penolakan pertama yang cocok.

    Urutan pengecekan (aturan 5; `lainnya` muncul di dua tempat):
      1. selesai_kosong        - `selesai` kosong, `-`, `NULL`, atau bukan waktu
                                 (termasuk tanggal mustahil seperti 2027-02-30).
      2. lainnya (waktu)       - `mulai` bukan waktu, atau zona tidak dikenal untuk
                                 waktu tanpa offset. Harus dicek sebelum durasi,
                                 karena durasi tidak bisa dihitung tanpanya.
      3. durasi_negatif        - `selesai` lebih awal dari `mulai` (absolut).
      4. durasi_tidak_wajar    - durasi lebih dari 24 jam.
      5. layanan_tidak_dikenal - tidak ada di daftar resmi.
      6. biaya_tidak_valid     - bukan angka, negatif, atau di atas Rp50.000.000.
      7. lainnya (peserta)     - `id_peserta` kosong. Paling akhir, sesuai posisi
                                 `lainnya` di spesifikasi (temuan QA B2).

    Args:
        b: Baris hasil `pilih_dobel`.

    Returns:
        Nama alasan (salah satu dari `ALASAN`), atau `None` jika baris valid.
    """
    # Cek tanpa zona: `selesai` yang benar-benar waktu tetapi zonanya tidak
    # dikenal bukan "kosong". Itu masalah zona, dan masuk `lainnya` di bawah.
    if not adalah_waktu(b.selesai_teks):
        return "selesai_kosong"
    if b.mulai is None or b.selesai is None:
        return "lainnya"
    if b.selesai < b.mulai:
        return "durasi_negatif"
    if b.selesai - b.mulai > BATAS_DURASI:  # tepat 24 jam masih lolos
        return "durasi_tidak_wajar"
    if not layanan_dikenal(b.layanan):
        return "layanan_tidak_dikenal"
    if not biaya_valid(b.biaya):
        return "biaya_tidak_valid"
    if not b.id_peserta:
        return "lainnya"
    return None


def _angka(x):
    """Tulis angka sebagai `int` bila bulat, selain itu `float`.

    Dipakai untuk median: median jumlah genap bisa berakhir .5 (misalnya
    15.5). Kalau bulat, ditulis `20`, bukan `20.0`, agar cocok dengan tipe di
    contoh spesifikasi.
    """
    return int(x) if x == int(x) else float(x)


def bangun_laporan(teks_csv: str) -> dict:
    """Buat laporan lengkap dari isi CSV kunjungan.

    Alurnya: `baca_csv` -> `normalisasi` -> `pilih_dobel` -> `validasi`, lalu
    agregasi kunjungan valid per layanan dan per tanggal.

    Args:
        teks_csv: Isi lengkap berkas `kunjungan.csv`.

    Returns:
        Dict dengan kunci dan urutan persis seperti di SPEC-LAPORAN:
        `baris_dibaca`, `baris_dobel_dibuang`, `kunjungan_valid`,
        `peserta_unik`, `ditolak`, `per_layanan`, `per_tanggal`.

    Raises:
        ValueError: jika kolom wajib tidak ada di baris judul (lihat `baca_csv`).
        RuntimeError: jika invarian
            `baris_dibaca == kunjungan_valid + len(ditolak) + baris_dobel_dibuang`
            tidak terpenuhi. Ini tanda ada bug, bukan tanda data buruk.
    """
    mentah = baca_csv(teks_csv)
    semua = normalisasi(mentah)
    dipakai, dobel = pilih_dobel(semua)

    # Pisahkan valid dan ditolak. Satu entri `ditolak` per id_kunjungan,
    # karena hanya baris terpilih yang divalidasi.
    valid: list[Baris] = []
    ditolak = []
    for b in dipakai:
        alasan = validasi(b)
        if alasan is None:
            valid.append(b)
        else:
            ditolak.append({"id_kunjungan": b.id_kunjungan, "alasan": alasan})
    ditolak.sort(key=lambda d: d["id_kunjungan"])

    # Kelompokkan kunjungan valid per layanan dan per tanggal.
    per_layanan_data: dict[str, list[Baris]] = {}
    per_tanggal_data: dict[str, int] = {}
    for b in valid:
        per_layanan_data.setdefault(b.layanan, []).append(b)
        # Keputusan D2: tanggal kunjungan = tanggal `mulai` setelah dikonversi ke WIB.
        tanggal = b.mulai.astimezone(WIB).date().isoformat()
        per_tanggal_data[tanggal] = per_tanggal_data.get(tanggal, 0) + 1

    # Ringkasan per layanan, diurutkan menurut nama.
    per_layanan = []
    for nama in sorted(per_layanan_data):
        isi = per_layanan_data[nama]
        durasi = [durasi_menit(b.mulai, b.selesai) for b in isi]  # sudah dibulatkan ke atas
        biaya_total = sum((b.biaya for b in isi), Decimal(0))
        per_layanan.append(
            {
                "layanan": nama,
                "kunjungan": len(isi),
                "durasi_total_menit": sum(durasi),
                "durasi_median_menit": _angka(statistics.median(durasi)),
                # Rupiah bulat, setengah ke atas (1.000,50 -> 1001). Default Decimal
                # adalah banker's rounding (QA B3); keputusan bersama: setengah ke atas.
                "biaya_total": int(biaya_total.to_integral_value(rounding=ROUND_HALF_UP)),
            }
        )

    # Urutan kunci di dict ini = urutan kunci di OUTPUT.json.
    laporan = {
        "baris_dibaca": len(mentah),
        "baris_dobel_dibuang": dobel,
        "kunjungan_valid": len(valid),
        "peserta_unik": len({b.id_peserta for b in valid}),
        "ditolak": ditolak,
        "per_layanan": per_layanan,
        "per_tanggal": [{"tanggal": t, "kunjungan": n} for t, n in sorted(per_tanggal_data.items())],
    }
    # Invarian dari spesifikasi; gagal di sini berarti ada baris yang hilang atau terhitung dua kali.
    # Pakai raise, bukan assert: assert dimatikan bila Python dijalankan dengan -O (QA B7).
    if laporan["baris_dibaca"] != laporan["kunjungan_valid"] + len(ditolak) + dobel:
        raise RuntimeError(
            f"Invarian gagal: baris_dibaca={laporan['baris_dibaca']} != valid "
            f"{laporan['kunjungan_valid']} + ditolak {len(ditolak)} + dobel {dobel}"
        )
    return laporan
