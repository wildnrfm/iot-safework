# Catatan Aset APD Lama

Dokumen ini merangkum keputusan tentang proyek APD lama (`project_lama`) yang sudah dihapus dari repo.

## Keputusan

Model lama **tidak dipakai** di aplikasi, dashboard, auto-label, maupun demo. Model aktif tetap
`runs/ppe-v2-ft1/weights/best.pt` (YOLO11n). Kandidat `runs/ppe-v2-ft2/weights/best.pt` hanya diuji
lewat `--weights` dan belum menjadi default.

## Alasan Model Lama Tidak Dipakai

- Checkpoint YOLOv5 (`version2.pt`) tidak kompatibel dengan runtime Ultralytics saat ini
  (`NOT forwards compatible with YOLOv8`).
- Hanya 5 kelas: `person`, `helmet`, `glove`, `shoes`, `wearpack`. Tidak ada `vest`, `mask`,
  `goggles`, `no_helmet`, `no_vest`, `no_gloves`, `no_boots`, `no_goggle`, atau `no_mask`.
- Saat diuji di kamera eksternal baru, model lama mendeteksi rambut sebagai `helmet` dengan
  confidence 0,76-0,79 (false positive). Pada frame yang sama, model sekarang mendeteksi
  `no_helmet` 0,70-0,83.
- Di CPU, model lama membutuhkan sekitar 0,4-0,7 detik per frame (~1,5-2 FPS), lebih lambat dari
  YOLO11n.
- `wearpack` adalah baju kerja/kemeja kuning, bukan rompi keselamatan. Kelas ini tidak boleh
  dipetakan ke `vest`.

## Aset yang Disimpan (Lokal, Tidak Masuk Git)

Semua ada di `data_local/legacy_apd/`:

- `video/lengkap.mp4`, `nohelm.mp4`, `noglove.mp4`, `noshoes.mp4`, `nowearpack.mp4` - video uji
  jebakan untuk menguji model sekarang.
- `referensi/Laporan.docx` - laporan lama.
- `referensi/Sistem Pemantauan Kepatuhan Penggunaan APD Berbasis AI di Lingkungan Industri_TIB23_Kelompok 9.pptx`
  - presentasi lama.

Video, laporan, dan presentasi hanya referensi lokal. Dataset asli 2000 foto dan label tidak tersedia,
sehingga klaim akurasi 97% pada laporan lama tidak dapat diverifikasi ulang.

## Catatan untuk Presentasi

- Data APD industri/konstruksi dipakai sebagai proksi karena data pekerja desa (penyemprot pestisida,
  pemangkas rumput) terbatas.
- Deteksi `mask` bukan pengganti uji respirator kimia.
- Sistem adalah pengingat, bukan pengganti penilaian K3.
