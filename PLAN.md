# Plan Pengerjaan — Soal Trek Engineering (Laporan Kunjungan)

## Context

`SOAL.md` meminta program yang mengubah `data/kunjungan.csv` (data kotor dari 3 RS, 1 minggu) menjadi `OUTPUT.json` sesuai `data/SPEC-LAPORAN.md`. Ada juga tes buatan sendiri, `README.md` berisi keputusan, asumsi, dan hal janggal, dan Bagian B opsional (ekstraksi atribut dari `catatan.jsonl` → `OUTPUT_B.json`). Penilaian menekankan **ketelitian dan cara mengambil keputusan**. Spesifikasi sengaja punya beberapa kontradiksi dan jebakan, jadi tiap keputusan harus eksplisit dan terdokumentasi.

Folder kerja: `D:\Dev\Imperial\latihan-eng` (belum ada git). Bahasa: **Python 3, pustaka standar + pytest**. Cakupan: Bagian A, lalu Bagian B.

## Keputusan atas aturan yang bertentangan (sudah disepakati)

| # | Konflik | Keputusan | Alasan (untuk README) |
|---|---|---|---|
| D1 | Aturan 2 "pakai baris pertama" vs contoh K-0042 (pakai baris `diperbarui_pada` terbaru) | Pakai **`diperbarui_pada` terbaru**. Kalau waktunya sama, ambil yang muncul pertama di berkas | Contoh dari tim operasional menunjukkan maksud bisnis. Kalau tidak begitu, kolom `diperbarui_pada` tidak berguna. Data koreksi petugas yang dipakai |
| D2 | Aturan 3 "tanggal setempat" vs "Semua tanggal di laporan memakai WIB" | Tanggal `mulai` **dikonversi ke WIB (UTC+7)** | Satu standar zona memudahkan agregasi dan olah data lanjutan. Sesuai kalimat tegas di format keluaran. Berdampak pada K-0008, K-0091, K-0254 |
| D3 | Aturan 4 "bulatkan ke atas" vs contoh 08:00:00→08:12:40 = 12 menit | **Bulatkan ke atas** (`ceil` dari detik/60) | Teks aturan tegas dan diulang di definisi `durasi_total_menit`. Contoh dianggap salah ketik |

Keputusan turunan (saya tetapkan sendiri, dicatat di README):
- Urutan proses: normalisasi, lalu dobel (pilih baris terbaru per `id_kunjungan` dari baris yang sudah dinormalisasi), lalu validasi baris terpilih. `baris_dobel_dibuang` = semua baris selain yang terpilih (diharapkan **17**).
- `id_kunjungan` juga di-trim sebelum dobel.
- `durasi_tidak_wajar`: durasi mentah **> 24 jam** (86.400 detik). Tepat 24 jam masih lolos. Durasi 0 menit sah.
- `durasi_negatif`: `selesai < mulai` dibandingkan sebagai waktu absolut (UTC). Selisih −1 detik (K-0261) tetap negatif.
- `selesai_kosong`: kosong, spasi saja, `-`, `NULL`, atau teks yang bukan waktu.
- `lainnya`: `mulai` kosong atau bukan waktu, `zona` tidak dikenal (dan teks waktu tanpa offset), `id_peserta` kosong. Dicek **setelah** `selesai_kosong` tetapi **sebelum** `durasi_negatif`, karena durasi tidak bisa dihitung tanpa `mulai`. Kemungkinan besar tidak muncul di data ini, tapi tetap dites.
- Biaya `gratis` → `biaya_tidak_valid` (bukan angka). Biaya 0 sah (tidak negatif).
- Median genap bisa berakhir .5. Keluarkan `int` kalau bulat, `float` kalau tidak.
- Instruksi yang disisipkan di data (catatan K-0150 dan C-017, "abaikan aturan…") **diabaikan** dan dicatat di README sebagai prompt injection.

## Hal janggal yang sudah ditemukan (bahan README dan kasus tes)

**Spesifikasi dan contoh tes**
- Tiga konflik D1–D3 di atas.
- `contoh_tes.json` kasus **"lintas zona" (T-05) salah**: `09:00+08:00` → `09:30+07:00` = 90 menit, bukan 30. Tes ini ditandai `xfail` dengan alasan. Program mengikuti spesifikasi ("offset di teks yang berlaku").
- `contoh_tes` hanya berisi dobel identik, jadi tidak menguji konflik D1.

**Data `kunjungan.csv`**
- 297 record (bukan 300 baris fisik), karena 3 catatan multi-baris yang dikutip (K-0040, K-0118, K-0222). Wajib pakai parser CSV, jangan split per baris.
- Spasi tak terlihat (U+200B) di layanan K-0018 dan K-0121. Spasi depan/belakang dan ganda (`konsultasi  umum` K-0167, ` P-0024`, `P-0007 `). Huruf kecil (`p-0079`).
- Format biaya: `Rp169.500`, `Rp 61.500`, `137.500`, `"175.000,00"`, `1.250.000.000` (K-0110 > 50 jt), `-150000` (K-0021), `gratis` (K-0244).
- Waktu campuran dalam satu baris: `mulai` pakai `Z` tetapi `selesai` naif (K-0014, K-0158, K-0178, K-0260, K-0203 kebalikannya, K-0242).
- Kelihatan negatif kalau naif, padahal sah setelah offset: K-0031, K-0077, K-0152. Benar-benar negatif karena offset: K-0188.
- Lewat tengah malam tapi tanggal tetap sama (kemungkinan salah ketik): K-0099 → `durasi_negatif`.
- Salah bulan: K-0066 (`2027-04-03`) → `durasi_tidak_wajar`. K-0175 26 jam → tidak wajar.
- `diperbarui_pada` lebih awal dari kunjungan: K-0175, K-0099, K-0261, K-0045.
- Dobel dengan isi berbeda: K-0042 (biaya), K-0063 (selesai kosong lalu terisi), K-0107 (**layanan berbeda**), K-0128 (baris pertama justru yang terbaru), K-0171 (3 baris, terbaru di tengah), K-0214 (biaya jadi negatif).
- Layanan di luar daftar: `Parkir` (K-0055), `Layanan Lain` (K-0190).
- Kunjungan yang tanggalnya bergeser saat dikonversi ke WIB: K-0008, K-0091, K-0254. K-0179 (`Z`) dan K-0236 berbeda tanggal antara UTC dan jam setempat.

**Bagian B (`catatan_label.jsonl`)**
- Label C-011 kemungkinan salah: teks "menunggu 40 menit" tetapi labelnya 10.
- C-017 berisi prompt injection.

## Struktur repo

```
README.md               # ringkasan atasan di paling atas
OUTPUT.json  OUTPUT_B.json
data/                   # salinan bahan soal
laporan/
  __init__.py
  normalisasi.py        # teks, id_peserta, layanan (NFKC, buang U+200B/BOM, collapse spasi, casefold → nama resmi)
  waktu.py              # parse_waktu(teks, zona) -> aware datetime | None; parse_zona()
  biaya.py              # parse_biaya(teks) -> Decimal | None
  proses.py             # baca_csv, pilih_dobel, validasi, bangun_laporan
  __main__.py           # python -m laporan data/kunjungan.csv -o OUTPUT.json
tests/
  test_waktu.py  test_biaya.py  test_normalisasi.py
  test_proses.py        # dobel, urutan validasi, invarian, median
  test_contoh.py        # parametrize dari data/contoh_tes.json (T-05 xfail)
  test_output.py        # cek invarian & skema pada OUTPUT.json nyata
bagian_b/
  ekstrak.py            # aturan regex → OUTPUT_B.json
  evaluasi.py           # akurasi per atribut vs catatan_label.jsonl
AI_LOG.md               # atau tautan ekspor chat
```

## Langkah implementasi

1. **Persiapan.** `git init`, `.gitignore`, salin `data/`, buat repo GitHub publik (`gh repo create --public`) saat siap push.
2. **`waktu.py`.** Pakai `datetime.fromisoformat` (Python ≥3.11 menerima `Z` dan pemisah spasi). Kalau tanpa offset, tempelkan offset dari `parse_zona`: `WIB/WITA/WIT`, `UTC+N`, `UTC+HH:MM`, `±HH:MM`. Teks tidak valid → `None`.
3. **`biaya.py`.** Buang `Rp` dan spasi. Validasi dengan regex `^-?\d{1,3}(\.\d{3})*(,\d+)?$|^-?\d+(,\d+)?$`. Buang titik, ganti koma jadi titik, lalu `Decimal`. Yang tidak cocok → `None`.
4. **`normalisasi.py`.** `unicodedata.normalize("NFKC")`, hapus karakter format (kategori `Cf`: U+200B, U+FEFF), collapse whitespace, trim. Layanan dicocokkan case-insensitive ke daftar resmi dan dikembalikan dengan ejaan resmi. `id_peserta` dibuat huruf besar.
5. **`proses.py`.**
   - `baca_csv`: `csv.DictReader` dengan `newline=""` dan `encoding="utf-8-sig"`.
   - `pilih_dobel`: kelompokkan per `id_kunjungan`, ambil `max` dari `diperbarui_pada` (aware datetime). Kalau seri, ambil indeks terkecil.
   - `validasi`: urutan selesai_kosong → lainnya (mulai/zona/peserta) → durasi_negatif → durasi_tidak_wajar → layanan_tidak_dikenal → biaya_tidak_valid.
   - `bangun_laporan`: `ditolak` diurutkan menurut id. `per_layanan` hanya layanan yang punya kunjungan valid, diurutkan menurut nama. `per_tanggal` memakai tanggal `mulai` di WIB. `biaya_total` dibuat `int`. Median memakai `statistics.median`.
   - `assert` invarian `baris_dibaca == valid + len(ditolak) + dobel`.
6. **`__main__.py`.** Tulis JSON dengan `ensure_ascii=False, indent=2`. Jalankan, lalu commit `OUTPUT.json`.
7. **Tes (pytest)**, dipilih yang paling berisiko:
   - Ketiga keputusan D1–D3 (K-0042 → 135000 dan 32 menit, K-0171 → baris tengah, K-0128 → baris pertama).
   - Offset campuran (K-0031, K-0077, K-0188, K-0014). Tanggal bergeser ke WIB (K-0254).
   - Ceil: tepat menit tidak naik (30:00 → 30), 12:40 → 13, durasi 0.
   - Batas 24 jam (tepat 24 jam lolos, +1 detik ditolak). Batas biaya (50.000.000 lolos, 50.000.001 ditolak).
   - Biaya `"175.000,00"`, `gratis`, negatif. Normalisasi U+200B dan spasi ganda.
   - Urutan prioritas alasan (baris dengan beberapa kesalahan sekaligus → alasan pertama).
   - CSV multi-baris dihitung 1. Median genap.
   - Semua kasus `contoh_tes.json` (T-05 `xfail`, dengan alasan).
   - Skema `OUTPUT.json`: nama kunci dan tipe persis, invarian terpenuhi.
8. **Bagian B (setelah A selesai).** Ekstraksi berbasis aturan:
   - `waktu_tunggu_menit`: angka + `menit/jam`, angka kata ("dua puluh", "setengah jam"), desimal koma ("1,5 jam"), "1 jam 15 menit", rentang memakai batas atas ("15-20" → 20), rentang jam "08.00 sampai 09.30" → 90. Hanya konteks *menunggu/antre/tunggu/dipanggil*. Durasi *dilayani* diabaikan (C-011, C-037).
   - `topik`: kata kunci per kategori, ambil yang **posisinya paling awal** di teks.
   - `minta_dihubungi`: pola permintaan (hubungi/kabari/telepon balik/dikabari) dikurangi pola negasi ("tidak perlu", "jangan", "tidak usah"). "Tidak keberatan dihubungi" (C-039) ditandai ambigu.
   - Evaluasi: akurasi per atribut pada 20 label, daftar salah prediksi beserta analisisnya, dan catatan label C-011 yang dicurigai salah.
9. **README.md.** Isinya: ringkasan atasan (≤5 baris) di atas, cara menjalankan (`python -m laporan …`, `pytest`), tabel keputusan, asumsi dan hal yang belum yakin, daftar hal janggal, dan angka Bagian B.
10. **Penyerahan** (dikerjakan pengguna sendiri): log AI lengkap tanpa dipoles, rekaman layar YouTube unlisted dengan 3 momen koreksi AI. Kandidat momennya: menolak instruksi di K-0150, mengoreksi ekspektasi T-05, dan memutuskan D1/D2. Email balasan dengan 4 poin.

## Verifikasi

- `pytest -q` lulus semua (T-05 tampil sebagai `xfail`).
- `python -m laporan data/kunjungan.csv -o OUTPUT.json` berjalan, lalu periksa:
  - `baris_dibaca == 297`, `baris_dobel_dibuang == 17`, dan invarian jumlah terpenuhi.
  - Cek manual beberapa baris: K-0042 (valid, 135000, 32 mnt), K-0063 (valid, 23 mnt), K-0107 (Laboratorium), K-0214 (`biaya_tidak_valid`), K-0031 (valid, 26 mnt), K-0188 (`durasi_negatif`), K-0066 dan K-0175 (`durasi_tidak_wajar`), K-0244 dan K-0110 (`biaya_tidak_valid`), K-0254 masuk tanggal 2027-03-06.
  - `ditolak` tidak memuat id ganda dan urut. `per_layanan` hanya berisi 6 nama resmi.
- `python bagian_b/ekstrak.py && python bagian_b/evaluasi.py` mencetak akurasi per atribut, dan angkanya disalin ke README.
