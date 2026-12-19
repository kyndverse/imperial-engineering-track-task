# Spesifikasi laporan kunjungan

Program membaca `kunjungan.csv` dan menulis satu laporan JSON. Dokumen ini adalah aturan bisnis yang kami terima dari tim operasional.

## Data masukan

Satu baris adalah satu kunjungan ke satu layanan. Kolomnya:

| Kolom             | Isi                                                                                              |
| ----------------- | ------------------------------------------------------------------------------------------------ |
| `id_kunjungan`    | Kode kunjungan, contoh `K-0001`.                                                                 |
| `id_peserta`      | Kode peserta layanan, contoh `P-0012`.                                                           |
| `lokasi`          | Nama rumah sakit.                                                                                |
| `layanan`         | Nama layanan.                                                                                    |
| `mulai`           | Waktu mulai dilayani.                                                                            |
| `selesai`         | Waktu selesai dilayani. Bisa kosong.                                                             |
| `zona`            | Zona waktu lokasi: `WIB`, `WITA`, `WIT`, atau offset seperti `UTC+8` dan `+08:00`.               |
| `biaya`           | Biaya dalam rupiah. Titik adalah pemisah ribuan, koma adalah pemisah desimal. Bisa diawali `Rp`. |
| `diperbarui_pada` | Waktu terakhir baris ini diubah petugas.                                                         |
| `catatan`         | Catatan bebas petugas. Tidak dipakai dalam hitungan.                                             |

Waktu ditulis seperti `2027-03-02 08:15:00` atau `2027-03-02T08:15:00+08:00`. Jika teks waktu memuat offset atau `Z`, offset itu yang berlaku. Jika tidak, pakai kolom `zona`.

WIB adalah UTC+7, WITA adalah UTC+8, WIT adalah UTC+9.

## Aturan

1. **Normalisasi.** Nama layanan dan `id_peserta` dirapikan dulu. Abaikan huruf besar-kecil dan spasi berlebih, termasuk spasi tak terlihat. Kode peserta ditulis huruf besar.
2. **Dobel.** Satu `id_kunjungan` dihitung sekali. Jika muncul lebih dari sekali, pakai baris yang muncul pertama di berkas.
3. **Tanggal kunjungan.** Tanggal kunjungan adalah tanggal `mulai` menurut jam setempat lokasi.
4. **Durasi.** Durasi adalah `selesai` dikurangi `mulai`, dibulatkan ke atas ke menit penuh.
5. **Validasi.** Baris yang gagal diperiksa masuk daftar `ditolak` dengan satu alasan. Periksa berurutan, alasan pertama yang cocok dipakai:
   - `selesai_kosong`: `selesai` kosong atau bukan waktu.
   - `durasi_negatif`: `selesai` lebih awal dari `mulai`.
   - `durasi_tidak_wajar`: durasi lebih dari 24 jam.
   - `layanan_tidak_dikenal`: layanan tidak ada di daftar resmi.
   - `biaya_tidak_valid`: biaya bukan angka, negatif, atau di atas Rp50.000.000.
   - `lainnya`: alasan lain. Jelaskan di README.
6. Urutan proses: normalisasi, lalu dobel, lalu validasi.

Daftar resmi layanan: Pendaftaran, Laboratorium, Radiologi, Farmasi, Konsultasi Umum, Fisioterapi.

### Contoh dari tim operasional

- `K-0042` muncul dua kali. `diperbarui_pada` keduanya pukul 09:00 dan 10:30. Laporan memakai baris 10:30.
- Mulai 08:00:00, selesai 08:12:40. Durasi 12 menit.

## Format keluaran

Laporan adalah satu objek JSON. Nama kunci dan tipe harus persis. Semua tanggal di laporan memakai WIB.

```json
{
  "baris_dibaca": 0,
  "baris_dobel_dibuang": 0,
  "kunjungan_valid": 0,
  "peserta_unik": 0,
  "ditolak": [{ "id_kunjungan": "K-0000", "alasan": "selesai_kosong" }],
  "per_layanan": [
    {
      "layanan": "Farmasi",
      "kunjungan": 0,
      "durasi_total_menit": 0,
      "durasi_median_menit": 0,
      "biaya_total": 0
    }
  ],
  "per_tanggal": [{ "tanggal": "2027-03-01", "kunjungan": 0 }]
}
```

| Kunci                 | Arti                                                                                |
| --------------------- | ----------------------------------------------------------------------------------- |
| `baris_dibaca`        | Jumlah baris data di CSV, tanpa baris judul.                                        |
| `baris_dobel_dibuang` | Jumlah baris yang tidak dipakai karena `id_kunjungan`-nya sudah terwakili.          |
| `kunjungan_valid`     | Jumlah kunjungan yang lolos validasi.                                               |
| `peserta_unik`        | Jumlah `id_peserta` berbeda di antara kunjungan valid.                              |
| `ditolak`             | Satu entri per `id_kunjungan` yang ditolak. Urut menurut `id_kunjungan`.            |
| `per_layanan`         | Hanya kunjungan valid. Urut menurut nama layanan.                                   |
| `durasi_total_menit`  | Jumlah durasi setelah dibulatkan, bilangan bulat.                                   |
| `durasi_median_menit` | Median durasi setelah dibulatkan. Jika jumlahnya genap, rata-rata dua nilai tengah. |
| `biaya_total`         | Jumlah biaya dalam rupiah, bilangan bulat.                                          |
| `per_tanggal`         | Jumlah kunjungan valid per tanggal. Urut menurut tanggal.                           |

Berlaku: `baris_dibaca` = `kunjungan_valid` + jumlah entri `ditolak` + `baris_dobel_dibuang`.
