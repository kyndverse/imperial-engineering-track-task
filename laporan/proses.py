"""Alur utama: baca CSV -> normalisasi -> dobel -> validasi -> laporan.

Keputusan untuk aturan yang tidak jelas ada di README.md (bagian "Keputusan").
"""

import csv
import io
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from .biaya import biaya_valid, parse_biaya
from .normalisasi import (
    layanan_dikenal,
    normalisasi_id_kunjungan,
    normalisasi_layanan,
    normalisasi_peserta,
    rapikan,
)
from .waktu import WIB, _POLA_WAKTU, parse_waktu, parse_zona

BATAS_DURASI = timedelta(hours=24)

ALASAN = (
    "selesai_kosong",
    "lainnya",  # mulai/zona/peserta tidak bisa dipakai; dicek sebelum durasi
    "durasi_negatif",
    "durasi_tidak_wajar",
    "layanan_tidak_dikenal",
    "biaya_tidak_valid",
)


@dataclass
class Baris:
    """Satu baris CSV setelah normalisasi."""

    urutan: int  # posisi di berkas, 0-based
    id_kunjungan: str
    id_peserta: str
    layanan: str
    mulai_teks: str
    selesai_teks: str
    zona_teks: str
    biaya_teks: str
    mulai: datetime | None = None
    selesai: datetime | None = None
    biaya: Decimal | None = None
    diperbarui_pada: datetime | None = None
    mentah: dict = field(default_factory=dict, repr=False)


def baca_csv(teks: str) -> list[dict]:
    """Parser CSV sungguhan: catatan multi-baris yang dikutip dihitung satu baris."""
    if teks.startswith("\ufeff"):
        teks = teks[1:]
    return list(csv.DictReader(io.StringIO(teks, newline="")))


def normalisasi(baris_mentah: list[dict]) -> list[Baris]:
    hasil = []
    for i, r in enumerate(baris_mentah):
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
    """Satu baris per id_kunjungan: `diperbarui_pada` paling baru (contoh K-0042
    dari tim operasional). Seri, atau tidak bisa dibaca, -> yang muncul pertama.
    Baris tanpa `diperbarui_pada` yang sah kalah dari baris yang punya."""
    terpilih: dict[str, Baris] = {}
    for b in semua:
        lama = terpilih.get(b.id_kunjungan)
        if lama is None or _lebih_baru(b, lama):
            terpilih[b.id_kunjungan] = b
    dipakai = sorted(terpilih.values(), key=lambda b: b.urutan)
    return dipakai, len(semua) - len(dipakai)


def _lebih_baru(baru: Baris, lama: Baris) -> bool:
    if baru.diperbarui_pada is None:
        return False
    if lama.diperbarui_pada is None:
        return True
    return baru.diperbarui_pada > lama.diperbarui_pada  # seri -> tetap yang lama (pertama)


def durasi_menit(mulai: datetime, selesai: datetime) -> int:
    """Selisih dibulatkan ke atas ke menit penuh (aritmetika bilangan bulat, tanpa float)."""
    mikro = (selesai - mulai) // timedelta(microseconds=1)
    return -(-mikro // 60_000_000)


def validasi(b: Baris) -> str | None:
    """Alasan penolakan pertama yang cocok, atau None jika valid."""
    if not _POLA_WAKTU.match(b.selesai_teks):
        return "selesai_kosong"
    if b.mulai is None or b.selesai is None or not b.id_peserta:
        # mulai kosong/bukan waktu, atau zona tidak dikenal untuk waktu tanpa offset
        return "lainnya"
    if b.selesai < b.mulai:
        return "durasi_negatif"
    if b.selesai - b.mulai > BATAS_DURASI:
        return "durasi_tidak_wajar"
    if not layanan_dikenal(b.layanan):
        return "layanan_tidak_dikenal"
    if not biaya_valid(b.biaya):
        return "biaya_tidak_valid"
    return None


def _angka(x):
    """Median bisa .5; tampilkan int jika bulat."""
    return int(x) if x == int(x) else float(x)


def bangun_laporan(teks_csv: str) -> dict:
    mentah = baca_csv(teks_csv)
    semua = normalisasi(mentah)
    dipakai, dobel = pilih_dobel(semua)

    valid: list[Baris] = []
    ditolak = []
    for b in dipakai:
        alasan = validasi(b)
        if alasan is None:
            valid.append(b)
        else:
            ditolak.append({"id_kunjungan": b.id_kunjungan, "alasan": alasan})
    ditolak.sort(key=lambda d: d["id_kunjungan"])

    per_layanan_data: dict[str, list[Baris]] = {}
    per_tanggal_data: dict[str, int] = {}
    for b in valid:
        per_layanan_data.setdefault(b.layanan, []).append(b)
        tanggal = b.mulai.astimezone(WIB).date().isoformat()  # keputusan D2: tanggal di WIB
        per_tanggal_data[tanggal] = per_tanggal_data.get(tanggal, 0) + 1

    per_layanan = []
    for nama in sorted(per_layanan_data):
        isi = per_layanan_data[nama]
        durasi = [durasi_menit(b.mulai, b.selesai) for b in isi]
        biaya_total = sum((b.biaya for b in isi), Decimal(0))
        per_layanan.append(
            {
                "layanan": nama,
                "kunjungan": len(isi),
                "durasi_total_menit": sum(durasi),
                "durasi_median_menit": _angka(statistics.median(durasi)),
                "biaya_total": int(biaya_total.to_integral_value()),
            }
        )

    laporan = {
        "baris_dibaca": len(mentah),
        "baris_dobel_dibuang": dobel,
        "kunjungan_valid": len(valid),
        "peserta_unik": len({b.id_peserta for b in valid}),
        "ditolak": ditolak,
        "per_layanan": per_layanan,
        "per_tanggal": [{"tanggal": t, "kunjungan": n} for t, n in sorted(per_tanggal_data.items())],
    }
    assert laporan["baris_dibaca"] == laporan["kunjungan_valid"] + len(ditolak) + dobel
    return laporan
