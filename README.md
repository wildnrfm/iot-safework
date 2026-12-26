# SAFEWORK AI

Prototipe pos cek APD berbasis webcam, YOLO, dashboard lokal, penyimpanan SQLite, dan indikator lampu/buzzer ESP32.
Hasil aplikasi adalah pengingat bagi pekerja, bukan pengganti penilaian risiko, pengawas K3, atau keputusan sanksi.

## Status

- 118 unit test lulus.
- Pola indikator: **Hijau** = LED hijau + 1× beep pendek (0,2 dtk); **Kuning** = LED kuning tanpa bunyi; **Merah** = LED merah + beep panjang 3 dtk setelah hasil dikonfirmasi; **FAULT** = LED kuning berkedip tanpa bunyi. Di dashboard, suara mengikuti tombol **Suara**: saat OFF, buzzer fisik & speaker tidak berbunyi untuk hasil apa pun (LED tetap menyala), kecuali tombol **Uji** yang selalu berbunyi.
- Tombol cadangan demo **Merah / Kuning / Hijau** di dashboard: paksa lampu + bunyi sesuai warna (hijau 0,2 dtk, kuning 0,15 dtk, merah 3 dtk), **tetap berbunyi meski Suara OFF**, dan **status panel ikut berubah** (Lengkap / Belum lengkap / Tidak dapat dipastikan) dengan centang APD mengikuti aturan profil (wajib tercentang, opsional tidak, tidak_diperlukan tidak muncul). Untuk berjaga-jaga bila deteksi kamera sulit (cahaya dll) saat presentasi — klik tombol sesuai print yang dipegang. Status palsu bersih otomatis begitu hasil deteksi nyata keluar.
- Mode simulasi `--fake` lulus untuk dashboard, stream MJPEG, profil, dan riwayat SQLite.
- Mode uji gambar `--image PATH` dan `scripts/uji_gambar.py` berjalan tanpa kamera; status tetap mengikuti bukti deteksi model (bukan dipaksa Hijau).
- Model bawaan CLI (`python -m safework`): `runs/ppe-v2-ft1/weights/best.pt` (YOLO11n fine-tune dari baseline `ppe-v1`, 14 kelas termasuk `mask` dan `no_mask`). Perintah singkat `safework` memakai model 6 kelas `runs/ppe6class-s-gpu/weights/best.pt` + model orang `runs/ppe-v2-ft1/weights/best.pt` bila tersedia.
- IoT ESP32 (`safework testiot` / `scripts/test_iot.py`) dan webcam eksternal sudah berjalan bersama aplikasi; uji alat peraga di lokasi sedang berlanjut (lihat [docs/PANDUAN_SAFEWORK.md](docs/PANDUAN_SAFEWORK.md)).

## Persyaratan

- Windows 10/11 atau Linux
- Python 3.10 atau lebih baru
- Webcam untuk mode nyata (tidak diperlukan untuk `--fake` atau `--image`)
- ESP32 untuk indikator lampu/buzzer

## Instalasi

Gunakan `.venv` sebagai environment tunggal untuk semua perintah:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-ai.txt
pip install -e ".[dev]"
```

Mode simulasi tidak memerlukan webcam atau Ultralytics:

```powershell
pip install -r requirements.txt
python -m safework --fake
```

Buka `http://127.0.0.1:8000`, lalu hentikan aplikasi dengan `Ctrl+C`.

## Perintah Singkat

Aktifkan venv sekali per terminal, lalu cukup:

```powershell
.\.venv\Scripts\Activate.ps1

safework            # LENGKAP: kamera + web + IoT (ESP32 dicari otomatis)
safework noiot      # kamera + web saja, tanpa lampu/buzzer
safework testiot    # cek koneksi ESP32 saja (tanpa kamera & model)
```

Tanpa aktivasi venv, pakai `.\.venv\Scripts\safework.exe` dengan subcommand yang sama.

- `safework` memakai setelan yang sudah diuji: model 6 kelas + model orang, `--imgsz 640 --person-imgsz 640 --conf-person 0.35`, kamera 0, `--mirror`, serta timing untuk CPU lambat (`--confirm-frames 2 --violation-votes 2 --window-seconds 5 --violation-seconds 3 --check-seconds 8 --min-check-seconds 0.2 --hold-seconds 4 --absent-seconds 2`). Bila profil aktif mewajibkan `mask` (mis. Penyemprot Pestisida), `safework` otomatis memakai `--imgsz 960` agar masker terdeteksi; bila berganti ke profil tersebut saat aplikasi sudah berjalan, jalankan ulang atau kirim `--imgsz 960`. Bila model 6 kelas atau model orangnya tidak ditemukan, dipakai model bawaan. Bila ESP32 tidak terdeteksi, aplikasi tetap jalan tanpa IoT dan menampilkan peringatan.
- `safework noiot` tidak mencari ESP32. Alias: `safework !iot` atau `safework tanpa-iot`.
- `safework testiot` hanya menguji port serial; alias `safework test iot`. Contoh: `safework testiot --serial COM5`. Hentikan aplikasi dulu karena satu port serial tidak bisa dibuka dua program. Untuk uji lampu/buzzer lengkap (GREEN/YELLOW/RED/TEST), pakai `python scripts\test_iot.py`.
- Opsi lanjutan tetap bisa ditambahkan dan menimpa bawaan, mis. `safework --debug`, `safework noiot --camera 1`, `safework --imgsz 960`. Daftar semua opsi: `safework --help-lengkap`.
- `safework --help` menampilkan ringkasan perintah singkat.

## Jalankan Mode Nyata

Cara tercepat adalah `safework` (lihat [Perintah Singkat](#perintah-singkat)). Perintah manual dengan model bawaan CLI (14 kelas, tanpa mirror, tanpa ROI):

```powershell
python -m safework --camera 0 --serial COM6 --width 1920 --height 1080 --debug
```

Atau pakai peluncur otomatis [scripts/jalankan.py](scripts/jalankan.py) (mendeteksi kamera dan ESP32, memakai model 14 kelas, ROI `0.25,0,0.75,1`, tanpa mirror, dan membuat token admin sesi; ESP32 wajib kecuali `--tanpa-indikator`):

```powershell
python scripts\jalankan.py --debug
```

Opsi yang berguna:

```text
--image PATH               uji tanpa kamera memakai gambar statis (mode uji gambar)
--weights PATH             bobot model (bawaan: runs/ppe-v2-ft1/weights/best.pt)
--imgsz 960                ukuran inferensi model utama (bawaan 640; model 6 kelas dilatih pada 960)
--person-weights PATH      bobot model tambahan untuk deteksi orang bila model utama tanpa kelas person
--person-imgsz 480         ukuran inferensi model orang (bawaan 640; lebih kecil = lebih cepat)
--camera 1                 pilih kamera lain
--camera-backend dshow     paksa DirectShow di Windows
--width 1920 --height 1080 atur resolusi kamera (default 1280x720)
--serial COM5              hubungkan ESP32
--roi "0.25,0,0.75,1"      batasi area pemeriksaan
--no-roi-crop              gunakan ROI sebagai filter, bukan pemotongan model
--mirror                   balik gambar kamera kiri-kanan (mode cermin/selfie)
--no-mirror                matikan mode cermin (menimpa --mirror)
--conf-pos-item mask=0.25  ambang APD terpasang khusus per item (boleh diulang)
--fps 10                   tetapkan target pemrosesan
--confirm-frames 2         jumlah frame berturut-turut APD dianggap terpenuhi (bawaan 4)
--violation-votes 3        jumlah bukti pelanggaran minimum dalam jendela waktu (bawaan 3)
--window-seconds 5         umur maksimum bukti APD terlihat sebelum kedaluwarsa, detik (bawaan 4.0)
--violation-seconds 3      lama bukti pelanggaran berkelanjutan sebelum Belum lengkap, detik (bawaan 1.0)
--check-seconds 12         batas waktu satu pemeriksaan (bawaan 3.0)
--min-check-seconds 0.5    waktu minimum sebelum hasil pasti keluar (bawaan 1.0)
--hold-seconds 10          lama hasil ditahan di layar dan lampu (bawaan 4.0)
--absent-seconds 6         lama pekerja tidak terlihat sebelum dianggap pergi (bawaan 1.0)
```

Di komputer tanpa GPU (dua model ±1 fps), waktu bawaan pos cek terlalu ketat: perbesar
`--check-seconds` dan `--absent-seconds`, kecilkan `--confirm-frames`/`--violation-votes`, misalnya
`--confirm-frames 2 --violation-votes 2 --window-seconds 5 --violation-seconds 3 --check-seconds 8 --min-check-seconds 0.2 --hold-seconds 4 --absent-seconds 2`
(ini juga setelan bawaan `safework`). Dengan setelan itu lampu menyala ±2–3 detik setelah pekerja terlihat
(2 evaluasi model). Selama pemeriksaan ulang otomatis setelah hasil belum lengkap, lampu tetap menyala
sampai hasil baru keluar.
Pratinjau video di dashboard dipisah dari loop inferensi: video tetap mengalir pada `--fps`
(bawaan 10 fps) walau inferensi CPU hanya beberapa evaluasi per detik; chip FPS menampilkan
`fps` video dan `AI` (fps inferensi). Untuk mempercepat inferensi, turunkan `--person-imgsz`
(mis. 480) atau `--imgsz` (khusus profil tanpa masker seperti Pekerja Proyek Desa, 640 tetap
akurat pada folder uji; profil Penyemprot Pestisida butuh 960 agar masker terdeteksi, dan `safework`
memilih 960 otomatis bila profil aktif mewajibkan `mask`).

## Uji Gambar Tanpa Kamera

Untuk menguji kategori **Penyemprot Pestisida** (atau profil aktif lain di `data/profiles.json`) memakai foto, tanpa webcam dan tanpa ESP32. Perintah `scripts/uji_gambar.py` di bawah memakai model bawaan 14 kelas `runs/ppe-v2-ft1/weights/best.pt`; untuk model 6 kelas + model orang seperti `safework`, tambahkan `--weights runs/ppe6class-s-gpu/weights/best.pt --person-weights runs/ppe-v2-ft1/weights/best.pt --imgsz 960`:

```powershell
# 1) Ringkasan cepat di terminal + gambar beranotasi
.\.venv\Scripts\python.exe scripts\uji_gambar.py "C:\path\foto-pekerja.jpg" --debug --keluaran data_local\uji\hasil.jpg

# 1b) Uji satu folder gambar (semua .png/.jpg/.jpeg), dengan ringkasan per gambar
.\.venv\Scripts\python.exe scripts\uji_gambar.py "C:\path\folder-gambar" --debug --keluaran data_local\uji\folder-hasil

# 2) Jalankan dashboard penuh dengan gambar statis (loop) sebagai pengganti kamera
.\.venv\Scripts\python.exe -m safework --image "C:\path\foto-pekerja.jpg"
```

Buka `http://127.0.0.1:8000` untuk mode dashboard. Mode `--image` menampilkan chip **UJI GAMBAR** dan **GAMBAR OK** (bukan `LIVE`), serta memakai `confirm_frames=1` karena gambar statis tidak berubah antar-frame. Status yang keluar tetap jujur: APD wajib yang tidak terdeteksi pada zona tubuh yang terlihat menghasilkan **Merah** (`belum_lengkap`); bila zona tubuhnya terpotong tepi frame (mis. kepala atau kaki di luar gambar) hasilnya **Kuning** (`tidak_dapat_dipastikan`). Tidak ada yang dipaksa Hijau. Deteksi `mask` bukan verifikasi respirator kimia.

Untuk scripts\uji_gambar.py, argumen posisi bisa berupa satu berkas gambar atau satu folder. Pada mode folder, skrip memproses semua berkas gambar (.png/.jpg/.jpeg, urut nama), mencetak hasil per gambar, lalu menampilkan ringkasan akhir; jika --keluaran diisi, nilainya dipakai sebagai folder keluaran dan anotasi disimpan dengan nama berkas yang sama.

Model 6 kelas ([notebook pelatihan](docs/notebooks/train_ppe6class_colab.ipynb); `runs/ppe6class-s-gpu/weights/best.pt`: hat, vest, gloves, mask, goggles, boots) tidak punya kelas `person`. Pakai `--person-weights runs/ppe-v2-ft1/weights/best.pt` agar orang dideteksi model lama, `--imgsz 960` (ukuran latih model 6 kelas), dan `--conf-pos-item` bila perlu ambang per kelas. Deteksi `vest` juga diverifikasi cepat: kotak yang didominasi oranye polos tanpa pita reflektif (mis. kaus oranye) ditolak, sehingga kaus oranye tidak dihitung rompi walaupun confidence model tinggi, sedangkan rompi reflektif asli tetap diterima walau confidence-nya sedang (mis. foto layar ponsel). Contoh profil Pekerja Proyek Desa:

```powershell
.\.venv\Scripts\python.exe scripts\uji_gambar.py "img_test\pekerja_proyek_desa" --profil pekerja-proyek-desa --weights runs\ppe6class-s-gpu\weights\best.pt --person-weights runs\ppe-v2-ft1\weights\best.pt --imgsz 960
```

Untuk kamera + dashboard dengan model 6 kelas (pilih profil **Pekerja Proyek Desa** di dropdown dashboard):

```powershell
.\.venv\Scripts\python.exe -m safework --weights runs\ppe6class-s-gpu\weights\best.pt --person-weights runs\ppe-v2-ft1\weights\best.pt --imgsz 960 --camera 0
```

Untuk profil **Pekerja Proyek Desa** di CPU lambat, `--imgsz 640 --person-imgsz 480` (ditambah opsi waktu di atas) mempercepat inferensi ±2x. Jangan pakai `--imgsz 640` untuk profil **Penyemprot Pestisida** karena deteksi `mask` hilang (`safework` memilih 960 otomatis bila profil aktif mewajibkan `mask`). Catatan: pada folder uji, `Kacamata baca biasa.png` masih terdeteksi `goggles` (conf ~0.61) sehingga bisa Hijau palsu; ini keterbatasan model yang perlu ditangani lewat uji alat peraga, threshold, atau pelatihan ulang.

## Cara Kerja

```text
Kamera -> YOLO -> Evaluasi profil -> State checkpoint -> Lampu/buzzer -> Dashboard
                                      |
                                      -> Riwayat SQLite
```

- Orang terbesar dalam ROI dipilih sebagai subjek pemeriksaan.
- APD wajib yang tidak terdeteksi pada zona tubuh yang terlihat dianggap tidak terpenuhi (Merah); zona tubuh yang terpotong tepi frame (mis. kepala atau kaki di luar gambar) dinilai tidak dapat dipastikan (Kuning). APD opsional tidak memengaruhi status akhir.
- Kelas `no_*` (bila model memilikinya) juga dihitung sebagai bukti pelanggaran.
- Konfirmasi APD diingat sementara selama `--window-seconds` agar satu miss singkat tidak langsung menghapus bukti; bukti lama kedaluwarsa sehingga tidak bisa membuat Hijau. Pelanggaran memerlukan bukti negatif berkelanjutan (`--violation-seconds` dan `--violation-votes`) sebelum menghasilkan "Belum lengkap"; bila bukti bergantian sampai batas waktu, hasilnya Kuning (bukan Hijau).
- Kamera terputus lebih dari 3 detik menghasilkan kondisi aman `FAULT`.
- ESP32 berhenti menerima heartbeat lebih dari 5 detik lalu masuk kondisi aman sendiri.

Konfigurasi threshold, zona tubuh, dan alias kelas berada di `safework/config.py`, `safework/labels.py`,
dan `safework/checkpoint.py`.

## Struktur

```text
safework/
  app.py                 endpoint FastAPI dan lifecycle server
  bootstrap.py           pembentukan layanan dari konfigurasi
  checkpoint.py          state machine pemeriksaan
  evaluator.py           evaluasi satu frame
  runner.py              thread pipeline webcam/deteksi
  storage.py             riwayat SQLite
  indicators/            virtual dan ESP32 serial
  profiles.py            profil APD

static/                  dashboard web
esp32_indicator/         firmware utama ESP32 (PlatformIO, src/main.cpp)
firmware/                skrip uji rakitan (hardware_test/hardware_test.ino)
scripts/                 peluncur, uji IoT, uji gambar, benchmark, ambil foto, alat bantu dataset
tests/                   unit test
docs/
  PANDUAN_SAFEWORK.md    panduan lengkap rakit, uji, pengemasan, dan latih ulang model
  local-dataset.example.yaml
  notebooks/
    train_ppe_v1_colab.ipynb     arsip baseline v1 (skema lama; 14 kelas ada di v2)
    train_ppe_v2_colab.ipynb     fine-tune v2 (mask/no_mask)
    train_ppe6class_colab.ipynb  model 6 kelas (hat/vest/gloves/mask/goggles/boots)
data/                    profil contoh (profiles.json dilacak Git) dan riwayat lokal (diabaikan)
runs/                    model & arsip latihan (sebagian diarsipkan di Git)
yolo11n.pt               bobot dasar YOLO11n (default scripts/benchmark_fps.py)
```

Data runtime (mis. `data/history.db`), dataset lokal, environment virtual, dan output latihan baru diabaikan Git melalui `.gitignore`.
Pengecualian: berkas yang sudah dilacak seperti `data/profiles.json` dan arsip tertentu di `runs/` tetap ada di Git.
Arsip eksperimen yang sudah dipilih untuk dibagikan ada di `runs/ppe-v2-ft1/` dan
`runs/ppe-v2-yolo11n/`; termasuk checkpoint per-epoch, konfigurasi, metrik, dan plot.
Model 6 kelas (`runs/ppe6class-s-gpu/weights/best.pt`) dan hasil latihan lokal lain disimpan di
`runs/` tanpa masuk Git; `safework` otomatis memakai model bawaan bila file tersebut tidak ada.

## Testing

```powershell
python -m unittest discover -s tests -t . -v
ruff check --select E4,E7,E9,F safework scripts tests
```

## Pelatihan Model

Model bawaan CLI (`python -m safework`): `runs/ppe-v2-ft1/weights/best.pt` (YOLO11n, fine-tune dari baseline `ppe-v1`, 14 kelas termasuk `mask` dan `no_mask`). Notebook: [docs/notebooks/train_ppe_v2_colab.ipynb](docs/notebooks/train_ppe_v2_colab.ipynb).

Model 6 kelas yang dipakai perintah singkat `safework`: `runs/ppe6class-s-gpu/weights/best.pt` (YOLO11s, kelas `hat`, `vest`, `gloves`, `mask`, `goggles`, `boots`; tanpa `person`). Notebook: [docs/notebooks/train_ppe6class_colab.ipynb](docs/notebooks/train_ppe6class_colab.ipynb). Bobot ini disimpan lokal di `runs/` (tidak masuk Git); bila tidak ada, `safework` memakai model bawaan.

Alat bantu dataset dan evaluasi: `capture_photos.py`, `prelabel_gambar.py`, `siapkan_dataset_v3.py`, dan `benchmark_fps.py` (detail di [docs/PANDUAN_SAFEWORK.md](docs/PANDUAN_SAFEWORK.md)).

| | Baseline v1 | v2 ft1 |
| --- | --- | --- |
| mAP50 Construction-PPE (200 gambar validasi) | 0,770 | 0,767 |
| AP50 `mask` dan `no_mask` (holdout PPEs) | tidak ada | 0,92 dan 0,93 |
| Kecepatan di laptop (CPU) | 107 ms (~9,3 FPS) | ~2,8–2,9 FPS saat uji live 1080p (ukur inferensi murni via `benchmark_fps.py`) |

Catatan: holdout PPEs kecil (33 contoh `mask`, 87 `no_mask` gabungan `val_ppes` + `test_ppes`) dan berasal dari kumpulan yang sama dengan data latih, jadi angka `mask` kemungkinan optimistis. Hasil di kamera dan jarak pos ditentukan oleh uji alat peraga ([docs/PANDUAN_SAFEWORK.md](docs/PANDUAN_SAFEWORK.md)). Eksperimen `ppe-v2-yolo11n` (data latih tanpa label masker) diarsipkan dan tidak dipakai.

Validasi dan ukur kecepatan di perangkat target:

```powershell
python scripts\benchmark_fps.py --weights runs\ppe-v2-ft1\weights\best.pt
python -m safework --debug --roi "0.25,0,0.75,1"
```

Nama model baru `mask` dan `no_mask` cocok dengan `ALIASES` di `safework/labels.py`.

## Sumber Data dan Lisensi

- Construction-PPE, Ultralytics, CC BY 4.0:
  <https://docs.ultralytics.com/datasets/detect/construction-ppe>
- PPEs Dataset, Roboflow Universe, CC BY 4.0:
  <https://universe.roboflow.com/personal-protective-equipment/ppes-kaxsi>
- Salinan dataset PPEs di Hugging Face:
  <https://huggingface.co/datasets/keremberke/protective-equipment-detection>
- Teks lisensi CC BY 4.0:
  <https://creativecommons.org/licenses/by/4.0/>

Pustaka Ultralytics berlisensi AGPL-3.0. Lisensi distribusi SAFEWORK AI dan atribusi model/dataset harus
ditinjau pemilik proyek sebelum deployment komersial.

## Keamanan dan Privasi

- Server default hanya mendengarkan `127.0.0.1`.
- Tetapkan `SAFEWORK_ADMIN_TOKEN` sebelum mengizinkan perubahan profil atau uji indikator.
- Di PowerShell, atur token untuk sesi saat ini dengan `$env:SAFEWORK_ADMIN_TOKEN = "token-rahasia"`.
- Jangan expose dashboard ke jaringan tanpa autentikasi dan enkripsi.
- Video tidak disimpan. Hanya waktu, profil, hasil, dan APD yang kurang disimpan di SQLite.
- Kamera harus diberi pemberitahuan kepada pekerja dan persetujuan harus diperoleh sesuai kebutuhan lokal.

## Kontributor

Ikuti [CONTRIBUTING.md](CONTRIBUTING.md). Laporkan masalah keamanan melalui [SECURITY.md](SECURITY.md).
