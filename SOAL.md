# Soal trek Engineering

## Tujuan

Kami perusahaan teknologi kesehatan untuk rumah sakit di Indonesia. Tim operasional butuh laporan ringkas dari data kunjungan layanan. Datanya berasal dari beberapa sistem dan tidak rapi. Tugasmu menulis program yang mengubah data itu menjadi laporan yang bisa dipercaya. Kami menilai ketelitian dan cara kamu mengambil keputusan, bukan kerapian kode.

## Bahan

- `data/kunjungan.csv`: data kunjungan dari tiga rumah sakit selama satu minggu.
- `data/SPEC-LAPORAN.md`: aturan bisnis dan format laporan.
- `data/contoh_tes.json`: contoh kasus kecil beserta hasil yang diharapkan.
- `data/catatan.jsonl`: catatan bebas petugas, untuk Bagian B.
- `data/catatan_label.jsonl`: 20 catatan yang sudah diberi label, untuk Bagian B.

## Tugas

### Bagian A (wajib)

1. Buat repo GitHub publik milikmu sendiri. Bahasa bebas. Python, JavaScript, atau TypeScript kami sarankan.
2. Tulis program yang membaca `data/kunjungan.csv` dan menghasilkan laporan sesuai `data/SPEC-LAPORAN.md`.
3. Jalankan program pada data itu. Simpan hasilnya sebagai `OUTPUT.json` di akar repo dan commit. Nama kunci dan tipe harus persis seperti di spesifikasi. Kami membandingkan berkas ini secara otomatis.
4. Tulis tes otomatis buatanmu sendiri. Pilih kasus yang menurutmu paling berisiko salah.
5. Tulis `README.md` yang berisi:
   - cara menjalankan program dan tes;
   - setiap keputusan yang kamu ambil saat aturan tidak jelas, beserta alasannya;
   - asumsi dan hal yang belum kamu yakini;
   - hal janggal yang kamu temukan di data, spesifikasi, atau contoh tes.

### Bagian B (opsional, nilai tambahan)

Kerjakan hanya jika Bagian A sudah selesai. Tidak mengerjakan Bagian B tidak mengurangi nilai.

1. Dari tiap baris `data/catatan.jsonl`, ambil tiga atribut:
   - `waktu_tunggu_menit`: lama menunggu sebelum dilayani, dalam menit bulat. Rentang memakai batas atas. Tidak disebut berarti `null`.
   - `topik`: salah satu dari `antrean`, `biaya`, `petugas`, `fasilitas`, `lainnya`. Jika lebih dari satu, pilih yang disebut pertama.
   - `minta_dihubungi`: `true` jika penulis meminta dihubungi atau dikabari.
2. Cara bebas: aturan, model, atau gabungan.
3. Simpan hasil untuk semua catatan sebagai `OUTPUT_B.json` di akar repo. Isinya daftar objek dengan kunci `id_catatan`, `waktu_tunggu_menit`, `topik`, `minta_dihubungi`.
4. Ukur hasilmu terhadap `data/catatan_label.jsonl`. Tulis angkanya dan analisis kesalahan di `README.md`.

## Ringkasan untuk atasan

Tulis maksimal 5 baris untuk atasan yang hanya sempat membaca ini. Isinya:

- apa yang paling penting;
- apa yang sengaja tidak kamu kerjakan, dan kenapa;
- satu hal yang akan kamu lakukan berbeda bila punya waktu sehari lagi.

## Rekaman layar

Rekam layar penuh selama kamu mengerjakan, sambil menjelaskan apa yang kamu pikirkan. Unggah sebagai video tidak terdaftar (unlisted) di YouTube.

- Rekam dari awal sampai selesai. Boleh dijeda, tidak perlu disunting.
- Tandai tiga momen saat kamu mengoreksi atau menolak jawaban AI. Catat menit dan detiknya di video, plus alasanmu dalam satu kalimat tiap momen.
- Tutup rekaman dengan penjelasan hasil kerjamu, sekitar 3 menit.

## Yang harus dikumpulkan

- Tautan repo GitHub publik berisi kode, tes, `README.md`, dan `OUTPUT.json`.
- `OUTPUT_B.json` jika mengerjakan Bagian B.
- Log AI, di repo atau sebagai tautan terpisah.
- Ringkasan untuk atasan, di `README.md` bagian paling atas.
- Tautan rekaman layar beserta tiga momen koreksi AI (menit:detik dan alasan).

## Aturan AI

AI boleh. Lampirkan log prompt/chat lengkap (tautan atau berkas). Log kosong atau dipoles dianggap tidak ada.

## Cara mengirim

Balas email undangan dengan empat hal:

1. Tanggal mulai tersedia: 11 Januari atau 1 Februari 2027.
2. Tautan hasil yang bisa dibuka publik, atau lampiran.
3. Tautan atau berkas log AI.
4. Tautan rekaman layar, lalu tiga momen koreksi AI dengan menit:detik dan alasan satu kalimat.

## Waktu

Kerjakan 3 sampai 4 jam. Batas akhir 48 jam sejak email undangan terkirim.
